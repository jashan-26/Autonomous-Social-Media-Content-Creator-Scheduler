"""
utils/helper.py - Utility Helper Functions
==========================================
Common utility functions used across the application.
"""

import re
import json
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Any


def format_datetime(dt_str: Optional[str], fmt: str = "%b %d, %Y at %I:%M %p") -> str:
    """Format an ISO datetime string for display."""
    if not dt_str:
        return "N/A"
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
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
    Convert an ISO datetime string to a human-readable 'time ago' format.
    Uses total_seconds() so multi-day differences never misreport as 'just now'.
    """
    if not dt_str:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        now = datetime.now(dt.tzinfo) if dt.tzinfo else datetime.now()
        total_secs = int((now - dt).total_seconds())

        if total_secs < 0:
            abs_secs = abs(total_secs)
            if abs_secs < 3600:
                return f"in {max(1, abs_secs // 60)} min"
            if abs_secs < 86400:
                return f"in {abs_secs // 3600} hr"
            return f"in {abs_secs // 86400} d"

        if total_secs < 60:
            return "just now"
        if total_secs < 3600:
            mins = total_secs // 60
            return f"{mins} min{'s' if mins != 1 else ''} ago"
        if total_secs < 86400:
            hours = total_secs // 3600
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        days = total_secs // 86400
        if days == 1:
            return "yesterday"
        if days < 7:
            return f"{days} days ago"
        if days < 30:
            weeks = days // 7
            return f"{weeks} week{'s' if weeks != 1 else ''} ago"
        return format_date_only(dt_str)
    except (ValueError, TypeError):
        return str(dt_str)


def calculate_next_post_time(
    frequency: str,
    preferred_time: str,
    from_dt: Optional[datetime] = None
) -> datetime:
    """Calculate the next scheduled datetime based on frequency."""
    base = from_dt or datetime.now()

    try:
        t = datetime.strptime(preferred_time, "%H:%M").time()
    except ValueError:
        try:
            t = datetime.strptime(preferred_time, "%I:%M %p").time()
        except ValueError:
            t = datetime.strptime("09:00", "%H:%M").time()

    next_dt = base.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)

    if next_dt <= base:
        next_dt += timedelta(days=1)

    if frequency == "Weekly":
        next_dt += timedelta(days=6)
    elif frequency == "Monthly":
        next_dt += timedelta(days=29)

    return next_dt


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


STATUS_EMOJIS = {
    "draft": "Draft",
    "review": "Review",
    "approved": "Approved",
    "scheduled": "Scheduled",
    "published": "Published",
    "failed": "Failed",
}

STATUS_COLORS = {
    "draft": "#737373",
    "review": "#D97706",
    "approved": "#2563EB",
    "scheduled": "#0284C7",
    "published": "#16A34A",
    "failed": "#DC2626",
}


def get_status_emoji(status: str) -> str:
    """Return status label for a post status."""
    return STATUS_EMOJIS.get((status or "draft").lower(), "Draft")


def get_status_color(status: str) -> str:
    """Return hex color for a post status."""
    return STATUS_COLORS.get((status or "draft").lower(), "#737373")


def safe_json_parse(text: str, default: Any = None) -> Any:
    """
    Safely parse JSON text, returning default on failure.
    Handles common AI response artifacts like markdown code fences.
    """
    if not text:
        return default

    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        return default


PLATFORM_ICONS = {
    "Instagram": "IG",
    "LinkedIn": "IN",
    "Twitter/X": "X",
    "Facebook": "FB",
    "Pinterest": "PI",
    "TikTok": "TT",
    "All Platforms": "ALL"
}


def get_platform_icon(platform: str) -> str:
    """Return short platform badge code."""
    return PLATFORM_ICONS.get(platform, "APP")


def calculate_post_completeness(post: dict) -> int:
    """Calculate a completeness percentage score for a post (0-100)."""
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


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()
