"""
frontend/history.py - Post History Page
========================================
Shows all published posts with search, filter, and full post view.
"""

import streamlit as st
from pathlib import Path
from datetime import datetime
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import get_all_posts, delete_post
from utils.helper import format_datetime, truncate_text, count_words, count_hashtags


def render_history_page():
    """Render the Post History page."""

    st.markdown("""
    <div class="page-header">
        <div class="page-header-icon">📖</div>
        <div>
            <h1 class="page-title">Post History</h1>
            <p class="page-subtitle">View and manage all your published content</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ---------- Filters ----------
    filter_col1, filter_col2, filter_col3 = st.columns([2, 1, 1])

    with filter_col1:
        search_query = st.text_input(
            "🔍 Search posts",
            placeholder="Search by topic, caption, or hashtag...",
            label_visibility="collapsed"
        )
    with filter_col2:
        status_filter = st.selectbox(
            "Status",
            options=["All", "Published", "Scheduled", "Draft"],
            label_visibility="collapsed"
        )
    with filter_col3:
        sort_order = st.selectbox(
            "Sort",
            options=["Newest First", "Oldest First"],
            label_visibility="collapsed"
        )

    # ---------- Fetch Posts ----------
    status_map = {
        "All": None,
        "Published": "published",
        "Scheduled": "scheduled",
        "Draft": "draft"
    }
    posts = get_all_posts(status=status_map.get(status_filter))

    # Apply search filter
    if search_query:
        q = search_query.lower()
        posts = [
            p for p in posts
            if q in (p.get("topic") or "").lower()
            or q in (p.get("caption") or "").lower()
            or q in (p.get("hashtags") or "").lower()
        ]

    # Apply sort
    if sort_order == "Oldest First":
        posts = list(reversed(posts))

    # ---------- Stats Bar ----------
    st.markdown(f"""
    <div class="history-stats-bar">
        <span>📊 Showing <strong>{len(posts)}</strong> post{'s' if len(posts) != 1 else ''}</span>
    </div>
    """, unsafe_allow_html=True)

    if not posts:
        st.markdown("""
        <div class="empty-state">
            <div class="empty-icon">📭</div>
            <div class="empty-title">No posts found</div>
            <div class="empty-subtitle">Create and publish content to see it here</div>
        </div>
        """, unsafe_allow_html=True)
        return

    # ---------- Posts Grid ----------
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    for post in posts:
        _render_history_post_card(post)


def _render_history_post_card(post: dict):
    """Render a full post card in the history view."""
    post_id = post["id"]
    topic = post.get("topic", "Untitled")
    status = post.get("status", "draft")
    caption = post.get("caption", "")
    hashtags = post.get("hashtags", "")
    cta = post.get("call_to_action", "")
    emojis = post.get("emojis", "")
    image_prompt = post.get("image_prompt", "")
    platform = post.get("platform", "All Platforms")

    created_at = format_datetime(post.get("created_at"))
    published_at = format_datetime(post.get("published_at")) if post.get("published_at") else None
    scheduled_at = format_datetime(post.get("scheduled_at")) if post.get("scheduled_at") else None

    status_class = f"status-{status}"
    word_count = count_words(caption)
    tag_count = count_hashtags(hashtags)

    with st.expander(f"{'✅' if status == 'published' else '🗓️' if status == 'scheduled' else '📝'} {topic}", expanded=False):

        # Top meta row
        st.markdown(f"""
        <div class="history-post-meta">
            <span class="status-badge {status_class}">{status.capitalize()}</span>
            <span>🌐 {platform}</span>
            <span>📅 Created: {created_at}</span>
            {f'<span>✅ Published: {published_at}</span>' if published_at else ''}
            {f'<span>🕐 Scheduled: {scheduled_at}</span>' if scheduled_at else ''}
            <span>📊 {word_count} words · {tag_count} tags</span>
        </div>
        """, unsafe_allow_html=True)

        # Post content columns
        content_col, meta_col = st.columns([3, 1])

        with content_col:
            # Caption
            st.markdown("**📝 Caption**")
            st.markdown(f"""
            <div class="history-caption-box">{caption}</div>
            """, unsafe_allow_html=True)

            # Hashtags
            if hashtags:
                st.markdown("**🏷️ Hashtags**")
                st.markdown(f"""
                <div class="history-hashtags-box">{hashtags}</div>
                """, unsafe_allow_html=True)

            # CTA
            if cta:
                st.markdown(f"**🎯 CTA:** {cta}")

        with meta_col:
            # Emojis
            if emojis:
                st.markdown("**😊 Emojis**")
                st.markdown(f"""
                <div class="emojis-display">{emojis}</div>
                """, unsafe_allow_html=True)

            # Image Prompt
            if image_prompt:
                st.markdown("**🖼️ Image Prompt**")
                st.markdown(f"""
                <div class="image-prompt-box">{truncate_text(image_prompt, 150)}</div>
                """, unsafe_allow_html=True)

        # Action Buttons
        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        act1, act2, act3, act4 = st.columns(4)

        with act1:
            if st.button("✏️ Edit", key=f"hist_edit_{post_id}", use_container_width=True):
                st.session_state["edit_post_id"] = post_id
                st.session_state["current_page"] = "Create Content"
                st.rerun()

        with act2:
            if status != "published":
                if st.button("✅ Publish", key=f"hist_pub_{post_id}", use_container_width=True):
                    from backend.database import publish_post
                    from backend.rag import add_post_to_memory
                    publish_post(post_id)
                    add_post_to_memory(post_id, caption, topic, hashtags, "published")
                    st.success("Published!")
                    st.rerun()

        with act3:
            # Copy caption to clipboard via text area trick
            if st.button("📋 Copy", key=f"hist_copy_{post_id}", use_container_width=True):
                st.session_state[f"show_copy_{post_id}"] = True

            if st.session_state.get(f"show_copy_{post_id}"):
                full_post = f"{emojis} {caption}\n\n{cta}\n\n{hashtags}"
                st.text_area(
                    "Copy this:",
                    value=full_post,
                    key=f"copy_ta_{post_id}",
                    height=120
                )

        with act4:
            if st.button("🗑️ Delete", key=f"hist_del_{post_id}", use_container_width=True):
                delete_post(post_id)
                st.warning("Post deleted.")
                st.rerun()
