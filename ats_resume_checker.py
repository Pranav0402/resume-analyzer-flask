import re


SECTION_ALIASES = {
    "Skills": (r"technical\s+skills?", r"skills", r"core\s+competencies", r"areas\s+of\s+expertise"),
    "Education": (r"education", r"academic\s+background"),
    "Experience": (r"work\s+experience", r"professional\s+experience", r"experience", r"employment\s+history"),
    "Projects": (r"academic\s+projects", r"projects?"),
}


def _section_present(text, aliases):
    lines = text.splitlines()
    patterns = [re.compile(r"^(?:" + alias + r")\s*(?::|\||\u2014|\u2013|-)?\s*$", re.IGNORECASE) for alias in aliases]
    for line in lines:
        cleaned = re.sub(r"[*_`#]", "", line).strip()
        if any(pattern.fullmatch(cleaned) for pattern in patterns):
            return True
        for alias in aliases:
            heading = re.compile(r"^(?:" + alias + r")\s*(?::|\||\u2014|\u2013|-)", re.IGNORECASE)
            if heading.match(cleaned):
                return True
        # PDF extraction can concatenate uppercase headings on a line.
        if cleaned.isupper() and any(re.search(r"\b(?:" + alias + r")\b", cleaned, re.IGNORECASE) for alias in aliases):
            return True
    # Fallback for PDF extractors that flatten headings into surrounding text.
    return any(re.search(r"\b(?:" + alias + r")\b", text, re.IGNORECASE) for alias in aliases)


def analyze_resume_ats(resume_text):
    text = resume_text or ""
    issues = []
    suggestions = []
    checks = {}

    for section, aliases in SECTION_ALIASES.items():
        present = _section_present(text, aliases)
        checks[section] = present
        if not present:
            issues.append(f"Could not identify a clear {section} section")
            suggestions.append(f"Add a clearly labeled '{section}' section if it is relevant to your background")

    word_count = len(re.findall(r"\b[\w+#.-]+\b", text))
    checks["word_count"] = word_count
    if word_count < 180:
        issues.append("Very little resume text was extracted")
        suggestions.append("Check that the PDF contains selectable text, or add more detail to the resume")
    elif word_count > 1200:
        issues.append("Resume text is unusually long")
        suggestions.append("Review the resume for repeated or nonessential content")

    has_email = bool(re.search(
        r"\b[A-Z0-9._%+-]+\s*@\s*[A-Z0-9-]+(?:\s*\.\s*[A-Z0-9-]+)+\b",
        text,
        re.IGNORECASE,
    ))
    has_phone = bool(re.search(r"(?:\+?\d[\d\s().-]{7,}\d)", text))
    checks["email"] = has_email
    checks["phone"] = has_phone
    if not has_email:
        issues.append("No email address was detected in the extracted text")
        suggestions.append("Include a readable email address in your contact section")
    if not has_phone:
        issues.append("No phone number was detected in the extracted text")
        suggestions.append("Include a readable phone number if employers should contact you by phone")

    replacement_count = text.count("\ufffd")
    checks["unreadable_character_count"] = replacement_count
    if replacement_count:
        issues.append("Some characters could not be read during text extraction")
        suggestions.append("Re-export the resume as a text-based PDF or upload the original DOCX")

    penalty = 0
    penalty += sum(10 for section in SECTION_ALIASES if not checks[section])
    penalty += 10 if word_count < 180 or word_count > 1200 else 0
    penalty += 5 if not has_email else 0
    penalty += 5 if not has_phone else 0
    penalty += 15 if replacement_count else 0

    return {
        "score": max(0, 100 - penalty),
        "issues": issues,
        "suggestions": suggestions,
        "checks": checks,
        "scope_note": "This is a basic text and section check, not a guarantee that every employer's ATS will parse or rank the resume correctly.",
    }
