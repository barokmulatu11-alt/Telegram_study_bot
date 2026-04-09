# database.py
import sqlite3
from config import DB_NAME

def get_connection():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # Store user preferences and current active context
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        chat_id INTEGER PRIMARY KEY,
        current_subject TEXT,
        current_unit TEXT,
        current_mode TEXT
    )
    """)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN preferred_name TEXT")
    except sqlite3.OperationalError:
        pass # Column already exists

    # Store chunks of PDFs linked to a specific subject/unit (Legacy local processing)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS pdfs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        subject TEXT,
        unit TEXT,
        file_name TEXT,
        chunk_sequence INTEGER,
        content TEXT
    )
    """)

    # Telegram Cloud File storage mapping
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS telegram_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        file_name TEXT,
        subject TEXT,
        unit TEXT,
        telegram_file_id TEXT,
        upload_date DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Store daily reminders
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reminders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        hour INTEGER,
        minute INTEGER
    )
    """)

    # Store quiz history and stats (optional/future expansion)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS quiz_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        subject TEXT,
        score INTEGER,
        total INTEGER,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Store study schedules
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schedule (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER,
        subject TEXT,
        topic TEXT,
        session_date TEXT,
        session_time TEXT,
        duration INTEGER,
        reminder_mins INTEGER,
        status TEXT DEFAULT 'pending'
    )
    """)

    conn.commit()
    conn.close()

def get_user_state(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT current_subject, current_unit, current_mode, preferred_name FROM users WHERE chat_id=?", (chat_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"subject": row[0], "unit": row[1], "mode": row[2], "preferred_name": row[3]}
    return {"subject": None, "unit": None, "mode": None, "preferred_name": None}


def update_user_state(chat_id, subject=None, unit=None, mode=None):
    conn = get_connection()
    cursor = conn.cursor()
    # Check if user exists
    cursor.execute("SELECT chat_id FROM users WHERE chat_id=?", (chat_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (chat_id) VALUES (?)", (chat_id,))
    
    if subject is not None:
        cursor.execute("UPDATE users SET current_subject=? WHERE chat_id=?", (subject, chat_id))
    if unit is not None:
        cursor.execute("UPDATE users SET current_unit=? WHERE chat_id=?", (unit, chat_id))
    if mode is not None:
        cursor.execute("UPDATE users SET current_mode=? WHERE chat_id=?", (mode, chat_id))
        
    # Hack to allow clearing subject passing empty string explicitly
    if subject == "": cursor.execute("UPDATE users SET current_subject=NULL WHERE chat_id=?", (chat_id,))
    if unit == "": cursor.execute("UPDATE users SET current_unit=NULL WHERE chat_id=?", (chat_id,))
        
    conn.commit()
    conn.close()

def update_user_name(chat_id, preferred_name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM users WHERE chat_id=?", (chat_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (chat_id, preferred_name) VALUES (?, ?)", (chat_id, preferred_name))
    else:
        cursor.execute("UPDATE users SET preferred_name=? WHERE chat_id=?", (preferred_name, chat_id))
    conn.commit()
    conn.close()

def save_pdf_chunk(chat_id, subject, unit, file_name, sequence, content):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO pdfs (chat_id, subject, unit, file_name, chunk_sequence, content) VALUES (?, ?, ?, ?, ?, ?)",
        (chat_id, subject, unit, file_name, sequence, content)
    )
    conn.commit()
    conn.close()

def get_local_pdf_content(chat_id, subject, unit):
    # Legacy fallback ONLY safely reading from database texts
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT content FROM pdfs WHERE chat_id=? AND subject=? AND unit=? ORDER BY chunk_sequence ASC",
        (chat_id, subject, unit)
    )
    rows = cursor.fetchall()
    conn.close()
    return " ".join([r[0] for r in rows]) if rows else None

def get_user_subjects(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    # Prioritize new telegram cloud subjects but maintain backwards compatibility visually
    cursor.execute("SELECT DISTINCT subject FROM telegram_files WHERE chat_id=?", (chat_id,))
    rows = cursor.fetchall()
    
    cursor.execute("SELECT DISTINCT subject FROM pdfs WHERE chat_id=?", (chat_id,))
    l_rows = cursor.fetchall()
    
    conn.close()
    combined = list(set([r[0] for r in rows] + [r[0] for r in l_rows]))
    return combined

def save_telegram_file(chat_id, file_name, subject, unit, telegram_file_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO telegram_files (chat_id, file_name, subject, unit, telegram_file_id) VALUES (?, ?, ?, ?, ?)",
        (chat_id, file_name, subject, unit, telegram_file_id)
    )
    conn.commit()
    conn.close()

def get_user_telegram_files(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT telegram_file_id, file_name, subject, unit FROM telegram_files WHERE chat_id=? ORDER BY upload_date DESC", (chat_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{"file_id": r[0], "file_name": r[1], "subject": r[2], "unit": r[3]} for r in rows]

def get_telegram_file_by_subject(chat_id, subject, unit):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT telegram_file_id, file_name, unit FROM telegram_files WHERE chat_id=? AND subject=? AND unit=? ORDER BY upload_date DESC LIMIT 1", (chat_id, subject, unit))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"file_id": row[0], "file_name": row[1], "unit": row[2]}
    return None

def get_recent_schedules(chat_id, limit=5):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, subject, topic, session_date, session_time, duration, status
        FROM schedule
        WHERE chat_id=?
        ORDER BY session_date DESC, session_time DESC
        LIMIT ?
    """, (chat_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "subject": r[1], "topic": r[2], "date": r[3], "time": r[4], "duration": r[5], "status": r[6]} for r in rows]

def add_schedule(chat_id, subject, topic, session_date, session_time, duration, reminder_mins=10):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO schedule (chat_id, subject, topic, session_date, session_time, duration, reminder_mins, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
    """, (chat_id, subject, topic, session_date, session_time, duration, reminder_mins))
    schedule_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return schedule_id

def update_schedule_status(schedule_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE schedule SET status=? WHERE id=?", (status, schedule_id))
    conn.commit()
    conn.close()

def delete_schedule(schedule_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM schedule WHERE id=?", (schedule_id,))
    conn.commit()
    conn.close()

def get_active_schedules(chat_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if chat_id:
        cursor.execute("SELECT id, chat_id, subject, topic, session_date, session_time, duration, reminder_mins, status FROM schedule WHERE chat_id=? AND status='pending'", (chat_id,))
    else:
        cursor.execute("SELECT id, chat_id, subject, topic, session_date, session_time, duration, reminder_mins, status FROM schedule WHERE status='pending'")
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "chat_id": r[1], "subject": r[2], "topic": r[3], "date": r[4], "time": r[5], "duration": r[6], "reminder_mins": r[7], "status": r[8]} for r in rows]

def get_today_schedules(chat_id, today_date):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, subject, topic, session_time, duration, status
        FROM schedule
        WHERE chat_id=? AND session_date=?
        ORDER BY session_time ASC
    """, (chat_id, today_date))
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "subject": r[1], "topic": r[2], "time": r[3], "duration": r[4], "status": r[5]} for r in rows]

def get_schedule_by_id(schedule_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, chat_id, subject, topic, session_date, session_time, duration, reminder_mins, status FROM schedule WHERE id=?", (schedule_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"id": row[0], "chat_id": row[1], "subject": row[2], "topic": row[3], "date": row[4], "time": row[5], "duration": row[6], "reminder_mins": row[7], "status": row[8]}
    return None

def clear_user_data(chat_id):
    conn = get_connection()
    cursor = conn.cursor()
            
    # Obliterate local data mapping
    tables = ["users", "pdfs", "telegram_files", "reminders", "quiz_history", "schedule"]
    for table in tables:
        cursor.execute(f"DELETE FROM {table} WHERE chat_id=?", (chat_id,))
        
    conn.commit()
    conn.close()
