"""
prompts/hashtag_prompt.py - Hashtag Refinement Prompt Templates
================================================================
Additional prompt for refining/expanding hashtags independently.
"""

from typing import List


def build_hashtag_refinement_prompt(
    caption: str,
    niche: str,
    platform: str,
    existing_hashtags: str = "",
    count: int = 20
) -> str:
    """
    Build a prompt to generate or refine hashtags for a post.

    Args:
        caption: The post caption text
        niche: Industry/niche for context
        platform: Target platform
        existing_hashtags: Already generated hashtags (for refinement)
        count: Number of hashtags to generate

    Returns:
        Prompt string for hashtag generation
    """

    existing = f"Existing hashtags to improve upon: {existing_hashtags}" if existing_hashtags else ""

    prompt = f"""You are a social media hashtag expert specializing in the {niche} industry.

POST CAPTION:
"{caption}"

TARGET PLATFORM: {platform}
INDUSTRY: {niche}
{existing}

TASK:
Generate exactly {count} highly relevant, optimized hashtags for this post.

HASHTAG MIX (follow this ratio):
- 5 broad/popular hashtags (1M+ posts, e.g. #marketing, #business)
- 8 niche-specific hashtags (10K-500K posts)
- 5 highly specific/long-tail hashtags (under 10K posts)
- 2 branded or campaign-style hashtags

RULES:
- All lowercase preferred (or title case for brands)
- No spaces within hashtags
- Relevant to both the caption AND the {niche} niche
- Avoid overused or banned hashtags
- Include emojis only if commonly used in that hashtag community

RESPOND WITH JUST THE HASHTAGS, space-separated:
#hashtag1 #hashtag2 #hashtag3 ..."""

    return prompt


def build_cta_prompt(
    caption: str,
    content_goal: str,
    tone: str,
    platform: str
) -> str:
    """
    Build a prompt to generate a strong call-to-action.

    Args:
        caption: The post caption
        content_goal: What the content aims to achieve
        tone: Writing tone
        platform: Target platform

    Returns:
        Prompt string for CTA generation
    """

    prompt = f"""You are a conversion copywriter expert.

POST CAPTION SUMMARY:
"{caption[:200]}..."

CONTENT GOAL: {content_goal}
WRITING TONE: {tone}
PLATFORM: {platform}

Generate ONE powerful, {tone.lower()} call-to-action sentence that:
- Directly relates to the content goal: {content_goal}
- Feels natural for {platform}
- Creates urgency or curiosity
- Is concise (max 20 words)

Respond with ONLY the CTA text, nothing else."""

    return prompt
