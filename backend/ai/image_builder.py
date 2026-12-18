"""
backend/ai/image_builder.py - Dedicated Visual Prompt Builder & Fallback
=======================================================================
Builds visual prompts directly from the final revised caption + Brand Voice
colors, enforces "no text in image", generates 3 distinct visual variants,
creates WCAG-friendly alt text, and provides a local SVG fallback if
Pollinations.ai is unreachable or rate-limited.
"""

import base64
import hashlib
import urllib.parse
from typing import Any, Dict, List, Optional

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
  <text x="64" y="420" font-family="monospace" font-size="13" fill="{fg}" opacity="0.6">Fallback studio preview · Pollinations offline or pending</text>
</svg>"""
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _probe_pollinations(url: str, timeout: float = 3.5) -> bool:
    """Lightweight HEAD/GET check to confirm Pollinations URL responds cleanly."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.head(url)
            if resp.status_code < 400:
                return True
            resp = client.get(url, headers={"Range": "bytes=0-1024"})
            return resp.status_code < 400
    except Exception:
        return False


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
    enforce strict no-text constraints, generate WCAG alt-text, and attach fallback SVGs.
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

    variants: List[ImageVariant] = []
    pollinations_ok = True

    for idx, spec in enumerate(VARIANT_STYLES):
        seed = base_seed + spec["seed_offset"] + regen_nonce * 17
        prompt = (
            f"{topic}, {niche} editorial concept, {caption_excerpt[:90]}. "
            f"{spec['directive']}. Subtle palette accents {brand_colors}."
        )
        encoded = urllib.parse.quote(prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=800&height=520&nologo=true&seed={seed}"
        svg_fallback = _make_svg_fallback(topic, spec["style"], brand_colors, seed)

        if verify_remote and idx == 0:
            pollinations_ok = _probe_pollinations(url)
            if not pollinations_ok:
                logger.warning("Pollinations.ai unreachable; surfacing SVG fallback URI.")

        variants.append(
            ImageVariant(
                id=f"{spec['id']}_{seed}",
                style=spec["style"],
                prompt=prompt,
                url=url if pollinations_ok else svg_fallback,
                fallback_svg_data_uri=svg_fallback,
                seed=seed,
            )
        )

    return ImagePackage(
        primary_prompt=primary_prompt,
        alt_text=alt_text,
        variants=variants,
    )
