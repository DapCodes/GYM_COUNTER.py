"""
Database Manager - SQLite handler for workout session history
"""
import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path


DB_PATH = Path(__file__).parent.parent / "assets" / "workout_history.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            exercise TEXT NOT NULL,
            total_reps INTEGER DEFAULT 0,
            duration_seconds INTEGER DEFAULT 0,
            calories REAL DEFAULT 0.0,
            avg_accuracy REAL DEFAULT 0.0,
            difficulty TEXT DEFAULT 'Beginner',
            notes TEXT DEFAULT ''
        )
    """)
    conn.commit()
    conn.close()


def save_session(exercise: str, total_reps: int, duration_seconds: int,
                 calories: float, avg_accuracy: float, difficulty: str = "Beginner", notes: str = ""):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO sessions (date, exercise, total_reps, duration_seconds, calories, avg_accuracy, difficulty, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        exercise, total_reps, duration_seconds,
        round(calories, 1), round(avg_accuracy, 1), difficulty, notes
    ))
    conn.commit()
    conn.close()


def get_all_sessions(limit: int = 100):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM sessions ORDER BY date DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_weekly_stats():
    """Returns daily rep totals for the last 7 days."""
    conn = get_connection()
    c = conn.cursor()
    result = {}
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        c.execute(
            "SELECT COALESCE(SUM(total_reps), 0) as reps FROM sessions WHERE date LIKE ?",
            (f"{day}%",)
        )
        row = c.fetchone()
        result[day] = row["reps"] if row else 0
    conn.close()
    return result


def get_summary_stats():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as total_sessions, COALESCE(SUM(total_reps),0) as total_reps, COALESCE(SUM(calories),0) as total_calories FROM sessions")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else {"total_sessions": 0, "total_reps": 0, "total_calories": 0}


def delete_session(session_id: int):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()


initialize_db()
