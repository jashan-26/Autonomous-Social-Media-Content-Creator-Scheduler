"""
frontend/settings.py - Onboarding & Settings Page
===================================================
First-run onboarding wizard and settings management page.
Collects brand preferences used for all AI content generation.
"""

import streamlit as st
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import save_settings, get_settings, is_onboarding_done
from backend.rag import add_preferences_to_memory
from config import TONE_OPTIONS, PLATFORM_OPTIONS, NICHE_OPTIONS, FREQUENCY_OPTIONS
from utils.helper import get_platform_icon


def render_settings_page():
    """Render the full Settings / Onboarding page."""

    settings = get_settings() or {}
    is_onboarded = is_onboarding_done()

    # ---------- Header ----------
    if not is_onboarded:
        st.markdown("""
        <div class="page-header">
            <div class="page-header-icon">🚀</div>
            <div>
                <h1 class="page-title">Welcome to SocialAI Studio</h1>
                <p class="page-subtitle">Let's set up your brand in just 2 minutes</p>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="info-banner">
            <span class="info-icon">💡</span>
            <span>Complete the setup once — the AI will autonomously generate and schedule all future content.</span>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="page-header">
            <div class="page-header-icon">⚙️</div>
            <div>
                <h1 class="page-title">Brand Settings</h1>
                <p class="page-subtitle">Update your brand preferences anytime</p>
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # ---------- Form ----------
    with st.form("settings_form", clear_on_submit=False):

        # Section 1: Brand Identity
        with st.container(border=True):
            st.markdown('<h3 class="section-title">🏢 Brand Identity</h3>', unsafe_allow_html=True)

            col1, col2 = st.columns(2)
            with col1:
                brand_name = st.text_input(
                    "Brand Name *",
                    value=settings.get("brand_name", ""),
                    placeholder="e.g. TechVision AI",
                    help="Your brand or business name"
                )
            with col2:
                business_niche = st.selectbox(
                    "Industry / Niche *",
                    options=NICHE_OPTIONS,
                    index=NICHE_OPTIONS.index(settings.get("business_niche", "Technology"))
                    if settings.get("business_niche") in NICHE_OPTIONS else 0
                )
        
        st.markdown("<div style='height:15px'></div>", unsafe_allow_html=True)

        # Section 2: Audience & Voice
        with st.container(border=True):
            st.markdown('<h3 class="section-title">🎯 Audience & Voice</h3>', unsafe_allow_html=True)

            col1, col2 = st.columns(2)
            with col1:
                target_audience = st.text_input(
                    "Target Audience *",
                    value=settings.get("target_audience", ""),
                    placeholder="e.g. Startup founders aged 25-40",
                    help="Describe your ideal audience in detail"
                )
            with col2:
                writing_tone = st.selectbox(
                    "Writing Tone *",
                    options=TONE_OPTIONS,
                    index=TONE_OPTIONS.index(settings.get("writing_tone", "Professional"))
                    if settings.get("writing_tone") in TONE_OPTIONS else 0
                )

            content_goal = st.text_input(
                "Content Goal *",
                value=settings.get("content_goal", ""),
                placeholder="e.g. Increase brand awareness and drive website traffic",
                help="What should your content achieve?"
            )
        
        st.markdown("<div style='height:15px'></div>", unsafe_allow_html=True)

        # Section 3: Scheduling
        with st.container(border=True):
            st.markdown('<h3 class="section-title">📅 Posting Schedule</h3>', unsafe_allow_html=True)

            col1, col2, col3 = st.columns(3)
            with col1:
                posting_frequency = st.selectbox(
                    "Posting Frequency *",
                    options=FREQUENCY_OPTIONS,
                    index=FREQUENCY_OPTIONS.index(settings.get("posting_frequency", "Daily"))
                    if settings.get("posting_frequency") in FREQUENCY_OPTIONS else 0
                )
            with col2:
                preferred_time = st.time_input(
                    "Preferred Posting Time",
                    value=None,
                    help="Best time to post for your audience"
                )
                preferred_time_str = preferred_time.strftime("%H:%M") if preferred_time else "09:00"
            with col3:
                platform = st.selectbox(
                    "Primary Platform",
                    options=PLATFORM_OPTIONS,
                    index=PLATFORM_OPTIONS.index(settings.get("platform", "All Platforms"))
                    if settings.get("platform") in PLATFORM_OPTIONS else 6,
                    format_func=lambda x: f"{get_platform_icon(x)} {x}"
                )
        
        st.markdown("<div style='height:15px'></div>", unsafe_allow_html=True)

        # Section 4: Content Preferences
        with st.container(border=True):
            st.markdown('<h3 class="section-title">💡 Content Preferences</h3>', unsafe_allow_html=True)

            preferred_topics_raw = st.text_area(
                "Preferred Topics",
                value=", ".join(settings.get("preferred_topics", [])),
                placeholder="e.g. AI trends, productivity, startup culture, growth hacking",
                help="Comma-separated topics the AI should focus on",
                height=80
            )

            keywords_raw = st.text_area(
                "Brand Keywords",
                value=", ".join(settings.get("keywords", [])),
                placeholder="e.g. innovation, disruption, scalability, future-ready",
                help="Keywords to weave into your content",
                height=80
            )

        # Submit Button
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        submitted = st.form_submit_button(
            "💾 Save Settings & Start AI" if not is_onboarded else "💾 Update Settings",
            use_container_width=True,
            type="primary"
        )

        if submitted:
            # Validate required fields
            if not brand_name.strip():
                st.error("❌ Brand Name is required!")
                return
            if not target_audience.strip():
                st.error("❌ Target Audience is required!")
                return
            if not content_goal.strip():
                st.error("❌ Content Goal is required!")
                return

            # Parse comma-separated fields
            preferred_topics = [t.strip() for t in preferred_topics_raw.split(",") if t.strip()]
            keywords = [k.strip() for k in keywords_raw.split(",") if k.strip()]

            settings_data = {
                "brand_name": brand_name.strip(),
                "business_niche": business_niche,
                "target_audience": target_audience.strip(),
                "writing_tone": writing_tone,
                "posting_frequency": posting_frequency,
                "preferred_time": preferred_time_str,
                "content_goal": content_goal.strip(),
                "preferred_topics": preferred_topics,
                "keywords": keywords,
                "platform": platform
            }

            # Save to database
            save_settings(settings_data)

            # Save to RAG memory
            with st.spinner("Updating AI memory..."):
                add_preferences_to_memory(settings_data)

            st.success("✅ Settings saved! Your AI assistant is ready.")
            st.balloons()

            # Redirect to dashboard
            st.session_state["current_page"] = "Dashboard"
            st.session_state["onboarding_complete"] = True
            st.rerun()

    # ---------- API Key Status ----------
    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
    st.markdown('<div class="settings-section">', unsafe_allow_html=True)
    st.markdown('<h3 class="section-title">🔑 API Configuration</h3>', unsafe_allow_html=True)

    from config import GEMINI_API_KEY
    if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
        st.markdown("""
        <div class="status-badge status-published">
            ✅ Gemini API Key is configured
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="status-badge status-draft">
            ⚠️ Gemini API Key not set
        </div>
        """, unsafe_allow_html=True)
        st.info(
            "🔑 Add your Gemini API key to the `.env` file:\n\n"
            "```\nGEMINI_API_KEY=your_key_here\n```\n\n"
            "Get a **free** key at [aistudio.google.com](https://aistudio.google.com)"
        )
    st.markdown('</div>', unsafe_allow_html=True)
