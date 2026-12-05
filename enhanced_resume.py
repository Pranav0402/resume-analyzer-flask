import re


def _has_heading(text, *names):
    aliases = [re.compile(r"^(?:" + re.escape(name).replace(r"\ ", r"\s+") + r")\s*(?::|\||\u2014|\u2013|-)?\s*$", re.IGNORECASE) for name in names]
    for line in text.splitlines():
        cleaned = re.sub(r"[*_`#]", "", line).strip()
        if any(pattern.fullmatch(cleaned) for pattern in aliases):
            return True
        if cleaned.isupper() and any(
            re.search(r"\b" + re.escape(name).replace(r"\ ", r"\s+") + r"\b", cleaned, re.IGNORECASE)
            for name in names
        ):
            return True
        for name in names:
            prefix = re.compile(r"^\s*" + re.escape(name).replace(r"\ ", r"\s+") + r"\s*(?::|\||\u2014|\u2013|-)", re.IGNORECASE)
            if prefix.match(cleaned):
                return True
    # PDF extraction may place a heading on the same line as nearby text.
    return any(
        re.search(r"\b" + re.escape(name).replace(r"\ ", r"\s+") + r"\b", text, re.IGNORECASE)
        for name in names
    )


def generate_resume_summary(text):
    text = text or ""
    structure = []
    formatting = []

    if not _has_heading(text, "professional summary", "profile summary", "career summary", "objective", "profile"):
        structure.append("Add a concise professional summary focused on the roles you are targeting.")

    has_skills = _has_heading(text, "technical skills", "skills", "core competencies", "areas of expertise")
    skill_category_patterns = (
        r"\bprogramming\b",
        r"\bsoftware\s+testing\b",
        r"\bweb\s*&\s*automation\b",
        r"\bai\s*&\s*data\b",
        r"\bdatabases\s*&\s*visualization\b",
        r"\btools\b",
        r"\btechnologies\b",
    )
    has_skill_categories = sum(
        bool(re.search(pattern, text, re.IGNORECASE))
        for pattern in skill_category_patterns
    ) >= 2
    if has_skills and not has_skill_categories:
        structure.append("Group skills into clear categories so relevant qualifications are easy to scan.")
    elif not has_skills:
        structure.append("Add a clearly labeled Skills section for relevant technical and professional skills.")

    if not _has_heading(text, "projects", "academic projects", "project experience"):
        structure.append("Add a Projects section for substantial academic or personal projects.")

    if not _has_heading(text, "certifications", "certificates", "certification & achievements", "certifications & achievements"):
        if re.search(r"\b(?:certified|certification|certificate)\b", text, re.IGNORECASE):
            structure.append("Group your certificates under a clearly labeled Certifications section.")

    if not _has_heading(text, "education", "academic background"):
        structure.append("Add an Education section with your degree, institution, and expected graduation date.")

    bullet_markers = set(re.findall(r"(?m)^\s*([\u2022\u25aa*]|-)(?=\s)", text))
    if len(bullet_markers) > 1:
        formatting.append("Use one bullet style consistently throughout the resume.")
    if re.search(r"\n{3,}", text):
        formatting.append("Reduce unusually large blank gaps between text sections.")

    return structure, formatting
