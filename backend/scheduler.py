"""
backend/scheduler.py - APScheduler-based Background Scheduler
=============================================================
Manages scheduled post publishing and autonomous content generation.
Runs as a background thread within the Streamlit application.
"""

import threading
from datetime import datetime
from typing import Optional
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config import SCHEDULER_TIMEZONE

# ------------------------------------------------------------------
# Singleton Scheduler Instance
# ------------------------------------------------------------------
_scheduler = None
_scheduler_lock = threading.Lock()


def get_scheduler():
    """Get or create the global APScheduler instance (singleton)."""
    global _scheduler

    with _scheduler_lock:
        if _scheduler is None:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.executors.pool import ThreadPoolExecutor

            executors = {"default": ThreadPoolExecutor(max_workers=2)}
            job_defaults = {
                "coalesce": True,       # Run once even if many fires missed
                "max_instances": 1,     # Only one instance at a time
                "misfire_grace_time": 300  # 5 min grace period for late jobs
            }

            _scheduler = BackgroundScheduler(
                executors=executors,
                job_defaults=job_defaults,
                timezone=SCHEDULER_TIMEZONE
            )

        return _scheduler


def start_scheduler() -> None:
    """Start the background scheduler if not already running."""
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()

        # Add recurring job: check for posts due to be published (every minute)
        if not scheduler.get_job("publish_checker"):
            scheduler.add_job(
                func=check_and_publish_posts,
                trigger="interval",
                seconds=60,
                id="publish_checker",
                name="Auto-Publish Checker",
                replace_existing=True
            )

        print("[SCHEDULER] Background scheduler started.")


def stop_scheduler() -> None:
    """Gracefully stop the scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        print("[SCHEDULER] Scheduler stopped.")


# ------------------------------------------------------------------
# Core Scheduler Jobs
# ------------------------------------------------------------------
def check_and_publish_posts() -> None:
    """
    Recurring job (every 60s): Checks for scheduled posts that are
    due and marks them as published. Then triggers auto-generation
    of the next post via the generator.
    """
    from backend.database import get_all_posts, publish_post
    from backend.rag import add_post_to_memory

    now = datetime.now()
    scheduled_posts = get_all_posts(status="scheduled")

    published_count = 0
    for post in scheduled_posts:
        scheduled_at_str = post.get("scheduled_at")
        if not scheduled_at_str:
            continue

        try:
            scheduled_at = datetime.fromisoformat(scheduled_at_str)
        except (ValueError, TypeError):
            continue

        # Check if it's time to publish
        if scheduled_at <= now:
            post_id = post["id"]
            publish_post(post_id)
            published_count += 1

            # Update RAG memory with published status
            add_post_to_memory(
                post_id=post_id,
                caption=post.get("caption", ""),
                topic=post.get("topic", ""),
                hashtags=post.get("hashtags", ""),
                status="published"
            )

            print(f"[SCHEDULER] Published post ID={post_id}")

            # Autonomously generate the next post after publishing
            try:
                from backend.generator import auto_generate_next_post
                auto_generate_next_post()
            except Exception as e:
                print(f"[SCHEDULER] Auto-generation failed: {e}")

    if published_count > 0:
        print(f"[SCHEDULER] Auto-published {published_count} post(s).")


# ------------------------------------------------------------------
# Manual Schedule Operations
# ------------------------------------------------------------------
def schedule_post_job(post_id: int, scheduled_at: datetime) -> str:
    """
    Add a one-time job to publish a specific post at a given time.

    Args:
        post_id: Database ID of the post to publish
        scheduled_at: Exact datetime to publish

    Returns:
        APScheduler job ID string
    """
    scheduler = get_scheduler()
    if not scheduler.running:
        start_scheduler()

    job_id = f"publish_post_{post_id}"

    scheduler.add_job(
        func=_publish_single_post,
        trigger="date",
        run_date=scheduled_at,
        args=[post_id],
        id=job_id,
        name=f"Publish Post #{post_id}",
        replace_existing=True,
        misfire_grace_time=300
    )

    print(f"[SCHEDULER] Job scheduled: {job_id} at {scheduled_at}")
    return job_id


def _publish_single_post(post_id: int) -> None:
    """Internal job function: publish a single post by ID."""
    from backend.database import publish_post, get_post
    from backend.rag import add_post_to_memory

    post = get_post(post_id)
    if post and post.get("status") == "scheduled":
        publish_post(post_id)

        # Update RAG memory
        add_post_to_memory(
            post_id=post_id,
            caption=post.get("caption", ""),
            topic=post.get("topic", ""),
            hashtags=post.get("hashtags", ""),
            status="published"
        )

        print(f"[SCHEDULER] Post #{post_id} published via scheduled job.")

        # Generate next post autonomously
        try:
            from backend.generator import auto_generate_next_post
            auto_generate_next_post()
        except Exception as e:
            print(f"[SCHEDULER] Auto-generation after publish failed: {e}")


def cancel_job(job_id: str) -> bool:
    """Cancel a scheduled job by its ID."""
    scheduler = get_scheduler()
    try:
        scheduler.remove_job(job_id)
        print(f"[SCHEDULER] Job {job_id} cancelled.")
        return True
    except Exception as e:
        print(f"[SCHEDULER] Could not cancel job {job_id}: {e}")
        return False


# ------------------------------------------------------------------
# Scheduler Status
# ------------------------------------------------------------------
def get_scheduler_status() -> dict:
    """Return current scheduler status and job list."""
    scheduler = get_scheduler()

    if not scheduler.running:
        return {"running": False, "jobs": [], "job_count": 0}

    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run": str(job.next_run_time) if job.next_run_time else "N/A"
        })

    return {
        "running": scheduler.running,
        "jobs": jobs,
        "job_count": len(jobs)
    }
