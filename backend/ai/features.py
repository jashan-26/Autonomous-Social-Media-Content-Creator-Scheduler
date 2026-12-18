"""
backend/ai/features.py - Advanced AI Product Features
======================================================
1. Content Repurposing (idea or URL -> multi-platform posts)
2. 1-Click Weekly/Monthly Content Plan generator
3. Niche Trend & Topic Suggestions
4. A/B Variant Generator with predicted winner
5. Hashtag & Keyword Research
"""

import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from backend.ai.pipeline import _call_gemini_structured, resolve_api_key
from backend.ai.platforms import get_platform_spec
from backend.core.logging_config import get_logger
from backend.rag import retrieve_relevant_posts

logger = get_logger("ai.features")


# ------------------------------------------------------------------
# Structured Output Models
# ------------------------------------------------------------------
class RepurposedItem(BaseModel):
    platform: str
    caption: str
    hashtags: str = ""
    call_to_action: str = ""
    hook_note: str = ""


class RepurposeResponse(BaseModel):
    source_summary: str
    posts: List[RepurposedItem]


class PlanSlot(BaseModel):
    day_offset: int
    date_label: str
    pillar: str
    platform: str
    topic: str
    angle: str
    recommended_time: str = "09:30"


class PlanResponse(BaseModel):
    title: str
    pillars: List[str]
    items: List[PlanSlot]


class TrendItem(BaseModel):
    topic: str
    angle: str
    why_now: str
    best_platform: str


class TrendsResponse(BaseModel):
    trends: List[TrendItem]


class ABResponse(BaseModel):
    variant_a: str
    variant_b: str
    recommended_winner: str  # "A" or "B"
    winner_reason: str
    predicted_lift: str


class HashtagGroup(BaseModel):
    broad: List[str]
    niche: List[str]
    long_tail: List[str]
    keywords: List[str]


# ------------------------------------------------------------------
# URL Fetcher (safe text extraction)
# ------------------------------------------------------------------
def extract_text_from_url(url: str) -> str:
    """Fetch an article/blog URL and extract clean readable text."""
    try:
        with httpx.Client(timeout=8.0, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "ASMSC-Bot/2.0"})
            resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        paragraphs = [p.get_text(" ", strip=True) for p in soup.find_all(["h1", "h2", "p", "li"])]
        body = "\n".join(p for p in paragraphs if len(p) > 25)
        return f"Title: {title}\n\n{body[:4500]}".strip()
    except Exception as exc:
        logger.warning("URL extraction failed for %s: %s", url, exc)
        return f"URL referenced: {url} (could not fetch full HTML; summarize based on topic/URL slug)."


# ------------------------------------------------------------------
# 1. Content Repurposing
# ------------------------------------------------------------------
def repurpose_content(
    source_text: Optional[str],
    source_url: Optional[str],
    platforms: List[str],
    settings: Dict[str, Any],
    tone: Optional[str] = None,
) -> Dict[str, Any]:
    raw_content = (source_text or "").strip()
    if source_url and source_url.strip():
        fetched = extract_text_from_url(source_url.strip())
        raw_content = f"{raw_content}\n\n{fetched}".strip() if raw_content else fetched
    if not raw_content:
        raise ValueError("Provide either source text or a valid URL to repurpose.")

    eff_tone = tone or settings.get("writing_tone", "Professional")
    brand = settings.get("brand_name", "Your Brand")
    audience = settings.get("target_audience", "Professionals")
    api_key = resolve_api_key(settings)

    if api_key:
        platform_rules = "\n".join(
            f"- {p}: max {get_platform_spec(p)['max_chars']} chars, {get_platform_spec(p)['formatting']}"
            for p in platforms
        )
        prompt = f"""Repurpose the source material below for {brand} (audience: {audience}, tone: {eff_tone}).
SOURCE:
{raw_content[:4000]}

TARGET PLATFORMS & RULES:
{platform_rules}

Return ONLY valid JSON:
{{
  "source_summary": "1-sentence core thesis",
  "posts": [
    {{"platform": "LinkedIn", "caption": "...", "hashtags": "#tag1 #tag2", "call_to_action": "...", "hook_note": "..."}},
    ...
  ]
}}"""
        res = _call_gemini_structured(api_key, prompt, RepurposeResponse, temperature=0.7)
        return {**res.model_dump(), "mode": "gemini"}

    # Offline fallback
    snippet = " ".join(raw_content.split())[:220]
    posts = []
    for p in platforms:
        if p == "Twitter/X":
            cap = f"{snippet[:190]}... Key takeaway: clarity beats complexity."
            tags = "#strategy #insights"
        elif p == "LinkedIn":
            cap = f"Distilling a key insight for {audience}:\n\n{snippet}\n\nWhat's your team seeing in practice?"
            tags = "#leadership #workflow #execution"
        else:
            cap = f"{snippet}\n\nSave this breakdown and share with a teammate."
            tags = "#content #growth #workflow #tips"
        posts.append({
            "platform": p,
            "caption": cap[: get_platform_spec(p)["max_chars"]],
            "hashtags": tags,
            "call_to_action": "Share your thoughts in the comments.",
            "hook_note": f"Adapted for {p} formatting",
        })
    return {"source_summary": snippet[:140], "posts": posts, "mode": "offline_demo"}


# ------------------------------------------------------------------
# 2. Weekly / Monthly Content Plan Generator
# ------------------------------------------------------------------
def generate_content_plan(
    horizon: str,
    pillars: List[str],
    posts_per_week: int,
    settings: Dict[str, Any],
    focus_goal: Optional[str] = None,
) -> Dict[str, Any]:
    eff_pillars = [p for p in pillars if p.strip()] or settings.get("preferred_topics") or [
        "Educational How-To", "Behind the Scenes", "Industry Perspective", "Case Study"
    ]
    weeks = 1 if horizon == "weekly" else 4
    total_posts = min(20, posts_per_week * weeks)
    api_key = resolve_api_key(settings)
    start_date = datetime.now().date() + timedelta(days=1)

    if api_key:
        prompt = f"""Create a {horizon} social media content plan ({total_posts} total slots) for {settings.get('brand_name', 'Brand')} ({settings.get('business_niche', 'Tech')}).
Audience: {settings.get('target_audience', 'Professionals')}
Goal: {focus_goal or settings.get('content_goal', 'Brand authority')}
Pillars: {', '.join(eff_pillars)}
Start date: {start_date.isoformat()}

Return ONLY valid JSON:
{{
  "title": "{horizon.capitalize()} Content Plan",
  "pillars": {eff_pillars},
  "items": [
    {{"day_offset": 0, "date_label": "Mon · YYYY-MM-DD", "pillar": "...", "platform": "LinkedIn", "topic": "...", "angle": "...", "recommended_time": "09:15"}}
  ]
}}"""
        res = _call_gemini_structured(api_key, prompt, PlanResponse, temperature=0.75)
        return {**res.model_dump(), "mode": "gemini"}

    platforms = ["LinkedIn", "Instagram", "Twitter/X", "Facebook"]
    items = []
    step = max(1, (7 * weeks) // max(total_posts, 1))
    for i in range(total_posts):
        d = start_date + timedelta(days=i * step)
        pillar = eff_pillars[i % len(eff_pillars)]
        plat = platforms[i % len(platforms)]
        items.append({
            "day_offset": i * step,
            "date_label": d.strftime("%a · %Y-%m-%d"),
            "pillar": pillar,
            "platform": plat,
            "topic": f"{pillar}: practical playbook #{i + 1} for {settings.get('business_niche', 'your team')}",
            "angle": f"Actionable checklist tailored for {plat}",
            "recommended_time": "09:15" if plat == "LinkedIn" else "12:30",
        })
    return {
        "title": f"{horizon.capitalize()} Editorial Plan ({total_posts} Posts)",
        "pillars": eff_pillars,
        "items": items,
        "mode": "offline_demo",
    }


# ------------------------------------------------------------------
# 3. Niche Trend & Topic Suggestions
# ------------------------------------------------------------------
def suggest_niche_trends(settings: Dict[str, Any], user_id: Optional[int] = None, count: int = 5) -> List[Dict[str, str]]:
    recent = retrieve_relevant_posts(settings.get("business_niche", "Technology"), top_k=6, user_id=user_id)
    past_topics = [r.get("topic", "") for r in recent if r.get("topic")]
    api_key = resolve_api_key(settings)
    niche = settings.get("business_niche", "Technology")
    audience = settings.get("target_audience", "Professionals")

    if api_key:
        prompt = f"""Suggest {count} timely, high-signal content topics for a {niche} brand targeting {audience}.
Avoid repeating these recent topics: {', '.join(past_topics) or 'none'}.
Return ONLY valid JSON:
{{
  "trends": [
    {{"topic": "...", "angle": "...", "why_now": "...", "best_platform": "LinkedIn"}}
  ]
}}"""
        try:
            res = _call_gemini_structured(api_key, prompt, TrendsResponse, temperature=0.8)
            return [t.model_dump() for t in res.trends[:count]]
        except Exception as exc:
            logger.warning("Trend suggestion fallback triggered: %s", exc)

    return [
        {
            "topic": f"Why {niche} teams are replacing manual checklists with lightweight automation",
            "angle": "Before/after workflow breakdown",
            "why_now": "Efficiency and lean operations are top-of-mind this quarter",
            "best_platform": "LinkedIn",
        },
        {
            "topic": f"3 subtle mistakes {audience.lower()} make when scaling {niche.lower()}",
            "angle": "Contrarian teardown with concrete fixes",
            "why_now": "High save-and-share potential among practitioners",
            "best_platform": "Instagram",
        },
        {
            "topic": f"Our honest scorecard for evaluating {niche.lower()} tools in under 15 minutes",
            "angle": "Transparent decision rubric",
            "why_now": "Buyers want fast signal without vendor hype",
            "best_platform": "Twitter/X",
        },
        {
            "topic": f"Behind the scenes: what we stopped doing in {niche.lower()} this month",
            "angle": "Subtraction over addition narrative",
            "why_now": "Authentic lessons outperform polished announcements",
            "best_platform": "LinkedIn",
        },
        {
            "topic": f"The 5-minute weekly audit every {niche.lower()} lead should run on Fridays",
            "angle": "Bookmarkable template",
            "why_now": "Tactical Friday frameworks drive weekend saves",
            "best_platform": "Facebook",
        },
    ][:count]


# ------------------------------------------------------------------
# 4. A/B Variant Generator & Predicted Winner
# ------------------------------------------------------------------
def generate_ab_variants(topic: str, platform: str, settings: Dict[str, Any], tone: Optional[str] = None) -> Dict[str, Any]:
    eff_tone = tone or settings.get("writing_tone", "Professional")
    audience = settings.get("target_audience", "Professionals")
    api_key = resolve_api_key(settings)

    if api_key:
        prompt = f"""Write two distinct A/B test caption variants for {platform} on "{topic}".
Audience: {audience}. Tone: {eff_tone}. Max chars: {get_platform_spec(platform)['max_chars']}.
Variant A: Direct insight / analytical hook.
Variant B: Story-led or contrarian question hook.
Pick a recommended winner ("A" or "B") and explain why.
Return ONLY valid JSON:
{{
  "variant_a": "...",
  "variant_b": "...",
  "recommended_winner": "B",
  "winner_reason": "...",
  "predicted_lift": "+14% reply & save rate"
}}"""
        res = _call_gemini_structured(api_key, prompt, ABResponse, temperature=0.75)
        return {**res.model_dump(), "mode": "gemini"}

    return {
        "variant_a": f"3 principles behind effective {topic} for {audience}:\n\n1. Define the constraint first\n2. Ship one measurable experiment\n3. Review outcomes weekly",
        "variant_b": f"Everyone talks about {topic}, yet most {audience.lower()} still lose hours on step one.\n\nHere is the simple fix we wish we adopted six months earlier.",
        "recommended_winner": "B",
        "winner_reason": "Opens with a relatable friction gap before the takeaway, boosting stop-scroll rate.",
        "predicted_lift": "+12-18% estimated engagement",
        "mode": "offline_demo",
    }


# ------------------------------------------------------------------
# 5. Hashtag & Keyword Research
# ------------------------------------------------------------------
def research_hashtags(topic: str, caption: str, platform: str, settings: Dict[str, Any], count: int = 15) -> Dict[str, Any]:
    niche = settings.get("business_niche", "Technology")
    api_key = resolve_api_key(settings)

    if api_key:
        prompt = f"""Research hashtags and SEO keywords for a {platform} post about "{topic}" in {niche}.
Caption context: {caption[:400]}
Return ONLY valid JSON:
{{
  "broad": ["#tag1", "#tag2"],
  "niche": ["#tag3", "#tag4"],
  "long_tail": ["#tag5", "#tag6"],
  "keywords": ["keyword 1", "keyword 2"]
}}"""
        res = _call_gemini_structured(api_key, prompt, HashtagGroup, temperature=0.5)
        return {**res.model_dump(), "mode": "gemini"}

    slug_niche = re.sub(r"\W+", "", niche).lower() or "tech"
    slug_topic = re.sub(r"\W+", "", topic.split()[0]).lower() if topic.strip() else "growth"
    return {
        "broad": [f"#{slug_niche}", "#marketing", "#productivity", "#innovation"],
        "niche": [f"#{slug_niche}strategy", f"#{slug_topic}workflow", "#contentops", "#b2bgrowth", "#digitalcraft"],
        "long_tail": [f"#{slug_niche}playbook", f"#{slug_topic}tips", "#editorialcalendar", "#audiencefirst"],
        "keywords": [topic, niche, f"{niche.lower()} workflow", "content strategy", "audience engagement"],
        "mode": "offline_demo",
    }
