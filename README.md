# AI Resume Analyzer (Flask + ATS Scoring)

An intelligent Resume Analyzer built with Flask that evaluates resumes using ATS (Applicant Tracking System) principles. It provides a score, matches relevant job roles, and suggests improvements to increase selection chances. > A Flask-based intelligent system that analyzes resumes using ATS scoring, semantic NLP techniques, and job-role matching to improve candidate selection chances.

---

Key Highlights

* ATS-based resume scoring using keyword matching
* Job description matching with TF-IDF cosine similarity
* Job role matching based on skills and domain
* Actionable suggestions to improve resume quality
* Fast and simple web interface using Flask

---

Tech Stack

* **Backend:** Python, Flask
* **Frontend:** HTML, CSS (Jinja Templates)
* **Data Processing:** NLP-based text analysis
* **Dataset:** CSV (profession/job roles)

---

Project Structure

```bash
resume-analyzer-flask/
│── app.py                  # Main Flask application
│── ats_resume_checker.py   # ATS scoring logic
│── job_matching.py         # Job role matching
│── enhanced_resume.py      # Resume improvement suggestions
│── semantic_ats.py         # Semantic analysis
│── courses.py              # Course recommendations
│── templates/              # HTML templates (UI)
│── models/                 # Supporting modules/models
│── requirements.txt        # Dependencies
│── profession.csv          # Dataset
│── README.md
│── .gitignore
```

---

Installation & Setup

Clone the repository

```bash
git clone https://github.com/Pranav0402/resume-analyzer-flask.git
cd resume-analyzer-flask
```

Create a Python 3.12 virtual environment

```bash
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies

```bash
pip install -r requirements.txt
```

Run the application

```bash
python app.py
```

Open in browser

```
http://127.0.0.1:5000/
```

---

Deploy to Vercel

Import this GitHub repository as a Vercel project and keep the project root set to the directory containing `app.py`. Vercel detects the Flask app and installs dependencies from `requirements.txt`; no build command or environment variables are required.

Resume uploads are limited to 4 MB to fit the Vercel Function request payload limit. Job description matching uses TF-IDF cosine similarity and does not download a transformer model at startup. Uploaded resumes are processed in memory and are not saved to disk.

---

How It Works

1. User uploads a resume
2. System extracts and processes text
3. ATS score is calculated using keyword matching
4. Resume text is compared with the job description using TF-IDF similarity
5. Relevant job roles are suggested
6. Improvement tips are generated

---

Screenshots

![Home](screenshots/Home.png)
![Job Prediction](screenshots/JP.png)
![ATS Resume Checker](screenshots/ATS%20Resume%20Checker.png)
![ATS Compatibility Score](screenshots/ATS%20Compatibility%20Score.png)

---

Use Cases

* Students preparing for campus placements
* Job seekers optimizing resumes for ATS systems
* Career guidance and skill gap identification

---

Future Improvements

* Integration with real job APIs (LinkedIn, Indeed)
* Advanced ML model for scoring
* Resume PDF parsing enhancements
* User login & dashboard

---

Contributing

Contributions are welcome. Feel free to fork the repo and submit a pull request.

---

Author

**Pranav Zaware**
GitHub: https://github.com/Pranav0402

---
