"""SQLite database operations for MindCare AI."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

if os.environ.get("VERCEL"):
    DB_DIR = "/tmp"
else:
    DB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database")

DB_PATH = os.path.join(DB_DIR, "mental_health.db")


def get_connection():
    """Return a SQLite connection with dict-like rows."""
    if os.environ.get("VERCEL"):
        if not os.path.exists(DB_PATH):
            import shutil
            orig_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "database",
                "mental_health.db",
            )
            if os.path.exists(orig_path):
                shutil.copy(orig_path, DB_PATH)
    else:
        os.makedirs(DB_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database():
    """Create tables and migrate an existing database safely."""
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_message TEXT NOT NULL,
                detected_emotion TEXT NOT NULL,
                emotion_score REAL NOT NULL,
                suicide_risk_score REAL NOT NULL,
                bot_response TEXT NOT NULL,
                emergency_flag INTEGER DEFAULT 0,
                timestamp TEXT NOT NULL
            )
            """
        )

        # Existing installations already have the conversations table.
        # Add user_id without deleting existing records.
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(conversations)").fetchall()
        }
        if "user_id" not in columns:
            conn.execute(
                "ALTER TABLE conversations ADD COLUMN user_id INTEGER REFERENCES users(id)"
            )

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_user_timestamp "
            "ON conversations(user_id, timestamp)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_timestamp ON conversations(timestamp)"
        )


def create_user(name, email, password_hash):
    """Create a user and return the new user's id."""
    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (name, email, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (name, email, password_hash, datetime.utcnow().isoformat()),
        )
        return cursor.lastrowid


def get_user_by_email(email):
    """Return a user dict by email, or None."""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT id, name, email, password_hash, created_at
            FROM users
            WHERE email = ?
            """,
            (email,),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id):
    """Return a user dict by id, or None."""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT id, name, email, password_hash, created_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def insert_conversation(
    user_id,
    user_message,
    detected_emotion,
    emotion_score,
    suicide_risk_score,
    bot_response,
    emergency_flag=0,
):
    """Store one chat exchange for the logged-in user."""
    timestamp = datetime.utcnow().isoformat()
    with get_db() as conn:
        cursor = conn.execute(
            """
            INSERT INTO conversations (
                user_id, user_message, detected_emotion, emotion_score,
                suicide_risk_score, bot_response, emergency_flag, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                user_message,
                detected_emotion,
                emotion_score,
                suicide_risk_score,
                bot_response,
                1 if emergency_flag else 0,
                timestamp,
            ),
        )
        return cursor.lastrowid


def get_recent_conversations(user_id, limit=20):
    """Fetch recent conversations belonging only to this user."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, user_message, detected_emotion, emotion_score,
                   suicide_risk_score, bot_response, emergency_flag, timestamp
            FROM conversations
            WHERE user_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def get_emergency_alerts(user_id, limit=10):
    """Fetch high-risk conversations belonging only to this user."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, user_message, suicide_risk_score, timestamp
            FROM conversations
            WHERE user_id = ? AND emergency_flag = 1
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]


def get_analytics_data(user_id):
    """Aggregate dashboard data for one user only."""
    with get_db() as conn:
        emotion_dist = conn.execute(
            """
            SELECT detected_emotion, COUNT(*) as count
            FROM conversations
            WHERE user_id = ?
            GROUP BY detected_emotion
            """,
            (user_id,),
        ).fetchall()

        risk_timeline = conn.execute(
            """
            SELECT date(timestamp) as day,
                   AVG(suicide_risk_score) as avg_risk,
                   MAX(suicide_risk_score) as max_risk,
                   COUNT(*) as message_count
            FROM conversations
            WHERE user_id = ?
            GROUP BY date(timestamp)
            ORDER BY day DESC
            LIMIT 14
            """,
            (user_id,),
        ).fetchall()

        weekly_emotions = conn.execute(
            """
            SELECT date(timestamp) as day, detected_emotion, COUNT(*) as count
            FROM conversations
            WHERE user_id = ?
              AND timestamp >= datetime('now', '-7 days')
            GROUP BY date(timestamp), detected_emotion
            ORDER BY day ASC
            """,
            (user_id,),
        ).fetchall()

        totals = conn.execute(
            """
            SELECT
                COUNT(*) as total_messages,
                AVG(emotion_score) as avg_emotion_confidence,
                AVG(suicide_risk_score) as avg_risk,
                COALESCE(SUM(emergency_flag), 0) as emergency_count
            FROM conversations
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        dominant = None
        if emotion_dist:
            top = max(emotion_dist, key=lambda r: r["count"])
            dominant = dict(top)

        return {
            "emotion_distribution": [dict(r) for r in emotion_dist],
            "risk_timeline": [dict(r) for r in risk_timeline],
            "weekly_emotions": [dict(r) for r in weekly_emotions],
            "totals": dict(totals) if totals else {},
            "dominant_emotion": dominant,
        }


def clean_stored_disclaimers():
    """Remove legacy disclaimer text from saved bot replies."""
    from utils.response_generator import strip_disclaimer

    with get_db() as conn:
        rows = conn.execute("SELECT id, bot_response FROM conversations").fetchall()
        updated = 0
        for row in rows:
            cleaned = strip_disclaimer(row["bot_response"])
            if cleaned != row["bot_response"]:
                conn.execute(
                    "UPDATE conversations SET bot_response = ? WHERE id = ?",
                    (cleaned, row["id"]),
                )
                updated += 1
        return updated
