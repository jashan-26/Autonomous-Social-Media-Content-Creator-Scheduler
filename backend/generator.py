"""
backend/generator.py - Backward-Compatible AI Content Generation Facade
=======================================================================
Delegates to the multi-step pipeline in backend/ai/pipeline.py while keeping
legacy function signatures (`generate_post`, `suggest_topics`,
`auto_generate_next_post`, `validate_api_key`) intact.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import GEMINI_API_KEY, GEMINI_MODEL
from backend.ai.features import suggest_niche_trends
from backend.ai.pipeline import resolve_api_key, run_generation_pipeline
from backend.database import create_post, get_settings
from backend.rag import add_post_to_memory
from utils.helper import calculate_next_post_time


def generate_post(
    topic: str,
    custom_settings: Optional[Dict[str, Any]] = None,
    user_id: Optional[int] = None,
    platform: Optional[str] = None,
    tone: Optional[str] = None,
    audience: Optional[str] = None,
    language: str = "English",
    length_pref: str = "medium",
    cta_goal: Optional[str] = None,
    include_hashtags: bool = True,
) -> Dict[str, Any]:
    """Generate a complete social media post using the 4-stage AI pipeline + RAG."""
    settings = custom_settings or get_settings(user_id=user_id)
    if not settings:
        raise ValueError("No user settings found. Please complete Brand Settings first.")

    return run_generation_pipeline(
        topic=topic,
        settings=settings,
        platform=platform,
        tone=tone,
        audience=audience,
        language=language,
        length_pref=length_pref,
        cta_goal=cta_goal,
        include_hashtags=include_hashtags,
        user_id=user_id if user_id is not None else settings.get("user_id"),
    )


def suggest_topics(count: int = 5, user_id: Optional[int] = None) -> List[Dict[str, str]]:
    """Suggest fresh, non-repetitive content topics based on brand & RAG."""
    settings = get_settings(user_id=user_id) or {"business_niche": "Technology", "target_audience": "Professionals"}
    return suggest_niche_trends(settings=settings, user_id=user_id, count=count)


def auto_generate_next_post(user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Autonomously generate and schedule the next post after a publish event."""
    settings = get_settings(user_id=user_id)
    if not settings:
        return None

    uid = user_id if user_id is not None else settings.get("user_id")
    topics = suggest_topics(count=1, user_id=uid)
    if not topics:
        return None

    topic = topics[0].get("topic", "Brand Update")
    try:
        post_data = generate_post(topic=topic, custom_settings=settings, user_id=uid)
        next_time = calculate_next_post_time(
            settings.get("posting_frequency", "Daily"),
            settings.get("preferred_time", "09:00"),
        )
        post_id = create_post(
            {
                **post_data,
                "platform": post_data.get("platform", settings.get("platform", "LinkedIn")),
                "status": "scheduled",
                "scheduled_at": next_time.isoformat(),
            },
            user_id=uid,
        )
        add_post_to_memory(
            post_id=post_id,
            caption=post_data.get("caption", ""),
            topic=topic,
            hashtags=post_data.get("hashtags", ""),
            status="scheduled",
            user_id=uid,
            platform=post_data.get("platform", "LinkedIn"),
            tone=post_data.get("tone", "Professional"),
        )
        return {"post_id": post_id, **post_data}
    except Exception as exc:
        print(f"[GEN] Auto-generation failed: {exc}")
        return None


def validate_api_key(settings: Optional[Dict[str, Any]] = None) -> bool:
    """Check whether a valid Gemini API key is configured."""
    key = resolve_api_key(settings)
    if not key:
        return False
    try:
        from google import genai
        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents="Reply OK",
        )
        return bool(response.text)
    except Exception:
        return False
