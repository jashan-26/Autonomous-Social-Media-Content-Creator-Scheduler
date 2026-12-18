"""
backend/ai/platforms.py - Platform-Specific Formatting & Constraint Rules
=========================================================================
Defines character limits, hashtag counts, hook style, formatting norms,
and length presets for each supported social network.
"""

from typing import Dict, Any

PLATFORM_SPECS: Dict[str, Dict[str, Any]] = {
    "Instagram": {
        "max_chars": 2200,
        "ideal_chars": {"short": (120, 280), "medium": (350, 750), "long": (800, 1400)},
        "hashtag_range": (8, 15),
        "emoji_guidance": "Moderate (3-5 expressive emojis to break visual rhythm)",
        "hook_style": "Visual-first punchy 1-line hook that lands before the '...more' truncation at 125 chars",
        "formatting": "Short paragraphs with line breaks; hashtags grouped cleanly at the bottom",
    },
    "LinkedIn": {
        "max_chars": 3000,
        "ideal_chars": {"short": (250, 500), "medium": (600, 1200), "long": (1300, 2100)},
        "hashtag_range": (3, 5),
        "emoji_guidance": "Minimal (0-2 subtle structural markers only, never spammy)",
        "hook_style": "Sharp insight, contrarian observation, or concrete lesson in the first 2 lines before 'See more'",
        "formatting": "Scannable 1-2 sentence paragraphs, generous whitespace, bullet takeaways, 3-5 niche hashtags at end",
    },
    "Twitter/X": {
        "max_chars": 280,
        "ideal_chars": {"short": (80, 170), "medium": (170, 250), "long": (220, 275)},
        "hashtag_range": (0, 2),
        "emoji_guidance": "Zero to 1 max; precision beats decoration",
        "hook_style": "Ultra-tight thesis, surprising contrast, or crisp takeaway under 280 chars total",
        "formatting": "Single tight block or 2-3 punchy lines; MUST stay <= 280 characters including CTA/hashtags",
    },
    "Facebook": {
        "max_chars": 63206,
        "ideal_chars": {"short": (120, 260), "medium": (300, 650), "long": (700, 1200)},
        "hashtag_range": (2, 5),
        "emoji_guidance": "Light conversational warmth (2-4 emojis)",
        "hook_style": "Relatable story opener or direct community question",
        "formatting": "Conversational paragraphs inviting comments and shares",
    },
    "Pinterest": {
        "max_chars": 500,
        "ideal_chars": {"short": (100, 200), "medium": (200, 350), "long": (350, 480)},
        "hashtag_range": (3, 6),
        "emoji_guidance": "Minimal (1-2)",
        "hook_style": "Searchable keyword-rich headline + clear benefit",
        "formatting": "Concise descriptive copy with strong visual context",
    },
    "TikTok": {
        "max_chars": 2200,
        "ideal_chars": {"short": (60, 130), "medium": (130, 240), "long": (240, 400)},
        "hashtag_range": (4, 8),
        "emoji_guidance": "2-4 native casual emojis",
        "hook_style": "Curiosity gap or punchy POV opener",
        "formatting": "Fast, punchy caption built to complement short-form video",
    },
    "All Platforms": {
        "max_chars": 1500,
        "ideal_chars": {"short": (150, 270), "medium": (350, 750), "long": (800, 1300)},
        "hashtag_range": (3, 7),
        "emoji_guidance": "Balanced (2-4 purposeful emojis)",
        "hook_style": "High-clarity hook in the first 120 characters",
        "formatting": "Clean short paragraphs adaptable across LinkedIn, Instagram, and Facebook",
    },
}


def get_platform_spec(platform: str) -> Dict[str, Any]:
    return PLATFORM_SPECS.get(platform, PLATFORM_SPECS["All Platforms"])
