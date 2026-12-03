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
    "c/c++": ("c++",),
    "c#": ("c sharp",),
    ".net": ("dotnet",),
    "scikit-learn": ("scikit learn", "sklearn"),
    "rest apis": ("rest api",),
    "excel": ("microsoft excel", "ms excel"),
}

CANONICAL_SKILLS = {
    alias: canonical
    for canonical, aliases in SKILL_ALIASES.items()
    for alias in aliases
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
    if variant.casefold() == "r":
        # R is a one-character language name; uppercase avoids incidental prose hits.
        return re.compile(r"(?<![A-Za-z0-9])R(?![A-Za-z0-9])")
    return re.compile(r"(?<!\w)" + phrase + r"(?!\w)", re.IGNORECASE)


def _variants_for(skill):
    return (skill, *SKILL_ALIASES.get(skill, ()))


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

    return dict(profession_skills), skill_patterns


def _find_skills(text, skill_patterns):
    return {
        skill
        for skill, patterns in skill_patterns.items()
        if any(pattern.search(text) for pattern in patterns)
    }


def run_job_matching_analysis(resume_text, csv_path):
    profession_skills, skill_patterns = _load_skill_catalog(csv_path)
    detected_skills = _find_skills(resume_text, skill_patterns)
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
