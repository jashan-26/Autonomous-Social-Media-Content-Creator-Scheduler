"""
utils/helper.py - Utility Helper Functions
==========================================
Common utility functions used across the application.
"""

import re
import json
from datetime import datetime, timedelta
from typing import Optional, List, Any


# ------------------------------------------------------------------
# Date & Time Utilities
# ------------------------------------------------------------------
def format_datetime(dt_str: Optional[str], fmt: str = "%b %d, %Y at %I:%M %p") -> str:
    """
    Format an ISO datetime string for display.

    Args:
        dt_str: ISO format datetime string
        fmt: Output format string

    Returns:
        Formatted datetime string or 'N/A' if input is None
    """
    if not dt_str:
        return "N/A"
    try:
        dt = datetime.fromisoformat(dt_str)
        return dt.strftime(fmt)
    except (ValueError, TypeError):
        return str(dt_str)


def format_date_only(dt_str: Optional[str]) -> str:
    """Format datetime string to date only."""
    return format_datetime(dt_str, fmt="%b %d, %Y")


def format_time_only(dt_str: Optional[str]) -> str:
    """Format datetime string to time only."""
    return format_datetime(dt_str, fmt="%I:%M %p")


def get_time_ago(dt_str: Optional[str]) -> str:
    """
    Convert a datetime string to a human-readable 'time ago' format.
    E.g., '2 hours ago', 'yesterday', '3 days ago'
    """
    if not dt_str:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(dt_str)
        now = datetime.now()
        diff = now - dt

        if diff.seconds < 60:
            return "just now"
        elif diff.seconds < 3600:
            mins = diff.seconds // 60
            return f"{mins} min{'s' if mins > 1 else ''} ago"
        elif diff.days == 0:
            hours = diff.seconds // 3600
            return f"{hours} hour{'s' if hours > 1 else ''} ago"
        elif diff.days == 1:
            return "yesterday"
        elif diff.days < 7:
            return f"{diff.days} days ago"
        elif diff.days < 30:
            weeks = diff.days // 7
            return f"{weeks} week{'s' if weeks > 1 else ''} ago"
        else:
            return format_date_only(dt_str)
    except (ValueError, TypeError):
        return str(dt_str)


def calculate_next_post_time(
    frequency: str,
    preferred_time: str,
    from_dt: Optional[datetime] = None
) -> datetime:
    """
    Calculate the next scheduled datetime based on frequency.

    Args:
        frequency: 'Daily', 'Weekly', or 'Monthly'
        preferred_time: Time string in "HH:MM" or "HH:MM AM/PM" format
        from_dt: Starting datetime (defaults to now)

    Returns:
        Next scheduled datetime
    """
    base = from_dt or datetime.now()

    # Parse preferred time
    try:
        # Try 24h format
        t = datetime.strptime(preferred_time, "%H:%M").time()
    except ValueError:
        try:
            # Try 12h format
            t = datetime.strptime(preferred_time, "%I:%M %p").time()
        except ValueError:
            t = datetime.strptime("09:00", "%H:%M").time()

    next_dt = base.replace(
        hour=t.hour, minute=t.minute, second=0, microsecond=0
    )

    # Ensure future time
    if next_dt <= base:
        next_dt += timedelta(days=1)

    # Apply frequency offset
    if frequency == "Daily":
        pass  # Already set to tomorrow at preferred time
    elif frequency == "Weekly":
        next_dt += timedelta(weeks=1)
    elif frequency == "Monthly":
        # Add roughly 30 days
        next_dt += timedelta(days=30)

    return next_dt


# ------------------------------------------------------------------
# Text Utilities
# ------------------------------------------------------------------
def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to max_length characters."""
    if not text:
        return ""
    return text[:max_length] + suffix if len(text) > max_length else text


def slugify(text: str) -> str:
    """Convert text to URL-friendly slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = re.sub(r"^-+|-+$", "", text)
    return text


def count_words(text: str) -> int:
    """Count words in a string."""
    if not text:
        return 0
    return len(text.split())


def count_hashtags(hashtag_str: str) -> int:
    """Count number of hashtags in a hashtag string."""
    if not hashtag_str:
        return 0
    return len(re.findall(r"#\w+", hashtag_str))


def extract_hashtag_list(hashtag_str: str) -> List[str]:
    """Extract individual hashtags from a space-separated string."""
    if not hashtag_str:
        return []
    return re.findall(r"#\w+", hashtag_str)


# ------------------------------------------------------------------
# Status Badge Utilities
# ------------------------------------------------------------------
STATUS_EMOJIS = {
    "draft": "📝",
    "scheduled": "🗓️",
    "published": "✅"
}

STATUS_COLORS = {
    "draft": "#6B7280",
    "scheduled": "#3B82F6",
    "published": "#10B981"
}


def get_status_emoji(status: str) -> str:
    """Return emoji for a post status."""
    return STATUS_EMOJIS.get(status.lower(), "❓")


def get_status_color(status: str) -> str:
    """Return hex color for a post status."""
    return STATUS_COLORS.get(status.lower(), "#6B7280")


# ------------------------------------------------------------------
# Safe JSON Parsing
# ------------------------------------------------------------------
def safe_json_parse(text: str, default: Any = None) -> Any:
    """
    Safely parse JSON text, returning default on failure.
    Handles common AI response artifacts like code block markers.
    """
    if not text:
        return default

    # Strip common markdown code block wrappers
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object within the text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return default


# ------------------------------------------------------------------
# Platform Icon Mapping
# ------------------------------------------------------------------
PLATFORM_ICONS = {
    "Instagram": "📸",
    "LinkedIn": "💼",
    "Twitter/X": "🐦",
    "Facebook": "👥",
    "Pinterest": "📌",
    "TikTok": "🎵",
    "All Platforms": "🌐"
}


def get_platform_icon(platform: str) -> str:
    """Return emoji icon for a platform."""
    return PLATFORM_ICONS.get(platform, "📱")


# ------------------------------------------------------------------
# Post Completion Score
# ------------------------------------------------------------------
def calculate_post_completeness(post: dict) -> int:
    """
    Calculate a completeness percentage score for a post (0-100).
    Used to show post quality indicator.
    """
    score = 0
    if post.get("caption"):
        score += 40
    if post.get("hashtags"):
        score += 25
    if post.get("call_to_action"):
        score += 20
    if post.get("image_prompt"):
        score += 10
    if post.get("emojis"):
        score += 5
    return score
