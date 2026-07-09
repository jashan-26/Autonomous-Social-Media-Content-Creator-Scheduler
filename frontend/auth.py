"""
frontend/auth.py - Authentication Module (Sign Up & Log In)
=============================================================
Handles user registration, authentication, session validation,
and persistence using a local session cache.
"""

import os
import json
import streamlit as st
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).parent.parent))

from backend.database import create_user, authenticate_user, has_users
from config import BASE_DIR

# Path to local session file
SESSION_FILE = BASE_DIR / "data" / "session.json"


def load_auth_session():
    """Load session from local file and initialize session state."""
    # Ensure data directory exists
    SESSION_FILE.parent.mkdir(exist_ok=True)
    
    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False
        st.session_state["user_email"] = None
        st.session_state["user_name"] = None

    # Only load from file if session state is not already authenticated
    if not st.session_state["authenticated"] and SESSION_FILE.exists():
        try:
            with open(SESSION_FILE, "r") as f:
                data = json.load(f)
                if data.get("email") and data.get("name"):
                    st.session_state["authenticated"] = True
                    st.session_state["user_email"] = data["email"]
                    st.session_state["user_name"] = data["name"]
        except Exception:
            pass  # Corrupted or unreadable session file


def save_auth_session(email: str, name: str):
    """Save the authenticated session locally and in session state."""
    st.session_state["authenticated"] = True
    st.session_state["user_email"] = email
    st.session_state["user_name"] = name
    
    try:
        # Ensure data directory exists
        SESSION_FILE.parent.mkdir(exist_ok=True)
        with open(SESSION_FILE, "w") as f:
            json.dump({"email": email, "name": name}, f)
    except Exception:
        pass


def clear_auth_session():
    """Clear session locally and in session state."""
    st.session_state["authenticated"] = False
    st.session_state["user_email"] = None
    st.session_state["user_name"] = None
    
    if SESSION_FILE.exists():
        try:
            os.remove(SESSION_FILE)
        except Exception:
            pass


def render_auth_page():
    """Render a premium centered landing page with top-right Auth controls."""
    
    # Initialize active mode state (default to landing overview if users exist)
    db_has_users = has_users()
    if "active_auth_mode" not in st.session_state:
        st.session_state["active_auth_mode"] = None if db_has_users else "Sign Up"

    # Custom CSS style for Auth Screen
    st.markdown("""
    <style>
    /* Remove top space */
    div.block-container {
        padding-top: 15px !important;
        margin-top: 0px !important;
    }
    div[data-testid="stHeader"] {
        display: none !important;
    }
    
    /* Fade-in animations for soft landing */
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    .animate-fade-in {
        opacity: 0;
        animation: fadeInUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
    }
    .delay-1 { animation-delay: 0.1s; }
    .delay-2 { animation-delay: 0.3s; }
    .delay-3 { animation-delay: 0.5s; }
    
    .landing-left-panel {
        padding: 20px 10px;
    }
    .landing-title {
        font-size: 46px;
        font-weight: 800;
        line-height: 1.2;
        background: linear-gradient(135deg, #A78BFA 0%, #3B82F6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-top: 0px;
        margin-bottom: 16px;
        letter-spacing: -1px;
    }
    .landing-tagline {
        font-size: 16px;
        color: #9CA3AF;
        line-height: 1.6;
        margin-bottom: 32px;
    }
    .feature-box {
        background: rgba(255, 255, 255, 0.02);
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-radius: 12px;
        padding: 18px;
        transition: all 0.3s ease;
        opacity: 0;
        animation: fadeInUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        animation-delay: 0.4s;
    }
    .feature-box:hover {
        border-color: rgba(139, 92, 246, 0.3);
        background: rgba(139, 92, 246, 0.03);
        transform: translateY(-2px);
    }
    .feature-icon {
        font-size: 24px;
        margin-bottom: 8px;
    }
    .feature-title {
        font-size: 14px;
        font-weight: 700;
        color: #F1F0FF;
        margin-bottom: 4px;
    }
    .feature-desc {
        font-size: 12px;
        color: #6B7280;
        line-height: 1.4;
    }
    
    .platforms-container {
        opacity: 0;
        animation: fadeInUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        animation-delay: 0.6s;
    }
    
    .platform-row {
        display: flex;
        gap: 16px;
        align-items: center;
        margin-top: 20px;
    }
    .platform-badge {
        font-size: 18px;
        color: #9CA3AF;
        transition: color 0.2s;
    }
    .platform-badge:hover {
        color: #A78BFA;
    }
    
    /* Logo button styling to look like raw text logo */
    div.element-container:has(button[key="logo_home_btn"]) button {
        background: transparent !important;
        border: none !important;
        font-size: 22px !important;
        font-weight: 800 !important;
        color: #F1F0FF !important;
        padding: 0 !important;
        box-shadow: none !important;
        text-align: left !important;
    }
    
    /* Premium Top Right Auth Buttons styling */
    div.element-container:has(button[key="nav_login_btn"]),
    div.element-container:has(button[key="nav_signup_btn"]) {
        margin-bottom: 0px !important;
    }
    
    .auth-logo {
        text-align: center;
        margin-bottom: 24px;
    }
    .auth-logo-icon {
        display: inline-flex;
        width: 54px;
        height: 54px;
        background: linear-gradient(135deg, #8B5CF6 0%, #3B82F6 100%);
        border-radius: 12px;
        align-items: center;
        justify-content: center;
        font-size: 28px;
        margin-bottom: 12px;
        box-shadow: 0 4px 14px rgba(139, 92, 246, 0.3);
    }
    .auth-title {
        font-size: 20px;
        font-weight: 800;
        color: #F1F0FF;
        letter-spacing: -0.5px;
        margin-bottom: 4px;
    }
    .auth-subtitle {
        font-size: 13px;
        color: #9CA3AF;
        margin-bottom: 20px;
    }
    </style>
    """, unsafe_allow_html=True)

    # 1. Header Navigation Row (Logo on Left, Big Auth Buttons on Right)
    nav_left, nav_right = st.columns([3, 1.4])
    with nav_left:
        if st.button("🤖 AutoPost AI", key="logo_home_btn"):
            st.session_state["active_auth_mode"] = None
            st.rerun()
    with nav_right:
        # Two bigger buttons for Log In / Sign Up
        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            if st.button("🔑 Log In", key="nav_login_btn", use_container_width=True):
                st.session_state["active_auth_mode"] = "Log In"
                st.rerun()
        with btn_col2:
            if st.button("📝 Sign Up", key="nav_signup_btn", use_container_width=True):
                st.session_state["active_auth_mode"] = "Sign Up"
                st.rerun()

    active_mode = st.session_state["active_auth_mode"]

    if active_mode is None:
        # ----- VIEW A: LANDING OVERVIEW PAGE (with soft animation) -----
        
        # 2. Centered Landing Header and details (Full-Width, Centered)
        st.markdown("""
        <div class="landing-left-panel animate-fade-in delay-1" style="text-align: center; max-width: 900px; margin: 20px auto 0 auto; padding-top: 0px;">
            <h1 class="landing-title" style="text-align: center; font-size: 46px; margin-top: 0; margin-bottom: 20px;">Autonomous Social Media Scheduler</h1>
            <p class="landing-tagline" style="text-align: center; font-size: 16px; max-width: 720px; margin: 0 auto 36px auto;">Set your preferences once, and let AI create, schedule, and manage engaging content for you automatically across all platform endpoints.</p>
        </div>
        """, unsafe_allow_html=True)

        # 4 Feature boxes in a row using Streamlit columns
        fcol1, fcol2, fcol3, fcol4 = st.columns(4)
        with fcol1:
            st.markdown("""
            <div class="feature-box" style="height: 100%;">
                <div class="feature-icon">🤖</div>
                <div class="feature-title">AI Content Generation</div>
                <div class="feature-desc">Smart, engaging and brand-specific updates.</div>
            </div>
            """, unsafe_allow_html=True)
        with fcol2:
            st.markdown("""
            <div class="feature-box" style="height: 100%;">
                <div class="feature-icon">📅</div>
                <div class="feature-title">Auto Scheduling</div>
                <div class="feature-desc">Set it once, let the AI publish on autopilot.</div>
            </div>
            """, unsafe_allow_html=True)
        with fcol3:
            st.markdown("""
            <div class="feature-box" style="height: 100%;">
                <div class="feature-icon">🧠</div>
                <div class="feature-title">RAG Memory</div>
                <div class="feature-desc">Learns preferences and avoids duplicate themes.</div>
            </div>
            """, unsafe_allow_html=True)
        with fcol4:
            st.markdown("""
            <div class="feature-box" style="height: 100%;">
                <div class="feature-icon">🌐</div>
                <div class="feature-title">Multi Platform Style</div>
                <div class="feature-desc">Supports Instagram, LinkedIn, and Twitter/X.</div>
            </div>
            """, unsafe_allow_html=True)

        # Supported platforms block
        st.markdown("""
        <div class="platforms-container" style="text-align: center; margin-top: 35px;">
            <div style="color: #6B7280; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 12px;">Supported Platforms</div>
            <div class="platform-row" style="justify-content: center; margin-top: 0; margin-bottom: 25px;">
                <span class="platform-badge" style="margin: 0 10px;">📸 Instagram</span>
                <span class="platform-badge" style="margin: 0 10px;">💼 LinkedIn</span>
                <span class="platform-badge" style="margin: 0 10px;">🐦 Twitter / X</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

    else:
        # ----- VIEW B: FULL-SCREEN CENTERED AUTH VIEW (takes the screen) -----
        st.markdown('<div class="animate-fade-in" style="margin-top: 40px;">', unsafe_allow_html=True)
        _, auth_col, _ = st.columns([1, 1.4, 1])

        with auth_col:
            with st.container(border=True):
                # Logo & Header
                st.markdown(f"""
                <div class="auth-logo">
                    <div class="auth-logo-icon">✨</div>
                    <div class="auth-title">{'Sign Up' if active_mode == "Sign Up" else 'Log In'}</div>
                    <div class="auth-subtitle">{'Create your administrator account' if active_mode == "Sign Up" else 'Welcome back! Log in to continue'}</div>
                </div>
                """, unsafe_allow_html=True)
                
                # Display message if it's the very first time
                if not db_has_users:
                    st.info("👋 Welcome! You are the first user. Please create the administrator account below.")
        
                st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        
                if active_mode == "Sign Up":
                    name = st.text_input("Name", placeholder="e.g. John Doe")
                    email = st.text_input("Email", placeholder="e.g. john@gmail.com")
                    password = st.text_input("Password", type="password", placeholder="Minimum 6 characters")
                    confirm_password = st.text_input("Confirm Password", type="password", placeholder="Repeat your password")
                    
                    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
                    
                    if st.button("Create Account & Sign In", use_container_width=True, type="primary"):
                        if not name.strip() or not email.strip() or not password.strip():
                            st.error("❌ Please fill in all fields.")
                        elif "@" not in email or "." not in email:
                            st.error("❌ Please enter a valid email address.")
                        elif len(password) < 6:
                            st.error("❌ Password must be at least 6 characters long.")
                        elif password != confirm_password:
                            st.error("❌ Passwords do not match.")
                        else:
                            success = create_user(email, password, name)
                            if success:
                                save_auth_session(email, name)
                                st.success("✅ Account created successfully!")
                                st.rerun()
                            else:
                                st.error("❌ An account with this email already exists.")
                                
                else:
                    email = st.text_input("Email", placeholder="e.g. john@gmail.com")
                    password = st.text_input("Password", type="password", placeholder="Enter your password")
                    
                    st.markdown("<div style='height: 15px;'></div>", unsafe_allow_html=True)
                    
                    if st.button("Sign In", use_container_width=True, type="primary"):
                        if not email.strip() or not password.strip():
                            st.error("❌ Please enter both email and password.")
                        else:
                            user = authenticate_user(email, password)
                            if user:
                                save_auth_session(user["email"], user["name"])
                                st.success(f"✅ Welcome back, {user['name']}!")
                                st.rerun()
                            else:
                                st.error("❌ Invalid email or password.")
                                
                st.markdown("<hr style='border-color: rgba(255,255,255,0.05); margin: 15px 0;'>", unsafe_allow_html=True)
                if st.button("← Back to Overview", key="back_btn", use_container_width=True):
                    st.session_state["active_auth_mode"] = None
                    st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
