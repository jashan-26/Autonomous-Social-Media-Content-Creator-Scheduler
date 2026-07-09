"""
prompts/caption_prompt.py - Caption & Full Post Prompt Templates
================================================================
Structured prompt templates for AI content generation.
Injects brand info, RAG context, and generation instructions.
"""

from typing import List, Optional


def build_post_prompt(
    brand_name: str,
    niche: str,
    target_audience: str,
    tone: str,
    topic: str,
    content_goal: str,
    keywords: List[str],
    platform: str,
    rag_context: str = "",
    past_topics: Optional[List[str]] = None
) -> str:
    """
    Build a comprehensive prompt for generating a complete social media post.

    Args:
        brand_name: Name of the brand
        niche: Industry/niche
        target_audience: Who the content is for
        tone: Writing tone (Professional, Casual, etc.)
        topic: Specific topic for this post
        content_goal: Overall content objective
        keywords: List of keywords to include
        platform: Target platform
        rag_context: Retrieved RAG context (past posts + preferences)
        past_topics: List of recently used topics to avoid

    Returns:
        A detailed prompt string for the Gemini API
    """

    keywords_str = ", ".join(keywords) if keywords else "none specified"
    past_topics_str = (
        "\n".join(f"- {t}" for t in past_topics)
        if past_topics else "None"
    )

    prompt = f"""You are an expert social media content strategist for {brand_name}.

BRAND CONTEXT:
- Brand Name: {brand_name}
- Industry/Niche: {niche}
- Target Audience: {target_audience}
- Writing Tone: {tone}
- Content Goal: {content_goal}
- Target Platform: {platform}
- Keywords to include: {keywords_str}

CURRENT TASK:
Create a high-quality social media post about: "{topic}"

{f"RAG MEMORY CONTEXT (use this to maintain consistency and avoid repetition):{chr(10)}{rag_context}" if rag_context else ""}

RECENTLY COVERED TOPICS (DO NOT repeat these ideas):
{past_topics_str}

GENERATION REQUIREMENTS:
1. Write an engaging {tone.lower()} caption (150-300 words) that resonates with {target_audience}
2. Generate 15-20 relevant hashtags (mix of popular and niche-specific)
3. Write a compelling call-to-action (1-2 sentences)
4. Suggest a detailed, high-quality, photorealistic image prompt for AI image generation (be extremely descriptive, focus on realistic photographic style, cinematic lighting, rich colors, premium aesthetics, and do not include text in the image)
5. Suggest 5-8 relevant emojis that fit the post's mood
6. The content must feel UNIQUE — avoid repeating ideas from past posts
7. Generate exactly 2 recommended alternative captions (different styles/hooks, 100-200 words each) in a JSON list
8. Suggest the most optimal posting time (24-hour format, e.g. "09:30" or "17:15") when {target_audience} is most active

RESPOND STRICTLY IN THIS JSON FORMAT (no markdown, no code blocks, just pure JSON):
{{
  "caption": "your engaging caption here",
  "alternative_captions": [
    "alternative caption option 1",
    "alternative caption option 2"
  ],
  "hashtags": "#hashtag1 #hashtag2 #hashtag3 ... (15-20 hashtags)",
  "call_to_action": "Your compelling CTA here",
  "image_prompt": "Detailed description for AI image generation: ...",
  "emojis": "🎯 💡 🚀 ✨ 💪",
  "topic": "{topic}",
  "content_angle": "brief description of the unique angle used",
  "suggested_post_time": "HH:MM"
}}

Remember: Quality over quantity. Make every word count for {brand_name}'s {target_audience} audience."""

    return prompt


def build_topic_suggestion_prompt(
    brand_name: str,
    niche: str,
    target_audience: str,
    content_goal: str,
    past_topics: List[str],
    preferred_topics: List[str],
    keywords: List[str],
    count: int = 5
) -> str:
    """
    Build a prompt to suggest fresh content topics for future posts.
    Used by the autonomous scheduler to plan next posts.

    Args:
        brand_name: Brand name
        niche: Industry niche
        target_audience: Target audience
        content_goal: Content objective
        past_topics: Already covered topics (avoid repeating)
        preferred_topics: User's preferred topic categories
        keywords: Brand keywords
        count: Number of topic suggestions to generate

    Returns:
        Prompt string for topic generation
    """

    past_topics_str = "\n".join(f"- {t}" for t in past_topics[-10:]) if past_topics else "None yet"
    pref_str = ", ".join(preferred_topics) if preferred_topics else "any relevant topics"
    kw_str = ", ".join(keywords) if keywords else "none"

    prompt = f"""You are a content strategist for {brand_name} in the {niche} industry.

BRAND INFO:
- Target Audience: {target_audience}
- Content Goal: {content_goal}
- Preferred Topic Areas: {pref_str}
- Brand Keywords: {kw_str}

RECENTLY COVERED TOPICS (must NOT repeat these):
{past_topics_str}

YOUR TASK:
Suggest exactly {count} fresh, unique, and highly engaging content topics for upcoming social media posts.

Each topic should:
- Be specific and actionable (not vague like "Tips for success")
- Appeal strongly to {target_audience}
- Connect naturally to {niche} and the keywords
- Be different from all past topics listed above
- Be suitable for the platform: social media content

RESPOND STRICTLY IN THIS JSON FORMAT:
{{
  "topics": [
    {{"topic": "specific topic title", "angle": "unique angle or hook"}},
    {{"topic": "specific topic title", "angle": "unique angle or hook"}},
    ...
  ]
}}

Generate exactly {count} topics. Be creative, timely, and brand-relevant."""

    return prompt
