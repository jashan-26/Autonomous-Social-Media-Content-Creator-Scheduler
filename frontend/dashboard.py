"""
frontend/dashboard.py - Dashboard Page
=======================================
Displays overview stats, upcoming posts, recent activity,
and AI status indicators.
"""

import streamlit as st
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import (
    get_dashboard_stats, get_upcoming_post,
    get_recent_activity, get_settings
)
from backend.scheduler import get_scheduler_status
from backend.rag import get_rag_stats
from utils.helper import format_datetime, get_time_ago, get_status_emoji, truncate_text


def render_metric_card(label: str, value: str, icon: str, color: str, delta: str = ""):
    """Render a styled metric stat card using st.html for correct nested div rendering."""
    delta_html = f'<div class="metric-delta">{delta}</div>' if delta else ""
    st.html(f"""
    <div class="metric-card" style="border-left: 4px solid {color}; background: linear-gradient(145deg, #13131F 0%, #1A1A2E 100%); border: 1px solid rgba(124,58,237,0.15); border-left: 4px solid {color}; border-radius: 14px; padding: 18px 20px; display: flex; align-items: center; gap: 16px; box-shadow: 0 4px 24px rgba(0,0,0,0.3); margin-bottom: 4px;">
        <div style="font-size:28px;">{icon}</div>
        <div>
            <div style="font-size:28px; font-weight:800; color:#F1F0FF; line-height:1;">{value}</div>
            <div style="font-size:11px; color:#6B7280; margin-top:3px; font-weight:500; text-transform:uppercase; letter-spacing:0.5px;">{label}</div>
            {delta_html}
        </div>
    </div>
    """)


def render_dashboard_page():
    """Render the full Dashboard page."""

    settings = get_settings()
    brand_name = settings.get("brand_name", "Your Brand") if settings else "Your Brand"

    # ---------- Page Header ----------
    st.markdown(f"""
    <div class="page-header">
        <div class="page-header-icon">🏠</div>
        <div>
            <h1 class="page-title">Dashboard</h1>
            <p class="page-subtitle">Welcome back! Here's your content overview for <strong>{brand_name}</strong></p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------- Stats Row ----------
    stats = get_dashboard_stats()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card(
            "Total Posts", str(stats["total"]),
            "📊", "#7C3AED"
        )
    with col2:
        render_metric_card(
            "Scheduled", str(stats["scheduled"]),
            "🗓️", "#3B82F6"
        )
    with col3:
        render_metric_card(
            "Published", str(stats["published"]),
            "✅", "#10B981"
        )
    with col4:
        render_metric_card(
            "Drafts", str(stats["drafts"]),
            "📝", "#F59E0B"
        )

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)

    # ---------- Main Content Row ----------
    left_col, right_col = st.columns([3, 2])

    with left_col:
        # Upcoming Post Card
        st.markdown('<h2 class="section-heading">⏰ Upcoming Post</h2>', unsafe_allow_html=True)
        upcoming = get_upcoming_post()

        if upcoming:
            scheduled_time = format_datetime(upcoming.get("scheduled_at"))
            caption_preview = truncate_text(upcoming.get("caption", ""), 200)
            topic = upcoming.get("topic", "Untitled")

            st.markdown(f"""
            <div class="upcoming-post-card">
                <div class="upcoming-header">
                    <span class="upcoming-topic">📌 {topic}</span>
                    <span class="upcoming-time">🕐 {scheduled_time}</span>
                </div>
                <div class="upcoming-caption">{caption_preview}</div>
                <div class="upcoming-hashtags">{upcoming.get('hashtags', '')[:100]}</div>
                <div class="upcoming-footer">
                    <span class="status-badge status-scheduled">🗓️ Scheduled</span>
                    <span class="upcoming-platform">🌐 {upcoming.get('platform', 'All Platforms')}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Quick actions
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if st.button("✏️ Edit", key="dash_edit_upcoming", use_container_width=True):
                    st.session_state["edit_post_id"] = upcoming["id"]
                    st.session_state["current_page"] = "Create Content"
                    st.rerun()
            with col_b:
                if st.button("✅ Publish Now", key="dash_publish_upcoming", use_container_width=True):
                    from backend.database import publish_post
                    from backend.rag import add_post_to_memory
                    publish_post(upcoming["id"])
                    add_post_to_memory(
                        upcoming["id"],
                        upcoming.get("caption", ""),
                        upcoming.get("topic", ""),
                        upcoming.get("hashtags", ""),
                        "published"
                    )
                    st.success("✅ Post published!")
                    st.rerun()
            with col_c:
                if st.button("🗑️ Delete", key="dash_delete_upcoming", use_container_width=True):
                    from backend.database import delete_post
                    delete_post(upcoming["id"])
                    st.warning("Post deleted.")
                    st.rerun()
        else:
            st.html("""
            <div style="text-align:center; padding:40px 20px; background:#13131F; border:1px dashed rgba(255,255,255,0.07); border-radius:14px;">
                <div style="font-size:48px; margin-bottom:12px;">📭</div>
                <div style="font-size:18px; font-weight:700; color:#F1F0FF; margin-bottom:6px;">No scheduled posts</div>
                <div style="font-size:14px; color:#6B7280;">Generate your first AI post to get started!</div>
            </div>
            """)
            if st.button("✨ Generate First Post", use_container_width=True, type="primary"):
                st.session_state["current_page"] = "Create Content"
                st.rerun()

        # Recent Activity
        st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
        st.markdown('<h2 class="section-heading">📋 Recent Activity</h2>', unsafe_allow_html=True)
        activity = get_recent_activity(limit=8)

        if activity:
            for item in activity:
                emoji = get_status_emoji(item.get("status", "draft"))
                time_ago = get_time_ago(item.get("created_at"))
                topic = truncate_text(item.get("topic", "Untitled"), 50)
                status = item.get("status", "draft").capitalize()

                st.html(f"""
                <div style="display:flex; align-items:center; gap:12px; padding:10px 14px; border-radius:8px; border:1px solid rgba(255,255,255,0.07); margin-bottom:6px; background:#13131F;">
                    <span style="font-size:18px; flex-shrink:0;">{emoji}</span>
                    <div>
                        <span style="font-size:13px; font-weight:600; color:#F1F0FF; display:block;">{topic}</span>
                        <span style="font-size:11px; color:#6B7280; margin-top:1px; display:block;">{status} · {time_ago}</span>
                    </div>
                </div>
                """)
        else:
            st.html("""
            <div style="padding:20px; text-align:center; font-size:13px; color:#6B7280;">
                No activity yet — generate your first post!
            </div>
            """)

    with right_col:
        # AI Status Panel
        st.markdown('<h2 class="section-heading">🤖 AI Status</h2>', unsafe_allow_html=True)
        scheduler_status = get_scheduler_status()
        rag_stats = get_rag_stats()

        from config import GEMINI_API_KEY
        api_ok = bool(GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here")
        scheduler_ok = scheduler_status.get("running", False)

        # Status indicators using native Streamlit
        api_color = "#10B981" if api_ok else "#EF4444"
        api_text = "🟢 Online" if api_ok else "🔴 Offline"
        sched_color = "#10B981" if scheduler_ok else "#EF4444"
        sched_text = "🟢 Online" if scheduler_ok else "🔴 Offline"
        job_count = scheduler_status.get('job_count', 0)
        rag_count = rag_stats.get('posts_in_memory', 0)

        st.html(f"""
        <div style="background:linear-gradient(145deg,#13131F 0%,#1A1A2E 100%); border:1px solid rgba(124,58,237,0.15); border-radius:14px; padding:16px; box-shadow:0 4px 24px rgba(0,0,0,0.3);">
            <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px; color:#9CA3AF;">
                <span>Gemini AI</span>
                <span style="background:{'rgba(16,185,129,0.15)' if api_ok else 'rgba(239,68,68,0.15)'}; color:{api_color}; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:600; border:1px solid {api_color}33;">{api_text}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px; color:#9CA3AF;">
                <span>Scheduler</span>
                <span style="background:{'rgba(16,185,129,0.15)' if scheduler_ok else 'rgba(239,68,68,0.15)'}; color:{sched_color}; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:600; border:1px solid {sched_color}33;">{sched_text} · {job_count} jobs</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; padding:8px 0; font-size:13px; color:#9CA3AF;">
                <span>🧠 RAG Memory</span>
                <span style="background:rgba(16,185,129,0.15); color:#10B981; padding:3px 10px; border-radius:20px; font-size:11px; font-weight:600; border:1px solid rgba(16,185,129,0.3);">{rag_count} posts</span>
            </div>
        </div>
        """)

        # Brand Settings Preview
        st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
        st.markdown('<h2 class="section-heading">🏢 Brand Overview</h2>', unsafe_allow_html=True)

        if settings:
            st.html(f"""
            <div style="background:linear-gradient(145deg,#13131F 0%,#1A1A2E 100%); border:1px solid rgba(124,58,237,0.15); border-radius:14px; padding:16px;">
                <div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px;"><span style="color:#6B7280;">Brand</span><span style="color:#F1F0FF; font-weight:500;">{settings.get('brand_name', '—')}</span></div>
                <div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px;"><span style="color:#6B7280;">Niche</span><span style="color:#F1F0FF; font-weight:500;">{settings.get('business_niche', '—')}</span></div>
                <div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px;"><span style="color:#6B7280;">Tone</span><span style="color:#F1F0FF; font-weight:500;">{settings.get('writing_tone', '—')}</span></div>
                <div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid rgba(255,255,255,0.07); font-size:13px;"><span style="color:#6B7280;">Platform</span><span style="color:#F1F0FF; font-weight:500;">{settings.get('platform', '—')}</span></div>
                <div style="display:flex; justify-content:space-between; padding:6px 0; font-size:13px;"><span style="color:#6B7280;">Frequency</span><span style="color:#F1F0FF; font-weight:500;">{settings.get('posting_frequency', '—')}</span></div>
            </div>
            """)
        else:
            st.info("Complete onboarding in Settings to see your brand overview.")

        # Quick Actions
        st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
        st.markdown('<h2 class="section-heading">⚡ Quick Actions</h2>', unsafe_allow_html=True)

        if st.button("✨ Generate New Post", use_container_width=True, type="primary", key="dash_generate"):
            st.session_state["current_page"] = "Create Content"
            st.rerun()

        if st.button("📅 View Calendar", use_container_width=True, key="dash_calendar"):
            st.session_state["current_page"] = "Calendar"
            st.rerun()

        if st.button("📖 Post History", use_container_width=True, key="dash_history"):
            st.session_state["current_page"] = "History"
            st.rerun()

        if st.button("⚙️ Settings", use_container_width=True, key="dash_settings"):
            st.session_state["current_page"] = "Settings"
            st.rerun()
