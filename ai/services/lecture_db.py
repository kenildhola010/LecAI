import sqlite3
import os
from datetime import datetime

DB_DIR = "data"
DB_PATH = os.path.join(DB_DIR, "lectures.db")


def init_db():
    """Initializes the SQLite database and creates the lectures table if it does not exist."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lectures (
            lecture_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            duration REAL NOT NULL,
            language TEXT NOT NULL,
            source_file TEXT NOT NULL,
            created_at TEXT NOT NULL,
            summary TEXT
        )
    """)
    
    # Auto-migration if database already existed without the summary column
    cursor.execute("PRAGMA table_info(lectures)")
    columns = [col[1] for col in cursor.fetchall()]
    if "summary" not in columns:
        cursor.execute("ALTER TABLE lectures ADD COLUMN summary TEXT")
        
    conn.commit()
    conn.close()


def create_lecture(lecture_id, title, duration, language, source_file, summary=None):
    """Inserts a new lecture record into the database."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    created_at = datetime.now().isoformat()
    
    cursor.execute("""
        INSERT INTO lectures (lecture_id, title, duration, language, source_file, created_at, summary)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (lecture_id, title, duration, language, source_file, created_at, summary))
    
    conn.commit()
    conn.close()
    
    import json
    parsed_summary = None
    if summary:
        try:
            parsed_summary = json.loads(summary)
        except Exception:
            parsed_summary = summary

    return {
        "lecture_id": lecture_id,
        "title": title,
        "duration": duration,
        "language": language,
        "source_file": source_file,
        "created_at": created_at,
        "summary": parsed_summary
    }


def get_lecture(lecture_id):
    """Retrieves metadata for a single lecture."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT lecture_id, title, duration, language, source_file, created_at, summary
        FROM lectures
        WHERE lecture_id = ?
    """, (lecture_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if row:
        import json
        summary_val = None
        if row[6]:
            try:
                summary_val = json.loads(row[6])
            except Exception:
                summary_val = row[6]
        return {
            "lecture_id": row[0],
            "title": row[1],
            "duration": row[2],
            "language": row[3],
            "source_file": row[4],
            "created_at": row[5],
            "summary": summary_val
        }
    return None


def list_lectures():
    """Lists all lectures currently registered in the system."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT lecture_id, title, duration, language, source_file, created_at, summary
        FROM lectures
        ORDER BY created_at DESC
    """)
    
    rows = cursor.fetchall()
    conn.close()
    
    import json
    lectures = []
    for row in rows:
        summary_val = None
        if row[6]:
            try:
                summary_val = json.loads(row[6])
            except Exception:
                summary_val = row[6]
        lectures.append({
            "lecture_id": row[0],
            "title": row[1],
            "duration": row[2],
            "language": row[3],
            "source_file": row[4],
            "created_at": row[5],
            "summary": summary_val
        })
    return lectures

