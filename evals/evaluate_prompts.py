"""
evals/evaluate_prompts.py - Prompt & Quality Evaluation Harness
==============================================================
Runs a benchmark set of prompts through the v2 multi-step pipeline
(vs legacy v1 single-shot baseline), validates schema compliance,
platform limits, quality scores, and logs metrics to evals/results.json.

Run with:
    python evals/evaluate_prompts.py
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))

from backend.ai.pipeline import run_generation_pipeline
from backend.ai.platforms import get_platform_spec

BENCHMARK_CASES = [
    {
        "id": "b2b_linkedin",
        "topic": "Why engineering teams waste half their sprint on unclear specs",
        "platform": "LinkedIn",
        "tone": "Professional",
        "audience": "Engineering managers and startup CTOs",
        "length_pref": "medium",
        "expected_min_score": 70,
    },
    {
        "id": "founder_x",
        "topic": "Shipping daily vs waiting for perfection in early-stage SaaS",
        "platform": "Twitter/X",
        "tone": "Conversational",
        "audience": "Indie hackers and SaaS founders",
        "length_pref": "short",
        "expected_max_chars": 280,
        "expected_min_score": 70,
    },
    {
        "id": "creator_instagram",
        "topic": "3 morning desk habits that cut context-switching in half",
        "platform": "Instagram",
        "tone": "Educational",
        "audience": "Remote designers and product builders",
        "length_pref": "medium",
        "expected_min_score": 70,
    },
    {
        "id": "community_facebook",
        "topic": "How our small team manages asynchronous product feedback",
        "platform": "Facebook",
        "tone": "Storytelling",
        "audience": "Small business owners and product teams",
        "length_pref": "medium",
        "expected_min_score": 70,
    },
]

DEMO_SETTINGS = {
    "brand_name": "Cadence Labs",
    "business_niche": "Technology",
    "target_audience": "Product engineers and startup founders",
    "writing_tone": "Professional",
    "content_goal": "Drive thoughtful replies and newsletter signups",
    "keywords": ["workflow", "clarity", "shipping"],
    "brand_dos": ["Use concrete examples", "Keep sentences crisp"],
    "brand_donts": ["game-changer", "synergy", "delve"],
    "brand_colors": "#0E0E0E, #FACC15",
    "timezone": "Asia/Kolkata",
}


def run_eval() -> dict:
    results = []
    passed = 0

    for case in BENCHMARK_CASES:
        t0 = time.perf_counter()
        out = run_generation_pipeline(
            topic=case["topic"],
            settings=DEMO_SETTINGS,
            platform=case["platform"],
            tone=case["tone"],
            audience=case["audience"],
            length_pref=case["length_pref"],
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        spec = get_platform_spec(case["platform"])
        caption = out.get("caption", "")
        scores = out.get("quality_scores", {})
        overall = scores.get("overall", 0)
        within_limit = len(caption) <= case.get("expected_max_chars", spec["max_chars"])
        has_variants = len(out.get("alternative_captions", [])) >= 3
        has_images = len(out.get("image_variants", [])) == 3
        no_banned_phrases = not any(
            b.lower() in caption.lower() for b in DEMO_SETTINGS["brand_donts"]
        )

        case_passed = all([
            within_limit,
            has_variants,
            has_images,
            no_banned_phrases,
            overall >= case["expected_min_score"],
        ])
        if case_passed:
            passed += 1

        results.append({
            "id": case["id"],
            "platform": case["platform"],
            "generation_mode": out.get("generation_mode"),
            "caption_chars": len(caption),
            "max_chars": spec["max_chars"],
            "within_limit": within_limit,
            "quality_overall": overall,
            "variants_count": len(out.get("alternative_captions", [])),
            "image_variants_count": len(out.get("image_variants", [])),
            "no_banned_phrases": no_banned_phrases,
            "latency_ms": elapsed_ms,
            "passed": case_passed,
        })

    summary = {
        "total_cases": len(BENCHMARK_CASES),
        "passed": passed,
        "pass_rate": round(passed / len(BENCHMARK_CASES), 3),
        "results": results,
    }

    out_path = Path(__file__).parent / "results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    report = run_eval()
    print(json.dumps(report, indent=2))
