"""
backend/rag.py - Enhanced Retrieval-Augmented Generation (RAG) Memory
====================================================================
Uses ChromaDB + Sentence Transformers to store:
  1. Brand Voice Profiles (scoped per user, including dos/don'ts & sample posts)
  2. Chunked & metadata-rich post history (user_id, platform, tone, date, performance_score)

Capabilities:
  - Semantic duplicate/similarity detection with threshold + explanation + fresh angles
  - Metadata-filtered top-k retrieval of past posts as few-shot style examples
  - Performance feedback updates when real/entered metrics improve a post's score
  - Non-destructive error recovery (never wipes ChromaDB on transient errors)
"""

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import (
    CHROMA_COLLECTION_POSTS,
    CHROMA_COLLECTION_PREFS,
    CHROMA_DIR,
    EMBEDDING_MODEL,
    RAG_SIMILARITY_THRESHOLD,
    RAG_TOP_K,
)
from backend.core.logging_config import get_logger

logger = get_logger("rag")

_chroma_client = None
_embedding_fn = None
_posts_collection = None
_prefs_collection = None


# ------------------------------------------------------------------
# Lazy Initialization (Non-Destructive)
# ------------------------------------------------------------------
def _get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        import chromadb
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _chroma_client


def _get_embedding_fn():
    global _embedding_fn
    if _embedding_fn is None:
        try:
            from sentence_transformers import SentenceTransformer
            st_model = SentenceTransformer(EMBEDDING_MODEL)

            class _STEmbeddingFn:
                def __call__(self, input: list) -> list:
                    return st_model.encode(input, convert_to_numpy=True, normalize_embeddings=True).tolist()

            _embedding_fn = _STEmbeddingFn()
            logger.info("Using sentence-transformers model: %s", EMBEDDING_MODEL)
        except Exception as exc:
            logger.warning("Falling back to ChromaDB DefaultEmbeddingFunction (%s)", exc)
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            _embedding_fn = DefaultEmbeddingFunction()
    return _embedding_fn


def _get_posts_collection():
    global _posts_collection
    if _posts_collection is None:
        client = _get_chroma_client()
        _posts_collection = client.get_or_create_collection(
            name=CHROMA_COLLECTION_POSTS,
            metadata={"description": "Social media post history with performance & platform metadata", "hnsw:space": "cosine"},
        )
    return _posts_collection


def _get_prefs_collection():
    global _prefs_collection
    if _prefs_collection is None:
        client = _get_chroma_client()
        _prefs_collection = client.get_or_create_collection(
            name=CHROMA_COLLECTION_PREFS,
            metadata={"description": "Per-user brand voice profiles"},
        )
    return _prefs_collection


def generate_embedding(text: str) -> List[float]:
    fn = _get_embedding_fn()
    result = fn([text])
    return result[0] if isinstance(result[0], list) else result[0].tolist()


def _chunk_text(text: str, max_chars: int = 360) -> List[str]:
    """Split long captions into semantic sentence chunks for cleaner embeddings."""
    clean = (text or "").strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    sentences = re.split(r"(?<=[.!?])\s+", clean)
    chunks: List[str] = []
    buf = ""
    for sent in sentences:
        if len(buf) + len(sent) + 1 <= max_chars:
            buf = f"{buf} {sent}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = sent[:max_chars]
    if buf:
        chunks.append(buf)
    return chunks or [clean[:max_chars]]


# ------------------------------------------------------------------
# Post Memory Operations
# ------------------------------------------------------------------
def add_post_to_memory(
    post_id: int,
    caption: str,
    topic: str,
    hashtags: str = "",
    status: str = "published",
    user_id: Optional[int] = None,
    platform: str = "All Platforms",
    tone: str = "Professional",
    performance_score: float = 0.0,
) -> None:
    """Store a post (plus semantic chunks) in ChromaDB with rich metadata."""
    try:
        collection = _get_posts_collection()
        now_iso = datetime.now(timezone.utc).isoformat()
        uid_str = str(user_id) if user_id is not None else "global"

        summary_doc = f"Topic: {topic}\nPlatform: {platform}\nTone: {tone}\nCaption: {caption}\nHashtags: {hashtags}"
        chunks = _chunk_text(caption)
        extra_docs = [topic] if topic else []
        extra_docs.extend(f"Topic: {topic} | Excerpt: {c}" for c in chunks)
        docs = [summary_doc] + extra_docs
        ids = [f"post_{post_id}"] + [f"post_{post_id}_chunk_{idx}" for idx in range(len(extra_docs))]
        embeddings = _get_embedding_fn()(docs)
        embeddings_list = [e if isinstance(e, list) else e.tolist() for e in embeddings]

        metadatas = [
            {
                "post_id": str(post_id),
                "user_id": uid_str,
                "topic": (topic or "")[:200],
                "platform": platform or "All Platforms",
                "tone": tone or "Professional",
                "status": status or "draft",
                "performance_score": float(performance_score or 0.0),
                "is_primary": True if i == 0 else False,
                "date": now_iso[:10],
                "created_at": now_iso,
            }
            for i in range(len(docs))
        ]

        collection.upsert(
            ids=ids,
            embeddings=embeddings_list,
            documents=docs,
            metadatas=metadatas,
        )
        logger.info("Post %s indexed into RAG (%d docs).", post_id, len(docs))
    except Exception as exc:
        logger.error("Failed adding post %s to RAG: %s", post_id, exc)


def update_post_performance_in_memory(post_id: int, performance_score: float) -> None:
    """Update performance_score metadata in ChromaDB when analytics arrive."""
    try:
        collection = _get_posts_collection()
        existing = collection.get(ids=[f"post_{post_id}"], include=["metadatas", "documents", "embeddings"])
        if existing and existing["ids"]:
            meta = dict(existing["metadatas"][0] or {})
            meta["performance_score"] = float(performance_score)
            collection.update(ids=[f"post_{post_id}"], metadatas=[meta])
            logger.info("Updated RAG performance_score=%.2f for post %s", performance_score, post_id)
    except Exception as exc:
        logger.warning("Could not update RAG performance score for post %s: %s", post_id, exc)


def retrieve_relevant_posts(
    query: str,
    top_k: int = RAG_TOP_K,
    exclude_ids: Optional[List[int]] = None,
    user_id: Optional[int] = None,
    platform: Optional[str] = None,
    min_performance: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Retrieve relevant past posts with optional metadata filtering."""
    try:
        collection = _get_posts_collection()
        total = collection.count()
        if total == 0:
            return []

        embedding = generate_embedding(query)

        where_clauses: List[Dict[str, Any]] = []
        if user_id is not None:
            where_clauses.append({"user_id": str(user_id)})
        if platform and platform != "All Platforms":
            where_clauses.append({"platform": platform})
        if min_performance is not None:
            where_clauses.append({"performance_score": {"$gte": float(min_performance)}})

        where_filter: Optional[Dict[str, Any]] = None
        if len(where_clauses) == 1:
            where_filter = where_clauses[0]
        elif len(where_clauses) > 1:
            where_filter = {"$and": where_clauses}

        try:
            results = collection.query(
                query_embeddings=[embedding],
                n_results=min(max(top_k * 4, 12), total),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            results = collection.query(
                query_embeddings=[embedding],
                n_results=min(max(top_k * 4, 12), total),
                include=["documents", "metadatas", "distances"],
            )

        best_by_post: Dict[str, Dict[str, Any]] = {}
        if results and results.get("documents") and results["documents"][0]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] or {}
                pid = str(meta.get("post_id", ""))
                if not pid:
                    continue
                if user_id is not None and meta.get("user_id") not in (None, "global", str(user_id)):
                    continue
                if exclude_ids and pid.isdigit() and int(pid) in exclude_ids:
                    continue

                distance = float(results["distances"][0][i])
                similarity = max(0.0, min(1.0, round(1.0 - distance, 3)))
                existing = best_by_post.get(pid)
                if not existing or similarity > existing["relevance_score"]:
                    best_by_post[pid] = {
                        "post_id": pid,
                        "topic": meta.get("topic", ""),
                        "platform": meta.get("platform", "All Platforms"),
                        "tone": meta.get("tone", "Professional"),
                        "date": meta.get("date", ""),
                        "performance_score": float(meta.get("performance_score", 0.0)),
                        "document": doc,
                        "relevance_score": similarity,
                    }

        relevant = sorted(best_by_post.values(), key=lambda x: x["relevance_score"], reverse=True)[:top_k]
        return relevant
    except Exception as exc:
        logger.warning("RAG retrieval error: %s", exc)
        return []


def check_topic_similarity(
    topic: str,
    user_id: Optional[int] = None,
    threshold: float = RAG_SIMILARITY_THRESHOLD,
) -> Dict[str, Any]:
    """
    Detect semantically similar past posts above `threshold`.
    Returns structured explanation and fresh angle suggestions when flagged.
    """
    matches = retrieve_relevant_posts(query=topic, top_k=5, user_id=user_id)
    if not matches:
        return {
            "is_duplicate": False,
            "max_similarity": 0.0,
            "threshold": threshold,
            "matched_topic": None,
            "matched_post_id": None,
            "explanation": "No overlapping topics found in your content memory.",
            "fresh_angles": [],
        }

    top = matches[0]
    sim = top["relevance_score"]
    is_dup = sim >= threshold

    if is_dup:
        explanation = (
            f"Topic overlaps strongly ({int(sim * 100)}% semantic match, threshold {int(threshold * 100)}%) "
            f"with your {top.get('platform', 'social')} post \"{top.get('topic', 'Untitled')}\" "
            f"from {top.get('date') or 'recently'}."
        )
        fresh_angles = [
            f"Contrarian take: challenge a common myth about {topic}",
            f"Case study / behind-the-scenes breakdown of {topic} in practice",
            f"Step-by-step tactical checklist for {topic} aimed at skeptics",
        ]
    else:
        explanation = f"Fresh topic (closest past post was {int(sim * 100)}% similar: \"{top.get('topic', '')}\")."
        fresh_angles = []

    return {
        "is_duplicate": is_dup,
        "max_similarity": sim,
        "threshold": threshold,
        "matched_topic": top.get("topic") if is_dup else None,
        "matched_post_id": top.get("post_id") if is_dup else None,
        "explanation": explanation,
        "fresh_angles": fresh_angles,
    }


def retrieve_top_style_examples(
    topic: str,
    user_id: Optional[int] = None,
    platform: Optional[str] = None,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """Retrieve past posts ranked by a blend of semantic relevance and performance_score."""
    candidates = retrieve_relevant_posts(query=topic, top_k=8, user_id=user_id, platform=platform)
    if not candidates and platform:
        candidates = retrieve_relevant_posts(query=topic, top_k=8, user_id=user_id)
    ranked = sorted(
        candidates,
        key=lambda p: (p.get("performance_score", 0.0) * 0.05) + p.get("relevance_score", 0.0),
        reverse=True,
    )
    return ranked[:top_k]


# ------------------------------------------------------------------
# Brand Voice Profile Memory
# ------------------------------------------------------------------
def add_preferences_to_memory(settings: Dict[str, Any], user_id: Optional[int] = None) -> None:
    """Store user's Brand Voice Profile (including dos/don'ts & sample posts) in ChromaDB."""
    try:
        collection = _get_prefs_collection()
        uid = user_id if user_id is not None else settings.get("user_id")
        doc_id = f"brand_voice_{uid}" if uid is not None else "user_preferences"

        dos = ", ".join(settings.get("brand_dos", []) or [])
        donts = ", ".join(settings.get("brand_donts", []) or [])
        samples = "\n---\n".join(settings.get("sample_posts", []) or [])

        prefs_text = (
            f"Brand Name: {settings.get('brand_name', 'Unknown Brand')}\n"
            f"Industry/Niche: {settings.get('business_niche', '')}\n"
            f"Target Audience: {settings.get('target_audience', '')}\n"
            f"Writing Tone: {settings.get('writing_tone', '')}\n"
            f"Content Goal: {settings.get('content_goal', '')}\n"
            f"Preferred Topics: {', '.join(settings.get('preferred_topics', []) or [])}\n"
            f"Keywords: {', '.join(settings.get('keywords', []) or [])}\n"
            f"Primary Platform: {settings.get('platform', 'All Platforms')}\n"
            f"Brand Colors: {settings.get('brand_colors', '')}\n"
            f"Brand Do's: {dos}\n"
            f"Brand Don'ts: {donts}\n"
            f"Sample Brand Posts:\n{samples}"
        ).strip()

        embedding = generate_embedding(prefs_text)
        collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[prefs_text],
            metadatas=[{
                "user_id": str(uid) if uid is not None else "global",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }],
        )
        logger.info("Brand voice profile saved to RAG for %s.", doc_id)
    except Exception as exc:
        logger.error("Failed saving brand voice to RAG: %s", exc)


def retrieve_preferences(user_id: Optional[int] = None) -> str:
    try:
        collection = _get_prefs_collection()
        if collection.count() == 0:
            return ""
        doc_id = f"brand_voice_{user_id}" if user_id is not None else "user_preferences"
        results = collection.get(ids=[doc_id], include=["documents"])
        if results and results.get("documents"):
            return results["documents"][0]
        if user_id is not None:
            fallback = collection.get(ids=["user_preferences"], include=["documents"])
            if fallback and fallback.get("documents"):
                return fallback["documents"][0]
        return ""
    except Exception as exc:
        logger.warning("Failed retrieving brand voice from RAG: %s", exc)
        return ""


# ------------------------------------------------------------------
# RAG Context Builder
# ------------------------------------------------------------------
def build_rag_context(
    topic: str,
    user_id: Optional[int] = None,
    platform: Optional[str] = None,
) -> str:
    """
    Build rich RAG context combining Brand Voice Profile, top-k high-performing
    few-shot style examples, and semantic overlap warnings.
    """
    parts: List[str] = []

    prefs = retrieve_preferences(user_id=user_id)
    if prefs:
        parts.append(f"=== BRAND VOICE PROFILE ===\n{prefs}")

    examples = retrieve_top_style_examples(topic=topic, user_id=user_id, platform=platform, top_k=3)
    if examples:
        lines = []
        for ex in examples:
            snippet = ex["document"].replace("\n", " ")[:280]
            lines.append(
                f"- [{ex.get('platform')} | sim={ex.get('relevance_score')} | perf={ex.get('performance_score')}] "
                f"Topic: {ex.get('topic')} -> {snippet}"
            )
        parts.append("=== RELEVANT PAST POSTS (use for voice consistency, avoid duplicating angles) ===\n" + "\n".join(lines))

    sim_check = check_topic_similarity(topic=topic, user_id=user_id)
    if sim_check["is_duplicate"]:
        parts.append(
            f"=== SIMILARITY ALERT ===\n{sim_check['explanation']}\n"
            f"Take a distinctly fresh angle: {'; '.join(sim_check['fresh_angles'])}"
        )

    return "\n\n".join(parts)


def get_rag_stats(user_id: Optional[int] = None) -> Dict[str, Any]:
    try:
        posts_col = _get_posts_collection()
        prefs_col = _get_prefs_collection()
        if user_id is None:
            return {
                "posts_in_memory": posts_col.count(),
                "preferences_stored": prefs_col.count(),
            }
        user_posts = posts_col.get(where={"$and": [{"user_id": str(user_id)}, {"is_primary": True}]}, include=[])
        return {
            "posts_in_memory": len(user_posts.get("ids", [])) if user_posts else 0,
            "preferences_stored": prefs_col.count(),
        }
    except Exception:
        return {"posts_in_memory": 0, "preferences_stored": 0}
