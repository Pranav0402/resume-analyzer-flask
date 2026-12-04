import csv
import re
from collections import defaultdict
from functools import lru_cache


MIN_MATCH_PERCENT = 30.0

# Clear, widely used equivalents. Keep these explicit so a short alias does not
# accidentally match an unrelated word in a resume.
SKILL_ALIASES = {
    "c++": ("cpp",),
    "c#": ("csharp", "c sharp"),
    "javascript": ("js", "es6"),
    "typescript": ("ts",),
    "react": ("react.js", "reactjs"),
    "node.js": ("nodejs", "node"),
    "express.js": ("expressjs", "express"),
    "next.js": ("nextjs",),
    "vue.js": ("vuejs",),
    "angular": ("angularjs",),
    "go": ("golang",),
    "machine learning": ("ml",),
    "deep learning": ("dl",),
    "artificial intelligence": ("ai",),
    "natural language processing": ("nlp",),
    "computer vision": ("cv",),
    "generative ai": ("genai", "gen ai"),
    "large language models": ("llm", "llms"),
    "power bi": ("powerbi", "microsoft power bi"),
    "excel": ("ms excel", "microsoft excel"),
    "kubernetes": ("k8s",),
    "aws": ("amazon web services",),
    "gcp": ("google cloud", "google cloud platform"),
    "azure": ("microsoft azure",),
    "ci/cd": (
        "cicd", "ci cd", "continuous integration",
        "continuous deployment", "continuous delivery",
        "continuous integration/continuous delivery",
    ),
    "infrastructure as code": ("iac",),
    "quality assurance": ("qa",),
    "regression testing": ("regression retesting",),
    "automation testing": ("test automation",),
    "jira": (),
    "rest apis": ("rest api", "restful api"),
    "tally": ("tally erp 9", "tally prime"),
    "customer relationship management": ("crm",),
    "search engine optimization": ("seo",),
    "pay-per-click": ("ppc", "pay per click"),
    "electronic health records": (
        "ehr", "emr", "electronic medical records",
        "electronic medical records (emr)",
    ),
    "mergers & acquisitions": ("m&a", "mergers and acquisitions"),
    "generally accepted accounting principles": ("gaap",),
    "enterprise resource planning": ("erp",),
    "database management systems": (
        "database management system", "dbms",
    ),
    "user interface": ("ui",),
    "user experience": ("ux",),
    "etl": ("extract, transform, load", "extract transform load"),
    "transmission control protocol/internet protocol": ("tcp/ip",),
    "google ads": ("google adwords", "adwords"),
    "search engine marketing": ("sem",),
    ".net": ("dotnet",),
    "scikit-learn": ("scikit learn", "sklearn"),
    "bug reporting": ("bug identification & reporting", "bug identification and reporting"),
    "gpt-4/4o": ("gpt-4o", "gpt-4"),
    "hugging face transformers": ("hugging face", "huggingface transformers"),
    "web application testing": (
        "testing of web applications", "testing web applications",
        "web applications testing", "web app testing",
    ),
    "openai whisper": ("whisper",),
    "opencv": ("open cv",),
    "mediapipe": ("media pipe",),
    "yolov8": ("yolo v8", "yolo-v8"),
    "ocr": ("optical character recognition",),
    "pymupdf": ("py mu pdf", "fitz"),
    "python-docx": ("python docx",),
}

CANONICAL_SKILLS = {
    alias.casefold(): canonical
    for canonical, aliases in SKILL_ALIASES.items()
    for alias in aliases
}

EXTRA_SKILLS = {
    "c",
    "software testing",
    "manual testing",
    "functional testing",
    "ui testing",
    "form validation",
    "regression testing",
    "bug reporting",
    "defect documentation",
    "test case design",
    "test automation",
    "api testing",
    "jira",
    "selenium",
    "pytest",
    "rest apis",
    "git",
    "generative ai",
    "prompt engineering",
    "agentic ai",
    "gpt-4/4o",
    "hugging face transformers",
    "n8n",
    "pyautogui",
    "express.js",
    "flask",
    "mysql",
    "opencv",
    "mediapipe",
    "openai whisper",
    "spacy",
    "yolov8",
    "ocr",
    "pymupdf",
    "python-docx",
    "tkinter",
    "speech recognition",
    "gesture recognition",
}

TECHNICAL_SKILLS_HEADINGS = {
    "technical skills",
    "technical skill",
    "skills",
    "skills & tools",
    "skills and tools",
    "technical expertise",
    "technical proficiencies",
}

SECTION_HEADINGS = {
    "profile summary",
    "professional summary",
    "summary",
    "experience",
    "work experience",
    "professional experience",
    "education",
    "projects",
    "certifications",
    "strengths",
    "achievements & extra-curricular activities",
    "achievements and extra-curricular activities",
    "achievements & extracurricular activities",
    "achievements and extracurricular activities",
}

SECTION_BOUNDARY_PATTERN = re.compile(
    r"\b(?:profile\s+summary|professional\s+summary|summary|"
    r"work\s+experience|professional\s+experience|experience|education|"
    r"projects|certifications|strengths|"
    r"achievements\s+(?:&|and)\s+extra[-\s]?curricular\s+activities|"
    r"achievements\s+(?:&|and)\s+extracurricular\s+activities)\b",
    re.IGNORECASE,
)

SKILL_CATEGORY_PATTERN = re.compile(
    r"(?i)(software\s+testing|programming|"
    r"databases\s*&\s*visualization|ai\s*&\s*data|"
    r"web\s*&\s*automation|currently\s+strengthening)"
    r"[ \t]*(?::|\||—|–|-(?=\s)|(?=\r?\n))[ \t]*"
)

SKILL_SECTION_PATTERN = re.compile(
    r"(?i)\b(?:technical\s+skills?|skills(?:\s+(?:&|and)\s+(?:tools|technologies))?|"
    r"core\s+(?:skills|competencies)|key\s+skills|areas\s+of\s+expertise|"
    r"technical\s+(?:expertise|proficiencies)|tools\s*(?:&|and)\s*technologies|"
    r"tech\s+stack)\b"
)

SKILL_REGION_END_PATTERN = re.compile(
    r"(?i)\b(?:year|degree|institute|cgpa|percentage|"
    r"profile\s+summary|professional\s+summary|summary|experience|"
    r"work\s+experience|education|projects|certifications|strengths|"
    r"achievements\s+(?:&|and)\s+extra[-\s]?curricular\s+activities)\b"
)

CONTEXTUAL_SKILLS = {
    "ats", "database", "databases", "github", "linkedin",
    "navigation", "quality assurance", "scheduling", "workflows",
}

SKILL_SUPPRESSIONS = {
    "documentation": {"defect documentation", "api documentation"},
    "reporting": {"bug reporting"},
    "validation": {"form validation"},
    "transformers": {"hugging face transformers"},
}


def normalize(skill):
    """Normalize labels and supported aliases to one canonical skill name."""
    skill = re.sub(r"\s+", " ", skill.strip().casefold())
    return CANONICAL_SKILLS.get(skill, skill)


def _compile_skill_pattern(variant):
    # Allow common separators between words (for example, "machine-learning")
    # while requiring non-word boundaries so Java won't match JavaScript.
    pieces = re.split(r"(\s+)", variant.strip())
    phrase = "".join(
        r"[\s._/-]+" if piece.isspace() else re.escape(piece)
        for piece in pieces
    )
    if variant.casefold() in {"r", "c", "go", "cv"}:
        # C and R are one-character language names; uppercase avoids incidental prose hits.
        suffix = r"(?![A-Za-z0-9+#])" if variant.casefold() == "c" else r"(?![A-Za-z0-9])"
        return re.compile(r"(?<![A-Za-z0-9])" + re.escape(variant.upper()) + suffix)
    return re.compile(r"(?<!\w)" + phrase + r"(?!\w)", re.IGNORECASE)


def _variants_for(skill):
    return (skill, *SKILL_ALIASES.get(skill, ()))


def _clean_heading(line):
    line = re.sub(r"[*_`#]", "", line).strip()
    line = re.sub(r"^[\s•\-]+|[\s•\-]+$", "", line)
    return re.sub(r"\s+", " ", line).rstrip(":").strip().casefold()


def _skill_search_text(text):
    text = _prepare_resume_text(text)
    # Category names are labels, not skills (for example, "Databases & Visualization").
    return SKILL_CATEGORY_PATTERN.sub(
        lambda match: " software testing "
        if match.group(1).casefold() == "software testing"
        else " ",
        text,
    )


def _prepare_resume_text(text):
    # Drop contact details before the first recognizable resume section.
    section_starts = [m.start() for m in SECTION_BOUNDARY_PATTERN.finditer(text)]
    section_starts.extend(m.start() for m in SKILL_SECTION_PATTERN.finditer(text))
    if section_starts and min(section_starts) < 1000:
        text = text[min(section_starts):]

    # Exclude skills the candidate explicitly labels as learning goals. Stop at
    # the next section heading so later projects and experience remain searchable.
    text = re.sub(
        r"(?is)\bcurrently\s+strengthening\b.*?(?=\b(?:year|degree|institute|cgpa|"
        r"experience|projects|education|certifications|profile\s+summary|achievements)\b|$)",
        " ",
        text,
    )
    # A job objective is not evidence that the candidate already has that skill.
    return re.sub(
        r"(?i)\bseeking\b[^.!?\r\n]{0,240}(?:[.!?]|(?=\r?\n|$))",
        " ",
        text,
    )


def _explicit_skill_text(text):
    text = _prepare_resume_text(text)
    categories = list(SKILL_CATEGORY_PATTERN.finditer(text))
    if categories:
        regions = []
        for index, category in enumerate(categories):
            if category.group(1).casefold() == "currently strengthening":
                continue
            end = categories[index + 1].start() if index + 1 < len(categories) else len(text)
            section_end = SKILL_REGION_END_PATTERN.search(text, category.end(), end)
            if section_end:
                end = section_end.start()
            regions.append(text[category.end():end])
        return "\n".join(regions)

    headings = list(SKILL_SECTION_PATTERN.finditer(text))
    regions = []
    for heading in headings:
        boundary = SECTION_BOUNDARY_PATTERN.search(text, heading.end())
        end = boundary.start() if boundary else len(text)
        regions.append(text[heading.end():end])
    return "\n".join(regions)


@lru_cache(maxsize=4)
def _load_skill_catalog(csv_path):
    profession_skills = defaultdict(set)
    skill_patterns = {}

    with open(csv_path, encoding="utf-8-sig", newline="") as csv_file:
        for row in csv.DictReader(csv_file):
            profession = (row.get("Profession") or "").strip()
            skill_list = row.get("Skills") or ""

            # The source file contains repeated header rows between sections.
            if not profession or profession.casefold() == "profession":
                continue

            for raw_skill in skill_list.split(","):
                skill = normalize(raw_skill)
                if not skill:
                    continue

                profession_skills[profession].add(skill)
                if skill not in skill_patterns:
                    skill_patterns[skill] = tuple(
                        _compile_skill_pattern(variant)
                        for variant in _variants_for(skill)
                    )

    for raw_skill in EXTRA_SKILLS:
        skill = normalize(raw_skill)
        skill_patterns.setdefault(
            skill,
            tuple(_compile_skill_pattern(variant) for variant in _variants_for(skill)),
        )

    return dict(profession_skills), skill_patterns


def _matching_catalog_skills(text, skill_patterns):
    return {
        skill
        for skill, patterns in skill_patterns.items()
        if any(pattern.search(text) for pattern in patterns)
    }


def _find_skills(text, skill_patterns, explicit_text=""):
    detected = _matching_catalog_skills(text, skill_patterns)
    explicit = _matching_catalog_skills(explicit_text, skill_patterns)
    detected -= CONTEXTUAL_SKILLS - explicit
    for general_skill, specific_skills in SKILL_SUPPRESSIONS.items():
        if general_skill in detected and detected & specific_skills:
            detected.remove(general_skill)
    return detected


def run_job_matching_analysis(resume_text, csv_path):
    profession_skills, skill_patterns = _load_skill_catalog(csv_path)
    detected_skills = _find_skills(
        _skill_search_text(resume_text),
        skill_patterns,
        _explicit_skill_text(resume_text),
    )
    results = []

    for profession, skills in profession_skills.items():
        matched = skills & detected_skills
        if not matched:
            continue

        match_percent = len(matched) / len(skills) * 100
        if match_percent < MIN_MATCH_PERCENT:
            continue

        results.append({
            "profession": profession,
            "match_percent": round(match_percent, 1),
            "match_count": len(matched),
            "total_skills": len(skills),
        })

    results.sort(key=lambda result: (-result["match_percent"], result["profession"]))

    return {
        "matches": results[:5],
        "skills": sorted(detected_skills),
    }
