"""
backend/database.py - SQLite Database & Repository Layer
=======================================================
Handles non-destructive schema initialization/migration and multi-user
isolated CRUD operations for users, brand settings, posts, versions,
comments, schedules, publish logs, analytics metrics, notifications,
content plans, and team collaboration.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import (
    DB_PATH,
    STATUS_DRAFT,
    STATUS_PUBLISHED,
    STATUS_SCHEDULED,
    STATUS_FAILED,
)
from backend.core.security import (
    hash_password_bcrypt,
    verify_password,
    generate_token,
)
from backend.core.logging_config import get_logger

logger = get_logger("database")


# ------------------------------------------------------------------
# Connection & Safe Migration Helpers
# ------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Create and return a SQLite connection with WAL mode and dict rows."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _table_columns(cursor: sqlite3.Cursor, table: str) -> set[str]:
    cursor.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cursor.fetchall()}


def _ensure_column(cursor: sqlite3.Cursor, table: str, column: str, ddl: str) -> None:
    """Add a column non-destructively if it does not yet exist."""
    cols = _table_columns(cursor, table)
    if column not in cols:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _json_loads(val: Any, default: Any) -> Any:
    if val is None or val == "":
        return default
    if isinstance(val, (list, dict)):
        return val
    try:
        return json.loads(val)
    except (ValueError, TypeError):
        return default


# ------------------------------------------------------------------
# Database Initialization & Non-Destructive Migrations
# ------------------------------------------------------------------
def init_database() -> None:
    """Initialize all database tables and apply non-destructive migrations."""
    conn = get_connection()
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            email              TEXT    NOT NULL UNIQUE,
            password_hash      TEXT    NOT NULL,
            name               TEXT    NOT NULL,
            role               TEXT    NOT NULL DEFAULT 'admin',
            email_verified     INTEGER NOT NULL DEFAULT 1,
            verification_token TEXT,
            reset_token        TEXT,
            reset_expires      TEXT,
            timezone           TEXT    NOT NULL DEFAULT 'Asia/Kolkata',
            theme_mode         TEXT    NOT NULL DEFAULT 'light',
            accent_theme       TEXT    NOT NULL DEFAULT 'yellow',
            created_at         TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Non-destructive migrations for legacy users table
    _ensure_column(cursor, "users", "role", "TEXT NOT NULL DEFAULT 'admin'")
    _ensure_column(cursor, "users", "email_verified", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(cursor, "users", "verification_token", "TEXT")
    _ensure_column(cursor, "users", "reset_token", "TEXT")
    _ensure_column(cursor, "users", "reset_expires", "TEXT")
    _ensure_column(cursor, "users", "timezone", "TEXT NOT NULL DEFAULT 'Asia/Kolkata'")
    _ensure_column(cursor, "users", "theme_mode", "TEXT NOT NULL DEFAULT 'light'")
    _ensure_column(cursor, "users", "accent_theme", "TEXT NOT NULL DEFAULT 'yellow'")

    # Settings / Brand Voice Profile table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id                      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id                 INTEGER REFERENCES users(id) ON DELETE CASCADE,
            brand_name              TEXT,
            business_niche          TEXT,
            target_audience         TEXT,
            writing_tone            TEXT,
            posting_frequency       TEXT,
            preferred_time          TEXT,
            content_goal            TEXT,
            preferred_topics        TEXT,
            keywords                TEXT,
            platform                TEXT,
            brand_dos               TEXT,
            brand_donts             TEXT,
            sample_posts            TEXT,
            brand_colors            TEXT DEFAULT '#0E0E0E, #FACC15',
            timezone                TEXT DEFAULT 'Asia/Kolkata',
            gemini_api_key_override TEXT,
            linkedin_connected      INTEGER DEFAULT 0,
            x_connected             INTEGER DEFAULT 0,
            onboarding_done         INTEGER DEFAULT 0,
            updated_at              TEXT    DEFAULT (datetime('now'))
        )
    """)

    _ensure_column(cursor, "settings", "user_id", "INTEGER")
    _ensure_column(cursor, "settings", "brand_dos", "TEXT")
    _ensure_column(cursor, "settings", "brand_donts", "TEXT")
    _ensure_column(cursor, "settings", "sample_posts", "TEXT")
    _ensure_column(cursor, "settings", "brand_colors", "TEXT DEFAULT '#0E0E0E, #FACC15'")
    _ensure_column(cursor, "settings", "timezone", "TEXT DEFAULT 'Asia/Kolkata'")
    _ensure_column(cursor, "settings", "gemini_api_key_override", "TEXT")
    _ensure_column(cursor, "settings", "linkedin_connected", "INTEGER DEFAULT 0")
    _ensure_column(cursor, "settings", "x_connected", "INTEGER DEFAULT 0")

    # Attach legacy settings row (user_id IS NULL) to first user if present
    cursor.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1")
    first_user = cursor.fetchone()
    if first_user:
        cursor.execute(
            "UPDATE settings SET user_id = ? WHERE user_id IS NULL",
            (first_user["id"],)
        )

    # Posts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id                      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id                 INTEGER REFERENCES users(id) ON DELETE CASCADE,
            caption                 TEXT,
            alternative_captions    TEXT,
            hashtags                TEXT,
            call_to_action          TEXT,
            image_prompt            TEXT,
            image_url               TEXT,
            image_variants          TEXT,
            alt_text                TEXT,
            emojis                  TEXT,
            platform                TEXT    DEFAULT 'All Platforms',
            status                  TEXT    DEFAULT 'draft',
            topic                   TEXT,
            content_angle           TEXT,
            language                TEXT    DEFAULT 'English',
            length_pref             TEXT    DEFAULT 'medium',
            rag_context             TEXT,
            quality_scores          TEXT,
            claims_to_verify        TEXT,
            safety_check            TEXT,
            posting_time_reason     TEXT,
            posting_time_confidence TEXT    DEFAULT 'medium',
            tags                    TEXT,
            ab_winner_index         INTEGER,
            recurrence              TEXT    DEFAULT 'Once',
            retry_count             INTEGER DEFAULT 0,
            last_error              TEXT,
            created_at              TEXT    DEFAULT (datetime('now')),
            updated_at              TEXT    DEFAULT (datetime('now')),
            scheduled_at            TEXT,
            published_at            TEXT,
            edited                  INTEGER DEFAULT 0
        )
    """)

    for col, ddl in [
        ("user_id", "INTEGER"),
        ("alternative_captions", "TEXT"),
        ("image_url", "TEXT"),
        ("image_variants", "TEXT"),
        ("alt_text", "TEXT"),
        ("content_angle", "TEXT"),
        ("language", "TEXT DEFAULT 'English'"),
        ("length_pref", "TEXT DEFAULT 'medium'"),
        ("quality_scores", "TEXT"),
        ("claims_to_verify", "TEXT"),
        ("safety_check", "TEXT"),
        ("posting_time_reason", "TEXT"),
        ("posting_time_confidence", "TEXT DEFAULT 'medium'"),
        ("tags", "TEXT"),
        ("ab_winner_index", "INTEGER"),
        ("recurrence", "TEXT DEFAULT 'Once'"),
        ("retry_count", "INTEGER DEFAULT 0"),
        ("last_error", "TEXT"),
        ("updated_at", "TEXT"),
    ]:
        _ensure_column(cursor, "posts", col, ddl)

    if first_user:
        cursor.execute(
            "UPDATE posts SET user_id = ? WHERE user_id IS NULL",
            (first_user["id"],)
        )

    # Post Versions (history & undo/restore)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_versions (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id        INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
            user_id        INTEGER REFERENCES users(id) ON DELETE CASCADE,
            version_num    INTEGER NOT NULL,
            caption        TEXT,
            hashtags       TEXT,
            call_to_action TEXT,
            note           TEXT,
            created_at     TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Post Comments (team collaboration)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_comments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id     INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
            user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
            author_name TEXT NOT NULL,
            body        TEXT NOT NULL,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Schedules Queue table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schedules (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER REFERENCES users(id) ON DELETE CASCADE,
            post_id       INTEGER REFERENCES posts(id) ON DELETE CASCADE,
            scheduled_at  TEXT    NOT NULL,
            frequency     TEXT    DEFAULT 'Once',
            timezone      TEXT    DEFAULT 'Asia/Kolkata',
            job_id        TEXT,
            status        TEXT    DEFAULT 'pending',
            retry_count   INTEGER DEFAULT 0,
            max_retries   INTEGER DEFAULT 3,
            next_retry_at TEXT,
            last_error    TEXT,
            created_at    TEXT    DEFAULT (datetime('now')),
            updated_at    TEXT    DEFAULT (datetime('now'))
        )
    """)

    for col, ddl in [
        ("user_id", "INTEGER"),
        ("timezone", "TEXT DEFAULT 'Asia/Kolkata'"),
        ("retry_count", "INTEGER DEFAULT 0"),
        ("max_retries", "INTEGER DEFAULT 3"),
        ("next_retry_at", "TEXT"),
        ("last_error", "TEXT"),
        ("updated_at", "TEXT"),
    ]:
        _ensure_column(cursor, "schedules", col, ddl)

    # Publish Logs
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS publish_logs (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER REFERENCES users(id) ON DELETE CASCADE,
            post_id         INTEGER REFERENCES posts(id) ON DELETE CASCADE,
            platform        TEXT NOT NULL,
            status          TEXT NOT NULL,
            response_detail TEXT,
            attempt         INTEGER DEFAULT 1,
            created_at      TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Post Metrics (feeds back into RAG & analytics)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS post_metrics (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id         INTEGER REFERENCES users(id) ON DELETE CASCADE,
            post_id         INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
            platform        TEXT NOT NULL,
            impressions     INTEGER DEFAULT 0,
            likes           INTEGER DEFAULT 0,
            comments        INTEGER DEFAULT 0,
            shares          INTEGER DEFAULT 0,
            clicks          INTEGER DEFAULT 0,
            engagement_rate REAL DEFAULT 0.0,
            recorded_at     TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # In-App Notifications
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
            title      TEXT NOT NULL,
            message    TEXT NOT NULL,
            kind       TEXT NOT NULL DEFAULT 'info',
            post_id    INTEGER,
            is_read    INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Content Plans
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS content_plans (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
            title      TEXT NOT NULL,
            horizon    TEXT NOT NULL DEFAULT 'weekly',
            pillars    TEXT,
            items      TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # Team Members
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS team_members (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            member_email  TEXT NOT NULL,
            member_name   TEXT NOT NULL,
            role          TEXT NOT NULL DEFAULT 'editor',
            status        TEXT NOT NULL DEFAULT 'active',
            created_at    TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(owner_user_id, member_email)
        )
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialized and migrated successfully.")


# ------------------------------------------------------------------
# User & Auth CRUD
# ------------------------------------------------------------------
def _sanitize_user(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d.pop("password_hash", None)
    d.pop("verification_token", None)
    d.pop("reset_token", None)
    d["email_verified"] = bool(d.get("email_verified", 1))
    return d


def create_user(
    email: str,
    password: str,
    name: str,
    role: str = "admin",
    email_verified: bool = False,
) -> Optional[Dict[str, Any]]:
    """Create a new user with bcrypt password hash and verification token."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        p_hash = hash_password_bcrypt(password)
        ver_token = generate_token(16)
        cursor.execute(
            """
            INSERT INTO users (email, password_hash, name, role, email_verified, verification_token)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                email.strip().lower(),
                p_hash,
                name.strip(),
                role,
                1 if email_verified else 0,
                ver_token,
            ),
        )
        user_id = cursor.lastrowid
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        return {**_sanitize_user(row), "verification_token": ver_token} if row else None
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate user; transparently upgrades legacy SHA-256 hashes to bcrypt."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None

    valid, needs_rehash = verify_password(password, row["password_hash"])
    if not valid:
        conn.close()
        return None

    if needs_rehash:
        new_hash = hash_password_bcrypt(password)
        cursor.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, row["id"]))
        conn.commit()

    user = _sanitize_user(row)
    conn.close()
    return user


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    return _sanitize_user(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
    row = cursor.fetchone()
    conn.close()
    return _sanitize_user(row) if row else None


def get_or_create_default_user() -> Dict[str, Any]:
    """Return the primary local workspace user without requiring login."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users ORDER BY id ASC LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    if row:
        return _sanitize_user(row)
    created = create_user(
        email="workspace@asmcc.local",
        password=generate_token(24),
        name="ASMCC Workspace",
        role="admin",
        email_verified=True,
    )
    if created:
        created.pop("verification_token", None)
        return created
    return {"id": 1, "email": "workspace@asmcc.local", "name": "ASMCC Workspace", "role": "admin", "timezone": "Asia/Kolkata", "theme_mode": "light", "accent_theme": "yellow"}


def has_users() -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    conn.close()
    return count > 0


def update_user_preferences(
    user_id: int,
    theme_mode: Optional[str] = None,
    accent_theme: Optional[str] = None,
    timezone_str: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    updates: Dict[str, Any] = {}
    if theme_mode in ("light", "dark"):
        updates["theme_mode"] = theme_mode
    if accent_theme in ("yellow", "green"):
        updates["accent_theme"] = accent_theme
    if timezone_str:
        updates["timezone"] = timezone_str

    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        cursor.execute(f"UPDATE users SET {set_clause} WHERE id = ?", list(updates.values()) + [user_id])
        conn.commit()
    conn.close()
    return get_user_by_id(user_id)


def verify_user_email_token(token: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE verification_token = ?", (token,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return False
    cursor.execute(
        "UPDATE users SET email_verified = 1, verification_token = NULL WHERE id = ?",
        (row["id"],),
    )
    conn.commit()
    conn.close()
    return True


def create_password_reset_token(email: str) -> Optional[str]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = ?", (email.strip().lower(),))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    token = generate_token(20)
    expires = datetime.now(timezone.utc).isoformat()
    cursor.execute(
        "UPDATE users SET reset_token = ?, reset_expires = ? WHERE id = ?",
        (token, expires, row["id"]),
    )
    conn.commit()
    conn.close()
    return token


def reset_password_with_token(token: str, new_password: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE reset_token = ?", (token,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return False
    p_hash = hash_password_bcrypt(new_password)
    cursor.execute(
        "UPDATE users SET password_hash = ?, reset_token = NULL, reset_expires = NULL WHERE id = ?",
        (p_hash, row["id"]),
    )
    conn.commit()
    conn.close()
    return True


# ------------------------------------------------------------------
# Settings / Brand Voice CRUD (Per-User Isolated)
# ------------------------------------------------------------------
def _deserialize_settings(row: sqlite3.Row) -> Dict[str, Any]:
    result = dict(row)
    result["preferred_topics"] = _json_loads(result.get("preferred_topics"), [])
    result["keywords"] = _json_loads(result.get("keywords"), [])
    result["brand_dos"] = _json_loads(result.get("brand_dos"), [])
    result["brand_donts"] = _json_loads(result.get("brand_donts"), [])
    result["sample_posts"] = _json_loads(result.get("sample_posts"), [])
    result["linkedin_connected"] = bool(result.get("linkedin_connected", 0))
    result["x_connected"] = bool(result.get("x_connected", 0))
    # Mask API key override in general responses unless explicitly needed internally
    raw_key = result.get("gemini_api_key_override") or ""
    result["has_custom_gemini_key"] = bool(raw_key.strip())
    return result


def save_settings(data: Dict[str, Any], user_id: Optional[int] = None) -> Dict[str, Any]:
    """Save or update brand voice settings scoped to user_id."""
    conn = get_connection()
    cursor = conn.cursor()

    topics = json.dumps(data.get("preferred_topics", []))
    keywords = json.dumps(data.get("keywords", []))
    dos = json.dumps(data.get("brand_dos", []))
    donts = json.dumps(data.get("brand_donts", []))
    samples = json.dumps(data.get("sample_posts", []))

    if user_id is not None:
        cursor.execute("SELECT id, gemini_api_key_override FROM settings WHERE user_id = ? LIMIT 1", (user_id,))
    else:
        cursor.execute("SELECT id, gemini_api_key_override FROM settings LIMIT 1")
    existing = cursor.fetchone()

    api_key_override = data.get("gemini_api_key_override")
    if api_key_override is None and existing:
        api_key_override = existing["gemini_api_key_override"]

    fields = (
        data.get("brand_name"),
        data.get("business_niche", "Technology"),
        data.get("target_audience"),
        data.get("writing_tone", "Professional"),
        data.get("posting_frequency", "Daily"),
        data.get("preferred_time", "09:00"),
        data.get("content_goal"),
        topics,
        keywords,
        data.get("platform", "All Platforms"),
        dos,
        donts,
        samples,
        data.get("brand_colors", "#0E0E0E, #FACC15"),
        data.get("timezone", "Asia/Kolkata"),
        api_key_override,
        1 if data.get("linkedin_connected") else 0,
        1 if data.get("x_connected") else 0,
    )

    if existing:
        cursor.execute(
            """
            UPDATE settings SET
                brand_name = ?, business_niche = ?, target_audience = ?,
                writing_tone = ?, posting_frequency = ?, preferred_time = ?,
                content_goal = ?, preferred_topics = ?, keywords = ?,
                platform = ?, brand_dos = ?, brand_donts = ?, sample_posts = ?,
                brand_colors = ?, timezone = ?, gemini_api_key_override = ?,
                linkedin_connected = ?, x_connected = ?,
                onboarding_done = 1, updated_at = datetime('now')
            WHERE id = ?
            """,
            fields + (existing["id"],),
        )
    else:
        cursor.execute(
            """
            INSERT INTO settings (
                user_id, brand_name, business_niche, target_audience,
                writing_tone, posting_frequency, preferred_time,
                content_goal, preferred_topics, keywords, platform,
                brand_dos, brand_donts, sample_posts, brand_colors,
                timezone, gemini_api_key_override, linkedin_connected, x_connected,
                onboarding_done
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (user_id,) + fields,
        )

    conn.commit()
    conn.close()
    return get_settings(user_id=user_id) or {}


def get_settings(user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Retrieve user settings as a dictionary."""
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute("SELECT * FROM settings WHERE user_id = ? LIMIT 1", (user_id,))
    else:
        cursor.execute("SELECT * FROM settings LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    return _deserialize_settings(row) if row else None


def is_onboarding_done(user_id: Optional[int] = None) -> bool:
    settings = get_settings(user_id=user_id)
    return bool(settings and settings.get("onboarding_done"))


# ------------------------------------------------------------------
# Posts CRUD + Versioning + Comments
# ------------------------------------------------------------------
def _deserialize_post(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["alternative_captions"] = _json_loads(d.get("alternative_captions"), [])
    d["image_variants"] = _json_loads(d.get("image_variants"), [])
    d["quality_scores"] = _json_loads(d.get("quality_scores"), None)
    d["claims_to_verify"] = _json_loads(d.get("claims_to_verify"), [])
    d["safety_check"] = _json_loads(d.get("safety_check"), None)
    d["tags"] = _json_loads(d.get("tags"), [])
    return d


def create_post(data: Dict[str, Any], user_id: Optional[int] = None) -> int:
    """Insert a new post record and record version 1."""
    conn = get_connection()
    cursor = conn.cursor()
    uid = user_id if user_id is not None else data.get("user_id")
    cursor.execute(
        """
        INSERT INTO posts (
            user_id, caption, alternative_captions, hashtags, call_to_action,
            image_prompt, image_url, image_variants, alt_text, emojis,
            platform, status, topic, content_angle, language, length_pref,
            rag_context, quality_scores, claims_to_verify, safety_check,
            posting_time_reason, posting_time_confidence, tags,
            ab_winner_index, recurrence, scheduled_at, published_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            data.get("caption", ""),
            json.dumps(data.get("alternative_captions", [])),
            data.get("hashtags", ""),
            data.get("call_to_action", ""),
            data.get("image_prompt", ""),
            data.get("image_url", ""),
            json.dumps(data.get("image_variants", [])),
            data.get("alt_text", ""),
            data.get("emojis", ""),
            data.get("platform", "All Platforms"),
            data.get("status", STATUS_DRAFT),
            data.get("topic", "Untitled"),
            data.get("content_angle", ""),
            data.get("language", "English"),
            data.get("length_pref", "medium"),
            data.get("rag_context", ""),
            json.dumps(data.get("quality_scores")) if data.get("quality_scores") is not None else None,
            json.dumps(data.get("claims_to_verify", [])),
            json.dumps(data.get("safety_check")) if data.get("safety_check") is not None else None,
            data.get("posting_time_reason", ""),
            data.get("posting_time_confidence", "medium"),
            json.dumps(data.get("tags", [])),
            data.get("ab_winner_index"),
            data.get("recurrence", "Once"),
            data.get("scheduled_at"),
            data.get("published_at"),
        ),
    )
    post_id = cursor.lastrowid
    # Initial version snapshot
    cursor.execute(
        """
        INSERT INTO post_versions (post_id, user_id, version_num, caption, hashtags, call_to_action, note)
        VALUES (?, ?, 1, ?, ?, ?, ?)
        """,
        (post_id, uid, data.get("caption", ""), data.get("hashtags", ""), data.get("call_to_action", ""), "Initial version"),
    )
    conn.commit()
    conn.close()
    return post_id


def get_post(post_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute("SELECT * FROM posts WHERE id = ? AND user_id = ?", (post_id, user_id))
    else:
        cursor.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    row = cursor.fetchone()
    conn.close()
    return _deserialize_post(row) if row else None


def get_all_posts(
    status: Optional[str] = None,
    user_id: Optional[int] = None,
    platform: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    clauses: List[str] = []
    params: List[Any] = []
    if user_id is not None:
        clauses.append("user_id = ?")
        params.append(user_id)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if platform and platform != "All":
        clauses.append("platform = ?")
        params.append(platform)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    cursor.execute(f"SELECT * FROM posts {where} ORDER BY created_at DESC, id DESC", params)
    rows = cursor.fetchall()
    conn.close()
    return [_deserialize_post(r) for r in rows]


def update_post(
    post_id: int,
    data: Dict[str, Any],
    user_id: Optional[int] = None,
    record_version: bool = True,
) -> bool:
    conn = get_connection()
    cursor = conn.cursor()

    if user_id is not None:
        cursor.execute("SELECT * FROM posts WHERE id = ? AND user_id = ?", (post_id, user_id))
    else:
        cursor.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        return False

    json_fields = {"alternative_captions", "image_variants", "quality_scores", "claims_to_verify", "safety_check", "tags"}
    allowed_fields = {
        "caption", "alternative_captions", "hashtags", "call_to_action",
        "image_prompt", "image_url", "image_variants", "alt_text", "emojis",
        "platform", "status", "topic", "content_angle", "language", "length_pref",
        "quality_scores", "claims_to_verify", "safety_check",
        "posting_time_reason", "posting_time_confidence", "tags",
        "ab_winner_index", "recurrence", "retry_count", "last_error",
        "scheduled_at", "published_at", "edited"
    }

    updates: Dict[str, Any] = {}
    for k, v in data.items():
        if k in allowed_fields:
            updates[k] = json.dumps(v) if k in json_fields and v is not None else v

    if not updates:
        conn.close()
        return False

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
    values = list(updates.values()) + [post_id]
    cursor.execute(f"UPDATE posts SET {set_clause} WHERE id = ?", values)

    # Save version snapshot if textual content changed
    if record_version and any(k in updates for k in ("caption", "hashtags", "call_to_action")):
        cursor.execute("SELECT COALESCE(MAX(version_num), 0) FROM post_versions WHERE post_id = ?", (post_id,))
        next_ver = cursor.fetchone()[0] + 1
        cursor.execute(
            """
            INSERT INTO post_versions (post_id, user_id, version_num, caption, hashtags, call_to_action, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post_id,
                existing["user_id"],
                next_ver,
                data.get("caption", existing["caption"]),
                data.get("hashtags", existing["hashtags"]),
                data.get("call_to_action", existing["call_to_action"]),
                data.get("version_note", "Edited"),
            ),
        )

    conn.commit()
    conn.close()
    return True


def delete_post(post_id: int, user_id: Optional[int] = None) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute("DELETE FROM posts WHERE id = ? AND user_id = ?", (post_id, user_id))
    else:
        cursor.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def publish_post(post_id: int, user_id: Optional[int] = None) -> bool:
    return update_post(
        post_id,
        {"status": STATUS_PUBLISHED, "published_at": datetime.now(timezone.utc).isoformat()},
        user_id=user_id,
        record_version=False,
    )


def schedule_post(post_id: int, scheduled_at: str, user_id: Optional[int] = None, recurrence: str = "Once") -> bool:
    return update_post(
        post_id,
        {"status": STATUS_SCHEDULED, "scheduled_at": scheduled_at, "recurrence": recurrence},
        user_id=user_id,
        record_version=False,
    )


def mark_post_failed(post_id: int, error_msg: str, retry_count: int) -> bool:
    return update_post(
        post_id,
        {"status": STATUS_FAILED, "last_error": error_msg, "retry_count": retry_count},
        record_version=False,
    )


def get_post_versions(post_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM post_versions WHERE post_id = ? ORDER BY version_num DESC",
        (post_id,),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_post_comment(post_id: int, user_id: Optional[int], author_name: str, body: str) -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO post_comments (post_id, user_id, author_name, body) VALUES (?, ?, ?, ?)",
        (post_id, user_id, author_name, body.strip()),
    )
    cid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM post_comments WHERE id = ?", (cid,))
    row = cursor.fetchone()
    conn.close()
    return dict(row)


def get_post_comments(post_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM post_comments WHERE post_id = ? ORDER BY created_at ASC", (post_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------
# Schedules Queue & Publish Logs
# ------------------------------------------------------------------
def upsert_schedule_record(
    post_id: int,
    user_id: Optional[int],
    scheduled_at: str,
    frequency: str = "Once",
    timezone_str: str = "Asia/Kolkata",
    job_id: str = "",
    status: str = "pending",
) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM schedules WHERE post_id = ? ORDER BY id DESC LIMIT 1", (post_id,))
    existing = cursor.fetchone()
    if existing:
        cursor.execute(
            """
            UPDATE schedules
            SET scheduled_at = ?, frequency = ?, timezone = ?, job_id = ?,
                status = ?, retry_count = 0, last_error = NULL, updated_at = datetime('now')
            WHERE id = ?
            """,
            (scheduled_at, frequency, timezone_str, job_id, status, existing["id"]),
        )
        sid = existing["id"]
    else:
        cursor.execute(
            """
            INSERT INTO schedules (user_id, post_id, scheduled_at, frequency, timezone, job_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, post_id, scheduled_at, frequency, timezone_str, job_id, status),
        )
        sid = cursor.lastrowid
    conn.commit()
    conn.close()
    return sid


def update_schedule_status(
    post_id: int,
    status: str,
    retry_count: int = 0,
    next_retry_at: Optional[str] = None,
    last_error: Optional[str] = None,
) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE schedules
        SET status = ?, retry_count = ?, next_retry_at = ?, last_error = ?, updated_at = datetime('now')
        WHERE post_id = ?
        """,
        (status, retry_count, next_retry_at, last_error, post_id),
    )
    conn.commit()
    conn.close()


def get_pending_schedules() -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT s.*, p.status AS post_status, p.platform, p.topic, p.caption, p.hashtags
        FROM schedules s
        JOIN posts p ON p.id = s.post_id
        WHERE s.status IN ('pending', 'retry')
        ORDER BY s.scheduled_at ASC
        """
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_publish_log(
    post_id: int,
    user_id: Optional[int],
    platform: str,
    status: str,
    response_detail: str,
    attempt: int = 1,
) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO publish_logs (user_id, post_id, platform, status, response_detail, attempt)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, post_id, platform, status, response_detail, attempt),
    )
    lid = cursor.lastrowid
    conn.commit()
    conn.close()
    return lid


def get_publish_logs(user_id: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute(
            """
            SELECT l.*, p.topic
            FROM publish_logs l
            LEFT JOIN posts p ON p.id = l.post_id
            WHERE l.user_id = ?
            ORDER BY l.created_at DESC, l.id DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
    else:
        cursor.execute(
            """
            SELECT l.*, p.topic
            FROM publish_logs l
            LEFT JOIN posts p ON p.id = l.post_id
            ORDER BY l.created_at DESC, l.id DESC
            LIMIT ?
            """,
            (limit,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------
# Metrics, Notifications, Content Plans & Team
# ------------------------------------------------------------------
def record_post_metrics(
    post_id: int,
    user_id: Optional[int],
    platform: str,
    impressions: int,
    likes: int,
    comments: int,
    shares: int,
    clicks: int,
) -> Dict[str, Any]:
    eng_rate = round(((likes + comments + shares + clicks) / max(impressions, 1)) * 100.0, 2)
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO post_metrics (user_id, post_id, platform, impressions, likes, comments, shares, clicks, engagement_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, post_id, platform, impressions, likes, comments, shares, clicks, eng_rate),
    )
    mid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM post_metrics WHERE id = ?", (mid,))
    row = cursor.fetchone()
    conn.close()
    return dict(row)


def get_analytics_summary(user_id: Optional[int] = None) -> Dict[str, Any]:
    posts = get_all_posts(user_id=user_id)
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute("SELECT * FROM post_metrics WHERE user_id = ? ORDER BY recorded_at DESC", (user_id,))
    else:
        cursor.execute("SELECT * FROM post_metrics ORDER BY recorded_at DESC")
    metrics = [dict(r) for r in cursor.fetchall()]
    conn.close()

    total_impressions = sum(m["impressions"] for m in metrics)
    avg_engagement = round(sum(m["engagement_rate"] for m in metrics) / len(metrics), 2) if metrics else 0.0
    quality_list = [
        p["quality_scores"]["overall"]
        for p in posts
        if isinstance(p.get("quality_scores"), dict) and "overall" in p["quality_scores"]
    ]
    avg_quality = round(sum(quality_list) / len(quality_list), 1) if quality_list else 0.0

    # Platform distribution
    platform_counts: Dict[str, int] = {}
    status_counts: Dict[str, int] = {}
    topic_counts: Dict[str, int] = {}
    for p in posts:
        plat = p.get("platform") or "All Platforms"
        platform_counts[plat] = platform_counts.get(plat, 0) + 1
        st_val = p.get("status") or "draft"
        status_counts[st_val] = status_counts.get(st_val, 0) + 1
        topic = (p.get("topic") or "General")[:40]
        topic_counts[topic] = topic_counts.get(topic, 0) + 1

    return {
        "total_posts": len(posts),
        "total_impressions": total_impressions,
        "avg_engagement_rate": avg_engagement,
        "avg_quality_score": avg_quality,
        "platform_distribution": platform_counts,
        "status_distribution": status_counts,
        "topic_distribution": topic_counts,
        "metrics": metrics,
    }


def add_notification(
    user_id: Optional[int],
    title: str,
    message: str,
    kind: str = "info",
    post_id: Optional[int] = None,
) -> int:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO notifications (user_id, title, message, kind, post_id) VALUES (?, ?, ?, ?, ?)",
        (user_id, title, message, kind, post_id),
    )
    nid = cursor.lastrowid
    conn.commit()
    conn.close()
    return nid


def get_notifications(user_id: Optional[int] = None, limit: int = 30) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute(
            "SELECT * FROM notifications WHERE user_id = ? OR user_id IS NULL ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
    else:
        cursor.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_notifications_read(user_id: Optional[int] = None) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
    else:
        cursor.execute("UPDATE notifications SET is_read = 1")
    conn.commit()
    conn.close()


def save_content_plan(user_id: int, title: str, horizon: str, pillars: List[str], items: List[Dict[str, Any]]) -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO content_plans (user_id, title, horizon, pillars, items) VALUES (?, ?, ?, ?, ?)",
        (user_id, title, horizon, json.dumps(pillars), json.dumps(items)),
    )
    pid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM content_plans WHERE id = ?", (pid,))
    row = cursor.fetchone()
    conn.close()
    d = dict(row)
    d["pillars"] = _json_loads(d.get("pillars"), [])
    d["items"] = _json_loads(d.get("items"), [])
    return d


def get_content_plans(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM content_plans WHERE user_id = ? ORDER BY id DESC", (user_id,))
    rows = cursor.fetchall()
    conn.close()
    out = []
    for r in rows:
        d = dict(r)
        d["pillars"] = _json_loads(d.get("pillars"), [])
        d["items"] = _json_loads(d.get("items"), [])
        out.append(d)
    return out


def add_team_member(owner_user_id: int, member_email: str, member_name: str, role: str = "editor") -> Dict[str, Any]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO team_members (owner_user_id, member_email, member_name, role)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(owner_user_id, member_email) DO UPDATE SET member_name = excluded.member_name, role = excluded.role
        """,
        (owner_user_id, member_email.strip().lower(), member_name.strip(), role),
    )
    conn.commit()
    cursor.execute(
        "SELECT * FROM team_members WHERE owner_user_id = ? AND member_email = ?",
        (owner_user_id, member_email.strip().lower()),
    )
    row = cursor.fetchone()
    conn.close()
    return dict(row)


def get_team_members(owner_user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM team_members WHERE owner_user_id = ? ORDER BY id ASC", (owner_user_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def remove_team_member(owner_user_id: int, member_id: int) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM team_members WHERE id = ? AND owner_user_id = ?", (member_id, owner_user_id))
    ok = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# ------------------------------------------------------------------
# Dashboard & Calendar Queries
# ------------------------------------------------------------------
def get_dashboard_stats(user_id: Optional[int] = None) -> Dict[str, Any]:
    posts = get_all_posts(user_id=user_id)
    total = len(posts)
    scheduled = sum(1 for p in posts if p.get("status") == "scheduled")
    published = sum(1 for p in posts if p.get("status") == "published")
    drafts = sum(1 for p in posts if p.get("status") == "draft")
    review = sum(1 for p in posts if p.get("status") == "review")
    approved = sum(1 for p in posts if p.get("status") == "approved")
    failed = sum(1 for p in posts if p.get("status") == "failed")

    scores = [
        p["quality_scores"]["overall"]
        for p in posts
        if isinstance(p.get("quality_scores"), dict) and "overall" in p["quality_scores"]
    ]
    avg_quality = round(sum(scores) / len(scores), 1) if scores else 0
    engagement_estimate = round(3.4 + (avg_quality / 100.0) * 3.8, 1) if posts else 0.0

    return {
        "total": total,
        "scheduled": scheduled,
        "published": published,
        "drafts": drafts,
        "review": review,
        "approved": approved,
        "failed": failed,
        "avg_quality": avg_quality,
        "engagement_estimate": engagement_estimate,
    }


def get_upcoming_post(user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute(
            "SELECT * FROM posts WHERE user_id = ? AND status = 'scheduled' ORDER BY scheduled_at ASC LIMIT 1",
            (user_id,),
        )
    else:
        cursor.execute(
            "SELECT * FROM posts WHERE status = 'scheduled' ORDER BY scheduled_at ASC LIMIT 1"
        )
    row = cursor.fetchone()
    conn.close()
    return _deserialize_post(row) if row else None


def get_recent_activity(limit: int = 10, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute(
            "SELECT id, topic, platform, status, created_at, published_at, scheduled_at FROM posts WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
    else:
        cursor.execute(
            "SELECT id, topic, platform, status, created_at, published_at, scheduled_at FROM posts ORDER BY id DESC LIMIT ?",
            (limit,),
        )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_scheduled_posts_for_calendar(user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    if user_id is not None:
        cursor.execute(
            """
            SELECT * FROM posts
            WHERE user_id = ? AND (scheduled_at IS NOT NULL OR status IN ('published', 'scheduled', 'approved', 'review', 'failed'))
            ORDER BY COALESCE(scheduled_at, published_at, created_at) ASC
            """,
            (user_id,),
        )
    else:
        cursor.execute(
            """
            SELECT * FROM posts
            WHERE scheduled_at IS NOT NULL OR status IN ('published', 'scheduled', 'approved', 'review', 'failed')
            ORDER BY COALESCE(scheduled_at, published_at, created_at) ASC
            """
        )
    rows = cursor.fetchall()
    conn.close()
    return [_deserialize_post(r) for r in rows]


if __name__ == "__main__":
    init_database()
    print("[DB] All tables initialized & migrated.")
