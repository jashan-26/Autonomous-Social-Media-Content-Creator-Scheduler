"""
config.py - Central Configuration Module
==========================================
All application-wide constants, paths, and settings live here.
Import from this file instead of hardcoding values anywhere.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# ------------------------------------------------------------------
# Base Paths (defined FIRST so load_dotenv can use the absolute path)
# ------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.resolve()

# Load .env from the project folder using its absolute path
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

# ------------------------------------------------------------------
# Derived Paths (DATA_DIR, CHROMA_DIR, DB_PATH)
# ------------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"
DB_PATH = DATA_DIR / "database.db"
ASSETS_DIR = BASE_DIR / "assets"
WEB_DIST_DIR = BASE_DIR / "frontend_web" / "dist"

# Ensure data directories exist
DATA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)

# ------------------------------------------------------------------
# Security & Auth Settings
# ------------------------------------------------------------------
JWT_SECRET = os.getenv("JWT_SECRET", "asmsc-dev-secret-change-in-production-9f8e7d6c")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = int(os.getenv("JWT_EXPIRATION_HOURS", "72"))
AUTH_RATE_LIMIT_PER_MIN = int(os.getenv("AUTH_RATE_LIMIT_PER_MIN", "20"))
AI_RATE_LIMIT_PER_MIN = int(os.getenv("AI_RATE_LIMIT_PER_MIN", "30"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000,http://localhost:8501,https://asmse.onrender.com,https://asmse.vercel.app"
    ).split(",")
    if origin.strip()
]

# ------------------------------------------------------------------
# Google Gemini AI Settings
# ------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash-lite")
GEMINI_MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS", "2048"))
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.75"))
AI_CACHE_TTL_SECONDS = int(os.getenv("AI_CACHE_TTL_SECONDS", "300"))

# ------------------------------------------------------------------
# OAuth / Publishing Integrations (Mock mode active if keys absent)
# ------------------------------------------------------------------
LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
X_CLIENT_ID = os.getenv("X_CLIENT_ID", "")
X_CLIENT_SECRET = os.getenv("X_CLIENT_SECRET", "")

# ------------------------------------------------------------------
# RAG / ChromaDB Settings
# ------------------------------------------------------------------
CHROMA_COLLECTION_POSTS = "social_media_posts"
CHROMA_COLLECTION_PREFS = "user_preferences"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
RAG_TOP_K = 5
RAG_SIMILARITY_THRESHOLD = 0.72

# ------------------------------------------------------------------
# Scheduler Settings
# ------------------------------------------------------------------
SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "Asia/Kolkata")
SCHEDULER_CHECK_INTERVAL = 30
SCHEDULER_MAX_RETRIES = 3

# ------------------------------------------------------------------
# Post Status Constants
# ------------------------------------------------------------------
STATUS_DRAFT = "draft"
STATUS_REVIEW = "review"
STATUS_APPROVED = "approved"
STATUS_SCHEDULED = "scheduled"
STATUS_PUBLISHED = "published"
STATUS_FAILED = "failed"

VALID_STATUSES = {
    STATUS_DRAFT,
    STATUS_REVIEW,
    STATUS_APPROVED,
    STATUS_SCHEDULED,
    STATUS_PUBLISHED,
    STATUS_FAILED,
}

# ------------------------------------------------------------------
# Options
# ------------------------------------------------------------------
FREQUENCY_OPTIONS = ["Daily", "Weekly", "Monthly", "Custom"]

TONE_OPTIONS = [
    "Professional", "Casual", "Humorous", "Inspirational",
    "Educational", "Storytelling", "Promotional", "Conversational"
]

PLATFORM_OPTIONS = [
    "Instagram", "LinkedIn", "Twitter/X", "Facebook",
    "Pinterest", "TikTok", "All Platforms"
]

NICHE_OPTIONS = [
    "Technology", "Fashion", "Food & Beverage", "Health & Wellness",
    "Finance", "Education", "Travel", "Real Estate", "Fitness",
    "Beauty & Skincare", "E-commerce", "Startup", "Gaming",
    "Photography", "Music", "Art & Design", "Other"
]

# ------------------------------------------------------------------
# App Metadata
# ------------------------------------------------------------------
APP_NAME = "ASMCC"
APP_VERSION = "2.0.0"
APP_TAGLINE = "Autonomous Social Media Content Creator"

# ------------------------------------------------------------------
# FastAPI Settings
# ------------------------------------------------------------------
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
API_BASE_URL = f"http://{API_HOST}:{API_PORT}"

# ------------------------------------------------------------------
# Editorial Design System Tokens (Fallback constants for Python views)
# ------------------------------------------------------------------
PRIMARY_COLOR = "#0E0E0E"
SECONDARY_COLOR = "#525252"
ACCENT_COLOR = "#FACC15"        # Warm Yellow (default) | #16A34A for Green
SUCCESS_COLOR = "#16A34A"
WARNING_COLOR = "#D97706"
ERROR_COLOR = "#DC2626"
DARK_BG = "#0E0E0E"
LIGHT_BG = "#FAFAF7"
CARD_BG = "#161616"
