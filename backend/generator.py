"""
backend/generator.py - AI Content Generation Engine
====================================================
Uses Google Gemini API to generate social media content.
Integrates with the RAG system to retrieve context before generation.
"""

import json
import time
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TEMPERATURE, GEMINI_MAX_TOKENS
from backend.rag import build_rag_context, add_post_to_memory
from backend.database import get_settings, get_all_posts
from prompts.caption_prompt import build_post_prompt, build_topic_suggestion_prompt
from utils.helper import safe_json_parse


# ------------------------------------------------------------------
# Gemini Client Initialization
# ------------------------------------------------------------------
def _get_gemini_model():
    """Initialize and return the Gemini generative model."""
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        raise ValueError(
            "❌ GEMINI_API_KEY is not set! "
            "Please add your key to the .env file.\n"
            "Get a free key at: https://aistudio.google.com"
        )

    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)

    model = genai.GenerativeModel(
        model_name=GEMINI_MODEL,
        generation_config={
            "temperature": GEMINI_TEMPERATURE,
            "max_output_tokens": GEMINI_MAX_TOKENS,
            "response_mime_type": "text/plain",
        }
    )
    return model


# ------------------------------------------------------------------
# Main Content Generator
# ------------------------------------------------------------------
def generate_post(
    topic: str,
    custom_settings: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Generate a complete social media post using Gemini AI + RAG context.

    Args:
        topic: The specific topic/theme to generate content about
        custom_settings: Override settings (uses DB settings if None)

    Returns:
        Dictionary with caption, hashtags, call_to_action, image_prompt,
        emojis, topic, content_angle, and rag_context_used
    """
    # 1. Load user settings
    settings = custom_settings or get_settings()
    if not settings:
        raise ValueError("No user settings found. Please complete onboarding first.")

    # 2. Get past topics to avoid repetition
    past_posts = get_all_posts()
    past_topics = [p.get("topic", "") for p in past_posts if p.get("topic")]

    # 3. Build RAG context (past posts + preferences)
    print(f"[GEN] Building RAG context for topic: {topic}")
    rag_context = build_rag_context(topic)

    # 4. Build the prompt
    prompt = build_post_prompt(
        brand_name=settings.get("brand_name", "Your Brand"),
        niche=settings.get("business_niche", "General"),
        target_audience=settings.get("target_audience", "General audience"),
        tone=settings.get("writing_tone", "Professional"),
        topic=topic,
        content_goal=settings.get("content_goal", "Brand awareness"),
        keywords=settings.get("keywords", []),
        platform=settings.get("platform", "All Platforms"),
        rag_context=rag_context,
        past_topics=past_topics[-5:]  # Last 5 topics
    )

    # 5. Call Gemini API
    print(f"[GEN] Calling Gemini API...")
    model = _get_gemini_model()

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            raw_text = response.text
            break
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"[GEN] Retry {attempt + 1}/{max_retries} after error: {e}")
                time.sleep(2 ** attempt)  # Exponential backoff
            else:
                raise RuntimeError(f"Gemini API failed after {max_retries} retries: {e}")

    # 6. Parse JSON response
    result = safe_json_parse(raw_text)

    if not result or not isinstance(result, dict):
        # Fallback: extract manually if JSON parsing fails
        result = {
            "caption": raw_text[:500] if raw_text else "Generated content unavailable.",
            "alternative_captions": [
                (raw_text[:200] if raw_text else "Check out our latest update!") + " #innovation",
                f"We are excited to share our thoughts on {topic}!"
            ],
            "hashtags": "#" + " #".join(settings.get("keywords", ["content"])[:5]),
            "call_to_action": "Follow us for more!",
            "image_prompt": f"Professional social media image for {topic}",
            "emojis": "✨ 🚀 💡",
            "topic": topic,
            "content_angle": "General",
            "suggested_post_time": "09:00"
        }

    # 7. Ensure all required fields exist
    result.setdefault("topic", topic)
    result.setdefault("caption", "")
    result.setdefault("alternative_captions", [result.get("caption", ""), "Alternative caption variation"])
    result.setdefault("hashtags", "")
    result.setdefault("call_to_action", "")
    result.setdefault("image_prompt", f"Social media post about {topic}")
    result.setdefault("emojis", "✨")
    result.setdefault("suggested_post_time", "09:00")

    # 8. Attach RAG context used (for storage)
    result["rag_context"] = rag_context[:500] if rag_context else ""
    result["generated_at"] = datetime.now().isoformat()

    print(f"[GEN] Post generated successfully for topic: {topic}")
    return result


# ------------------------------------------------------------------
# Topic Suggestion Engine
# ------------------------------------------------------------------
def suggest_topics(count: int = 5) -> List[Dict[str, str]]:
    """
    Use Gemini AI to suggest fresh content topics based on brand + RAG.

    Args:
        count: Number of topic suggestions to generate

    Returns:
        List of dicts with 'topic' and 'angle' keys
    """
    settings = get_settings()
    if not settings:
        return [{"topic": "Brand Introduction", "angle": "Tell your story"}]

    past_posts = get_all_posts()
    past_topics = [p.get("topic", "") for p in past_posts if p.get("topic")]

    prompt = build_topic_suggestion_prompt(
        brand_name=settings.get("brand_name", "Your Brand"),
        niche=settings.get("business_niche", "General"),
        target_audience=settings.get("target_audience", "General audience"),
        content_goal=settings.get("content_goal", "Brand awareness"),
        past_topics=past_topics,
        preferred_topics=settings.get("preferred_topics", []),
        keywords=settings.get("keywords", []),
        count=count
    )

    try:
        model = _get_gemini_model()
        response = model.generate_content(prompt)
        result = safe_json_parse(response.text)

        if result and "topics" in result:
            return result["topics"]
    except Exception as e:
        print(f"[GEN] Topic suggestion failed: {e}")

    # Fallback topics
    return [
        {"topic": "Industry Trends 2024", "angle": "What's changing in the market"},
        {"topic": "Behind the Scenes", "angle": "Show your process"},
        {"topic": "Customer Success Story", "angle": "Social proof"},
        {"topic": "Top 5 Tips", "angle": "Educational value"},
        {"topic": "Product Spotlight", "angle": "Feature showcase"},
    ][:count]


# ------------------------------------------------------------------
# Autonomous Next Post Generator
# ------------------------------------------------------------------
def auto_generate_next_post() -> Optional[Dict[str, Any]]:
    """
    Autonomously generate and save the next post to the database.
    Called by the scheduler after a post is published.

    Returns:
        Generated post data dict, or None on failure
    """
    from backend.database import create_post
    from utils.helper import calculate_next_post_time

    settings = get_settings()
    if not settings:
        print("[GEN] No settings found, skipping auto-generation.")
        return None

    # Suggest a fresh topic
    topics = suggest_topics(count=1)
    if not topics:
        print("[GEN] No topics suggested.")
        return None

    topic = topics[0].get("topic", "Brand Update")
    print(f"[GEN] Auto-generating post for topic: {topic}")

    try:
        # Generate the post
        post_data = generate_post(topic=topic)

        # Calculate next scheduled time
        frequency = settings.get("posting_frequency", "Daily")
        preferred_time = settings.get("preferred_time", "09:00")
        next_time = calculate_next_post_time(frequency, preferred_time)

        # Save to database as scheduled
        post_id = create_post({
            "caption": post_data.get("caption"),
            "hashtags": post_data.get("hashtags"),
            "call_to_action": post_data.get("call_to_action"),
            "image_prompt": post_data.get("image_prompt"),
            "emojis": post_data.get("emojis"),
            "platform": settings.get("platform", "All Platforms"),
            "status": "scheduled",
            "topic": topic,
            "rag_context": post_data.get("rag_context", ""),
            "scheduled_at": next_time.isoformat()
        })

        # Add to RAG memory
        add_post_to_memory(
            post_id=post_id,
            caption=post_data.get("caption", ""),
            topic=topic,
            hashtags=post_data.get("hashtags", ""),
            status="scheduled"
        )

        print(f"[GEN] Auto-generated post ID={post_id}, scheduled for {next_time}")
        return {"post_id": post_id, **post_data}

    except Exception as e:
        print(f"[GEN] Auto-generation failed: {e}")
        return None


# ------------------------------------------------------------------
# API Key Validation
# ------------------------------------------------------------------
def validate_api_key() -> bool:
    """Check if the Gemini API key is configured and valid."""
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        return False
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel(GEMINI_MODEL)
        response = model.generate_content("Say 'OK' in exactly 2 characters.")
        return bool(response.text)
    except Exception:
        return False
