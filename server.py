# server.py - FINAL, ROBUST CODE (Combines structured output with text cleansing)

from flask import Flask, request, jsonify, render_template, send_from_directory
from werkzeug.utils import secure_filename
import os
import sqlite3
from flask_cors import CORS 
import json 
from google import genai 
from google.genai import types 

# --- Configuration ---
app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}) 

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

DATABASE = 'resume_analyzer.db' 

# Initialize the Gemini Client
client = None
if os.getenv("GEMINI_API_KEY"):
    try:
        client = genai.Client()
    except Exception as e:
        print(f"ERROR: Could not initialize Gemini client. Check API key. Error: {e}")
else:
    print("WARNING: GEMINI_API_KEY environment variable is not set. AI analysis will be skipped.")


# --- ROBUST JSON PARSING HELPER (Essential for handling messy AI output) ---
def safe_json_load(text):
    """
    Safely attempts to extract and parse a JSON object from text 
    by finding the first '{' and last '}' characters.
    """
    try:
        # 1. Find the first '{' and the last '}'
        start = text.find('{')
        end = text.rfind('}')
        
        if start != -1 and end != -1:
            json_string = text[start:end+1]
            return json.loads(json_string)
        
        # 2. Try direct load if boundary markers aren't helpful
        return json.loads(text)
    
    except json.JSONDecodeError as e:
        # Log the parsing failure for debugging
        print(f"Failed to parse JSON even with cleanup: {e}")
        return None 

# --- Database Helper Functions ---

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def setup_database():
    """Initializes the required tables if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            email TEXT NOT NULL UNIQUE
        );
    """)
    cursor.execute("INSERT OR IGNORE INTO users (user_id, email) VALUES (?, ?)", (1, 'dummy_user@example.com'))
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS files (
            file_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            extracted_text TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            application_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            resume_file_id INTEGER NOT NULL,
            desired_role TEXT NOT NULL,
            company_name TEXT NOT NULL,
            job_description_text TEXT,
            ai_analysis_json TEXT,  
            applied_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            FOREIGN KEY (resume_file_id) REFERENCES files(file_id)
        );
    """)
    
    conn.commit()
    conn.close()

# --- API Endpoints ---

@app.route('/')
def index():
    return render_template('index.html') 

@app.route('/files/<filename>', methods=['GET'])
def get_file(filename):
    """Serves the uploaded file for the iframe preview."""
    print(f"Serving file: {filename}")
    return send_from_directory(
        app.config['UPLOAD_FOLDER'],
        filename,
        as_attachment=False
    )

@app.route('/analyze', methods=['POST'])
def analyze_resume():
    """Handles file upload, saves the file to DB, and returns the file ID and filename."""
    if 'resumeFile' not in request.files:
        return jsonify({'error': 'No file part in the request'}), 400

    file = request.files['resumeFile']
    
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if file and file.filename.endswith(('.pdf', '.doc', '.docx')):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

        # MOCK RESUME PARSING 
        extracted_text = f"This is mock extracted text from {filename}. The user has experience with Python, SQL, REST APIs, and team leadership for 5 years."
        
        conn = get_db_connection()
        cursor = conn.cursor()
        user_id = 1 
        
        try:
            cursor.execute(
                "INSERT INTO files (user_id, filename, filepath, extracted_text) VALUES (?, ?, ?, ?)",
                (user_id, filename, filepath, extracted_text)
            )
            file_id = cursor.lastrowid
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            return jsonify({'error': f'Database error during file save: {e}'}), 500
        finally:
            conn.close()

        return jsonify({
            'message': 'File uploaded and parsed successfully!',
            'textLength': len(extracted_text),
            'extractedTextSnippet': extracted_text[:50] + '...',
            'fileId': file_id,
            'filename': filename # <-- CRITICAL for iframe src
        }), 200
        
    else:
        return jsonify({'error': 'Invalid file type. Only PDF, DOC, DOCX allowed.'}), 400


@app.route('/api/save_application_details', methods=['POST'])
def save_application_details():
    """Handles job details, triggers AI analysis using structured output, and saves the full result."""
    
    data = request.get_json()
    user_id = 1 
    ai_analysis_json = json.dumps({"status": "AI Analysis Skipped/Failed."}) 
    
    try:
        resume_file_id = data['resume_file_id']
        desired_role = data['desired_role']
        company_name = data['company_name']
        job_description_text = data.get('job_description_text', '') 
    except KeyError:
        return jsonify({'success': False, 'message': 'Missing required form fields.'}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. RETRIEVE RESUME TEXT
    try:
        cursor.execute("SELECT extracted_text FROM files WHERE file_id = ?", (resume_file_id,))
        resume_record = cursor.fetchone()
        resume_text = resume_record['extracted_text']
    except Exception:
        conn.close()
        return jsonify({'success': False, 'message': 'Resume content not found for analysis.'}), 404

    # 2. PROMPT GENERATION AND AI CALL
    summary_feedback = "AI client failed to initialize (API key missing)."
    match_score = "N/A"

    if client:
        print("--- Calling Gemini for analysis with ROBUST CONFIG... ---")
        
        prompt = f"""
        Analyze the following resume against the job description to generate a structured ATS report:
        
        [JOB DESCRIPTION]
        {job_description_text}
        
        [RESUME CONTENT]
        {resume_text}
        """
        try:
            # === CRITICAL FIX: Use a generation config to force JSON schema ===
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema={
                        "type": "object",
                        "properties": {
                            "match_score": {"type": "integer", "description": "Percentage score from 1 to 100."},
                            "summary_feedback": {"type": "string", "description": "A concise paragraph summarizing the match."},
                            "missing_skills": {"type": "array", "items": {"type": "string"}, "description": "3-5 critical skills in the JD NOT found in the resume."},
                            "resume_improvements": {"type": "array", "items": {"type": "string"}, "description": "3 specific, actionable suggestions."}
                        },
                        "required": ["match_score", "summary_feedback", "missing_skills", "resume_improvements"]
                    }
                )
            )
            
            # --- FINAL ROBUST PARSING ATTEMPT ---
            # This handles cases where the model inserts extra non-JSON text.
            parsed_result = safe_json_load(response.text) 
            
            if parsed_result:
                ai_analysis_json = json.dumps(parsed_result)
                summary_feedback = parsed_result.get("summary_feedback", "Analysis complete.")
                match_score = parsed_result.get("match_score", "N/A")
            else:
                # If even the robust parser fails, log the raw text
                raise json.JSONDecodeError("Robust parser failed to extract clean JSON.", response.text, 0)

        except Exception as e:
            print(f"Gemini API or JSON Parsing Error: {e}")
            summary_feedback = "AI analysis failed due to formatting error."
            match_score = "N/A"
            # Store the raw, problematic output for debugging
            ai_analysis_json = json.dumps({"error": str(e), "raw_output": response.text if 'response' in locals() else "No response received"})
    

    # 3. SAVE APPLICATION AND AI RESULT
    try:
        cursor.execute(
            """
            INSERT INTO applications 
            (user_id, resume_file_id, desired_role, company_name, job_description_text, ai_analysis_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """, 
            (user_id, resume_file_id, desired_role, company_name, job_description_text, ai_analysis_json)
        )
        
        new_app_id = cursor.lastrowid
        conn.commit()

        return jsonify({
            'success': True, 
            'message': summary_feedback,
            'match_score': match_score,
            'application_id': new_app_id
        }), 201

    except sqlite3.Error as e:
        conn.rollback()
        return jsonify({'success': False, 'message': f'Internal database error: {e}'}), 500
    finally:
        conn.close()


# --- Run Server ---

if __name__ == '__main__':
    print("Setting up database and 'uploads' folder...")
    setup_database() 
    print(f"Flask server starting on http://127.0.0.1:5000")
    print("Go to http://127.0.0.1:5000 in your browser.")
    app.run(debug=True)
