"""
backend/rag.py - Retrieval-Augmented Generation (RAG) System
=============================================================
Uses ChromaDB as a local vector store and Sentence Transformers
for generating embeddings. Stores post history and user preferences
to provide context for future AI-generated content.
"""

import json
import uuid
import shutil
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import (
    CHROMA_DIR, CHROMA_COLLECTION_POSTS,
    CHROMA_COLLECTION_PREFS, EMBEDDING_MODEL, RAG_TOP_K
)

# Lazy imports to avoid slow startup time
_chroma_client = None
_embedding_model = None
_embedding_fn = None          # ChromaDB embedding function (onnxruntime-based)
_posts_collection = None
_prefs_collection = None


# ------------------------------------------------------------------
# Initialization (lazy)
# ------------------------------------------------------------------
def _reset_chroma_db():
    """Delete corrupted chroma_db and recreate an empty directory."""
    global _chroma_client, _posts_collection, _prefs_collection
    print("[RAG] Resetting corrupted ChromaDB...")
    try:
        if CHROMA_DIR.exists():
            shutil.rmtree(str(CHROMA_DIR))
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        print(f"[RAG] Could not delete chroma_db: {e}")
    _chroma_client = None
    _posts_collection = None
    _prefs_collection = None


def _get_chroma_client():
    """Lazily initialize ChromaDB client, auto-recovering from corruption."""
    global _chroma_client
    if _chroma_client is None:
        import chromadb
        try:
            _chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        except Exception as e:
            print(f"[RAG] ChromaDB init failed ({e}), resetting DB...")
            _reset_chroma_db()
            _chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return _chroma_client


def _get_embedding_fn():
    """
    Lazily load an embedding function.

    Strategy (in priority order):
      1. sentence-transformers + torch  — best quality, needs torch installed
      2. chromadb DefaultEmbeddingFunction — onnxruntime-based, no torch needed
         (uses all-MiniLM-L6-v2 under the hood, same model as our default)
    """
    global _embedding_fn
    if _embedding_fn is None:
        try:
            from sentence_transformers import SentenceTransformer
            import torch  # confirm torch is actually available
            _st_model = SentenceTransformer(EMBEDDING_MODEL)
            # Wrap in a callable that matches ChromaDB's embedding function interface
            class _STEmbeddingFn:
                def __call__(self, input: list) -> list:
                    return _st_model.encode(input, convert_to_numpy=True).tolist()
            _embedding_fn = _STEmbeddingFn()
            print(f"[RAG] Using sentence-transformers model: {EMBEDDING_MODEL}")
        except Exception:
            # torch not available (e.g. Windows long-path issue) — fall back to
            # ChromaDB's built-in onnxruntime embedding (same underlying model).
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            _embedding_fn = DefaultEmbeddingFunction()
            print("[RAG] Using ChromaDB DefaultEmbeddingFunction (onnxruntime).")
    return _embedding_fn


def _get_embedding_model():
    """Kept for backward compatibility — delegates to _get_embedding_fn."""
    return _get_embedding_fn()


def _get_posts_collection():
    """Get or create the posts ChromaDB collection."""
    global _posts_collection
    if _posts_collection is None:
        client = _get_chroma_client()
        _posts_collection = client.get_or_create_collection(
            name=CHROMA_COLLECTION_POSTS,
            metadata={"description": "Social media post history"}
        )
    return _posts_collection


def _get_prefs_collection():
    """Get or create the preferences ChromaDB collection."""
    global _prefs_collection
    if _prefs_collection is None:
        client = _get_chroma_client()
        _prefs_collection = client.get_or_create_collection(
            name=CHROMA_COLLECTION_PREFS,
            metadata={"description": "User brand preferences"}
        )
    return _prefs_collection


# ------------------------------------------------------------------
# Embedding Generation
# ------------------------------------------------------------------
def generate_embedding(text: str) -> List[float]:
    """
    Convert text to a numerical embedding vector.
    Works with both sentence-transformers and ChromaDB's DefaultEmbeddingFunction.
    """
    fn = _get_embedding_fn()
    # Both our custom wrapper and DefaultEmbeddingFunction accept a list of strings
    result = fn([text])
    return result[0] if isinstance(result[0], list) else result[0].tolist()


# ------------------------------------------------------------------
# Post Memory Operations
# ------------------------------------------------------------------
def add_post_to_memory(
    post_id: int,
    caption: str,
    topic: str,
    hashtags: str = "",
    status: str = "published"
) -> None:
    """
    Add a generated post to the RAG memory store.
    Called after each post is created or published.

    Args:
        post_id: Database ID of the post
        caption: The post caption text
        topic: The topic/theme of the post
        hashtags: Space-separated hashtags
        status: Post status (draft/scheduled/published)
    """
    collection = _get_posts_collection()

    # Build a rich text representation for embedding
    full_text = f"Topic: {topic}\nCaption: {caption}\nHashtags: {hashtags}"
    embedding = generate_embedding(full_text)

    doc_id = f"post_{post_id}"

    # Upsert (add or update if exists)
    collection.upsert(
        ids=[doc_id],
        embeddings=[embedding],
        documents=[full_text],
        metadatas=[{
            "post_id": str(post_id),
            "topic": topic,
            "status": status,
            "created_at": datetime.now().isoformat()
        }]
    )
    print(f"[RAG] Post {post_id} added to memory.")


def retrieve_relevant_posts(
    query: str,
    top_k: int = RAG_TOP_K,
    exclude_ids: Optional[List[int]] = None
) -> List[Dict[str, Any]]:
    """
    Retrieve the most relevant past posts for a given query.
    Used before generating new content to avoid repetition.

    Args:
        query: The topic or theme to search for
        top_k: Number of results to return
        exclude_ids: Post IDs to exclude from results

    Returns:
        List of relevant post documents with metadata
    """
    collection = _get_posts_collection()

    # Check if collection has documents
    if collection.count() == 0:
        return []

    embedding = generate_embedding(query)

    results = collection.query(
        query_embeddings=[embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    relevant_posts = []
    if results and results["documents"]:
        for i, doc in enumerate(results["documents"][0]):
            meta = results["metadatas"][0][i]
            distance = results["distances"][0][i]

            # Skip excluded IDs
            if exclude_ids and int(meta.get("post_id", 0)) in exclude_ids:
                continue

            relevant_posts.append({
                "document": doc,
                "topic": meta.get("topic", ""),
                "post_id": meta.get("post_id", ""),
                "relevance_score": round(1 - distance, 3)  # Convert distance to similarity
            })

    return relevant_posts


# ------------------------------------------------------------------
# Preferences Memory
# ------------------------------------------------------------------
def add_preferences_to_memory(settings: Dict[str, Any]) -> None:
    """
    Store user brand preferences in RAG memory.
    Retrieved before every AI generation to maintain brand voice.

    Args:
        settings: User settings dictionary from database
    """
    collection = _get_prefs_collection()

    prefs_text = f"""
    Brand: {settings.get('brand_name', 'Unknown Brand')}
    Niche: {settings.get('business_niche', '')}
    Target Audience: {settings.get('target_audience', '')}
    Writing Tone: {settings.get('writing_tone', '')}
    Content Goal: {settings.get('content_goal', '')}
    Preferred Topics: {', '.join(settings.get('preferred_topics', []))}
    Keywords: {', '.join(settings.get('keywords', []))}
    Platform: {settings.get('platform', 'All Platforms')}
    """.strip()

    embedding = generate_embedding(prefs_text)

    collection.upsert(
        ids=["user_preferences"],
        embeddings=[embedding],
        documents=[prefs_text],
        metadatas=[{"updated_at": datetime.now().isoformat()}]
    )
    print("[RAG] User preferences saved to memory.")


def retrieve_preferences() -> str:
    """
    Retrieve stored user preferences from RAG memory.

    Returns:
        Preferences as a formatted string, or empty string if not found.
    """
    collection = _get_prefs_collection()

    if collection.count() == 0:
        return ""

    results = collection.get(
        ids=["user_preferences"],
        include=["documents"]
    )

    if results and results["documents"]:
        return results["documents"][0]
    return ""


# ------------------------------------------------------------------
# RAG Context Builder
# ------------------------------------------------------------------
def build_rag_context(topic: str) -> str:
    """
    Build a complete RAG context string for AI prompt injection.
    Combines user preferences + relevant past posts.
    Gracefully handles a corrupted or empty vector store.

    Args:
        topic: The topic being generated about

    Returns:
        A formatted context string ready to inject into AI prompt
    """
    try:
        context_parts = []

        # 1. User preferences
        prefs = retrieve_preferences()
        if prefs:
            context_parts.append(f"=== BRAND PREFERENCES ===\n{prefs}")

        # 2. Past relevant posts (for avoiding repetition)
        past_posts = retrieve_relevant_posts(topic)
        if past_posts:
            past_summary = "\n".join([
                f"- Topic: {p['topic']} | {p['document'][:150]}..."
                for p in past_posts[:3]
            ])
            context_parts.append(f"=== RECENT PAST POSTS (avoid repeating) ===\n{past_summary}")

        return "\n\n".join(context_parts)

    except Exception as e:
        print(f"[RAG] Context build failed ({e}), resetting ChromaDB and continuing...")
        _reset_chroma_db()
        return ""  # Return empty context so generation still proceeds


# ------------------------------------------------------------------
# RAG Stats
# ------------------------------------------------------------------
def get_rag_stats() -> Dict[str, int]:
    """Return RAG memory statistics."""
    return {
        "posts_in_memory": _get_posts_collection().count(),
        "preferences_stored": _get_prefs_collection().count()
    }


if __name__ == "__main__":
    # Quick smoke test
    print("[RAG] Testing RAG system...")
    test_settings = {
        "brand_name": "TestBrand",
        "business_niche": "Technology",
        "target_audience": "Developers",
        "writing_tone": "Professional",
        "content_goal": "Brand awareness",
        "preferred_topics": ["AI", "Cloud Computing"],
        "keywords": ["innovation", "technology"],
        "platform": "LinkedIn"
    }
    add_preferences_to_memory(test_settings)
    context = build_rag_context("AI trends 2024")
    print(f"[RAG] Context built ({len(context)} chars):\n{context[:300]}...")
    print("[RAG] Test complete!")
