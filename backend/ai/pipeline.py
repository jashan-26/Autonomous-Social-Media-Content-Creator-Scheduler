"""
backend/ai/pipeline.py - Multi-Step Structured AI Content Pipeline
===================================================================
Upgrades single-shot prompting into a 4-stage validated pipeline:
  (A) Research & Angle generation -> AngleBrief
  (B) Draft generation (3 variations) -> DraftOutput
  (C) Rubric self-critique + Fact/Safety guardrails -> CritiqueOutput
  (D) Revision pass -> RevisedPostOutput

Validated with Pydantic v2, backed by TTL caching, retry with backoff,
and a clean offline fallback if GEMINI_API_KEY is not configured.
"""

import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel

from config import (
    GEMINI_API_KEY,
    GEMINI_FALLBACK_MODEL,
    GEMINI_MAX_TOKENS,
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
)
from backend.ai.image_builder import build_image_package
from backend.ai.offline_writer import synthesize_topic_captions
from backend.ai.platforms import get_platform_spec
from backend.ai.posting_time import recommend_posting_time
from backend.core.cache import ai_cache
from backend.core.logging_config import get_logger
from backend.rag import build_rag_context, check_topic_similarity
from backend.schemas import (
    AngleBrief,
    CritiqueOutput,
    DraftOutput,
    QualityBreakdown,
    RevisedPostOutput,
    SafetyAndFactReport,
)
from utils.helper import safe_json_parse

logger = get_logger("ai.pipeline")
TModel = TypeVar("TModel", bound=BaseModel)


def resolve_api_key(settings: Optional[Dict[str, Any]] = None) -> str:
    """Resolve Gemini API key from per-user settings override or environment."""
    if settings and settings.get("gemini_api_key_override"):
        override = str(settings["gemini_api_key_override"]).strip()
        if override and override != "your_gemini_api_key_here":
            return override
    if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
        return GEMINI_API_KEY
    return ""


def _get_client(api_key: str):
    from google import genai
    return genai.Client(api_key=api_key)


def _call_gemini_structured(
    api_key: str,
    prompt: str,
    schema_cls: Type[TModel],
    temperature: float = GEMINI_TEMPERATURE,
    max_tokens: int = GEMINI_MAX_TOKENS,
) -> TModel:
    """
    Call Gemini with JSON output mode, validate against Pydantic `schema_cls`,
    and retry with exponential backoff + fallback model on transient or parse errors.
    """
    from google.genai import types

    client = _get_client(api_key)
    models_to_try = [GEMINI_MODEL, GEMINI_FALLBACK_MODEL]
    last_error: Optional[Exception] = None

    for model_name in models_to_try:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                        response_mime_type="application/json",
                    ),
                )
                raw = response.text or ""
                parsed = safe_json_parse(raw)
                if not isinstance(parsed, dict):
                    raise ValueError(f"Expected JSON object, got {type(parsed).__name__}")
                return schema_cls.model_validate(parsed)
            except Exception as exc:
                last_error = exc
                logger.warning("Gemini step (%s attempt %d) failed: %s", model_name, attempt + 1, exc)
                time.sleep(0.8 * (attempt + 1))

    raise RuntimeError(f"Structured AI generation failed: {last_error}")


def _build_brand_block(settings: Dict[str, Any]) -> str:
    dos = ", ".join(settings.get("brand_dos", []) or []) or "Be concrete, useful, and authentic"
    donts = ", ".join(settings.get("brand_donts", []) or []) or "Avoid buzzwords, generic filler, and unverified stats"
    samples = settings.get("sample_posts", []) or []
    sample_str = "\n".join(f"Sample {i+1}: {s[:280]}" for i, s in enumerate(samples[:3])) if samples else "None provided"
    return (
        f"Brand Name: {settings.get('brand_name', 'Your Brand')}\n"
        f"Industry/Niche: {settings.get('business_niche', 'Technology')}\n"
        f"Target Audience: {settings.get('target_audience', 'Professionals')}\n"
        f"Writing Tone: {settings.get('writing_tone', 'Professional')}\n"
        f"Content Goal: {settings.get('content_goal', 'Educate and build trust')}\n"
        f"Keywords: {', '.join(settings.get('keywords', []) or []) or 'none'}\n"
        f"Brand Do's: {dos}\n"
        f"Brand Don'ts: {donts}\n"
        f"Reference Brand Samples:\n{sample_str}"
    )


def _enforce_platform_constraints(text: str, platform: str) -> str:
    """Guarantee hard platform limits (such as X/Twitter 280 chars)."""
    spec = get_platform_spec(platform)
    max_c = spec["max_chars"]
    clean = (text or "").strip()
    if len(clean) <= max_c:
        return clean
    truncated = clean[: max_c - 3].rsplit(" ", 1)[0]
    return f"{truncated}..."


def _heuristic_score_and_guardrails(
    caption: str,
    hashtags: str,
    platform: str,
    brand_donts: List[str],
) -> tuple[QualityBreakdown, SafetyAndFactReport]:
    """Deterministic fallback/verification scorer for offline mode or sanity checks."""
    spec = get_platform_spec(platform)
    length = len(caption)
    first_line = caption.split("\n")[0] if caption else ""
    hook = 82 if 20 <= len(first_line) <= 130 else 66
    clarity = 84 if "\n" in caption or len(caption.split(".")) >= 2 else 70
    readability = 86 if len(caption) <= spec["max_chars"] else 55
    engagement = 80 if ("?" in caption or len(caption) > 80) else 65

    donts_hit = [d for d in (brand_donts or []) if d and d.lower() in caption.lower()]
    brand_fit = 86 if not donts_hit else max(40, 86 - 15 * len(donts_hit))

    suggestions: List[str] = []
    if len(first_line) > 125:
        suggestions.append("Shorten your opening line under 125 chars so the hook isn't truncated.")
    if "?" not in caption:
        suggestions.append("Add a specific question to invite replies rather than passive likes.")
    if length > spec["max_chars"]:
        suggestions.append(f"Trim caption under {spec['max_chars']} characters for {platform}.")
    if donts_hit:
        suggestions.append(f"Remove brand-restricted phrases: {', '.join(donts_hit)}")
    if not suggestions:
        suggestions.append("Strong structure. Test a sharper numerical or contrarian hook as variant B.")

    overall = round((hook + clarity + engagement + readability + brand_fit) / 5)

    # Extract numeric/percentage claims to verify
    stat_matches = re.findall(r"[^.!?\n]*\b\d+(?:\.\d+)?%[^.!?\n]*", caption)
    claims = [m.strip() for m in stat_matches[:4]]
    safety_notes = []
    safety_status = "pass"
    if donts_hit:
        safety_status = "caution"
        safety_notes.append(f"Matches brand don't terms: {', '.join(donts_hit)}")

    return (
        QualityBreakdown(
            overall=overall,
            hook_strength=hook,
            clarity=clarity,
            engagement_potential=engagement,
            readability=readability,
            brand_fit=brand_fit,
            suggestions=suggestions,
        ),
        SafetyAndFactReport(
            claims_to_verify=claims,
            safety_status=safety_status,
            safety_notes=safety_notes,
            contains_unverified_stats=bool(claims),
        ),
    )


def _offline_demo_pipeline(
    topic: str,
    platform: str,
    tone: str,
    audience: str,
    language: str,
    length_pref: str,
    cta_goal: str,
    include_hashtags: bool,
    settings: Dict[str, Any],
    rag_context: str,
    sim_warning: Dict[str, Any],
    regen_nonce: int = 0,
) -> Dict[str, Any]:
    """
    Topic-aware synthesizer fallback when no GEMINI_API_KEY is present.
    Generates unique captions, facts, angles, and hashtags tailored to `topic`.
    """
    niche = settings.get("business_niche", "Technology")
    synth = synthesize_topic_captions(
        topic=topic,
        platform=platform,
        tone=tone,
        audience=audience,
        length_pref=length_pref,
        cta_goal=cta_goal,
        include_hashtags=include_hashtags,
        regen_nonce=regen_nonce,
    )

    c1 = _enforce_platform_constraints(synth["caption"], platform)
    alts = [_enforce_platform_constraints(a, platform) for a in synth["alternative_captions"]]
    hashtags = synth["hashtags"]
    cta = synth["call_to_action"]
    emojis = synth["emojis"]

    scores, guardrails = _heuristic_score_and_guardrails(
        c1, hashtags, platform, settings.get("brand_donts", [])
    )
    img_pkg = build_image_package(
        topic=topic,
        caption=c1,
        niche=niche,
        brand_colors=settings.get("brand_colors", "#0E0E0E, #FACC15"),
        regen_nonce=regen_nonce,
    )
    time_rec = recommend_posting_time(
        platform=platform,
        target_audience=audience,
        timezone_str=settings.get("timezone", "Asia/Kolkata"),
        preferred_time=settings.get("preferred_time"),
        user_id=settings.get("user_id"),
    )

    return {
        "topic": topic,
        "platform": platform,
        "tone": tone,
        "language": language,
        "length_pref": length_pref,
        "caption": c1,
        "alternative_captions": alts,
        "hashtags": hashtags,
        "call_to_action": cta,
        "emojis": emojis,
        "content_angle": synth["content_angle"],
        "image_prompt": img_pkg.primary_prompt,
        "image_url": img_pkg.variants[0].url if img_pkg.variants else "",
        "image_variants": [v.model_dump() for v in img_pkg.variants],
        "alt_text": img_pkg.alt_text,
        "suggested_post_time": time_rec.recommended_time,
        "posting_time": time_rec.model_dump(),
        "quality_scores": scores.model_dump(),
        "claims_to_verify": guardrails.claims_to_verify,
        "safety_check": guardrails.model_dump(),
        "critique_summary": "Evaluated against hook strength, platform fit, and topic relevance.",
        "similarity_warning": sim_warning,
        "rag_context": rag_context[:800],
        "generation_mode": "offline_demo",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def run_generation_pipeline(
    topic: str,
    settings: Dict[str, Any],
    platform: Optional[str] = None,
    tone: Optional[str] = None,
    audience: Optional[str] = None,
    language: str = "English",
    length_pref: str = "medium",
    cta_goal: Optional[str] = None,
    include_hashtags: bool = True,
    user_id: Optional[int] = None,
    regen_nonce: int = 0,
    bypass_cache: bool = False,
) -> Dict[str, Any]:
    """
    Execute the 4-stage AI generation pipeline (or topic-aware synthesizer if no API key).
    """
    eff_platform = platform or settings.get("platform") or "LinkedIn"
    eff_tone = tone or settings.get("writing_tone") or "Professional"
    eff_audience = audience or settings.get("target_audience") or "General professionals"
    eff_cta = cta_goal or settings.get("content_goal") or "Invite thoughtful discussion"
    niche = settings.get("business_niche", "Technology")

    cache_key = ai_cache.make_key(
        "generate_v3",
        {
            "topic": topic,
            "platform": eff_platform,
            "tone": eff_tone,
            "audience": eff_audience,
            "language": language,
            "length": length_pref,
            "cta": eff_cta,
            "hashtags": include_hashtags,
            "brand": settings.get("brand_name"),
            "uid": user_id,
            "nonce": regen_nonce,
        },
    )
    if not bypass_cache:
        cached = ai_cache.get(cache_key)
        if cached:
            logger.info("Serving cached generation for topic='%s' (%s)", topic, eff_platform)
            return cached

    # RAG context + Similarity guard
    sim_warning = check_topic_similarity(topic=topic, user_id=user_id)
    rag_context = build_rag_context(topic=topic, user_id=user_id, platform=eff_platform)
    api_key = resolve_api_key(settings)

    if not api_key:
        result = _offline_demo_pipeline(
            topic=topic,
            platform=eff_platform,
            tone=eff_tone,
            audience=eff_audience,
            language=language,
            length_pref=length_pref,
            cta_goal=eff_cta,
            include_hashtags=include_hashtags,
            settings=settings,
            rag_context=rag_context,
            sim_warning=sim_warning,
            regen_nonce=regen_nonce,
        )
        ai_cache.set(cache_key, result, ttl=120)
        return result

    spec = get_platform_spec(eff_platform)
    min_chars, max_ideal = spec["ideal_chars"].get(length_pref, spec["ideal_chars"]["medium"])
    min_h, max_h = spec["hashtag_range"]
    brand_block = _build_brand_block(settings)

    # ---------------- STAGE A: Angle & Research ----------------
    angle_prompt = f"""You are a senior content strategist.
BRAND PROFILE:
{brand_block}

RAG MEMORY:
{rag_context or 'No prior posts yet.'}

TASK: Plan a sharp, non-generic social post about "{topic}" for {eff_platform}.
Target audience: {eff_audience}. Language: {language}. Tone: {eff_tone}.
Platform hook rule: {spec['hook_style']}.
Do NOT invent fake statistics or made-up studies.

Return ONLY valid JSON matching:
{{
  "core_angle": "string",
  "hook_strategy": "string",
  "key_points": ["point 1", "point 2", "point 3"],
  "target_emotion": "string",
  "platform_notes": "string"
}}"""
    angle = _call_gemini_structured(api_key, angle_prompt, AngleBrief, temperature=0.7)

    # ---------------- STAGE B: Draft (3 Variations) ----------------
    hashtag_instr = (
        f"Generate {min_h}-{max_h} relevant hashtags formatted as '#tag1 #tag2'."
        if include_hashtags
        else 'Set "hashtags" to empty string "".'
    )
    draft_prompt = f"""You are an editorial copywriter writing in {language} for {eff_platform}.
BRAND PROFILE:
{brand_block}

ANGLE BRIEF:
{angle.model_dump_json()}

PLATFORM RULES ({eff_platform}):
- Hard max chars: {spec['max_chars']} | Target length: {min_chars}-{max_ideal} chars ({length_pref})
- Formatting: {spec['formatting']}
- Emoji rule: {spec['emoji_guidance']}
- {hashtag_instr}
- CTA goal: {eff_cta}
- Zero fluff, zero corporate clichés ("In today's fast-paced world", "game-changer", "delve").
- Anchor EVERY sentence specifically in "{topic}" with concrete domain details, examples, and topic-specific hashtags (do NOT reuse generic template phrasing).
- Do NOT fabricate statistics, survey percentages, or citations.

Return ONLY valid JSON:
{{
  "caption": "primary polished caption",
  "alternative_captions": ["primary or variation 1", "contrarian/story variation 2", "tactical/list variation 3"],
  "hashtags": "#tag1 #tag2",
  "call_to_action": "1 concise CTA sentence",
  "emojis": "2-4 fitting emojis or empty",
  "content_angle": "{angle.core_angle}"
}}"""
    draft = _call_gemini_structured(api_key, draft_prompt, DraftOutput, temperature=0.8)

    # ---------------- STAGE C: Self-Critique & Fact/Safety Guardrails ----------------
    critique_prompt = f"""You are a strict editorial reviewer auditing a {eff_platform} draft.
BRAND PROFILE:
{brand_block}

DRAFT TO AUDIT:
Caption: {draft.caption}
Hashtags: {draft.hashtags}
CTA: {draft.call_to_action}

Score each dimension 0-100 honestly (no inflated 99s):
- hook_strength, clarity, engagement_potential, readability, brand_fit, overall.
List any statistical/factual claims that the author should verify before publishing in "claims_to_verify".
Check content safety ("pass", "caution", or "flagged").

Return ONLY valid JSON:
{{
  "critique_summary": "1-2 sentences",
  "weaknesses": ["weakness 1"],
  "scores": {{
    "overall": 82,
    "hook_strength": 80,
    "clarity": 85,
    "engagement_potential": 78,
    "readability": 86,
    "brand_fit": 84,
    "suggestions": ["concrete actionable improvement 1", "improvement 2"]
  }},
  "guardrails": {{
    "claims_to_verify": ["any specific stat/claim to verify or empty list"],
    "safety_status": "pass",
    "safety_notes": [],
    "contains_unverified_stats": false
  }},
  "revision_instructions": "specific edits to elevate hook and cut fluff"
}}"""
    critique = _call_gemini_structured(api_key, critique_prompt, CritiqueOutput, temperature=0.3)

    # ---------------- STAGE D: Final Revision ----------------
    revise_prompt = f"""Revise the draft strictly applying the critique instructions while keeping {language} and {eff_platform} limits (hard max {spec['max_chars']} chars).
DRAFT:
{draft.model_dump_json()}

CRITIQUE INSTRUCTIONS:
{critique.revision_instructions}
Weaknesses to fix: {', '.join(critique.weaknesses)}

Return ONLY valid JSON:
{{
  "caption": "final revised caption",
  "alternative_captions": ["final caption", "variation 2", "variation 3"],
  "hashtags": "{draft.hashtags if include_hashtags else ''}",
  "call_to_action": "revised CTA",
  "emojis": "{draft.emojis}",
  "content_angle": "{draft.content_angle or angle.core_angle}"
}}"""
    revised = _call_gemini_structured(api_key, revise_prompt, RevisedPostOutput, temperature=0.55)

    final_caption = _enforce_platform_constraints(revised.caption, eff_platform)
    alts = [_enforce_platform_constraints(c, eff_platform) for c in (revised.alternative_captions or []) if c]
    if final_caption not in alts:
        alts.insert(0, final_caption)
    while len(alts) < 3:
        alts.append(final_caption)
    alts = alts[:3]

    final_hashtags = revised.hashtags if include_hashtags else ""

    # Image prompt builder (derived from final caption)
    img_pkg = build_image_package(
        topic=topic,
        caption=final_caption,
        niche=niche,
        brand_colors=settings.get("brand_colors", "#0E0E0E, #FACC15"),
    )

    # Posting time engine
    time_rec = recommend_posting_time(
        platform=eff_platform,
        target_audience=eff_audience,
        timezone_str=settings.get("timezone", "Asia/Kolkata"),
        preferred_time=settings.get("preferred_time"),
        user_id=user_id,
    )

    result = {
        "topic": topic,
        "platform": eff_platform,
        "tone": eff_tone,
        "language": language,
        "length_pref": length_pref,
        "caption": final_caption,
        "alternative_captions": alts,
        "hashtags": final_hashtags,
        "call_to_action": revised.call_to_action,
        "emojis": revised.emojis,
        "content_angle": revised.content_angle or angle.core_angle,
        "angle_brief": angle.model_dump(),
        "image_prompt": img_pkg.primary_prompt,
        "image_url": img_pkg.variants[0].url if img_pkg.variants else "",
        "image_variants": [v.model_dump() for v in img_pkg.variants],
        "alt_text": img_pkg.alt_text,
        "suggested_post_time": time_rec.recommended_time,
        "posting_time": time_rec.model_dump(),
        "quality_scores": critique.scores.model_dump(),
        "claims_to_verify": critique.guardrails.claims_to_verify,
        "safety_check": critique.guardrails.model_dump(),
        "critique_summary": critique.critique_summary,
        "similarity_warning": sim_warning,
        "rag_context": rag_context[:800],
        "generation_mode": "gemini",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    ai_cache.set(cache_key, result, ttl=300)
    return result
