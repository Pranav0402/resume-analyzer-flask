import csv
import re
from collections import defaultdict
from functools import lru_cache


MIN_MATCH_PERCENT = 30.0

# Clear, widely used equivalents. Keep these explicit so a short alias does not
# accidentally match an unrelated word in a resume.
SKILL_ALIASES = {
    "javascript": ("js",),
    "react": ("react.js", "reactjs"),
    "node.js": ("nodejs",),
    "machine learning": ("ml",),
    "artificial intelligence": ("ai",),
    "natural language processing": ("nlp",),
    "power bi": ("powerbi",),
    "aws": ("amazon web services",),
    "gcp": ("google cloud", "google cloud platform"),
    "ci/cd": ("ci cd", "continuous integration/continuous delivery"),
    "c#": ("c sharp",),
    ".net": ("dotnet",),
    "scikit-learn": ("scikit learn", "sklearn"),
    "rest apis": ("rest api",),
    "excel": ("microsoft excel", "ms excel"),
    "regression testing": ("regression retesting",),
    "bug reporting": ("bug identification & reporting", "bug identification and reporting"),
    "express.js": ("express",),
    "gpt-4/4o": ("gpt-4o",),
    "hugging face transformers": ("huggingface transformers",),
}

CANONICAL_SKILLS = {
    alias: canonical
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

SKILL_SUPPRESSIONS = {
    "documentation": {"defect documentation", "api documentation"},
    "reporting": {"bug reporting"},
    "validation": {"form validation"},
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
    if variant.casefold() in {"r", "c"}:
        # C and R are one-character language names; uppercase avoids incidental prose hits.
        return re.compile(r"(?<![A-Za-z0-9])" + re.escape(variant.upper()) + r"(?![A-Za-z0-9])")
    return re.compile(r"(?<!\w)" + phrase + r"(?!\w)", re.IGNORECASE)


def _variants_for(skill):
    return (skill, *SKILL_ALIASES.get(skill, ()))


def _clean_heading(line):
    line = re.sub(r"[*_`#]", "", line).strip()
    line = re.sub(r"^[\s•\-]+|[\s•\-]+$", "", line)
    return re.sub(r"\s+", " ", line).rstrip(":").strip().casefold()


def _skill_search_text(text):
    # Some PDF layouts extract the Technical Skills title separately from its
    # category lists. Collect those labeled lists directly when they exist.
    categories = list(SKILL_CATEGORY_PATTERN.finditer(text))
    if categories:
        sections = []
        for index, category in enumerate(categories):
            category_name = category.group(1).casefold()
            if category_name == "currently strengthening":
                continue
            end = categories[index + 1].start() if index + 1 < len(categories) else len(text)
            if category_name == "software testing":
                sections.append(category.group(1))
            sections.append(text[category.end():end])
        return "\n".join(sections)

    # PDF extraction may put a heading and its contents on the same line, so
    # find the heading in the full text instead of requiring an exact line.
    heading = re.search(r"\btechnical\s+skills?\b", text, re.IGNORECASE)
    if heading:
        skills_text = text[heading.end():]
    else:
        # Fall back to a standalone generic Skills heading when available.
        lines = text.splitlines(keepends=True)
        offset = 0
        skills_text = text
        for line in lines:
            if _clean_heading(line) in TECHNICAL_SKILLS_HEADINGS:
                skills_text = text[offset + len(line):]
                break
            offset += len(line)

    section_end = SECTION_BOUNDARY_PATTERN.search(skills_text)
    if section_end:
        skills_text = skills_text[:section_end.start()]

    # Do not report skills explicitly marked as future learning goals.
    strengthening = re.search(r"\bcurrently\s+strengthening\b", skills_text, re.IGNORECASE)
    if strengthening:
        skills_text = skills_text[:strengthening.start()]

    return skills_text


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


def _find_skills(text, skill_patterns):
    detected = {
        skill
        for skill, patterns in skill_patterns.items()
        if any(pattern.search(text) for pattern in patterns)
    }
    for general_skill, specific_skills in SKILL_SUPPRESSIONS.items():
        if general_skill in detected and detected & specific_skills:
            detected.remove(general_skill)
    return detected


def run_job_matching_analysis(resume_text, csv_path):
    profession_skills, skill_patterns = _load_skill_catalog(csv_path)
    detected_skills = _find_skills(_skill_search_text(resume_text), skill_patterns)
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
