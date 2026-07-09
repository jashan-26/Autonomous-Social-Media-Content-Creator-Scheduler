"""
backend/database.py - SQLite Database Layer
=============================================
Handles all database operations: initialization, CRUD for posts,
schedules, settings, and users. Uses sqlite3 (built-in, no ORM).
"""

import sqlite3
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

# Import paths from config
import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import DB_PATH, STATUS_DRAFT, STATUS_SCHEDULED, STATUS_PUBLISHED


# ------------------------------------------------------------------
# Connection Helper
# ------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Create and return a SQLite connection with row factory."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row          # Returns dict-like rows
    conn.execute("PRAGMA journal_mode=WAL") # Better concurrent writes
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ------------------------------------------------------------------
# Database Initialization
# ------------------------------------------------------------------
def init_database() -> None:
    """
    Initialize all database tables if they don't exist.
    Called once at application startup.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # --- Check and handle legacy users table schema ---
    try:
        cursor.execute("SELECT email FROM users LIMIT 1")
    except sqlite3.OperationalError:
        # Table exists but doesn't have email column. Drop and recreate.
        cursor.execute("DROP TABLE IF EXISTS users")

    # --- Users table ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            email         TEXT    NOT NULL UNIQUE,
            password_hash TEXT    NOT NULL,
            name          TEXT    NOT NULL,
            created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # --- Settings table (brand preferences) ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            brand_name        TEXT,
            business_niche    TEXT,
            target_audience   TEXT,
            writing_tone      TEXT,
            posting_frequency TEXT,
            preferred_time    TEXT,
            content_goal      TEXT,
            preferred_topics  TEXT,   -- JSON array stored as string
            keywords          TEXT,   -- JSON array stored as string
            platform          TEXT,
            onboarding_done   INTEGER DEFAULT 0,
            updated_at        TEXT    DEFAULT (datetime('now'))
        )
    """)

    # --- Posts table ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            caption         TEXT,
            hashtags        TEXT,
            call_to_action  TEXT,
            image_prompt    TEXT,
            emojis          TEXT,
            platform        TEXT    DEFAULT 'All Platforms',
            status          TEXT    DEFAULT 'draft',
            topic           TEXT,
            rag_context     TEXT,   -- Serialized RAG context used
            created_at      TEXT    DEFAULT (datetime('now')),
            scheduled_at    TEXT,
            published_at    TEXT,
            edited          INTEGER DEFAULT 0
        )
    """)

    # --- Schedules table ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schedules (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id         INTEGER REFERENCES posts(id) ON DELETE CASCADE,
            scheduled_at    TEXT    NOT NULL,
            frequency       TEXT    DEFAULT 'Once',
            job_id          TEXT,
            status          TEXT    DEFAULT 'pending',
            created_at      TEXT    DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()
    print("[DB] Database initialized successfully.")


# ------------------------------------------------------------------
# Settings CRUD
# ------------------------------------------------------------------
def save_settings(data: Dict[str, Any]) -> None:
    """Save or update user brand settings (upsert pattern)."""
    conn = get_connection()
    cursor = conn.cursor()

    # Serialize list fields to JSON strings
    topics = json.dumps(data.get("preferred_topics", []))
    keywords = json.dumps(data.get("keywords", []))

    cursor.execute("SELECT id FROM settings LIMIT 1")
    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            UPDATE settings SET
                brand_name        = ?,
                business_niche    = ?,
                target_audience   = ?,
                writing_tone      = ?,
                posting_frequency = ?,
                preferred_time    = ?,
                content_goal      = ?,
                preferred_topics  = ?,
                keywords          = ?,
                platform          = ?,
                onboarding_done   = 1,
                updated_at        = datetime('now')
            WHERE id = ?
        """, (
            data.get("brand_name"), data.get("business_niche"),
            data.get("target_audience"), data.get("writing_tone"),
            data.get("posting_frequency"), data.get("preferred_time"),
            data.get("content_goal"), topics, keywords,
            data.get("platform"), existing["id"]
        ))
    else:
        cursor.execute("""
            INSERT INTO settings (
                brand_name, business_niche, target_audience,
                writing_tone, posting_frequency, preferred_time,
                content_goal, preferred_topics, keywords,
                platform, onboarding_done
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, (
            data.get("brand_name"), data.get("business_niche"),
            data.get("target_audience"), data.get("writing_tone"),
            data.get("posting_frequency"), data.get("preferred_time"),
            data.get("content_goal"), topics, keywords,
            data.get("platform")
        ))

    conn.commit()
    conn.close()


def get_settings() -> Optional[Dict[str, Any]]:
    """Retrieve user settings as a dictionary."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM settings LIMIT 1")
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    result = dict(row)
    # Deserialize JSON fields
    result["preferred_topics"] = json.loads(result.get("preferred_topics") or "[]")
    result["keywords"] = json.loads(result.get("keywords") or "[]")
    return result


def is_onboarding_done() -> bool:
    """Check if the user has completed onboarding."""
    settings = get_settings()
    return bool(settings and settings.get("onboarding_done"))


# ------------------------------------------------------------------
# Posts CRUD
# ------------------------------------------------------------------
def create_post(data: Dict[str, Any]) -> int:
    """Insert a new post record and return its ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO posts (
            caption, hashtags, call_to_action, image_prompt,
            emojis, platform, status, topic, rag_context,
            scheduled_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data.get("caption"), data.get("hashtags"),
        data.get("call_to_action"), data.get("image_prompt"),
        data.get("emojis"), data.get("platform", "All Platforms"),
        data.get("status", STATUS_DRAFT), data.get("topic"),
        data.get("rag_context"), data.get("scheduled_at")
    ))
    post_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return post_id


def get_post(post_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single post by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_posts(status: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieve all posts, optionally filtered by status."""
    conn = get_connection()
    cursor = conn.cursor()
    if status:
        cursor.execute(
            "SELECT * FROM posts WHERE status = ? ORDER BY created_at DESC",
            (status,)
        )
    else:
        cursor.execute("SELECT * FROM posts ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_post(post_id: int, data: Dict[str, Any]) -> bool:
    """Update specified fields of a post."""
    conn = get_connection()
    cursor = conn.cursor()

    # Build dynamic SET clause from provided fields
    allowed_fields = [
        "caption", "hashtags", "call_to_action", "image_prompt",
        "emojis", "platform", "status", "topic", "scheduled_at",
        "published_at", "edited"
    ]
    updates = {k: v for k, v in data.items() if k in allowed_fields}
    if not updates:
        return False

    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [post_id]

    cursor.execute(f"UPDATE posts SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
    return True


def delete_post(post_id: int) -> bool:
    """Permanently delete a post."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()
    return True


def publish_post(post_id: int) -> bool:
    """Mark a post as published with current timestamp."""
    return update_post(post_id, {
        "status": STATUS_PUBLISHED,
        "published_at": datetime.now().isoformat()
    })


def schedule_post(post_id: int, scheduled_at: str) -> bool:
    """Mark a post as scheduled with the provided datetime."""
    return update_post(post_id, {
        "status": STATUS_SCHEDULED,
        "scheduled_at": scheduled_at
    })


# ------------------------------------------------------------------
# Dashboard Stats
# ------------------------------------------------------------------
def get_dashboard_stats() -> Dict[str, int]:
    """Return aggregated counts for dashboard display."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM posts")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM posts WHERE status = 'scheduled'")
    scheduled = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM posts WHERE status = 'published'")
    published = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM posts WHERE status = 'draft'")
    drafts = cursor.fetchone()[0]

    conn.close()
    return {
        "total": total,
        "scheduled": scheduled,
        "published": published,
        "drafts": drafts
    }


def get_upcoming_post() -> Optional[Dict[str, Any]]:
    """Return the next scheduled post (soonest scheduled_at)."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM posts
        WHERE status = 'scheduled'
        ORDER BY scheduled_at ASC
        LIMIT 1
    """)
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_recent_activity(limit: int = 10) -> List[Dict[str, Any]]:
    """Return the most recently created/updated posts."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, topic, status, created_at, published_at
        FROM posts
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_scheduled_posts_for_calendar() -> List[Dict[str, Any]]:
    """Return all posts formatted for calendar display."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, topic, caption, status, scheduled_at, published_at, created_at
        FROM posts
        WHERE scheduled_at IS NOT NULL OR status = 'published'
        ORDER BY scheduled_at ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ------------------------------------------------------------------
# User Authentication Helpers
# ------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Return SHA-256 hash of password with a static salt."""
    salt = "social_ai_salt_123"
    return hashlib.sha256((password + salt).encode('utf-8')).hexdigest()


def create_user(email: str, password: str, name: str) -> bool:
    """Create a new user with hashed password."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        p_hash = hash_password(password)
        cursor.execute("""
            INSERT INTO users (email, password_hash, name)
            VALUES (?, ?, ?)
        """, (email.strip().lower(), p_hash, name.strip()))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate a user by email and password, returning user data if successful."""
    conn = get_connection()
    cursor = conn.cursor()
    p_hash = hash_password(password)
    cursor.execute("""
        SELECT id, email, name, created_at FROM users
        WHERE email = ? AND password_hash = ?
    """, (email.strip().lower(), p_hash))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Retrieve user details by email."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, email, name, created_at FROM users
        WHERE email = ?
    """, (email.strip().lower(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def has_users() -> bool:
    """Check if any users exist in the database."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    conn.close()
    return count > 0


# ------------------------------------------------------------------
# Entry point: initialize on direct run
# ------------------------------------------------------------------
if __name__ == "__main__":
    init_database()
    print("[DB] All tables created.")
