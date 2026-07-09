"""
backend/api.py - FastAPI REST API Server
=========================================
Provides a RESTful API interface. Can be run independently alongside
Streamlit, or used for external integrations and testing.

Run with: uvicorn backend.api:app --reload --port 8000
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))

from backend.database import (
    init_database, get_settings, save_settings,
    create_post, get_post, get_all_posts, update_post,
    delete_post, publish_post, schedule_post,
    get_dashboard_stats, get_upcoming_post, get_recent_activity
)
from backend.generator import generate_post, suggest_topics, validate_api_key
from backend.rag import add_post_to_memory, get_rag_stats
from backend.scheduler import start_scheduler, get_scheduler_status
from config import APP_NAME, APP_VERSION

# ------------------------------------------------------------------
# App Initialization
# ------------------------------------------------------------------
app = FastAPI(
    title=f"{APP_NAME} API",
    description="Autonomous Social Media Content Creator & Scheduler API",
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Allow Streamlit to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ------------------------------------------------------------------
# Pydantic Models (Request/Response Schemas)
# ------------------------------------------------------------------
class SettingsRequest(BaseModel):
    brand_name: str
    business_niche: str
    target_audience: str
    writing_tone: str
    posting_frequency: str
    preferred_time: str
    content_goal: str
    preferred_topics: List[str] = []
    keywords: List[str] = []
    platform: str = "All Platforms"


class GenerateRequest(BaseModel):
    topic: str
    custom_settings: Optional[Dict[str, Any]] = None


class PostUpdateRequest(BaseModel):
    caption: Optional[str] = None
    hashtags: Optional[str] = None
    call_to_action: Optional[str] = None
    image_prompt: Optional[str] = None
    emojis: Optional[str] = None
    status: Optional[str] = None
    topic: Optional[str] = None
    scheduled_at: Optional[str] = None
    edited: Optional[int] = 1


class ScheduleRequest(BaseModel):
    post_id: int
    scheduled_at: str  # ISO format datetime string
    frequency: str = "Once"


# ------------------------------------------------------------------
# Startup Event
# ------------------------------------------------------------------
@app.on_event("startup")
async def startup_event():
    """Initialize database and start scheduler on API startup."""
    init_database()
    start_scheduler()
    print(f"[API] {APP_NAME} API v{APP_VERSION} started.")


# ------------------------------------------------------------------
# Health Check
# ------------------------------------------------------------------
@app.get("/", tags=["Health"])
async def root():
    """API health check endpoint."""
    return {
        "app": APP_NAME,
        "version": APP_VERSION,
        "status": "running",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Detailed health check with AI and scheduler status."""
    return {
        "api": "ok",
        "database": "ok",
        "ai_key_set": validate_api_key(),
        "scheduler": get_scheduler_status(),
        "rag": get_rag_stats()
    }


# ------------------------------------------------------------------
# Settings Endpoints
# ------------------------------------------------------------------
@app.post("/settings", tags=["Settings"])
async def save_user_settings(request: SettingsRequest):
    """Save user brand settings and preferences."""
    from backend.rag import add_preferences_to_memory
    data = request.model_dump()
    save_settings(data)
    add_preferences_to_memory(data)
    return {"success": True, "message": "Settings saved successfully."}


@app.get("/settings", tags=["Settings"])
async def get_user_settings():
    """Retrieve current user settings."""
    settings = get_settings()
    if not settings:
        raise HTTPException(status_code=404, detail="No settings found. Complete onboarding first.")
    return settings


# ------------------------------------------------------------------
# AI Content Generation Endpoints
# ------------------------------------------------------------------
@app.post("/generate", tags=["AI"])
async def generate_content(request: GenerateRequest):
    """Generate a complete social media post using Gemini AI + RAG."""
    try:
        result = generate_post(
            topic=request.topic,
            custom_settings=request.custom_settings
        )
        return {"success": True, "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/topics", tags=["AI"])
async def get_topic_suggestions(count: int = 5):
    """Get AI-generated topic suggestions for future posts."""
    topics = suggest_topics(count=count)
    return {"topics": topics}


# ------------------------------------------------------------------
# Posts Endpoints
# ------------------------------------------------------------------
@app.get("/posts", tags=["Posts"])
async def list_posts(status: Optional[str] = None):
    """List all posts, optionally filtered by status."""
    posts = get_all_posts(status=status)
    return {"posts": posts, "count": len(posts)}


@app.post("/posts", tags=["Posts"])
async def create_new_post(data: Dict[str, Any]):
    """Create and save a new post."""
    post_id = create_post(data)

    # Add to RAG memory
    add_post_to_memory(
        post_id=post_id,
        caption=data.get("caption", ""),
        topic=data.get("topic", ""),
        hashtags=data.get("hashtags", ""),
        status=data.get("status", "draft")
    )

    return {"success": True, "post_id": post_id}


@app.get("/posts/{post_id}", tags=["Posts"])
async def get_single_post(post_id: int):
    """Retrieve a single post by ID."""
    post = get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail=f"Post {post_id} not found.")
    return post


@app.put("/posts/{post_id}", tags=["Posts"])
async def update_existing_post(post_id: int, request: PostUpdateRequest):
    """Update fields of an existing post."""
    data = {k: v for k, v in request.model_dump().items() if v is not None}
    success = update_post(post_id, data)
    if not success:
        raise HTTPException(status_code=404, detail="Post not found or no valid fields.")
    return {"success": True, "message": f"Post {post_id} updated."}


@app.delete("/posts/{post_id}", tags=["Posts"])
async def delete_existing_post(post_id: int):
    """Permanently delete a post."""
    delete_post(post_id)
    return {"success": True, "message": f"Post {post_id} deleted."}


@app.post("/posts/{post_id}/publish", tags=["Posts"])
async def publish_existing_post(post_id: int):
    """Mark a post as published immediately."""
    success = publish_post(post_id)
    if not success:
        raise HTTPException(status_code=404, detail="Post not found.")
    return {"success": True, "message": f"Post {post_id} published."}


# ------------------------------------------------------------------
# Scheduler Endpoints
# ------------------------------------------------------------------
@app.post("/schedule", tags=["Scheduler"])
async def schedule_a_post(request: ScheduleRequest):
    """Schedule a post for automatic publishing."""
    from backend.scheduler import schedule_post_job

    try:
        scheduled_dt = datetime.fromisoformat(request.scheduled_at)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid datetime format. Use ISO format.")

    # Update post status in DB
    schedule_post(request.post_id, request.scheduled_at)

    # Add APScheduler job
    job_id = schedule_post_job(request.post_id, scheduled_dt)

    return {
        "success": True,
        "job_id": job_id,
        "message": f"Post {request.post_id} scheduled for {request.scheduled_at}"
    }


@app.get("/scheduler/status", tags=["Scheduler"])
async def scheduler_status():
    """Get current scheduler status and active jobs."""
    return get_scheduler_status()


# ------------------------------------------------------------------
# Dashboard Endpoints
# ------------------------------------------------------------------
@app.get("/dashboard/stats", tags=["Dashboard"])
async def dashboard_stats():
    """Get aggregated dashboard statistics."""
    stats = get_dashboard_stats()
    upcoming = get_upcoming_post()
    activity = get_recent_activity(limit=5)
    return {
        "stats": stats,
        "upcoming_post": upcoming,
        "recent_activity": activity,
        "scheduler": get_scheduler_status()
    }
