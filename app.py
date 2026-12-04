from flask import Flask, request, render_template, jsonify
from werkzeug.exceptions import RequestEntityTooLarge
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
import pymupdf
import os
from dotenv import load_dotenv

load_dotenv()

from job_matching import run_job_matching_analysis
from enhanced_resume import generate_resume_summary
from semantic_ats import calculate_semantic_ats_score
from ats_resume_checker import analyze_resume_ats

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024


@app.errorhandler(RequestEntityTooLarge)
def handle_large_upload(_error):
    return jsonify({"error": "The uploaded file is too large. Maximum size is 4 MB."}), 413

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROFESSION_CSV = os.path.join(BASE_DIR, "profession.csv")


# ---------------- FILE TEXT EXTRACTION ----------------
def extract_text_from_file(file):
    name = file.filename.lower()

    if name.endswith(".pdf"):
        with pymupdf.open(stream=file.read(), filetype="pdf") as pdf:
            return "\n".join(page.get_text("text", sort=True) for page in pdf)

    if name.endswith(".docx"):
        doc = Document(file)
        paragraphs = []
        for element in doc.element.body.iterchildren():
            if isinstance(element, CT_P):
                paragraph = Paragraph(element, doc).text.strip()
                if paragraph:
                    paragraphs.append(paragraph)
            elif isinstance(element, CT_Tbl):
                table = Table(element, doc)
                for row in table.rows:
                    cells = []
                    seen_cells = set()
                    for cell in row.cells:
                        if id(cell._tc) in seen_cells:
                            continue
                        seen_cells.add(id(cell._tc))
                        cell_text = " ".join(
                            paragraph.text.strip()
                            for paragraph in cell.paragraphs
                            if paragraph.text.strip()
                        )
                        if cell_text:
                            cells.append(cell_text)
                    if cells:
                        paragraphs.append(" | ".join(cells))
        return "\n".join(paragraphs)

    raise ValueError("Unsupported file format")


# ---------------- HOME ----------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------- ANALYZE ----------------
@app.route("/analyze", methods=["POST"])
def analyze():
    resume = request.files.get("resume")
    jd = request.form.get("job_description", "").strip()
    analysis_type = request.form.get("analysis_type")

    if not resume or resume.filename == "":
        return jsonify({"error": "Resume required"}), 400

    if not resume.filename.lower().endswith((".pdf", ".docx")):
        return jsonify({"error": "Upload a PDF or DOCX file"}), 400

    try:
        resume_text = extract_text_from_file(resume)
    except Exception:
        return jsonify({"error": "Could not read this file. Please upload a valid PDF or DOCX."}), 400
    if len(resume_text) < 50:
        return jsonify({"error": "Resume text too short"}), 400

    # ---------------- JOB PREDICTION ----------------
    if analysis_type == "job_prediction":
        result = run_job_matching_analysis(resume_text, PROFESSION_CSV)
        return render_template("job_results.html", result=result, active_tab="job")

    # ---------------- ATS COMPATIBILITY ----------------
    if analysis_type == "ats_match":
        if not jd:
            return jsonify({"error": "Job description required"}), 400

        result = calculate_semantic_ats_score(resume_text, jd.lower())
        return render_template("ats_score_results.html", result=result, show_pairs=True,
                               show_missing=True, active_tab="ats")

    # ---------------- ATS RESUME CHECKER ----------------
    if analysis_type == "resume_ats":
        result = analyze_resume_ats(resume_text)
        return render_template("ats_resume_checker.html", result=result,
                               active_tab="resume_ats")

    # ---------------- RESUME SUMMARY ----------------
    if analysis_type == "resume_summary":
        structure, formatting = generate_resume_summary(resume_text)
        return render_template("resume_summary.html",
                               result={"structure": structure, "formatting": formatting},
                               active_tab="summary")

    return jsonify({"error": "Invalid analysis type"}), 400



# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run()
