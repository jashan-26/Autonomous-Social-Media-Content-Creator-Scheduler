"""
frontend/create_post.py - AI Content Creation Page
====================================================
Allows users to generate AI content, edit it, save as draft,
schedule, or publish immediately.
"""

import streamlit as st
from pathlib import Path
from datetime import datetime, timedelta
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import (
    get_settings, create_post, update_post, get_post
)
from backend.generator import generate_post, suggest_topics
from backend.rag import add_post_to_memory
from backend.scheduler import schedule_post_job
from utils.helper import count_words, count_hashtags, get_platform_icon
from config import STATUS_DRAFT, STATUS_SCHEDULED, STATUS_PUBLISHED


def render_create_post_page():
    """Render the AI Content Creation page."""

    settings = get_settings()

    # ---------- Page Header ----------
    st.markdown("""
    <div class="page-header">
        <div class="page-header-icon">✨</div>
        <div>
            <h1 class="page-title">Create Content</h1>
            <p class="page-subtitle">Generate AI-powered social media posts with RAG memory</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if not settings:
        st.warning("⚠️ Please complete your brand settings first!")
        if st.button("Go to Settings →"):
            st.session_state["current_page"] = "Settings"
            st.rerun()
        return

    from config import GEMINI_API_KEY
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here":
        st.error(
            "❌ Gemini API key not configured. "
            "Add your key to `.env` file and restart the app."
        )
        return

    # ---------- Check if editing existing post ----------
    edit_post_id = st.session_state.get("edit_post_id")
    edit_post = get_post(edit_post_id) if edit_post_id else None

    # ------------------------------------------------------------------
    # Left column: Generation Controls | Right column: Preview
    # ------------------------------------------------------------------
    with st.container():
        st.markdown('<h3 class="panel-title">🎯 Create Content</h3>', unsafe_allow_html=True)
    
        topic = st.text_input(
            "Enter your prompt or post topic...",
            value=edit_post.get("topic", "") if edit_post else "",
            placeholder="e.g. How AI is transforming software testing",
            label_visibility="collapsed"
        )
    
        # Generate button
        generate_btn = st.button(
            "⚡ Generate with AI",
            use_container_width=True,
            type="primary",
            key="generate_btn",
            disabled=not topic.strip()
        )

    # ---------- Generation Logic ----------
    generated = None

    if generate_btn and topic.strip():
        with st.spinner(f"✨ Generating AI content for: **{topic}**..."):
            try:
                generated = generate_post(topic=topic.strip())
                st.session_state["generated_post"] = generated
                st.session_state["edit_post_id"] = None  # Clear edit mode
                st.success("✅ Content generated successfully!")
            except ValueError as e:
                st.error(f"❌ {str(e)}")
            except Exception as e:
                st.error(f"❌ Generation failed: {str(e)}")

    # Use session state if available
    if not generated:
        generated = st.session_state.get("generated_post")
        if edit_post and not generated:
            # Populate from existing post being edited
            generated = {
                "caption": edit_post.get("caption", ""),
                "alternative_captions": [edit_post.get("caption", ""), "Alternative Option"],
                "hashtags": edit_post.get("hashtags", ""),
                "call_to_action": edit_post.get("call_to_action", ""),
                "image_prompt": edit_post.get("image_prompt", ""),
                "emojis": edit_post.get("emojis", ""),
                "topic": edit_post.get("topic", topic if 'topic' in dir() else ""),
                "suggested_post_time": "09:00"
            }

    if generated:
        # SINGLE-COLUMN LINEAR OUTPUT FEED
        with st.container():
            
            # 1. 🖼️ AI-Generated Photo Visual Preview Card
            st.markdown('<h4 style="color: #A78BFA; margin-bottom: 12px; font-weight:700;">🖼️ Generated Visual Asset</h4>', unsafe_allow_html=True)
            image_prompt_val = generated.get("image_prompt", "")
            if image_prompt_val.strip():
                import urllib.parse
                encoded_prompt = urllib.parse.quote(image_prompt_val.strip() + " highly detailed, professional digital marketing graphic")
                image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=600&height=400&nologo=true&seed=42"
                
                # Show visual in a clean preview card container style
                st.image(image_url, caption=f"Prompt: {image_prompt_val}", use_container_width=True)
    
            st.markdown("<hr style='border-color: rgba(255,255,255,0.05); margin: 20px 0;'>", unsafe_allow_html=True)
    
            # 2. ⏰ AI Suggested Posting Time Suggestion Card
            suggested_time = generated.get("suggested_post_time", "09:00")
            st.markdown(f"""
            <div style="background: rgba(139, 92, 246, 0.08); border-left: 4px solid #8B5CF6; border-radius: 8px; padding: 14px 18px; margin-bottom: 24px; font-size: 14px; color: #F1F0FF;">
                ⏰ <strong>AI Recommended Posting Time</strong>: <span style="color:#A78BFA; font-weight:700; font-size: 15px;">{suggested_time}</span> (optimized for highest audience engagement)
            </div>
            """, unsafe_allow_html=True)
    
            # 3. ✏️ Edit Form (Caption, Hashtags, CTA, Emojis, Prompts) wrapped in a native container
            with st.container(border=True):
                st.markdown('<h4 style="color: var(--text-primary); margin-top: 0; margin-bottom: 16px; font-weight:700;">📝 Edit & Refine Post</h4>', unsafe_allow_html=True)
        
                # Alternative Caption Selection
                options = []
                main_cap = generated.get("caption", "")
                if main_cap:
                    options.append(main_cap)
                alt_caps = generated.get("alternative_captions", [])
                if isinstance(alt_caps, list):
                    for c in alt_caps:
                        if c and c not in options:
                            options.append(c)
                
                if len(options) > 1:
                    selected_option = st.selectbox(
                        "💡 AI Caption Suggestions (Choose style variation)",
                        options=options,
                        index=0,
                        key="caption_option_selector"
                    )
                else:
                    selected_option = main_cap
        
                # Editable inputs
                caption = st.text_area(
                    "Caption Text",
                    value=selected_option,
                    height=160,
                    key="edit_caption"
                )
        
                hashtags = st.text_area(
                    "Hashtags",
                    value=generated.get("hashtags", ""),
                    height=70,
                    key="edit_hashtags"
                )
        
                col_cta, col_em = st.columns([2, 1])
                with col_cta:
                    cta = st.text_input(
                        "Call-to-Action (CTA)",
                        value=generated.get("call_to_action", ""),
                        key="edit_cta"
                    )
                with col_em:
                    emojis = st.text_input(
                        "Suggested Emojis",
                        value=generated.get("emojis", ""),
                        key="edit_emojis"
                    )
        
                image_prompt = st.text_area(
                    "Image Generation Prompt (DALL-E / Stable Diffusion)",
                    value=generated.get("image_prompt", ""),
                    height=70,
                    key="edit_image_prompt"
                )
        
                # Word & hashtag count stats
                word_count = count_words(caption)
                tag_count = count_hashtags(hashtags)
                st.markdown(f"""
                <div class="content-stats" style="margin-top: 10px; font-size: 12px; color: var(--text-secondary);">
                    <span>📊 {word_count} words</span> | <span>🏷️ {tag_count} hashtags</span>
                </div>
                """, unsafe_allow_html=True)
    
            # 4. ⚡ Actions & Scheduling Modal
            st.markdown('<h4 style="color: var(--text-primary); margin-bottom: 12px; font-weight:700;">⚡ Actions</h4>', unsafe_allow_html=True)
            btn1, btn2, btn3 = st.columns(3)
    
            # Save Draft Action
            with btn1:
                if st.button("📝 Save as Draft", use_container_width=True, key="save_draft"):
                    post_data = {
                        "caption": caption,
                        "hashtags": hashtags,
                        "call_to_action": cta,
                        "image_prompt": image_prompt,
                        "emojis": emojis,
                        "platform": settings.get("platform", "All Platforms"),
                        "status": STATUS_DRAFT,
                        "topic": generated.get("topic", topic if 'topic' in dir() else ""),
                        "rag_context": generated.get("rag_context", "")
                    }
    
                    if edit_post_id:
                        update_post(edit_post_id, {**post_data, "edited": 1})
                        post_id = edit_post_id
                        msg = "✅ Draft updated!"
                    else:
                        post_id = create_post(post_data)
                        msg = "✅ Saved as draft!"
    
                    add_post_to_memory(
                        post_id, caption,
                        post_data["topic"], hashtags, STATUS_DRAFT
                    )
                    st.success(msg)
                    st.session_state["generated_post"] = None
                    st.session_state["edit_post_id"] = None
                    st.rerun()
    
            # Schedule Action
            with btn2:
                if st.button("🗓️ Schedule Post", use_container_width=True, key="open_schedule"):
                    st.session_state["show_schedule_modal"] = True
    
            # Publish Now
            with btn3:
                if st.button("🚀 Publish Now", use_container_width=True, type="primary", key="publish_now"):
                    post_data = {
                        "caption": caption,
                        "hashtags": hashtags,
                        "call_to_action": cta,
                        "image_prompt": image_prompt,
                        "emojis": emojis,
                        "platform": settings.get("platform", "All Platforms"),
                        "status": STATUS_PUBLISHED,
                        "topic": generated.get("topic", ""),
                        "rag_context": generated.get("rag_context", ""),
                        "published_at": datetime.now().isoformat()
                    }
    
                    if edit_post_id:
                        update_post(edit_post_id, {**post_data, "edited": 1})
                        post_id = edit_post_id
                    else:
                        post_id = create_post(post_data)
    
                    add_post_to_memory(
                        post_id, caption,
                        post_data["topic"], hashtags, STATUS_PUBLISHED
                    )
    
                    st.success("🚀 Post published successfully!")
                    st.balloons()
                    st.session_state["generated_post"] = None
                    st.session_state["edit_post_id"] = None
                    st.rerun()
    
            # Schedule Modal rendering
            if st.session_state.get("show_schedule_modal"):
                with st.container(border=True):
                    st.markdown('<h4>📅 Schedule Post Settings</h4>', unsafe_allow_html=True)
        
                    sched_col1, sched_col2 = st.columns(2)
                    with sched_col1:
                        sched_date = st.date_input(
                            "Select Date",
                            value=datetime.now().date() + timedelta(days=1),
                            min_value=datetime.now().date(),
                            key="sched_date"
                        )
                    with sched_col2:
                        sched_time = st.time_input("Select Time", value=datetime.strptime(generated.get("suggested_post_time", "09:00"), "%H:%M").time(), key="sched_time")
        
                    sched_freq = st.selectbox("Recurrence Frequency", ["Once", "Daily", "Weekly", "Monthly"], key="sched_freq")
        
                    confirm_col, cancel_col = st.columns(2)
                    with confirm_col:
                        if st.button("✅ Confirm Schedule", use_container_width=True, type="primary", key="confirm_sched"):
                            scheduled_dt = datetime.combine(sched_date, sched_time)
        
                            post_data = {
                                "caption": caption,
                                "hashtags": hashtags,
                                "call_to_action": cta,
                                "image_prompt": image_prompt,
                                "emojis": emojis,
                                "platform": settings.get("platform", "All Platforms"),
                                "status": STATUS_SCHEDULED,
                                "topic": generated.get("topic", ""),
                                "rag_context": generated.get("rag_context", ""),
                                "scheduled_at": scheduled_dt.isoformat()
                            }
        
                            if edit_post_id:
                                update_post(edit_post_id, {**post_data, "edited": 1})
                                post_id = edit_post_id
                            else:
                                post_id = create_post(post_data)
        
                            schedule_post_job(post_id, scheduled_dt)
                            add_post_to_memory(
                                post_id, caption,
                                post_data["topic"], hashtags, STATUS_SCHEDULED
                            )
        
                            st.success(f"✅ Post scheduled for {scheduled_dt.strftime('%b %d at %I:%M %p')}")
                            st.session_state["show_schedule_modal"] = False
                            st.session_state["generated_post"] = None
                            st.session_state["edit_post_id"] = None
                            st.rerun()
        
                    with cancel_col:
                        if st.button("❌ Cancel", use_container_width=True, key="cancel_sched"):
                            st.session_state["show_schedule_modal"] = False
                            st.rerun()
    
    else:
        # Show nothing before generation to keep the screen clean as requested
        pass
