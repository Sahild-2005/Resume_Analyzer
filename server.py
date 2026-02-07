# server.py - FINAL, CLEAN, ATS-READY 

from flask import Flask, request, jsonify, render_template, send_from_directory
from werkzeug.utils import secure_filename
from flask_cors import CORS
import os
import sqlite3
import json

# ===== ATS Semantic Matching =====
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# ===== Gemini AI =====
from google import genai
from google.genai import types


# ---------------- CONFIG ----------------

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

DATABASE = 'resume_analyzer.db'

# Load SBERT once
sbert_model = SentenceTransformer("all-MiniLM-L6-v2")

# Initialize Gemini
client = None
if os.getenv("GEMINI_API_KEY"):
    client = genai.Client()
else:
    print("WARNING: GEMINI_API_KEY not set. AI feedback will be skipped.")


# ---------------- HELPERS ----------------

def safe_json_load(text):
    try:
        start = text.find('{')
        end = text.rfind('}')
        if start != -1 and end != -1:
            return json.loads(text[start:end + 1])
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# === STEP 3: Deterministic Semantic Matching ===
def calculate_semantic_similarity(resume_text, jd_text):
    resume_vec = sbert_model.encode([resume_text])
    jd_vec = sbert_model.encode([jd_text])
    score = cosine_similarity(resume_vec, jd_vec)[0][0]
    return float(round(score, 4))  # Python float (JSON safe)


# ---------------- DATABASE ----------------

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            email TEXT UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS files (
            file_id INTEGER PRIMARY KEY,
            user_id INTEGER,
            filename TEXT,
            filepath TEXT,
            extracted_text TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            application_id INTEGER PRIMARY KEY,
            user_id INTEGER,
            resume_file_id INTEGER,
            desired_role TEXT,
            company_name TEXT,
            job_description_text TEXT,
            ai_analysis_json TEXT,
            applied_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, email) VALUES (1, 'dummy@example.com')"
    )

    conn.commit()
    conn.close()


# ---------------- ROUTES ----------------

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/files/<filename>')
def serve_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/analyze', methods=['POST'])
def analyze_resume():
    if 'resumeFile' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['resumeFile']
    filename = secure_filename(file.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    # MOCK resume extraction (replace later)
    extracted_text = (
        "Backend developer with Java, SQL, REST APIs, "
        "team leadership and 5 years experience."
    )

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO files (user_id, filename, filepath, extracted_text) VALUES (?, ?, ?, ?)",
        (1, filename, filepath, extracted_text)
    )
    file_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({
        "fileId": file_id,
        "filename": filename
    })


@app.route('/api/save_application_details', methods=['POST'])
def save_application_details():
    data = request.get_json()

    resume_file_id = data['resume_file_id']
    desired_role = data['desired_role']
    company_name = data['company_name']
    job_description_text = data['job_description_text']

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT extracted_text FROM files WHERE file_id = ?",
        (resume_file_id,)
    )
    row = cursor.fetchone()
    resume_text = row['extracted_text']

    # -------- STEP 3D: Semantic Matching --------
    semantic_similarity = calculate_semantic_similarity(
        resume_text,
        job_description_text
    )

    ats_score = float(round(semantic_similarity * 100, 2))

    print("[ATS] Semantic Similarity:", semantic_similarity)
    print("[ATS] ATS Score:", ats_score)

    ai_feedback = {
        "ats_score": ats_score,
        "semantic_similarity": semantic_similarity
    }

    # -------- AI Feedback (Explain Only) --------
    if client:
        prompt = f"""
        ATS Score: {ats_score}%

        Resume:
        {resume_text}

        Job Description:
        {job_description_text}

        Explain why this score was given and how to improve the resume.
        """

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )

        parsed = safe_json_load(response.text)
        if parsed:
            ai_feedback["ai_feedback"] = parsed

    # -------- SAVE RESULT --------
    cursor.execute(
        """
        INSERT INTO applications
        (user_id, resume_file_id, desired_role, company_name, job_description_text, ai_analysis_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            1,
            resume_file_id,
            desired_role,
            company_name,
            job_description_text,
            json.dumps(ai_feedback)
        )
    )

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "application_id": cursor.lastrowid,
        "ats_score": ats_score,
        "company": company_name,
        "status": (
            "Strong Match" if ats_score >= 75 else
            "Moderate Match" if ats_score >= 50 else
            "Low Match"
        )
    })



# ---------------- RUN ----------------

if __name__ == '__main__':
    setup_database()
    app.run(debug=True)
