"""
frontend/calendar_page.py - Calendar View Page
===============================================
Displays all posts on a visual calendar using streamlit-calendar.
Color-coded by status: scheduled (blue), published (green), draft (gray).
"""

import streamlit as st
from pathlib import Path
from datetime import datetime
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import get_scheduled_posts_for_calendar, get_post
from utils.helper import truncate_text


def render_calendar_page():
    """Render the Calendar view page."""

    st.markdown("""
    <div class="page-header">
        <div class="page-header-icon">📅</div>
        <div>
            <h1 class="page-title">Content Calendar</h1>
            <p class="page-subtitle">Visual overview of your content schedule</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------- Legend ----------
    st.markdown("""
    <div class="calendar-legend">
        <div class="legend-item">
            <span class="legend-dot" style="background:#3B82F6"></span>
            <span>Scheduled</span>
        </div>
        <div class="legend-item">
            <span class="legend-dot" style="background:#10B981"></span>
            <span>Published</span>
        </div>
        <div class="legend-item">
            <span class="legend-dot" style="background:#6B7280"></span>
            <span>Draft</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------- Build Calendar Events ----------
    posts = get_scheduled_posts_for_calendar()
    events = []

    status_colors = {
        "scheduled": "#3B82F6",
        "published": "#10B981",
        "draft": "#6B7280"
    }

    for post in posts:
        status = post.get("status", "draft")
        color = status_colors.get(status, "#6B7280")

        # Use scheduled_at or published_at or created_at for date
        event_date = (
            post.get("scheduled_at") or
            post.get("published_at") or
            post.get("created_at", datetime.now().isoformat())
        )

        # Format datetime for calendar
        try:
            dt = datetime.fromisoformat(event_date)
            formatted_start = dt.strftime("%Y-%m-%dT%H:%M:%S")
            formatted_end = dt.replace(hour=min(dt.hour + 1, 23)).strftime("%Y-%m-%dT%H:%M:%S")
        except (ValueError, TypeError):
            continue

        topic = post.get("topic", "Untitled Post")
        events.append({
            "id": str(post["id"]),
            "title": f"{topic}",
            "start": formatted_start,
            "end": formatted_end,
            "color": color,
            "textColor": "#FFFFFF",
            "extendedProps": {
                "status": status,
                "post_id": post["id"]
            }
        })

    # ---------- Calendar Component ----------
    try:
        from streamlit_calendar import calendar

        calendar_options = {
            "editable": False,
            "selectable": True,
            "headerToolbar": {
                "left": "prev,next today",
                "center": "title",
                "right": "dayGridMonth,timeGridWeek,listWeek"
            },
            "initialView": "dayGridMonth",
            "height": 600,
            "navLinks": True,
            "dayMaxEvents": True,
            "eventDisplay": "block"
        }

        custom_css = """
        .fc-event {
            border-radius: 6px !important;
            font-size: 11px !important;
            padding: 2px 6px !important;
            font-weight: 500 !important;
        }
        .fc-toolbar-title {
            font-size: 1.2rem !important;
            font-weight: 700 !important;
        }
        .fc-button {
            border-radius: 6px !important;
            font-weight: 500 !important;
        }
        """

        calendar_result = calendar(
            events=events,
            options=calendar_options,
            custom_css=custom_css,
            key="content_calendar"
        )

        # ---------- Handle Click Events ----------
        if calendar_result and calendar_result.get("eventClick"):
            clicked_event = calendar_result["eventClick"].get("event", {})
            post_id = clicked_event.get("extendedProps", {}).get("post_id")

            if post_id:
                _render_post_detail_modal(post_id)

    except ImportError:
        st.warning("⚠️ streamlit-calendar not installed. Showing list view instead.")
        _render_list_fallback(posts)

    # ---------- Summary Stats ----------
    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
    scheduled_count = len([p for p in posts if p.get("status") == "scheduled"])
    published_count = len([p for p in posts if p.get("status") == "published"])

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"""
        <div class="calendar-stat-card" style="border-color: #3B82F6;">
            <div class="cal-stat-num" style="color:#3B82F6">{scheduled_count}</div>
            <div class="cal-stat-label">Scheduled</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="calendar-stat-card" style="border-color: #10B981;">
            <div class="cal-stat-num" style="color:#10B981">{published_count}</div>
            <div class="cal-stat-label">Published</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="calendar-stat-card" style="border-color: #7C3AED;">
            <div class="cal-stat-num" style="color:#7C3AED">{len(posts)}</div>
            <div class="cal-stat-label">Total Posts</div>
        </div>
        """, unsafe_allow_html=True)


def _render_post_detail_modal(post_id: int):
    """Show post details when a calendar event is clicked."""
    post = get_post(post_id)
    if not post:
        return

    st.markdown(f"""
    <div class="post-detail-modal">
        <h4>📌 {post.get('topic', 'Untitled')}</h4>
        <p class="detail-caption">{post.get('caption', '')[:300]}...</p>
        <div class="detail-meta">
            <span class="status-badge status-{post.get('status', 'draft')}">{post.get('status', '').capitalize()}</span>
            <span>🌐 {post.get('platform', 'All Platforms')}</span>
        </div>
        <div class="detail-hashtags">{post.get('hashtags', '')[:100]}</div>
    </div>
    """, unsafe_allow_html=True)


def _render_list_fallback(posts: list):
    """Fallback list view if calendar component unavailable."""
    if not posts:
        st.info("No posts to display.")
        return

    for post in posts:
        status = post.get("status", "draft")
        status_class = f"status-{status}"
        topic = post.get("topic", "Untitled")
        date_str = post.get("scheduled_at") or post.get("published_at") or post.get("created_at", "")

        try:
            dt = datetime.fromisoformat(date_str)
            date_display = dt.strftime("%b %d, %Y at %I:%M %p")
        except (ValueError, TypeError):
            date_display = "Unknown"

        st.markdown(f"""
        <div class="list-post-item">
            <div class="list-post-left">
                <span class="list-topic">{topic}</span>
                <span class="list-caption">{truncate_text(post.get('caption', ''), 100)}</span>
            </div>
            <div class="list-post-right">
                <span class="status-badge {status_class}">{status.capitalize()}</span>
                <span class="list-date">{date_display}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
