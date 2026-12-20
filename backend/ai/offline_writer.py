"""
backend/ai/offline_writer.py - Topic-Aware Caption Synthesizer
==============================================================
Generates genuinely distinct, topic-grounded captions and hashtags when
GEMINI_API_KEY is not configured, using:
  1. Live DuckDuckGo Instant Answer lookup for real topic context & related subtopics
  2. Domain classification (product/fashion, tech, science, food/wellness, finance/business, general)
  3. Multiple structural templates selected by topic hash + tone + platform + regen nonce
  4. Topic-derived hashtags (never repeating fixed generic boilerplate tags)
"""

import hashlib
import re
from typing import Any, Dict, List, Tuple

import httpx

from backend.ai.platforms import get_platform_spec
from backend.core.logging_config import get_logger

logger = get_logger("ai.offline_writer")

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "up", "about", "into", "through", "during", "before",
    "after", "above", "below", "between", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "can", "how", "why", "what", "when",
    "where", "who", "which", "this", "that", "these", "those", "your", "our",
    "my", "their", "its", "it", "you", "we", "they", "make", "making", "best",
}

DOMAIN_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "footwear_fashion": ("shoe", "shoes", "nike", "adidas", "sneaker", "fashion", "wear", "apparel", "outfit", "style", "clothing", "watch", "bag"),
    "food_drink": ("food", "coffee", "tea", "matcha", "latte", "recipe", "bread", "cook", "bake", "diet", "nutrition", "breakfast", "meal", "restaurant"),
    "science_space": ("space", "black hole", "physics", "quantum", "planet", "star", "galaxy", "science", "biology", "chemistry", "atom", "climate", "energy"),
    "fitness_wellness": ("workout", "fitness", "yoga", "gym", "run", "running", "health", "sleep", "mental", "meditation", "cardio", "strength"),
    "tech_software": ("python", "code", "coding", "software", "ai", "api", "app", "cloud", "data", "rust", "react", "web", "security", "developer", "database"),
    "finance_business": ("finance", "invest", "stock", "crypto", "startup", "marketing", "brand", "sales", "saas", "pricing", "career", "leadership", "money"),
    "travel_culture": ("travel", "trip", "city", "mountain", "beach", "hotel", "flight", "photography", "camera", "music", "book", "film", "art"),
}

DOMAIN_TAG_MAP: Dict[str, List[str]] = {
    "footwear_fashion": ["Footwear", "StyleGuide", "DailyWear", "DesignCraft"],
    "food_drink": ["FoodCulture", "FlavorNotes", "DailyRitual", "CraftedFresh"],
    "science_space": ["ScienceExplained", "Curiosity", "DeepDive", "Discovery"],
    "fitness_wellness": ["DailyMovement", "WellnessHabits", "TrainingNotes", "Longevity"],
    "tech_software": ["Engineering", "BuildInPublic", "SoftwareCraft", "DevNotes"],
    "finance_business": ["BusinessInsights", "FounderNotes", "GrowthPlaybook", "Strategy"],
    "travel_culture": ["VisualStories", "CreativeLife", "ExploreMore", "FieldNotes"],
    "general": ["FreshPerspective", "DeepDive", "EverydayCraft", "Takeaways"],
}


def fetch_topic_knowledge(topic: str) -> Dict[str, Any]:
    """Fetch brief factual context and related concepts from DuckDuckGo Instant Answer API."""
    clean = (topic or "").strip()
    if not clean:
        return {"abstract": "", "related": [], "heading": ""}

    queries = [clean]
    tokens = [w for w in re.findall(r"[a-zA-Z0-9]+", clean) if w.lower() not in STOP_WORDS]
    if len(tokens) > 2:
        queries.append(" ".join(tokens[:2]))

    for q in queries:
        try:
            with httpx.Client(timeout=3.5, follow_redirects=True) as client:
                resp = client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": q, "format": "json", "no_html": 1, "skip_disambig": 1},
                    headers={"User-Agent": "ASMCC/2.0"},
                )
                if resp.status_code not in (200, 202) or not resp.text.strip().startswith("{"):
                    continue
                data = resp.json()
                abstract = (data.get("AbstractText") or "").strip()
                heading = (data.get("Heading") or "").strip()
                related: List[str] = []
                for item in data.get("RelatedTopics", []):
                    if isinstance(item, dict) and item.get("Text"):
                        txt = item["Text"].strip()
                        if len(txt) >= 45 and "Category" not in txt:
                            if " - " in txt:
                                txt = txt.split(" - ", 1)[1].strip()
                            if len(txt) >= 35:
                                related.append(txt)
                    elif isinstance(item, dict) and isinstance(item.get("Topics"), list):
                        for sub in item["Topics"]:
                            if isinstance(sub, dict) and sub.get("Text"):
                                txt = sub["Text"].strip()
                                if len(txt) >= 45 and "Category" not in txt:
                                    related.append(txt)
                if abstract or related:
                    return {
                        "abstract": abstract,
                        "related": related[:4],
                        "heading": heading or clean,
                    }
        except Exception as exc:
            logger.debug("DuckDuckGo topic lookup skipped for '%s': %s", q, exc)

    return {"abstract": "", "related": [], "heading": clean}


def _detect_domain(topic: str, abstract: str) -> str:
    combined = f"{topic} {abstract}".lower()
    for domain, kws in DOMAIN_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(k)}\b", combined) for k in kws):
            return domain
    return "general"


def _extract_topic_hashtags(topic: str, domain: str, abstract: str, count: int) -> str:
    if count <= 0:
        return ""
    tokens = [w for w in re.findall(r"[a-zA-Z0-9]+", topic) if w.lower() not in STOP_WORDS and len(w) >= 2]
    tags: List[str] = []

    if len(tokens) >= 2:
        joined = "".join(t.capitalize() for t in tokens[:3])
        tags.append(f"#{joined}")
    for t in tokens[:4]:
        candidate = f"#{t.capitalize()}"
        if candidate not in tags:
            tags.append(candidate)

    # Pull 1-2 meaningful capitalized/noun terms from abstract if available
    if abstract:
        extra_words = [
            w for w in re.findall(r"[a-zA-Z]{5,16}", abstract)
            if w.lower() not in STOP_WORDS and f"#{w.capitalize()}" not in tags
        ]
        for w in extra_words[:2]:
            tags.append(f"#{w.capitalize()}")

    for dt in DOMAIN_TAG_MAP.get(domain, DOMAIN_TAG_MAP["general"]):
        tag = f"#{dt}"
        if tag not in tags:
            tags.append(tag)

    return " ".join(tags[:count])


def _first_sentences(text: str, max_chars: int = 240) -> str:
    clean = " ".join((text or "").split())
    if not clean:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    out = ""
    for s in sentences:
        if len(out) + len(s) + 1 <= max_chars:
            out = f"{out} {s}".strip()
        else:
            break
    return out or clean[:max_chars].rsplit(" ", 1)[0] + "..."


def _clean_related_line(text: str) -> str:
    clean = " ".join((text or "").split())
    return clean[:120].rsplit(" ", 1)[0] if len(clean) > 120 else clean


def _tone_opener(tone: str, topic: str, idx: int) -> str:
    t = (tone or "Professional").lower()
    if t == "humorous":
        return [
            f"Nobody asked, yet here we are talking about {topic} again—and honestly, it deserves the hype.",
            f"Unpopular confession: I spent way too much time overthinking {topic} this week.",
            f"Quick reality check on {topic} before everyone pretends they knew this already:",
        ][idx % 3]
    if t == "casual":
        return [
            f"Been thinking a lot about {topic} lately.",
            f"Let's talk honestly about {topic} for a second.",
            f"If {topic} has been on your radar lately, here's what actually stands out:",
        ][idx % 3]
    if t == "inspirational":
        return [
            f"Small details around {topic} quietly compound into big breakthroughs.",
            f"What {topic} reminds us about consistency and craft:",
            f"Every standout story around {topic} starts with caring about the fundamentals.",
        ][idx % 3]
    if t == "storytelling":
        return [
            f"The first time you really look closely at {topic}, one detail changes how you see the whole thing.",
            f"There's a story behind {topic} that rarely makes the headline.",
            f"Most people only notice the surface of {topic}—until they experience what happens underneath.",
        ][idx % 3]
    if t == "promotional":
        return [
            f"Spotlight on {topic}: built for people who care about performance and detail.",
            f"Why {topic} continues to set the bar right now:",
            f"Looking closely at what makes {topic} stand out from the crowd:",
        ][idx % 3]
    return [
        f"A closer look at {topic}—and why the details matter more than the hype.",
        f"What actually makes {topic} worth paying attention to right now:",
        f"Breaking down {topic} without the usual noise:",
        f"Here's what most quick takes on {topic} tend to overlook.",
        f"Thinking seriously about {topic}? Start with what actually holds up in practice.",
        f"One perspective on {topic} that deserves a closer look:",
    ][idx % 6]


def _domain_points(topic: str, domain: str, related: List[str]) -> List[str]:
    topic_terms = [w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", topic) if w.lower() not in STOP_WORDS]
    clean_related = [
        _clean_related_line(r)
        for r in related
        if any(term in r.lower() for term in topic_terms)
        and not any(bio in r.lower() for bio in ("was an american", "born ", "politician", "lawyer"))
    ]
    if len(clean_related) >= 2:
        return clean_related[:3]

    if domain == "footwear_fashion":
        return [
            f"Comfort and midsole support matter hours after the first impression of {topic}.",
            f"Materials, traction, and daily durability separate classics from passing trends.",
            f"Pick the silhouette that fits your actual routine, not just the product shot.",
        ]
    if domain == "food_drink":
        return [
            f"Ingredient quality and temperature control make or break {topic}.",
            f"Small prep adjustments—ratios, timing, and texture—change the whole cup or plate.",
            f"Consistency turns a weekend treat into an effortless daily ritual.",
        ]
    if domain == "science_space":
        return [
            f"Even at massive scales, {topic} comes down to fundamental physical laws in action.",
            f"Observing subtle indirect signals helps scientists map what we cannot see directly.",
            f"Every new measurement refines long-standing models of how our universe behaves.",
        ]
    if domain == "fitness_wellness":
        return [
            f"Sustainable progression around {topic} beats all-out intensity every single week.",
            f"Form, recovery, and repeatable pacing keep momentum going long term.",
            f"Track how you feel after the session—not just the numbers during it.",
        ]
    if domain == "tech_software":
        return [
            f"Reliable architecture around {topic} starts with clear constraints and measurable edge cases.",
            f"Simple, inspectable defaults save more debugging hours than clever abstractions.",
            f"Test real workloads early so surprises show up in staging, not production.",
        ]
    if domain == "finance_business":
        return [
            f"Strong positioning around {topic} connects real customer demand with disciplined execution.",
            f"Measure unit outcomes instead of vanity noise before scaling up.",
            f"Long-term trust compounds faster than short-term spikes.",
        ]
    return [
        f"Context around {topic} is changing faster than most surface-level summaries admit.",
        f"Paying attention to real-world execution reveals nuances missed in quick takes.",
        f"Start with one concrete experiment or observation around {topic} today.",
    ]


def _trim_to_limit(text: str, max_chars: int) -> str:
    clean = (text or "").strip()
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3].rsplit(" ", 1)[0] + "..."


def synthesize_topic_captions(
    topic: str,
    platform: str,
    tone: str,
    audience: str,
    length_pref: str,
    cta_goal: str,
    include_hashtags: bool,
    regen_nonce: int = 0,
) -> Dict[str, Any]:
    """
    Generate 3 distinct, topic-grounded captions + topic-specific hashtags & angle.
    """
    spec = get_platform_spec(platform)
    max_chars = spec["max_chars"]
    min_h, max_h = spec["hashtag_range"]

    knowledge = fetch_topic_knowledge(topic)
    abstract = knowledge.get("abstract", "")
    related = knowledge.get("related", [])
    domain = _detect_domain(topic, abstract)

    seed_num = int(hashlib.sha256(f"{topic.lower()}:{platform}:{tone}:{regen_nonce}".encode("utf-8")).hexdigest()[:8], 16)
    tag_count = min(max_h, max(min_h, 5)) if include_hashtags else 0
    if platform == "Twitter/X" and include_hashtags:
        tag_count = 2
    hashtags = _extract_topic_hashtags(topic, domain, abstract, tag_count)

    fact_bit = _first_sentences(abstract, max_chars=220)
    points = _domain_points(topic, domain, related)
    opener_a = _tone_opener(tone, topic, seed_num)
    opener_b = _tone_opener(tone, topic, seed_num + 1)
    opener_c = _tone_opener(tone, topic, seed_num + 2)

    if platform == "Twitter/X":
        if fact_bit:
            v1 = f"{opener_a}\n\n{_first_sentences(fact_bit, 145)}\n\nThoughts?"
        else:
            v1 = f"{opener_a}\n\n{points[0]}"
        v2 = f"{opener_b}\n\nKey detail: {points[1]}"
        v3 = f"Quick take on {topic} for {audience.lower()}: {points[2]}"
    else:
        # Build 3 genuinely different structural variations based on topic hash
        arch = seed_num % 4
        if arch == 0:
            v1_parts = [opener_a]
            if fact_bit:
                v1_parts.append(fact_bit)
            if length_pref != "short":
                v1_parts.append("What stands out:\n" + "\n".join(f"• {p}" for p in points[:3]))
            v1_parts.append(f"What's your take on {topic} right now?")
        elif arch == 1:
            lead = fact_bit or f"For {audience}, {topic} comes down to choosing craft over quick shortcuts."
            v1_parts = [
                opener_a,
                lead,
                f"In practice: {points[0]} {points[1]}" if length_pref != "short" else points[0],
                f"Have you noticed this with {topic} too?",
            ]
        elif arch == 2:
            v1_parts = [
                opener_a,
                fact_bit if fact_bit else f"Looking at {topic} through a practical lens for {audience}:",
                "\n".join(f"{i+1}. {p}" for i, p in enumerate(points[:3])),
                f"Which point on {topic} resonates most with you?",
            ]
        else:
            v1_parts = [
                opener_a,
                f"Quick context: {fact_bit}" if fact_bit else f"Why {topic} keeps coming up among {audience}:",
                f"The real difference shows up when {points[0].rstrip('.').lower()}—and {points[1].rstrip('.').lower()}.",
                f"Where do you stand on {topic}?",
            ]
        v1 = "\n\n".join(p for p in v1_parts if p)

        # Variation 2: Story / Craft & perspective angle
        v2_parts = [
            opener_b,
            f"When people look at {topic}, it's easy to focus only on the surface. What really stands out is how {points[0].rstrip('.').lower()}.",
        ]
        if length_pref == "long" and len(points) > 1:
            v2_parts.append(f"On top of that, {points[1].rstrip('.').lower()}.")
        v2_parts.append(f"Worth keeping in mind next time {topic} comes up with {audience}.")
        v2 = "\n\n".join(v2_parts)

        # Variation 3: Actionable checklist / conversation starter
        v3_parts = [
            opener_c,
            "\n".join(f"{i+1}. {p}" for i, p in enumerate(points[:3])),
            f"Which of these matters most to you when it comes to {topic}?",
        ]
        v3 = "\n\n".join(v3_parts)

    variants = [
        _trim_to_limit(v1, max_chars),
        _trim_to_limit(v2, max_chars),
        _trim_to_limit(v3, max_chars),
    ]
    # Rotate order when user clicks Regenerate so primary caption visibly changes
    rot = regen_nonce % 3
    if rot:
        variants = variants[rot:] + variants[:rot]

    cta = cta_goal or f"Share your experience with {topic} in the comments."
    emojis = "" if platform == "Twitter/X" else ("•" if platform == "LinkedIn" else "✨ 📌 💡")
    angle = f"{domain.replace('_', ' ').title()} · {tone} perspective on {topic}"

    return {
        "caption": variants[0],
        "alternative_captions": variants,
        "hashtags": hashtags,
        "call_to_action": cta,
        "emojis": emojis,
        "content_angle": angle,
        "topic_context_used": bool(fact_bit),
    }
