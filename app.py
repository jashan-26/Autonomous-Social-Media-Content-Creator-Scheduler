"""
app.py - Main Streamlit Application Entry Point
================================================
Bootstraps the app, handles navigation, applies global CSS styling,
initializes the database and scheduler, and renders the correct page.

Run with: streamlit run app.py
"""

import streamlit as st
import sys
from pathlib import Path

# ------------------------------------------------------------------
# Path Setup
# ------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))

# ------------------------------------------------------------------
# Page Configuration (MUST be first Streamlit call)
# ------------------------------------------------------------------
st.set_page_config(
    page_title="SocialAI Studio",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ------------------------------------------------------------------
# Initialize Database & Scheduler on first run
# ------------------------------------------------------------------
@st.cache_resource
def initialize_app():
    """Initialize database tables and start background scheduler."""
    from backend.database import init_database
    from backend.scheduler import start_scheduler

    init_database()
    start_scheduler()
    return True

initialize_app()

# ------------------------------------------------------------------
# Session State Defaults
# ------------------------------------------------------------------
if "current_page" not in st.session_state:
    st.session_state["current_page"] = "Dashboard"
if "generated_post" not in st.session_state:
    st.session_state["generated_post"] = None
if "edit_post_id" not in st.session_state:
    st.session_state["edit_post_id"] = None
if "show_schedule_modal" not in st.session_state:
    st.session_state["show_schedule_modal"] = False
if "theme" not in st.session_state:
    st.session_state["theme"] = "dark"

# ------------------------------------------------------------------
# Global CSS Styling
# ------------------------------------------------------------------
def inject_css():
    """Inject global premium CSS styles."""
    st.markdown("""
<style>
/* ============================================================
   GOOGLE FONTS
============================================================ */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

/* ============================================================
   CSS VARIABLES
============================================================ */
:root {
    --primary: #8B5CF6;
    --primary-light: #A78BFA;
    --primary-dark: #7C3AED;
    --secondary: #3B82F6;
    --accent: #C084FC;
    --success: #10B981;
    --warning: #F59E0B;
    --error: #EF4444;
    --dark-bg: #080710;
    --card-bg: #100F1E;
    --card-border: rgba(139, 92, 246, 0.15);
    --surface: #14132B;
    --text-primary: #F1F0FF;
    --text-secondary: #9CA3AF;
    --text-muted: #6B7280;
    --sidebar-bg: #06050C;
    --border: rgba(255, 255, 255, 0.06);
    --gradient-primary: linear-gradient(135deg, #8B5CF6 0%, #3B82F6 100%);
    --gradient-card: linear-gradient(145deg, #100F1E 0%, #15142E 100%);
    --shadow-card: 0 8px 32px rgba(0, 0, 0, 0.5);
    --shadow-glow: 0 0 30px rgba(139, 92, 246, 0.15);
    --radius: 14px;
    --radius-sm: 8px;
    --radius-lg: 20px;
}

/* ============================================================
   BASE RESET
============================================================ */
* { box-sizing: border-box; }

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

.stApp {
    background: var(--dark-bg) !important;
    color: var(--text-primary) !important;
}

/* ============================================================
   SIDEBAR STYLING
============================================================ */
[data-testid="stSidebar"] {
    background: var(--sidebar-bg) !important;
    border-right: 1px solid var(--border) !important;
    min-width: 260px !important;
}

[data-testid="stSidebar"] > div {
    padding: 0 !important;
}

/* Hide default sidebar header */
[data-testid="stSidebarHeader"] {
    display: none !important;
}

/* ============================================================
   MAIN CONTENT AREA
============================================================ */
.main .block-container {
    padding: 1.5rem 2rem 2rem 2rem !important;
    max-width: 1400px !important;
}

/* ============================================================
   SCROLLBAR
============================================================ */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: var(--dark-bg); }
::-webkit-scrollbar-thumb {
    background: var(--primary-light);
    border-radius: 3px;
}

/* ============================================================
   LOGO & SIDEBAR BRAND
============================================================ */
.sidebar-logo {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 24px 20px 20px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 8px;
}
.sidebar-logo-icon {
    width: 40px;
    height: 40px;
    background: var(--gradient-primary);
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
}
.sidebar-app-name {
    font-size: 17px;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.3px;
}
.sidebar-app-tagline {
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 1px;
}

/* ============================================================
   SIDEBAR NAVIGATION
============================================================ */
.nav-section-label {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
    color: var(--text-muted);
    text-transform: uppercase;
    padding: 16px 20px 6px;
}

.nav-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 20px;
    margin: 2px 12px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    transition: all 0.2s ease;
    color: var(--text-secondary);
    font-size: 14px;
    font-weight: 500;
    text-decoration: none;
    border: 1px solid transparent;
}
.nav-item:hover {
    background: rgba(139, 92, 246, 0.1);
    color: var(--accent);
    border-color: rgba(139, 92, 246, 0.2);
}
.nav-item.active {
    background: rgba(139, 92, 246, 0.15);
    color: var(--primary-light);
    border-color: rgba(139, 92, 246, 0.3);
    font-weight: 600;
}
.nav-icon { font-size: 16px; }

/* ============================================================
   PAGE HEADER
============================================================ */
.page-header {
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 8px;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border);
}
.page-header-icon {
    width: 48px;
    height: 48px;
    background: var(--gradient-primary);
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    flex-shrink: 0;
}
.page-title {
    font-size: 26px !important;
    font-weight: 800 !important;
    color: var(--text-primary) !important;
    margin: 0 !important;
    letter-spacing: -0.5px;
}
.page-subtitle {
    font-size: 14px;
    color: var(--text-secondary);
    margin: 2px 0 0;
}

/* ============================================================
   METRIC CARDS
============================================================ */
.metric-card {
    background: var(--gradient-card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 18px 20px;
    display: flex;
    align-items: center;
    gap: 16px;
    box-shadow: var(--shadow-card);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.metric-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-glow);
}
.metric-icon { font-size: 28px; }
.metric-value {
    font-size: 28px;
    font-weight: 800;
    color: var(--text-primary);
    line-height: 1;
}
.metric-label {
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 3px;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* ============================================================
   SECTION HEADINGS
============================================================ */
.section-heading {
    font-size: 16px !important;
    font-weight: 700 !important;
    color: var(--text-primary) !important;
    margin: 0 0 12px !important;
}
.section-title {
    font-size: 15px;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0 0 16px;
}

/* ============================================================
   UPCOMING POST CARD
============================================================ */
.upcoming-post-card {
    background: var(--gradient-card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 20px;
    box-shadow: var(--shadow-card);
}
.upcoming-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
}
.upcoming-topic {
    font-weight: 700;
    font-size: 14px;
    color: var(--primary-light);
}
.upcoming-time {
    font-size: 12px;
    color: var(--text-muted);
}
.upcoming-caption {
    font-size: 14px;
    color: var(--text-secondary);
    line-height: 1.6;
    margin-bottom: 12px;
}
.upcoming-hashtags {
    font-size: 12px;
    color: var(--secondary);
    margin-bottom: 14px;
}
.upcoming-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.upcoming-platform { font-size: 12px; color: var(--text-muted); }

/* ============================================================
   ACTIVITY FEED
============================================================ */
.activity-item {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border);
    margin-bottom: 6px;
    background: var(--card-bg);
    transition: background 0.2s;
}
.activity-item:hover { background: var(--surface); }
.activity-emoji { font-size: 18px; flex-shrink: 0; }
.activity-topic {
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary);
    display: block;
}
.activity-meta {
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 1px;
    display: block;
}

/* ============================================================
   AI STATUS PANEL
============================================================ */
.ai-status-panel {
    background: var(--gradient-card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 16px;
    box-shadow: var(--shadow-card);
}
.ai-status-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px solid var(--border);
    font-size: 13px;
    color: var(--text-secondary);
}
.ai-status-row:last-child { border-bottom: none; }

/* ============================================================
   STATUS BADGES
============================================================ */
.status-badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.3px;
}
.status-published { background: rgba(16,185,129,0.15); color: #10B981; border: 1px solid rgba(16,185,129,0.3); }
.status-scheduled { background: rgba(59,130,246,0.15); color: #3B82F6; border: 1px solid rgba(59,130,246,0.3); }
.status-draft { background: rgba(107,114,128,0.15); color: #9CA3AF; border: 1px solid rgba(107,114,128,0.3); }

/* ============================================================
   BRAND OVERVIEW CARD
============================================================ */
.brand-overview-card {
    background: var(--gradient-card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 16px;
    box-shadow: var(--shadow-card);
}
.brand-row {
    display: flex;
    justify-content: space-between;
    padding: 6px 0;
    border-bottom: 1px solid var(--border);
    font-size: 13px;
}
.brand-row:last-child { border-bottom: none; }
.brand-label { color: var(--text-muted); }
.brand-value { color: var(--text-primary); font-weight: 500; }

/* ============================================================
   SETTINGS PAGE
============================================================ */
.settings-section {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
    margin-bottom: 16px;
}
.info-banner {
    background: rgba(59,130,246,0.1);
    border: 1px solid rgba(59,130,246,0.2);
    border-radius: var(--radius-sm);
    padding: 12px 16px;
    display: flex;
    gap: 12px;
    align-items: center;
    font-size: 14px;
    color: var(--text-secondary);
    margin-bottom: 20px;
}
.info-icon { font-size: 18px; }

/* ============================================================
   CREATE POST PAGE
============================================================ */
.gen-panel {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
    height: fit-content;
}
.panel-title {
    font-size: 16px;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0 0 16px;
}
.context-preview {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 12px;
    margin: 12px 0;
}
.context-row {
    font-size: 12px;
    color: var(--text-secondary);
    padding: 2px 0;
}
.post-editor {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
}
.content-stats {
    display: flex;
    gap: 16px;
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 6px;
}
.create-empty-state {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 40px;
    text-align: center;
    height: 100%;
}
.create-empty-state h3 {
    color: var(--text-primary);
    font-size: 20px;
    font-weight: 700;
}
.create-empty-state p { color: var(--text-secondary); font-size: 14px; }
.empty-features {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: center;
    margin-top: 20px;
}
.empty-feature {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 6px 14px;
    font-size: 12px;
    color: var(--text-secondary);
}
.schedule-modal {
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 20px;
    margin-top: 16px;
}
.schedule-modal h4 {
    color: var(--text-primary);
    font-size: 15px;
    font-weight: 700;
    margin: 0 0 16px;
}

/* ============================================================
   SCHEDULER PAGE
============================================================ */
.scheduler-status-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 12px 20px;
    font-size: 13px;
    color: var(--text-secondary);
}
.scheduler-status-left { display: flex; align-items: center; gap: 10px; }
.status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    animation: pulse 2s infinite;
}
@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}
.status-separator { color: var(--border); }
.scheduler-status-right { font-size: 12px; color: var(--text-muted); }

.post-card-content { padding: 4px 0 12px; }
.post-caption-preview {
    font-size: 13px;
    color: var(--text-secondary);
    line-height: 1.6;
    margin-bottom: 8px;
}
.post-meta {
    display: flex;
    gap: 10px;
    align-items: center;
    font-size: 12px;
    color: var(--text-muted);
    flex-wrap: wrap;
    margin-bottom: 6px;
}
.post-hashtags-preview {
    font-size: 11px;
    color: var(--secondary);
}

/* ============================================================
   CALENDAR PAGE
============================================================ */
.calendar-legend {
    display: flex;
    gap: 20px;
    margin-bottom: 16px;
}
.legend-item {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    color: var(--text-secondary);
}
.legend-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
}
.calendar-stat-card {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-top: 3px solid;
    border-radius: var(--radius);
    padding: 16px;
    text-align: center;
}
.cal-stat-num {
    font-size: 28px;
    font-weight: 800;
    line-height: 1;
}
.cal-stat-label {
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 4px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* ============================================================
   HISTORY PAGE
============================================================ */
.history-stats-bar {
    font-size: 13px;
    color: var(--text-muted);
    padding: 8px 0;
    border-bottom: 1px solid var(--border);
    margin-bottom: 12px;
}
.history-post-meta {
    display: flex;
    gap: 12px;
    align-items: center;
    flex-wrap: wrap;
    font-size: 12px;
    color: var(--text-muted);
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--border);
}
.history-caption-box {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    padding: 14px;
    font-size: 14px;
    color: var(--text-primary);
    line-height: 1.7;
    margin-bottom: 12px;
    white-space: pre-wrap;
}
.history-hashtags-box {
    background: rgba(59,130,246,0.05);
    border: 1px solid rgba(59,130,246,0.15);
    border-radius: var(--radius-sm);
    padding: 10px 14px;
    font-size: 13px;
    color: var(--secondary);
    word-break: break-all;
}
.emojis-display {
    font-size: 20px;
    letter-spacing: 4px;
    padding: 8px 0;
}
.image-prompt-box {
    background: rgba(124,58,237,0.05);
    border: 1px solid rgba(124,58,237,0.15);
    border-radius: var(--radius-sm);
    padding: 10px;
    font-size: 12px;
    color: var(--text-muted);
    line-height: 1.5;
}

/* ============================================================
   EMPTY STATES
============================================================ */
.empty-state {
    text-align: center;
    padding: 60px 20px;
    background: var(--card-bg);
    border: 1px dashed var(--border);
    border-radius: var(--radius);
}
.empty-icon { font-size: 48px; margin-bottom: 12px; }
.empty-title {
    font-size: 18px;
    font-weight: 700;
    color: var(--text-primary);
    margin-bottom: 6px;
}
.empty-subtitle { font-size: 14px; color: var(--text-muted); }
.empty-state-small {
    padding: 20px;
    text-align: center;
    font-size: 13px;
    color: var(--text-muted);
}

/* ============================================================
   STREAMLIT COMPONENT OVERRIDES
============================================================ */
/* Buttons */
.stButton > button {
    background: var(--gradient-primary) !important;
    color: white !important;
    border: none !important;
    border-radius: var(--radius-sm) !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    padding: 8px 16px !important;
    transition: all 0.2s ease !important;
    box-shadow: 0 2px 8px rgba(124, 58, 237, 0.3) !important;
}
.stButton > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 4px 16px rgba(124, 58, 237, 0.5) !important;
}

/* Input fields */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div > div {
    background: var(--surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: var(--primary) !important;
    box-shadow: 0 0 0 2px rgba(124,58,237,0.2) !important;
}

/* Labels */
.stTextInput label, .stSelectbox label,
.stTextArea label, .stRadio label,
.stDateInput label, .stTimeInput label {
    color: var(--text-secondary) !important;
    font-size: 13px !important;
    font-weight: 500 !important;
}

/* Expander */
.streamlit-expanderHeader {
    background: var(--card-bg) !important;
    border: 1px solid var(--border) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--text-primary) !important;
    font-weight: 600 !important;
}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
    background: var(--card-bg);
    padding: 4px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 6px !important;
    padding: 8px 16px !important;
    font-weight: 500 !important;
    font-size: 13px !important;
    color: var(--text-muted) !important;
    background: transparent !important;
}
.stTabs [aria-selected="true"] {
    background: var(--gradient-primary) !important;
    color: white !important;
}

/* Spinner */
.stSpinner { color: var(--primary-light) !important; }

/* Success/Error/Warning boxes */
.stSuccess { background: rgba(16,185,129,0.1) !important; border-color: rgba(16,185,129,0.3) !important; }
.stError { background: rgba(239,68,68,0.1) !important; border-color: rgba(239,68,68,0.3) !important; }
.stWarning { background: rgba(245,158,11,0.1) !important; border-color: rgba(245,158,11,0.3) !important; }
.stInfo { background: rgba(59,130,246,0.1) !important; border-color: rgba(59,130,246,0.3) !important; }

/* Hide Streamlit branding */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header[data-testid="stHeader"] { display: none; }

/* ============================================================
   SIDEBAR BOTTOM INFO
============================================================ */
.sidebar-footer {
    padding: 16px 20px;
    border-top: 1px solid var(--border);
    margin-top: auto;
}
.sidebar-footer-text {
    font-size: 11px;
    color: var(--text-muted);
    text-align: center;
}

/* ============================================================
   LOADING ANIMATION
============================================================ */
@keyframes shimmer {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}
.loading-shimmer {
    background: linear-gradient(90deg, var(--surface) 25%, rgba(124,58,237,0.1) 50%, var(--surface) 75%);
    background-size: 200% 100%;
    animation: shimmer 1.5s infinite;
    border-radius: var(--radius-sm);
    height: 16px;
}

/* ============================================================
   POST DETAIL MODAL
============================================================ */
.post-detail-modal {
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 20px;
    margin-top: 16px;
}
.post-detail-modal h4 {
    color: var(--primary-light);
    font-size: 16px;
    font-weight: 700;
    margin: 0 0 12px;
}
.detail-caption {
    color: var(--text-secondary);
    font-size: 14px;
    line-height: 1.6;
    margin-bottom: 12px;
}
.detail-meta { display: flex; gap: 10px; margin-bottom: 8px; }
.detail-hashtags { font-size: 12px; color: var(--secondary); }

/* ============================================================
   SOCIAL POST PREVIEW CARD (MOCK)
============================================================ */
.social-card {
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 16px;
    margin-top: 10px;
    box-shadow: var(--shadow-card);
}
.card-header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
}
.card-avatar {
    width: 38px;
    height: 38px;
    background: var(--gradient-primary);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 16px;
    color: #FFFFFF;
    font-weight: 700;
}
.card-user-info {
    display: flex;
    flex-direction: column;
}
.card-username {
    font-size: 14px;
    font-weight: 700;
    color: var(--text-primary);
}
.card-platform {
    font-size: 11px;
    color: var(--text-muted);
}
.card-image-container {
    border-radius: var(--radius-sm);
    overflow: hidden;
    margin-bottom: 12px;
    border: 1px solid var(--border);
}
.card-interaction {
    display: flex;
    gap: 16px;
    font-size: 18px;
    color: var(--text-primary);
    margin-bottom: 10px;
}
.card-likes {
    font-size: 13px;
    font-weight: 700;
    color: var(--text-primary);
    margin-bottom: 6px;
}
.card-caption-container {
    font-size: 13px;
    line-height: 1.5;
    color: var(--text-secondary);
}

/* ============================================================
   LIST FALLBACK (CALENDAR)
============================================================ */
.list-post-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 14px 18px;
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    margin-bottom: 8px;
}
.list-post-left { display: flex; flex-direction: column; gap: 4px; }
.list-topic { font-size: 14px; font-weight: 600; color: var(--text-primary); }
.list-caption { font-size: 12px; color: var(--text-muted); }
.list-post-right { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.list-date { font-size: 12px; color: var(--text-muted); }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------
# Sidebar Navigation
# ------------------------------------------------------------------
def render_sidebar():
    """Render the custom sidebar with navigation."""

    with st.sidebar:
        # Logo / Brand
        st.markdown("""
        <div class="sidebar-logo">
            <div class="sidebar-logo-icon">✨</div>
            <div>
                <div class="sidebar-app-name">SocialAI Studio</div>
                <div class="sidebar-app-tagline">Autonomous AI Manager</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Navigation items
        nav_pages = [
            ("Dashboard", "🏠"),
            ("Create Content", "✨"),
            ("Scheduler", "🗓️"),
            ("Calendar", "📅"),
            ("History", "📖"),
            ("Settings", "⚙️"),
        ]

        st.markdown('<div class="nav-section-label">Navigation</div>', unsafe_allow_html=True)

        current = st.session_state["current_page"]

        for page_name, icon in nav_pages:
            is_active = current == page_name
            active_class = "active" if is_active else ""

            if st.button(
                f"{icon}  {page_name}",
                key=f"nav_{page_name}",
                use_container_width=True,
                type="secondary"
            ):
                st.session_state["current_page"] = page_name
                st.session_state["generated_post"] = None
                st.session_state["show_schedule_modal"] = False
                st.rerun()

        # Separator
        st.markdown("---")

        # Quick stats in sidebar
        from backend.database import get_dashboard_stats
        try:
            stats = get_dashboard_stats()
            st.markdown(f"""
            <div style="padding: 0 4px;">
                <div style="font-size:10px;color:var(--text-muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:8px;">QUICK STATS</div>
                <div style="display:flex;flex-direction:column;gap:4px;">
                    <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--text-secondary);">
                        <span>📊 Total Posts</span><strong style="color:var(--text-primary)">{stats['total']}</strong>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--text-secondary);">
                        <span>🗓️ Scheduled</span><strong style="color:#3B82F6">{stats['scheduled']}</strong>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--text-secondary);">
                        <span>✅ Published</span><strong style="color:#10B981">{stats['published']}</strong>
                    </div>
                    <div style="display:flex;justify-content:space-between;font-size:12px;color:var(--text-secondary);">
                        <span>📝 Drafts</span><strong style="color:#F59E0B">{stats['drafts']}</strong>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        except Exception:
            pass

        # User & Logout Section
        st.markdown("---")
        st.markdown(f"""
        <div style="padding: 0 4px; margin-bottom: 8px; display: flex; align-items: center; justify-content: space-between; font-size: 13px; color: var(--text-secondary);">
            <span>👤 {st.session_state.get('user_name', 'User')}</span>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🚪 Log Out", key="sidebar_logout", use_container_width=True):
            from frontend.auth import clear_auth_session
            clear_auth_session()
            st.rerun()

        # Footer
        st.markdown("""
        <div class="sidebar-footer">
            <div class="sidebar-footer-text">
                SocialAI Studio v1.0<br>
                Powered by Gemini AI + RAG
            </div>
        </div>
        """, unsafe_allow_html=True)


# ------------------------------------------------------------------
# Page Router
# ------------------------------------------------------------------
def route_to_page(page_name: str):
    """Import and render the appropriate page module."""
    from backend.database import is_onboarding_done

    # Force onboarding if not done
    if not is_onboarding_done() and page_name != "Settings":
        page_name = "Settings"
        st.session_state["current_page"] = "Settings"

    if page_name == "Dashboard":
        from frontend.dashboard import render_dashboard_page
        render_dashboard_page()

    elif page_name == "Create Content":
        from frontend.create_post import render_create_post_page
        render_create_post_page()

    elif page_name == "Scheduler":
        from frontend.scheduler_page import render_scheduler_page
        render_scheduler_page()

    elif page_name == "Calendar":
        from frontend.calendar_page import render_calendar_page
        render_calendar_page()

    elif page_name == "History":
        from frontend.history import render_history_page
        render_history_page()

    elif page_name == "Settings":
        from frontend.settings import render_settings_page
        render_settings_page()

    else:
        st.error(f"Page '{page_name}' not found.")


# ------------------------------------------------------------------
# Main App
# ------------------------------------------------------------------
def main():
    """Main application entry point."""
    inject_css()

    # Load authentication session on startup
    from frontend.auth import load_auth_session, render_auth_page
    load_auth_session()

    # If user is not logged in, render the auth screen only
    if not st.session_state.get("authenticated"):
        render_auth_page()
        return

    render_sidebar()
    route_to_page(st.session_state["current_page"])


if __name__ == "__main__":
    main()
