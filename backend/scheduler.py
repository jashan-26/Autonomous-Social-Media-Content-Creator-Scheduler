"""
backend/scheduler.py - Reliable Timezone-Aware Scheduler & Retry Queue
======================================================================
Runs APScheduler backed by the SQLite `schedules` queue so scheduled jobs
survive restarts, handle timezone-aware datetimes, retry with exponential
backoff on failure, track publish logs/notifications, and advance recurring posts.
"""

import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import SCHEDULER_CHECK_INTERVAL, SCHEDULER_MAX_RETRIES, SCHEDULER_TIMEZONE
from backend.core.logging_config import get_logger

logger = get_logger("scheduler")

_scheduler = None
_scheduler_lock = threading.Lock()
_publish_guard_lock = threading.Lock()


def _parse_aware_dt(dt_str: str, tz_name: str = SCHEDULER_TIMEZONE) -> datetime:
    """Parse an ISO string into a timezone-aware UTC datetime."""
    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        try:
            dt = dt.replace(tzinfo=ZoneInfo(tz_name))
        except Exception:
            dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_scheduler():
    """Get or create the global APScheduler instance (singleton)."""
    global _scheduler
    with _scheduler_lock:
        if _scheduler is None:
            from apscheduler.executors.pool import ThreadPoolExecutor
            from apscheduler.schedulers.background import BackgroundScheduler

            _scheduler = BackgroundScheduler(
                executors={"default": ThreadPoolExecutor(max_workers=2)},
                job_defaults={
                    "coalesce": True,
                    "max_instances": 1,
                    "misfire_grace_time": 300,
                },
                timezone=SCHEDULER_TIMEZONE,
            )
        return _scheduler


def start_scheduler() -> None:
    """Start the background scheduler and rehydrate pending DB schedules."""
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()
        if not scheduler.get_job("publish_checker"):
            scheduler.add_job(
                func=check_and_publish_posts,
                trigger="interval",
                seconds=SCHEDULER_CHECK_INTERVAL,
                id="publish_checker",
                name="Auto-Publish Queue Poller",
                replace_existing=True,
            )
        rehydrate_scheduled_jobs()
        logger.info("Background scheduler started (poll interval=%ss).", SCHEDULER_CHECK_INTERVAL)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("Scheduler stopped.")


def rehydrate_scheduled_jobs() -> int:
    """Ensure every scheduled post in SQLite has a matching queue entry."""
    from backend.database import get_all_posts, upsert_schedule_record

    scheduled_posts = get_all_posts(status="scheduled")
    count = 0
    for p in scheduled_posts:
        if p.get("scheduled_at"):
            upsert_schedule_record(
                post_id=p["id"],
                user_id=p.get("user_id"),
                scheduled_at=p["scheduled_at"],
                frequency=p.get("recurrence", "Once"),
                timezone_str=SCHEDULER_TIMEZONE,
                job_id=f"publish_post_{p['id']}",
                status="pending",
            )
            count += 1
    return count


def _advance_recurrence_if_needed(post: Dict[str, Any], frequency: str) -> None:
    """If post is recurring (Daily/Weekly/Monthly), clone next scheduled occurrence."""
    if frequency not in ("Daily", "Weekly", "Monthly"):
        return
    from backend.database import create_post, upsert_schedule_record

    delta = timedelta(days=1) if frequency == "Daily" else (
        timedelta(weeks=1) if frequency == "Weekly" else timedelta(days=30)
    )
    try:
        base_dt = _parse_aware_dt(post["scheduled_at"]) if post.get("scheduled_at") else datetime.now(timezone.utc)
    except Exception:
        base_dt = datetime.now(timezone.utc)

    next_dt = (base_dt + delta).isoformat()
    new_id = create_post(
        {
            "caption": post.get("caption", ""),
            "alternative_captions": post.get("alternative_captions", []),
            "hashtags": post.get("hashtags", ""),
            "call_to_action": post.get("call_to_action", ""),
            "image_prompt": post.get("image_prompt", ""),
            "image_url": post.get("image_url", ""),
            "alt_text": post.get("alt_text", ""),
            "emojis": post.get("emojis", ""),
            "platform": post.get("platform", "All Platforms"),
            "status": "scheduled",
            "topic": post.get("topic", "Recurring Post"),
            "recurrence": frequency,
            "scheduled_at": next_dt,
            "tags": post.get("tags", []),
        },
        user_id=post.get("user_id"),
    )
    upsert_schedule_record(
        post_id=new_id,
        user_id=post.get("user_id"),
        scheduled_at=next_dt,
        frequency=frequency,
        job_id=f"publish_post_{new_id}",
        status="pending",
    )
    logger.info("Scheduled next %s recurrence post #%s for %s", frequency, new_id, next_dt)


def _execute_publish_with_retry(post: Dict[str, Any], retry_count: int = 0, frequency: str = "Once") -> bool:
    """Publish a post via publisher service; on failure schedule exponential backoff retry."""
    from backend.database import (
        add_notification,
        get_post,
        mark_post_failed,
        publish_post,
        update_post,
        update_schedule_status,
    )
    from backend.rag import add_post_to_memory
    from backend.services.publisher import dispatch_to_platform

    post_id = post["id"]
    with _publish_guard_lock:
        fresh = get_post(post_id)
        if not fresh or fresh.get("status") != "scheduled":
            return False

        attempt = retry_count + 1
        ok, _, detail = dispatch_to_platform(fresh, attempt=attempt)

        if ok:
            publish_post(post_id)
            update_schedule_status(post_id, "completed", retry_count=retry_count)
            add_post_to_memory(
                post_id=post_id,
                caption=fresh.get("caption", ""),
                topic=fresh.get("topic", ""),
                hashtags=fresh.get("hashtags", ""),
                status="published",
                user_id=fresh.get("user_id"),
                platform=fresh.get("platform", "All Platforms"),
            )
            _advance_recurrence_if_needed(fresh, frequency)
            return True

        # Failure handling with exponential backoff (1m, 4m, 9m)
        next_retries = retry_count + 1
        if next_retries <= SCHEDULER_MAX_RETRIES:
            backoff_mins = next_retries ** 2
            next_retry = (datetime.now(timezone.utc) + timedelta(minutes=backoff_mins)).isoformat()
            update_post(post_id, {"retry_count": next_retries, "last_error": detail}, record_version=False)
            update_schedule_status(
                post_id,
                status="retry",
                retry_count=next_retries,
                next_retry_at=next_retry,
                last_error=detail,
            )
            logger.warning("Post #%s publish failed (attempt %d); retry in %dm.", post_id, attempt, backoff_mins)
        else:
            mark_post_failed(post_id, detail, next_retries)
            update_schedule_status(post_id, status="failed", retry_count=next_retries, last_error=detail)
            add_notification(
                fresh.get("user_id"),
                "Publishing failed",
                f"Post \"{fresh.get('topic', 'Untitled')}\" failed after {SCHEDULER_MAX_RETRIES} retries: {detail}",
                kind="failed",
                post_id=post_id,
            )
            logger.error("Post #%s permanently marked failed: %s", post_id, detail)
        return False


def check_and_publish_posts() -> int:
    """Poll due pending/retry schedules and execute timezone-aware publishing."""
    from backend.database import get_all_posts, get_pending_schedules, get_post

    now_utc = datetime.now(timezone.utc)
    published_count = 0

    # 1. Check persisted schedule queue
    queue_items = get_pending_schedules()
    handled_post_ids: set[int] = set()
    for item in queue_items:
        post_id = item["post_id"]
        if item.get("post_status") != "scheduled":
            continue
        tz_name = item.get("timezone") or SCHEDULER_TIMEZONE
        due_str = item.get("next_retry_at") if item.get("status") == "retry" else item.get("scheduled_at")
        if not due_str:
            continue
        try:
            due_utc = _parse_aware_dt(due_str, tz_name)
        except Exception:
            continue
        if due_utc <= now_utc:
            post = get_post(post_id)
            if post:
                handled_post_ids.add(post_id)
                if _execute_publish_with_retry(
                    post,
                    retry_count=int(item.get("retry_count") or 0),
                    frequency=item.get("frequency") or post.get("recurrence") or "Once",
                ):
                    published_count += 1

    # 2. Safety sweep for any scheduled posts without a queue row
    for post in get_all_posts(status="scheduled"):
        if post["id"] in handled_post_ids or not post.get("scheduled_at"):
            continue
        try:
            due_utc = _parse_aware_dt(post["scheduled_at"], SCHEDULER_TIMEZONE)
        except Exception:
            continue
        if due_utc <= now_utc:
            if _execute_publish_with_retry(post, retry_count=int(post.get("retry_count") or 0), frequency=post.get("recurrence") or "Once"):
                published_count += 1

    return published_count


def schedule_post_job(
    post_id: int,
    scheduled_at: datetime,
    user_id: Optional[int] = None,
    frequency: str = "Once",
    timezone_str: str = SCHEDULER_TIMEZONE,
) -> str:
    """Persist schedule in SQLite queue and register one-off APScheduler job."""
    from backend.database import upsert_schedule_record

    scheduler = get_scheduler()
    if not scheduler.running:
        start_scheduler()

    aware_dt = scheduled_at
    if aware_dt.tzinfo is None:
        try:
            aware_dt = aware_dt.replace(tzinfo=ZoneInfo(timezone_str))
        except Exception:
            aware_dt = aware_dt.replace(tzinfo=timezone.utc)

    job_id = f"publish_post_{post_id}"
    upsert_schedule_record(
        post_id=post_id,
        user_id=user_id,
        scheduled_at=aware_dt.isoformat(),
        frequency=frequency,
        timezone_str=timezone_str,
        job_id=job_id,
        status="pending",
    )

    scheduler.add_job(
        func=_publish_single_post,
        trigger="date",
        run_date=aware_dt,
        args=[post_id, frequency],
        id=job_id,
        name=f"Publish Post #{post_id}",
        replace_existing=True,
        misfire_grace_time=300,
    )
    logger.info("Scheduled job %s for %s (%s)", job_id, aware_dt.isoformat(), frequency)
    return job_id


def _publish_single_post(post_id: int, frequency: str = "Once") -> None:
    from backend.database import get_post
    post = get_post(post_id)
    if post and post.get("status") == "scheduled":
        _execute_publish_with_retry(post, retry_count=int(post.get("retry_count") or 0), frequency=frequency)


def cancel_job(job_id: str) -> bool:
    scheduler = get_scheduler()
    try:
        scheduler.remove_job(job_id)
        return True
    except Exception:
        return False


def get_scheduler_status() -> dict:
    scheduler = get_scheduler()
    if not scheduler.running:
        return {"running": False, "jobs": [], "job_count": 0}
    jobs = [
        {
            "id": j.id,
            "name": j.name,
            "next_run": str(j.next_run_time) if j.next_run_time else "N/A",
        }
        for j in scheduler.get_jobs()
    ]
    return {
        "running": scheduler.running,
        "timezone": SCHEDULER_TIMEZONE,
        "jobs": jobs,
        "job_count": len(jobs),
    }
