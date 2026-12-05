import os
import re

from job_matching import (
    _compile_skill_pattern,
    _explicit_skill_text,
    _find_skills,
    _load_skill_catalog,
    _skill_search_text,
    normalize,
)


MIN_SKILL_MATCH = 0.65

# Wording commonly used in job descriptions that differs from the skill label.
# These aliases are local to ATS analysis and do not change job predictions.
ATS_SKILL_ALIASES = {
    "test case design": (
        "test cases", "test scenarios", "test case writing",
        "test case design",
    ),
    "automation testing": (
        "automated tests", "automated testing", "automated test scripts",
    ),
    "api testing": (
        "api tests", "rest api testing", "testing rest apis",
    ),
    "bug reporting": (
        "report bugs", "document bugs", "bug reports", "defect reporting",
    ),
    "bug tracking": ("track defects", "defect tracking"),
    "ui testing": ("ui/ux testing", "ui ux testing"),
    "attention to detail": ("detail-oriented", "detail oriented"),
}

SECTION_PATTERN = re.compile(
    r"(?i)\b(profile\s+summary|professional\s+summary|summary|"
    r"work\s+experience|professional\s+experience|experience|"
    r"academic\s+projects|projects?|education|technical\s+skills?|skills|"
    r"certifications?|strengths|achievements)\b"
)
RELEVANT_SECTION_NAMES = {
    "experience", "work experience", "professional experience",
    "projects", "project", "academic projects",
}
EDUCATION_REQUIREMENT_PATTERN = re.compile(
    r"\b(?:bachelor(?:'s)?|b\.tech|b\.e\.?|b\.sc\.?|master(?:'s)?|"
    r"m\.tech|m\.sc\.?|associate(?:'s)?|ph\.?d\.?|doctorate|degree)\b",
    re.IGNORECASE,
)
DEGREE_PATTERN = re.compile(
    r"\b(?:bachelor(?:'s)?|b\.tech|b\.e\.?|b\.sc\.?|master(?:'s)?|"
    r"m\.tech|m\.sc\.?|associate(?:'s)?|ph\.?d\.?|doctorate)\b",
    re.IGNORECASE,
)


def _load_ats_skill_patterns(csv_path=None):
    """Copy the shared catalog patterns and add ATS-only wording variants."""
    if csv_path is None:
        csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profession.csv")

    _, shared_patterns = _load_skill_catalog(os.path.abspath(csv_path))
    patterns = {skill: tuple(variants) for skill, variants in shared_patterns.items()}
    for raw_skill, aliases in ATS_SKILL_ALIASES.items():
        skill = normalize(raw_skill)
        extra = tuple(_compile_skill_pattern(alias) for alias in aliases)
        patterns[skill] = patterns.get(skill, ()) + extra
    return patterns


def _skill_set(text, patterns, is_job_description=False):
    if is_job_description:
        # JD skill mentions are requirements by context, including short labels
        # such as QA, SQL, and UI.
        return _find_skills(text, patterns, explicit_text=text)

    return _find_skills(
        _skill_search_text(text),
        patterns,
        explicit_text=_explicit_skill_text(text),
    )


def _split_chunks(text, min_len=16):
    chunks = []
    for piece in re.split(r"(?:\r?\n)+|(?<=[.!?;])\s+", text):
        chunk = re.sub(r"\s+", " ", piece).strip(" \t\u2022-*:")
        if len(chunk) >= min_len:
            chunks.append(chunk)
    return chunks


def _relevant_experience_text(resume_text):
    """Collect experience and project sections for evidence scoring."""
    headings = []
    offset = 0
    for line in resume_text.splitlines(keepends=True):
        visible = re.sub(r"[*_`#]", "", line).strip()
        if not visible:
            offset += len(line)
            continue
        # Accept standalone headings, heading labels followed by a colon, or
        # uppercase section labels. Do not treat prose like "years of experience"
        # as an Experience section.
        for match in SECTION_PATTERN.finditer(visible):
            title = match.group(1).casefold()
            tail = visible[match.end():].strip()
            is_heading = (
                not tail
                or tail.startswith((":", "|", "-", "\u2014", "\u2013"))
                or visible.isupper()
            )
            if is_heading:
                headings.append((offset + match.start(), offset + match.end(), title))
        offset += len(line)

    sections = []
    for index, (start, heading_end, title) in enumerate(headings):
        if title not in RELEVANT_SECTION_NAMES:
            continue
        end = headings[index + 1][0] if index + 1 < len(headings) else len(resume_text)
        section = resume_text[heading_end:end].strip()
        if section:
            sections.append(section)
    if sections:
        return "\n".join(sections)

    # Some PDF extractors flatten headings into neighboring text. In that case,
    # use only action-oriented work/project sentences as experience evidence.
    action = re.compile(
        r"\b(?:performed|identified|tested|checked|built|developed|implemented|"
        r"integrated|processed|generated|applied|created|designed|conducted|"
        r"automated|managed|analyzed|analysed|collaborated|delivered|deployed)\b",
        re.IGNORECASE,
    )
    action_positions = list(action.finditer(resume_text))
    windows = []
    for index, match in enumerate(action_positions):
        start = max(0, match.start() - 100)
        next_action = action_positions[index + 1].start() if index + 1 < len(action_positions) else len(resume_text)
        end = min(next_action, match.end() + 450)
        windows.append(resume_text[start:end])
    return "\n".join(windows)


def _find_evidence(text, skill, patterns):
    # Prefer a local excerpt around the actual skill mention. PDF text can be
    # flattened into one long line, so sentence splitting alone is unreliable.
    for pattern in patterns.get(skill, ()):
        match = pattern.search(text)
        if match:
            start = max(0, match.start() - 90)
            end = min(len(text), match.end() + 150)
            excerpt = re.sub(r"\s+", " ", text[start:end]).strip()
            if start:
                excerpt = "…" + excerpt
            if end < len(text):
                excerpt += "…"
            return excerpt[:280]
    return skill


def _education_score(resume_text, job_description):
    if not EDUCATION_REQUIREMENT_PATTERN.search(job_description):
        return None

    resume_has_degree = bool(DEGREE_PATTERN.search(resume_text))
    education_heading = bool(re.search(r"\beducation\b", resume_text, re.IGNORECASE))
    if not resume_has_degree or not education_heading:
        return 0.0

    requested_fields = [
        field for field in (
            "computer science", "information technology", "software engineering",
            "engineering", "mathematics", "statistics",
        )
        if field in job_description.casefold()
    ]
    if not requested_fields or "related field" in job_description.casefold():
        return 100.0
    if any(field in resume_text.casefold() for field in requested_fields):
        return 100.0
    return 50.0


def build_suggestions(components, missing):
    suggestions = []
    if components["skills"] < 70:
        suggestions.append("If you have relevant skills, state them clearly; otherwise, consider developing the highest-priority missing skills.")
    if components["experience"] < 50:
        suggestions.append("Add specific project or work examples that show how you used the required skills.")
    if components["education"] == 0:
        suggestions.append("Make your degree and field of study easy to find in an Education section.")
    if missing:
        suggestions.append("Unmatched listed skills: " + ", ".join(missing[:6]) + ".")
    return suggestions


def calculate_semantic_ats_score(resume_text, job_description):
    """Return a transparent, skill-based compatibility estimate for an ATS JD."""
    patterns = _load_ats_skill_patterns()
    jd_skills = _skill_set(job_description, patterns, is_job_description=True)
    resume_skills = _skill_set(resume_text, patterns)

    # A general desktop automation project is not evidence of test automation.
    if "automation testing" in jd_skills:
        jd_skills.discard("automation")
        resume_for_automation = _skill_search_text(resume_text)
        if not re.search(
            r"\b(?:test\s+automation|automation\s+testing|automated\s+test(?:s|ing)?|test\s+scripts)\b",
            resume_for_automation,
            re.IGNORECASE,
        ):
            resume_skills.discard("automation")

    if not jd_skills:
        return {
            "score": 0.0,
            "components": {"skills": 0.0, "experience": 0.0, "education": None},
            "matched_pairs": [],
            "unmatched": [],
            "suggestions": ["Add a job description with specific skills or qualifications to compare."],
            "score_note": "No recognized job requirements were found, so a meaningful score could not be calculated.",
        }

    matched = jd_skills & resume_skills
    missing = sorted(jd_skills - resume_skills)
    skills_score = len(matched) / len(jd_skills) * 100

    experience_text = _relevant_experience_text(resume_text)
    experience_skills = _skill_set(experience_text, patterns) if experience_text else set()
    experience_score = (
        len(jd_skills & experience_skills) / len(jd_skills) * 100
        if experience_text else 0.0
    )
    education_score = _education_score(resume_text, job_description)

    weighted_scores = [(0.60, skills_score), (0.30, experience_score)]
    if education_score is not None:
        weighted_scores.append((0.10, education_score))
    total_weight = sum(weight for weight, _ in weighted_scores)
    total_score = sum(weight * score for weight, score in weighted_scores) / total_weight

    matched_pairs = [
        {
            "jd": skill,
            "resume": _find_evidence(resume_text, skill, patterns),
            "similarity": 100.0,
        }
        for skill in sorted(matched)
    ][:8]
    components = {
        "skills": round(skills_score, 1),
        "experience": round(experience_score, 1),
        "education": round(education_score, 1) if education_score is not None else None,
    }

    return {
        "score": round(total_score, 1),
        "components": components,
        "matched_pairs": matched_pairs,
        "unmatched": missing,
        "suggestions": build_suggestions(components, missing),
        "score_note": "Estimate based on recognized skill overlap, evidence in work/projects, and stated education requirements. It is not a score issued by an employer's ATS.",
    }
