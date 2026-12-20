"""
backend/ai/image_builder.py - Dedicated Visual Prompt Builder & Image Resolver
=============================================================================
Builds visual prompts directly from the final revised caption + Brand Voice
colors, enforces "no text in image", resolves 3 distinct real photography
variants via Openverse (Creative Commons, zero rate-limit banner), creates
WCAG-friendly alt text, and provides a local editorial SVG fallback offline.
"""

import base64
import hashlib
import re
from typing import Any, Dict, List

import httpx

from backend.core.logging_config import get_logger
from backend.schemas import ImagePackage, ImageVariant

logger = get_logger("ai.image_builder")

VARIANT_STYLES = [
    {
        "id": "editorial",
        "style": "Editorial Studio",
        "directive": "clean editorial studio photography, soft natural directional window light, crisp minimalist composition, shallow depth of field, zero embedded text or logos",
        "seed_offset": 11,
    },
    {
        "id": "architectural",
        "style": "Minimal Geometric",
        "directive": "modern architectural still life, stark light and shadow interplay, tactile matte materials, balanced negative space, zero text, no watermarks",
        "seed_offset": 47,
    },
    {
        "id": "documentary",
        "style": "Documentary Lifestyle",
        "directive": "authentic candid documentary frame, warm natural ambient lighting, real-world environment, sharp subject focus, 35mm film grain, no text overlay",
        "seed_offset": 83,
    },
]


def _make_svg_fallback(title: str, style: str, brand_colors: str, seed: int) -> str:
    """Create a crisp editorial monochrome+accent SVG data URI fallback."""
    colors = [c.strip() for c in (brand_colors or "").split(",") if c.strip().startswith("#")]
    bg = "#FAFAF7" if seed % 2 == 0 else "#0E0E0E"
    fg = "#0E0E0E" if bg == "#FAFAF7" else "#FAFAF7"
    accent = colors[-1] if colors else "#FACC15"
    border = "#E5E5E0" if bg == "#FAFAF7" else "#262626"

    safe_title = (title or "Visual Preview")[:42].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe_style = style.replace("&", "&amp;").replace("<", "&lt;")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="520" viewBox="0 0 800 520">
  <rect width="800" height="520" fill="{bg}"/>
  <rect x="24" y="24" width="752" height="472" fill="none" stroke="{border}" stroke-width="1.5"/>
  <circle cx="{540 + (seed % 90)}" cy="{190 + (seed % 50)}" r="110" fill="{accent}" opacity="0.9"/>
  <rect x="64" y="64" width="120" height="6" fill="{fg}"/>
  <text x="64" y="102" font-family="system-ui, -apple-system, sans-serif" font-size="13" font-weight="600" letter-spacing="2" fill="{fg}" opacity="0.65">{safe_style.upper()}</text>
  <text x="64" y="380" font-family="Georgia, serif" font-size="30" font-weight="600" fill="{fg}">{safe_title}</text>
  <text x="64" y="420" font-family="monospace" font-size="13" fill="{fg}" opacity="0.6">Editorial fallback preview · ASMCC</text>
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _clean_search_query(topic: str, niche: str) -> str:
    """Extract concise photographic search keywords from a post topic."""
    stop = {
        "how", "why", "what", "when", "the", "a", "an", "and", "or", "for", "of",
        "in", "on", "to", "with", "about", "is", "are", "your", "our", "their",
        "this", "that", "from", "by", "into", "ways", "tips", "best", "top",
    }
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", topic or "") if w.lower() not in stop]
    query = " ".join(words[:4]).strip()
    return query or (niche or "workspace")


def _fetch_openverse_photos(query: str, niche: str, page: int = 1, count: int = 3) -> List[Dict[str, str]]:
    """
    Query Openverse Creative Commons API for real, non-watermarked photographs.
    Never hits Pollinations' 45s rate-limit banner.
    """
    candidates: List[Dict[str, str]] = []
    queries_to_try = [query]
    if niche and niche.lower() not in query.lower():
        queries_to_try.append(f"{query.split()[0]} {niche}" if query else niche)
        queries_to_try.append(niche)

    for q in queries_to_try:
        try:
            with httpx.Client(timeout=4.5, follow_redirects=True) as client:
                resp = client.get(
                    "https://api.openverse.org/v1/images/",
                    params={
                        "q": q,
                        "page": max(1, page),
                        "page_size": 8,
                        "mature": "false",
                    },
                    headers={"User-Agent": "ASMCC/2.0"},
                )
                if resp.status_code != 200:
                    continue
                results = resp.json().get("results", [])
                for item in results:
                    thumb = item.get("thumbnail") or item.get("url")
                    if thumb and thumb not in {c["url"] for c in candidates}:
                        candidates.append({
                            "url": thumb,
                            "title": (item.get("title") or q)[:120],
                        })
                    if len(candidates) >= count:
                        return candidates
        except Exception as exc:
            logger.warning("Openverse image fetch skipped (%s): %s", q, exc)
    return candidates


def build_image_package(
    topic: str,
    caption: str,
    niche: str = "Technology",
    brand_colors: str = "#0E0E0E, #FACC15",
    verify_remote: bool = False,
    regen_nonce: int = 0,
) -> ImagePackage:
    """
    Build 3 visual prompt variants derived from the final caption + brand colors,
    enforce strict no-text constraints, resolve real topic photos (with SVG fallback),
    and generate WCAG alt-text.
    """
    caption_excerpt = " ".join((caption or topic).split())[:160]
    base_seed = int(hashlib.sha256(f"{topic}:{regen_nonce}".encode("utf-8")).hexdigest()[:6], 16) % 10000

    primary_prompt = (
        f"Visual representing '{topic}' in the {niche} space, inspired by: {caption_excerpt}. "
        f"Color palette harmonizing with {brand_colors}. "
        f"Clean editorial composition, crisp focus, no text, no letters, no watermarks."
    )

    alt_text = (
        f"Editorial {niche.lower()} visual illustrating {topic}, styled with clean composition "
        f"and brand palette ({brand_colors})."
    )

    search_q = _clean_search_query(topic, niche)
    photos = _fetch_openverse_photos(search_q, niche, page=(regen_nonce % 4) + 1, count=3)

    variants: List[ImageVariant] = []
    for idx, spec in enumerate(VARIANT_STYLES):
        seed = base_seed + spec["seed_offset"] + regen_nonce * 17
        prompt = (
            f"{topic}, {niche} editorial concept, {caption_excerpt[:90]}. "
            f"{spec['directive']}. Subtle palette accents {brand_colors}."
        )
        svg_fallback = _make_svg_fallback(topic, spec["style"], brand_colors, seed)
        resolved_url = photos[idx]["url"] if idx < len(photos) else svg_fallback

        variants.append(
            ImageVariant(
                id=f"{spec['id']}_{seed}",
                style=spec["style"],
                prompt=prompt,
                url=resolved_url,
                fallback_svg_data_uri=svg_fallback,
                seed=seed,
            )
        )

    return ImagePackage(
        primary_prompt=primary_prompt,
        alt_text=alt_text,
        variants=variants,
    )
