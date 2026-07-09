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
# This works regardless of where `streamlit run` is called from
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

# ------------------------------------------------------------------
# Derived Paths (DATA_DIR, CHROMA_DIR, DB_PATH)
# ------------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"
DB_PATH = DATA_DIR / "database.db"
ASSETS_DIR = BASE_DIR / "assets"

# Ensure data directories exist
DATA_DIR.mkdir(exist_ok=True)
CHROMA_DIR.mkdir(exist_ok=True)

# ------------------------------------------------------------------
# Google Gemini AI Settings
# ------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash-lite"     # Confirmed working on free tier
GEMINI_MAX_TOKENS = 1024                    # Max output tokens per request
GEMINI_TEMPERATURE = 0.85                   # Creativity level (0-1)

# ------------------------------------------------------------------
# RAG / ChromaDB Settings
# ------------------------------------------------------------------
CHROMA_COLLECTION_POSTS = "social_media_posts"
CHROMA_COLLECTION_PREFS = "user_preferences"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"       # Lightweight sentence transformer
RAG_TOP_K = 5                               # How many past posts to retrieve

# ------------------------------------------------------------------
# Scheduler Settings
# ------------------------------------------------------------------
SCHEDULER_TIMEZONE = "Asia/Kolkata"         # Change to your timezone
SCHEDULER_CHECK_INTERVAL = 60               # Seconds between scheduler checks

# ------------------------------------------------------------------
# Post Status Constants
# ------------------------------------------------------------------
STATUS_DRAFT = "draft"
STATUS_SCHEDULED = "scheduled"
STATUS_PUBLISHED = "published"

# ------------------------------------------------------------------
# Frequency Options
# ------------------------------------------------------------------
FREQUENCY_OPTIONS = ["Daily", "Weekly", "Monthly", "Custom"]

# ------------------------------------------------------------------
# Content Tones
# ------------------------------------------------------------------
TONE_OPTIONS = [
    "Professional", "Casual", "Humorous", "Inspirational",
    "Educational", "Storytelling", "Promotional", "Conversational"
]

# ------------------------------------------------------------------
# Platform Targets (internal simulation only)
# ------------------------------------------------------------------
PLATFORM_OPTIONS = [
    "Instagram", "LinkedIn", "Twitter/X", "Facebook",
    "Pinterest", "TikTok", "All Platforms"
]

# ------------------------------------------------------------------
# Niche / Industry Options
# ------------------------------------------------------------------
NICHE_OPTIONS = [
    "Technology", "Fashion", "Food & Beverage", "Health & Wellness",
    "Finance", "Education", "Travel", "Real Estate", "Fitness",
    "Beauty & Skincare", "E-commerce", "Startup", "Gaming",
    "Photography", "Music", "Art & Design", "Other"
]

# ------------------------------------------------------------------
# App Metadata
# ------------------------------------------------------------------
APP_NAME = "SocialAI Studio"
APP_VERSION = "1.0.0"
APP_TAGLINE = "Autonomous AI Social Media Manager"

# ------------------------------------------------------------------
# FastAPI Settings
# ------------------------------------------------------------------
API_HOST = "127.0.0.1"
API_PORT = 8000
API_BASE_URL = f"http://{API_HOST}:{API_PORT}"

# ------------------------------------------------------------------
# UI Theme Colors
# ------------------------------------------------------------------
PRIMARY_COLOR = "#8B5CF6"       # Purple
SECONDARY_COLOR = "#3B82F6"     # Blue
ACCENT_COLOR = "#A78BFA"        # Light purple
SUCCESS_COLOR = "#10B981"       # Green
WARNING_COLOR = "#F59E0B"       # Amber
ERROR_COLOR = "#EF4444"         # Red
DARK_BG = "#080710"             # Dark background
CARD_BG = "#100F1E"             # Card background
