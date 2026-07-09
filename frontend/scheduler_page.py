"""
frontend/scheduler_page.py - Scheduler Management Page
=======================================================
View, manage, and create scheduled posts. Shows all scheduled
posts with options to reschedule, publish, or delete.
"""

import streamlit as st
from pathlib import Path
from datetime import datetime, timedelta
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import get_all_posts, publish_post, delete_post, update_post
from backend.scheduler import get_scheduler_status, schedule_post_job
from utils.helper import format_datetime, get_time_ago, truncate_text


def render_scheduler_page():
    """Render the Scheduler management page."""

    st.markdown("""
    <div class="page-header">
        <div class="page-header-icon">🗓️</div>
        <div>
            <h1 class="page-title">Scheduler</h1>
            <p class="page-subtitle">Manage your content publishing schedule</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------- Scheduler Status ----------
    status = get_scheduler_status()
    is_running = status.get("running", False)
    job_count = status.get("job_count", 0)

    status_color = "#10B981" if is_running else "#EF4444"
    status_text = "Running" if is_running else "Stopped"

    st.markdown(f"""
    <div class="scheduler-status-bar">
        <div class="scheduler-status-left">
            <span class="status-dot" style="background:{status_color}"></span>
            <span>Scheduler: <strong>{status_text}</strong></span>
            <span class="status-separator">·</span>
            <span>{job_count} active job{'s' if job_count != 1 else ''}</span>
        </div>
        <div class="scheduler-status-right">
            <span>🔄 Auto-checks every 60 seconds</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # ---------- Tabs ----------
    tab1, tab2, tab3 = st.tabs(["📅 Scheduled Posts", "📝 Drafts", "⚡ Quick Schedule"])

    with tab1:
        _render_scheduled_posts()

    with tab2:
        _render_draft_posts()

    with tab3:
        _render_quick_schedule()


def _render_scheduled_posts():
    """Render list of currently scheduled posts."""
    posts = get_all_posts(status="scheduled")

    if not posts:
        st.markdown("""
        <div class="empty-state">
            <div class="empty-icon">📭</div>
            <div class="empty-title">No scheduled posts</div>
            <div class="empty-subtitle">Create content and schedule it to see it here</div>
        </div>
        """, unsafe_allow_html=True)
        return

    st.markdown(f"**{len(posts)} post{'s' if len(posts) > 1 else ''} scheduled**")

    for post in posts:
        _render_post_card(post, allow_reschedule=True)


def _render_draft_posts():
    """Render list of draft posts with scheduling options."""
    posts = get_all_posts(status="draft")

    if not posts:
        st.markdown("""
        <div class="empty-state">
            <div class="empty-icon">📝</div>
            <div class="empty-title">No drafts</div>
            <div class="empty-subtitle">Save posts as drafts while creating content</div>
        </div>
        """, unsafe_allow_html=True)
        return

    st.markdown(f"**{len(posts)} draft{'s' if len(posts) > 1 else ''}**")

    for post in posts:
        _render_post_card(post, allow_reschedule=False)


def _render_post_card(post: dict, allow_reschedule: bool = True):
    """Render a single post card in the scheduler view."""
    post_id = post["id"]
    topic = post.get("topic", "Untitled")
    caption_preview = truncate_text(post.get("caption", ""), 120)
    scheduled_time = format_datetime(post.get("scheduled_at")) if post.get("scheduled_at") else "—"
    platform = post.get("platform", "All Platforms")
    status = post.get("status", "draft")

    status_class = f"status-{status}"
    status_text = status.capitalize()

    with st.expander(f"📌 {topic} — {scheduled_time}", expanded=False):
        col_main, col_actions = st.columns([3, 1])

        with col_main:
            st.markdown(f"""
            <div class="post-card-content">
                <div class="post-caption-preview">{caption_preview}</div>
                <div class="post-meta">
                    <span class="status-badge {status_class}">{status_text}</span>
                    <span>🌐 {platform}</span>
                    <span>🕐 {scheduled_time}</span>
                </div>
                <div class="post-hashtags-preview">{post.get('hashtags', '')[:80]}...</div>
            </div>
            """, unsafe_allow_html=True)

        with col_actions:
            # Publish Now
            if st.button("✅ Publish", key=f"pub_{post_id}", use_container_width=True):
                from backend.rag import add_post_to_memory
                publish_post(post_id)
                add_post_to_memory(
                    post_id, post.get("caption", ""),
                    topic, post.get("hashtags", ""), "published"
                )
                st.success("Published!")
                st.rerun()

            # Edit
            if st.button("✏️ Edit", key=f"edit_{post_id}", use_container_width=True):
                st.session_state["edit_post_id"] = post_id
                st.session_state["current_page"] = "Create Content"
                st.rerun()

            # Delete
            if st.button("🗑️ Delete", key=f"del_{post_id}", use_container_width=True):
                delete_post(post_id)
                st.warning("Post deleted.")
                st.rerun()

        # Reschedule form (inline)
        if allow_reschedule or status == "draft":
            with st.expander("🗓️ Schedule / Reschedule", expanded=False):
                r_col1, r_col2 = st.columns(2)
                with r_col1:
                    new_date = st.date_input(
                        "New Date",
                        value=datetime.now().date() + timedelta(days=1),
                        key=f"rdate_{post_id}",
                        min_value=datetime.now().date()
                    )
                with r_col2:
                    new_time = st.time_input(
                        "New Time",
                        value=datetime.strptime("09:00", "%H:%M").time(),
                        key=f"rtime_{post_id}"
                    )

                if st.button("Confirm Schedule", key=f"rsched_{post_id}", type="primary"):
                    new_dt = datetime.combine(new_date, new_time)
                    update_post(post_id, {
                        "status": "scheduled",
                        "scheduled_at": new_dt.isoformat()
                    })
                    schedule_post_job(post_id, new_dt)
                    st.success(f"✅ Scheduled for {new_dt.strftime('%b %d at %I:%M %p')}")
                    st.rerun()


def _render_quick_schedule():
    """Render quick scheduling form for new topic + auto-generate."""
    st.markdown('<h3 class="section-heading">⚡ Quick Generate & Schedule</h3>', unsafe_allow_html=True)
    st.markdown(
        "Enter a topic and schedule date — the AI will generate content and schedule it automatically.",
        unsafe_allow_html=False
    )

    from config import GEMINI_API_KEY
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        st.error("❌ Configure Gemini API key in Settings first.")
        return

    with st.form("quick_schedule_form"):
        topic = st.text_input(
            "Topic *",
            placeholder="e.g. 5 ways AI is changing content marketing"
        )
        col1, col2 = st.columns(2)
        with col1:
            sched_date = st.date_input(
                "Schedule Date",
                value=datetime.now().date() + timedelta(days=1),
                min_value=datetime.now().date()
            )
        with col2:
            sched_time = st.time_input(
                "Schedule Time",
                value=datetime.strptime("09:00", "%H:%M").time()
            )

        submitted = st.form_submit_button("⚡ Generate & Schedule", type="primary", use_container_width=True)

        if submitted and topic.strip():
            with st.spinner("🤖 Generating AI content..."):
                try:
                    from backend.generator import generate_post
                    from backend.database import create_post
                    from backend.rag import add_post_to_memory
                    settings = __import__('backend.database', fromlist=['get_settings']).get_settings()

                    post_data_gen = generate_post(topic.strip())
                    scheduled_dt = datetime.combine(sched_date, sched_time)

                    post_id = create_post({
                        "caption": post_data_gen.get("caption"),
                        "hashtags": post_data_gen.get("hashtags"),
                        "call_to_action": post_data_gen.get("call_to_action"),
                        "image_prompt": post_data_gen.get("image_prompt"),
                        "emojis": post_data_gen.get("emojis"),
                        "platform": settings.get("platform", "All Platforms") if settings else "All Platforms",
                        "status": "scheduled",
                        "topic": topic.strip(),
                        "rag_context": post_data_gen.get("rag_context", ""),
                        "scheduled_at": scheduled_dt.isoformat()
                    })

                    schedule_post_job(post_id, scheduled_dt)
                    add_post_to_memory(
                        post_id, post_data_gen.get("caption", ""),
                        topic.strip(), post_data_gen.get("hashtags", ""), "scheduled"
                    )

                    st.success(f"✅ Post generated and scheduled for {scheduled_dt.strftime('%b %d, %Y at %I:%M %p')}!")
                    st.rerun()

                except Exception as e:
                    st.error(f"❌ Failed: {str(e)}")
