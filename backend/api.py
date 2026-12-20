"""
backend/api.py - Production FastAPI REST API Server
====================================================
Clean API layer separating HTTP routing from AI pipeline, scheduler,
RAG, export/import, and database repositories.

Run with:
    uvicorn backend.api:app --reload --port 8000
"""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import sys

sys.path.append(str(Path(__file__).parent.parent))

from fastapi import Depends, FastAPI, File, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import (
    APP_NAME,
    APP_VERSION,
    CORS_ORIGINS,
    STATUS_APPROVED,
    STATUS_DRAFT,
    STATUS_REVIEW,
    WEB_DIST_DIR,
)
from backend.ai.features import (
    generate_ab_variants,
    generate_content_plan,
    repurpose_content,
    research_hashtags,
    suggest_niche_trends,
)
from backend.ai.image_builder import build_image_package
from backend.ai.pipeline import resolve_api_key, run_generation_pipeline
from backend.core.logging_config import get_logger
from backend.core.security import (
    create_access_token,
    get_current_user,
    limit_ai_requests,
    limit_auth_requests,
    require_editor,
)
from backend.database import (
    add_notification,
    add_post_comment,
    add_team_member,
    authenticate_user,
    create_password_reset_token,
    create_post,
    create_user,
    delete_post,
    get_all_posts,
    get_analytics_summary,
    get_content_plans,
    get_dashboard_stats,
    get_notifications,
    get_post,
    get_post_comments,
    get_post_versions,
    get_publish_logs,
    get_recent_activity,
    get_scheduled_posts_for_calendar,
    get_settings,
    get_team_members,
    get_upcoming_post,
    init_database,
    mark_notifications_read,
    publish_post,
    record_post_metrics,
    remove_team_member,
    reset_password_with_token,
    save_content_plan,
    save_settings,
    schedule_post,
    update_post,
    update_user_preferences,
    verify_user_email_token,
)
from backend.generator import generate_post, suggest_topics, validate_api_key
from backend.rag import (
    add_post_to_memory,
    add_preferences_to_memory,
    check_topic_similarity,
    get_rag_stats,
    update_post_performance_in_memory,
)
from backend.scheduler import get_scheduler_status, schedule_post_job, start_scheduler
from backend.schemas import (
    ABTestRequest,
    BulkActionRequest,
    CommentCreateRequest,
    ContentPlanRequest,
    ForgotPasswordRequest,
    GenerateRequest,
    HashtagResearchRequest,
    LoginRequest,
    MetricsCreateRequest,
    PostCreateRequest,
    PostUpdateRequest,
    RepurposeRequest,
    ResetPasswordRequest,
    ScheduleRequest,
    SettingsRequest,
    SignupRequest,
    ThemePreferenceRequest,
    TeamInviteRequest,
)
from backend.services.export_import import (
    export_calendar_pdf,
    export_posts_csv,
    parse_posts_csv,
)
from backend.services.publisher import dispatch_to_platform, get_oauth_status

logger = get_logger("api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()
    start_scheduler()
    logger.info("%s API v%s started.", APP_NAME, APP_VERSION)
    yield


app = FastAPI(
    title=f"{APP_NAME} API",
    description="Autonomous Social Media Content Creator & Scheduler API",
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_settings(user_id: int) -> Dict[str, Any]:
    settings = get_settings(user_id=user_id)
    if not settings:
        return {
            "user_id": user_id,
            "brand_name": "My Brand",
            "business_niche": "Technology",
            "target_audience": "Product builders and professionals",
            "writing_tone": "Professional",
            "posting_frequency": "Daily",
            "preferred_time": "09:15",
            "content_goal": "Educate audience and grow engagement",
            "preferred_topics": [],
            "keywords": [],
            "platform": "LinkedIn",
            "brand_dos": [],
            "brand_donts": [],
            "sample_posts": [],
            "brand_colors": "#0E0E0E, #FACC15",
            "timezone": "Asia/Kolkata",
        }
    return settings


# ------------------------------------------------------------------
# Health
# ------------------------------------------------------------------
@app.get("/api/health", tags=["Health"])
@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "api": "ok",
        "app": APP_NAME,
        "version": APP_VERSION,
        "ai_key_set": bool(resolve_api_key()),
        "scheduler": get_scheduler_status(),
        "rag": get_rag_stats(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ------------------------------------------------------------------
# Authentication Routes
# ------------------------------------------------------------------
@app.post("/api/auth/signup", tags=["Auth"], dependencies=[Depends(limit_auth_requests)])
async def auth_signup(req: SignupRequest):
    if "@" not in req.email or "." not in req.email:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    created = create_user(req.email, req.password, req.name, role="admin", email_verified=False)
    if not created:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    ver_token = created.pop("verification_token", "")
    token = create_access_token({"sub": created["id"], "email": created["email"], "role": created["role"]})
    add_notification(
        created["id"],
        "Welcome to ASMCC",
        "Complete your Brand Voice Profile in Settings to tailor AI output.",
        kind="info",
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": created,
        "verification_token_preview": ver_token,
    }


@app.post("/api/auth/login", tags=["Auth"], dependencies=[Depends(limit_auth_requests)])
async def auth_login(req: LoginRequest):
    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token({"sub": user["id"], "email": user["email"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/api/auth/me", tags=["Auth"])
async def auth_me(user: Dict[str, Any] = Depends(get_current_user)):
    settings = get_settings(user_id=user["id"])
    return {"user": user, "onboarding_done": bool(settings and settings.get("onboarding_done"))}


@app.post("/api/auth/forgot-password", tags=["Auth"], dependencies=[Depends(limit_auth_requests)])
async def auth_forgot_password(req: ForgotPasswordRequest):
    token = create_password_reset_token(req.email)
    return {
        "success": True,
        "message": "If an account exists for that email, a reset token has been generated.",
        "reset_token_preview": token,
    }


@app.post("/api/auth/reset-password", tags=["Auth"], dependencies=[Depends(limit_auth_requests)])
async def auth_reset_password(req: ResetPasswordRequest):
    if not reset_password_with_token(req.token, req.new_password):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    return {"success": True, "message": "Password updated successfully."}


@app.post("/api/auth/verify-email", tags=["Auth"])
async def auth_verify_email(token: str = Query(...)):
    if not verify_user_email_token(token):
        raise HTTPException(status_code=400, detail="Invalid verification token.")
    return {"success": True, "message": "Email verified."}


@app.put("/api/auth/preferences", tags=["Auth"])
async def auth_update_preferences(
    req: ThemePreferenceRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    updated = update_user_preferences(
        user["id"],
        theme_mode=req.theme_mode,
        accent_theme=req.accent_theme,
        timezone_str=req.timezone,
    )
    return {"user": updated}


# ------------------------------------------------------------------
# Settings & Brand Voice Profile
# ------------------------------------------------------------------
@app.get("/api/settings", tags=["Settings"])
async def api_get_settings(user: Dict[str, Any] = Depends(get_current_user)):
    settings = get_settings(user_id=user["id"])
    if not settings:
        return {"onboarding_done": False, "settings": None}
    safe_settings = {k: v for k, v in settings.items() if k != "gemini_api_key_override"}
    return {"onboarding_done": bool(settings.get("onboarding_done")), "settings": safe_settings}


@app.post("/api/settings", tags=["Settings"])
async def api_save_settings(
    req: SettingsRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    data = req.model_dump()
    saved = save_settings(data, user_id=user["id"])
    add_preferences_to_memory(saved, user_id=user["id"])
    if req.timezone:
        update_user_preferences(user["id"], timezone_str=req.timezone)
    safe_saved = {k: v for k, v in saved.items() if k != "gemini_api_key_override"}
    return {"success": True, "settings": safe_saved}


@app.get("/api/integrations", tags=["Settings"])
async def api_get_integrations(user: Dict[str, Any] = Depends(get_current_user)):
    settings = get_settings(user_id=user["id"])
    return {
        "oauth": get_oauth_status(settings),
        "gemini_configured": bool(resolve_api_key(settings)),
    }


# ------------------------------------------------------------------
# AI Studio & Advanced Features
# ------------------------------------------------------------------
@app.post("/api/ai/check-similarity", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_check_similarity(
    topic: str = Query(..., min_length=2),
    user: Dict[str, Any] = Depends(get_current_user),
):
    return check_topic_similarity(topic=topic, user_id=user["id"])


@app.post("/api/ai/generate", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_generate(
    req: GenerateRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    settings = req.custom_settings or _require_settings(user["id"])
    try:
        result = run_generation_pipeline(
            topic=req.topic,
            settings=settings,
            platform=req.platform,
            tone=req.tone,
            audience=req.audience,
            language=req.language,
            length_pref=req.length_pref,
            cta_goal=req.cta_goal,
            include_hashtags=req.include_hashtags,
            user_id=user["id"],
            regen_nonce=req.regen_nonce,
            bypass_cache=req.bypass_cache,
        )
        return {"success": True, "data": result}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/ai/regenerate-images", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_regenerate_images(
    topic: str = Query(...),
    caption: str = Query(""),
    nonce: int = Query(1),
    user: Dict[str, Any] = Depends(get_current_user),
):
    settings = _require_settings(user["id"])
    pkg = build_image_package(
        topic=topic,
        caption=caption or topic,
        niche=settings.get("business_niche", "Technology"),
        brand_colors=settings.get("brand_colors", "#0E0E0E, #FACC15"),
        regen_nonce=nonce,
    )
    return pkg.model_dump()


@app.post("/api/ai/repurpose", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_repurpose(
    req: RepurposeRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    settings = _require_settings(user["id"])
    try:
        return repurpose_content(
            source_text=req.source_text,
            source_url=req.source_url,
            platforms=req.platforms,
            settings=settings,
            tone=req.tone,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/ai/content-plan", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_create_content_plan(
    req: ContentPlanRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    settings = _require_settings(user["id"])
    plan = generate_content_plan(
        horizon=req.horizon,
        pillars=req.pillars,
        posts_per_week=req.posts_per_week,
        settings=settings,
        focus_goal=req.focus_goal,
    )
    saved = save_content_plan(
        user_id=user["id"],
        title=plan["title"],
        horizon=req.horizon,
        pillars=plan["pillars"],
        items=plan["items"],
    )
    return {**plan, "plan_id": saved["id"]}


@app.get("/api/ai/plans", tags=["AI"])
async def api_list_plans(user: Dict[str, Any] = Depends(get_current_user)):
    return {"plans": get_content_plans(user["id"])}


@app.get("/api/ai/trends", tags=["AI"])
async def api_trends(
    count: int = Query(5, ge=1, le=10),
    user: Dict[str, Any] = Depends(get_current_user),
):
    settings = _require_settings(user["id"])
    return {"trends": suggest_niche_trends(settings=settings, user_id=user["id"], count=count)}


@app.post("/api/ai/ab-test", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_ab_test(
    req: ABTestRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    settings = _require_settings(user["id"])
    return generate_ab_variants(topic=req.topic, platform=req.platform, settings=settings, tone=req.tone)


@app.post("/api/ai/hashtags", tags=["AI"], dependencies=[Depends(limit_ai_requests)])
async def api_hashtags(
    req: HashtagResearchRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    settings = _require_settings(user["id"])
    return research_hashtags(
        topic=req.topic,
        caption=req.caption,
        platform=req.platform,
        settings=settings,
        count=req.count,
    )


# ------------------------------------------------------------------
# Posts, Versions, Comments & Bulk Operations
# ------------------------------------------------------------------
@app.get("/api/posts", tags=["Posts"])
async def api_list_posts(
    status: Optional[str] = None,
    platform: Optional[str] = None,
    search: Optional[str] = None,
    tag: Optional[str] = None,
    user: Dict[str, Any] = Depends(get_current_user),
):
    posts = get_all_posts(status=status, user_id=user["id"], platform=platform)
    if search:
        q = search.lower()
        posts = [
            p for p in posts
            if q in (p.get("topic") or "").lower()
            or q in (p.get("caption") or "").lower()
            or q in (p.get("hashtags") or "").lower()
        ]
    if tag:
        posts = [p for p in posts if tag in (p.get("tags") or [])]
    return {"posts": posts, "count": len(posts)}


@app.post("/api/posts", tags=["Posts"])
async def api_create_post(
    req: PostCreateRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    data = req.model_dump()
    post_id = create_post(data, user_id=user["id"])
    if data.get("status") == "scheduled" and data.get("scheduled_at"):
        try:
            dt = datetime.fromisoformat(data["scheduled_at"].replace("Z", "+00:00"))
            schedule_post_job(post_id, dt, user_id=user["id"], frequency=data.get("recurrence", "Once"))
        except Exception:
            pass
    add_post_to_memory(
        post_id=post_id,
        caption=data.get("caption", ""),
        topic=data.get("topic", ""),
        hashtags=data.get("hashtags", ""),
        status=data.get("status", "draft"),
        user_id=user["id"],
        platform=data.get("platform", "All Platforms"),
    )
    return {"success": True, "post_id": post_id, "post": get_post(post_id, user_id=user["id"])}


@app.get("/api/posts/{post_id}", tags=["Posts"])
async def api_get_post(post_id: int, user: Dict[str, Any] = Depends(get_current_user)):
    post = get_post(post_id, user_id=user["id"])
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    return {
        "post": post,
        "versions": get_post_versions(post_id),
        "comments": get_post_comments(post_id),
    }


@app.put("/api/posts/{post_id}", tags=["Posts"])
async def api_update_post(
    post_id: int,
    req: PostUpdateRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    updates = {k: v for k, v in req.model_dump().items() if v is not None}
    ok = update_post(post_id, updates, user_id=user["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="Post not found or nothing to update.")
    updated = get_post(post_id, user_id=user["id"])
    if updated:
        add_post_to_memory(
            post_id=post_id,
            caption=updated.get("caption", ""),
            topic=updated.get("topic", ""),
            hashtags=updated.get("hashtags", ""),
            status=updated.get("status", "draft"),
            user_id=user["id"],
            platform=updated.get("platform", "All Platforms"),
        )
    return {"success": True, "post": updated}


@app.delete("/api/posts/{post_id}", tags=["Posts"])
async def api_delete_post(post_id: int, user: Dict[str, Any] = Depends(require_editor)):
    if not delete_post(post_id, user_id=user["id"]):
        raise HTTPException(status_code=404, detail="Post not found.")
    return {"success": True}


@app.post("/api/posts/{post_id}/publish", tags=["Posts"])
async def api_publish_post(post_id: int, user: Dict[str, Any] = Depends(require_editor)):
    post = get_post(post_id, user_id=user["id"])
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    ok, mode_status, detail = dispatch_to_platform(post, attempt=1)
    if not ok:
        raise HTTPException(status_code=502, detail=detail)
    publish_post(post_id, user_id=user["id"])
    add_post_to_memory(
        post_id=post_id,
        caption=post.get("caption", ""),
        topic=post.get("topic", ""),
        hashtags=post.get("hashtags", ""),
        status="published",
        user_id=user["id"],
        platform=post.get("platform", "All Platforms"),
    )
    return {"success": True, "mode": mode_status, "detail": detail, "post": get_post(post_id, user_id=user["id"])}


@app.post("/api/posts/{post_id}/comments", tags=["Posts"])
async def api_add_comment(
    post_id: int,
    req: CommentCreateRequest,
    user: Dict[str, Any] = Depends(get_current_user),
):
    if not get_post(post_id, user_id=user["id"]):
        raise HTTPException(status_code=404, detail="Post not found.")
    comment = add_post_comment(post_id, user["id"], user["name"], req.body)
    return {"comment": comment}


@app.post("/api/posts/bulk", tags=["Posts"])
async def api_bulk_action(
    req: BulkActionRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    affected = 0
    for pid in req.post_ids:
        post = get_post(pid, user_id=user["id"])
        if not post:
            continue
        if req.action == "delete":
            if delete_post(pid, user_id=user["id"]):
                affected += 1
        elif req.action in ("approve", "review", "draft"):
            status_map = {"approve": STATUS_APPROVED, "review": STATUS_REVIEW, "draft": STATUS_DRAFT}
            if update_post(pid, {"status": status_map[req.action]}, user_id=user["id"], record_version=False):
                affected += 1
        elif req.action == "tag" and req.tag:
            tags = list(dict.fromkeys((post.get("tags") or []) + [req.tag.strip()]))
            if update_post(pid, {"tags": tags}, user_id=user["id"], record_version=False):
                affected += 1
    return {"success": True, "affected": affected}


@app.post("/api/posts/{post_id}/metrics", tags=["Analytics"])
async def api_record_metrics(
    post_id: int,
    req: MetricsCreateRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    post = get_post(post_id, user_id=user["id"])
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    saved = record_post_metrics(
        post_id=post_id,
        user_id=user["id"],
        platform=post.get("platform", "All Platforms"),
        impressions=req.impressions,
        likes=req.likes,
        comments=req.comments,
        shares=req.shares,
        clicks=req.clicks,
    )
    # Feed engagement rate back into ChromaDB RAG memory
    update_post_performance_in_memory(post_id, saved["engagement_rate"])
    return {"success": True, "metric": saved}


# ------------------------------------------------------------------
# Scheduler & Calendar
# ------------------------------------------------------------------
@app.post("/api/schedule", tags=["Scheduler"])
async def api_schedule_post(
    req: ScheduleRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    post = get_post(req.post_id, user_id=user["id"])
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    try:
        dt = datetime.fromisoformat(req.scheduled_at.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid ISO datetime string.")
    schedule_post(req.post_id, dt.isoformat(), user_id=user["id"], recurrence=req.frequency)
    job_id = schedule_post_job(
        req.post_id,
        dt,
        user_id=user["id"],
        frequency=req.frequency,
        timezone_str=req.timezone,
    )
    return {"success": True, "job_id": job_id, "post": get_post(req.post_id, user_id=user["id"])}


@app.put("/api/calendar/reschedule/{post_id}", tags=["Calendar"])
async def api_calendar_reschedule(
    post_id: int,
    scheduled_at: str = Query(...),
    user: Dict[str, Any] = Depends(require_editor),
):
    post = get_post(post_id, user_id=user["id"])
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    try:
        normalized_ts = scheduled_at.strip().replace(" ", "+").replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized_ts)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid scheduled_at format.")
    schedule_post(post_id, dt.isoformat(), user_id=user["id"], recurrence=post.get("recurrence", "Once"))
    schedule_post_job(post_id, dt, user_id=user["id"], frequency=post.get("recurrence", "Once"))
    return {"success": True, "post": get_post(post_id, user_id=user["id"])}


@app.get("/api/calendar/events", tags=["Calendar"])
async def api_calendar_events(user: Dict[str, Any] = Depends(get_current_user)):
    posts = get_scheduled_posts_for_calendar(user_id=user["id"])
    # Gap detection for next 7 days
    today = datetime.now().date()
    scheduled_days = set()
    for p in posts:
        dt_str = p.get("scheduled_at") or p.get("published_at")
        if dt_str:
            scheduled_days.add(str(dt_str)[:10])

    gaps = []
    for offset in range(7):
        day = today + timedelta(days=offset)
        iso = day.isoformat()
        if iso not in scheduled_days:
            gaps.append({"date": iso, "day_name": day.strftime("%A")})

    return {"events": posts, "gaps": gaps}


@app.get("/api/scheduler/status", tags=["Scheduler"])
async def api_scheduler_status(_: Dict[str, Any] = Depends(get_current_user)):
    return get_scheduler_status()


@app.get("/api/publish-logs", tags=["Scheduler"])
async def api_publish_logs(user: Dict[str, Any] = Depends(get_current_user)):
    return {"logs": get_publish_logs(user_id=user["id"])}


# ------------------------------------------------------------------
# Export / Import
# ------------------------------------------------------------------
@app.get("/api/export/csv", tags=["Export"])
async def api_export_csv(user: Dict[str, Any] = Depends(get_current_user)):
    posts = get_all_posts(user_id=user["id"])
    csv_data = export_posts_csv(posts)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=asmcc_content_calendar.csv"},
    )


@app.get("/api/export/pdf", tags=["Export"])
async def api_export_pdf(user: Dict[str, Any] = Depends(get_current_user)):
    posts = get_all_posts(user_id=user["id"])
    settings = get_settings(user_id=user["id"])
    brand = settings.get("brand_name", APP_NAME) if settings else APP_NAME
    pdf_bytes = export_calendar_pdf(posts, brand_name=brand)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=asmcc_content_calendar.pdf"},
    )


@app.post("/api/import/csv", tags=["Export"])
async def api_import_csv(
    file: UploadFile = File(...),
    user: Dict[str, Any] = Depends(require_editor),
):
    raw = (await file.read()).decode("utf-8", errors="replace")
    rows = parse_posts_csv(raw)
    created_ids = []
    for item in rows:
        pid = create_post(item, user_id=user["id"])
        created_ids.append(pid)
        add_post_to_memory(
            post_id=pid,
            caption=item.get("caption", ""),
            topic=item.get("topic", ""),
            hashtags=item.get("hashtags", ""),
            status=item.get("status", "draft"),
            user_id=user["id"],
            platform=item.get("platform", "LinkedIn"),
        )
    return {"success": True, "imported_count": len(created_ids), "post_ids": created_ids}


# ------------------------------------------------------------------
# Dashboard, Analytics, Notifications & Team
# ------------------------------------------------------------------
@app.get("/api/dashboard", tags=["Dashboard"])
async def api_dashboard(user: Dict[str, Any] = Depends(get_current_user)):
    return {
        "stats": get_dashboard_stats(user_id=user["id"]),
        "upcoming_post": get_upcoming_post(user_id=user["id"]),
        "recent_activity": get_recent_activity(limit=8, user_id=user["id"]),
        "scheduler": get_scheduler_status(),
        "rag": get_rag_stats(user_id=user["id"]),
        "ai_key_set": bool(resolve_api_key(get_settings(user_id=user["id"]))),
        "settings": get_settings(user_id=user["id"]),
    }


@app.get("/api/analytics", tags=["Analytics"])
async def api_analytics(user: Dict[str, Any] = Depends(get_current_user)):
    summary = get_analytics_summary(user_id=user["id"])
    posts = get_all_posts(user_id=user["id"])

    # Build 7x4 Best Times Heatmap (Mon-Sun x Morning/Midday/Evening/Night)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    buckets = ["06-11", "11-15", "15-19", "19-23"]
    heatmap = {d: {b: 0 for b in buckets} for d in days}
    for p in posts:
        dt_str = p.get("scheduled_at") or p.get("published_at") or p.get("created_at")
        if not dt_str:
            continue
        try:
            dt = datetime.fromisoformat(str(dt_str).replace("Z", "+00:00"))
            d_lbl = days[dt.weekday()]
            h = dt.hour
            b_lbl = "06-11" if h < 11 else ("11-15" if h < 15 else ("15-19" if h < 19 else "19-23"))
            score = (p.get("quality_scores") or {}).get("overall", 70)
            heatmap[d_lbl][b_lbl] = max(heatmap[d_lbl][b_lbl], int(score))
        except Exception:
            continue

    return {**summary, "heatmap": heatmap, "days": days, "buckets": buckets}


@app.get("/api/notifications", tags=["Notifications"])
async def api_notifications(user: Dict[str, Any] = Depends(get_current_user)):
    items = get_notifications(user_id=user["id"])
    unread = sum(1 for n in items if not n.get("is_read"))
    return {"notifications": items, "unread_count": unread}


@app.post("/api/notifications/read", tags=["Notifications"])
async def api_read_notifications(user: Dict[str, Any] = Depends(get_current_user)):
    mark_notifications_read(user_id=user["id"])
    return {"success": True}


@app.get("/api/team", tags=["Team"])
async def api_get_team(user: Dict[str, Any] = Depends(get_current_user)):
    return {"members": get_team_members(user["id"])}


@app.post("/api/team", tags=["Team"])
async def api_invite_team(
    req: TeamInviteRequest,
    user: Dict[str, Any] = Depends(require_editor),
):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only workspace admins can manage team roles.")
    member = add_team_member(user["id"], req.member_email, req.member_name, req.role)
    return {"member": member}


@app.delete("/api/team/{member_id}", tags=["Team"])
async def api_remove_team(member_id: int, user: Dict[str, Any] = Depends(require_editor)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only workspace admins can remove team members.")
    ok = remove_team_member(user["id"], member_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Team member not found.")
    return {"success": True}


# ------------------------------------------------------------------
# Legacy Unprefixed Endpoints (Preserved for existing callers/tests)
# ------------------------------------------------------------------
@app.get("/", tags=["Health"])
async def root():
    if WEB_DIST_DIR.exists() and (WEB_DIST_DIR / "index.html").exists():
        return FileResponse(str(WEB_DIST_DIR / "index.html"))
    return {"app": APP_NAME, "version": APP_VERSION, "status": "running"}


@app.get("/posts", tags=["Legacy"])
async def legacy_list_posts(status: Optional[str] = None):
    posts = get_all_posts(status=status)
    return {"posts": posts, "count": len(posts)}


@app.get("/topics", tags=["Legacy"])
async def legacy_topics(count: int = 5):
    return {"topics": suggest_topics(count=count)}


@app.get("/scheduler/status", tags=["Legacy"])
async def legacy_scheduler_status():
    return get_scheduler_status()


@app.get("/dashboard/stats", tags=["Legacy"])
async def legacy_dashboard_stats():
    return {
        "stats": get_dashboard_stats(),
        "upcoming_post": get_upcoming_post(),
        "recent_activity": get_recent_activity(limit=5),
        "scheduler": get_scheduler_status(),
    }


# Serve built React frontend assets when present
if WEB_DIST_DIR.exists():
    assets_dir = WEB_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="web-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        candidate = WEB_DIST_DIR / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(WEB_DIST_DIR / "index.html"))
