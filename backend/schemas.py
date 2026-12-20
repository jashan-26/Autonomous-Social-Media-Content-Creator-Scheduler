"""
backend/schemas.py - Pydantic v2 Data & AI Pipeline Schemas
==========================================================
Strict validation schemas for the multi-step AI pipeline, API requests/responses,
quality scoring, RAG similarity diagnostics, content planning, and analytics.
"""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# ------------------------------------------------------------------
# AI Multi-Step Pipeline Schemas
# ------------------------------------------------------------------
class AngleBrief(BaseModel):
    """Step A output: researched angle & structural plan."""
    core_angle: str = Field(..., min_length=3)
    hook_strategy: str = Field(..., min_length=3)
    key_points: List[str] = Field(default_factory=list, min_length=1, max_length=6)
    target_emotion: str = Field(default="curiosity")
    platform_notes: str = Field(default="")


class DraftOutput(BaseModel):
    """Step B output: primary draft + variations + metadata."""
    caption: str = Field(..., min_length=10)
    alternative_captions: List[str] = Field(default_factory=list)
    hashtags: str = Field(default="")
    call_to_action: str = Field(default="")
    emojis: str = Field(default="")
    content_angle: str = Field(default="")


class QualityBreakdown(BaseModel):
    """0-100 quality scores across 5 editorial dimensions."""
    overall: int = Field(ge=0, le=100)
    hook_strength: int = Field(ge=0, le=100)
    clarity: int = Field(ge=0, le=100)
    engagement_potential: int = Field(ge=0, le=100)
    readability: int = Field(ge=0, le=100)
    brand_fit: int = Field(ge=0, le=100)
    suggestions: List[str] = Field(default_factory=list)


class SafetyAndFactReport(BaseModel):
    """Fact-checking and content-safety guardrails."""
    claims_to_verify: List[str] = Field(default_factory=list)
    safety_status: Literal["pass", "caution", "flagged"] = "pass"
    safety_notes: List[str] = Field(default_factory=list)
    contains_unverified_stats: bool = False


class CritiqueOutput(BaseModel):
    """Step C output: rubric self-critique + guardrails."""
    critique_summary: str
    weaknesses: List[str] = Field(default_factory=list)
    scores: QualityBreakdown
    guardrails: SafetyAndFactReport
    revision_instructions: str = ""


class RevisedPostOutput(BaseModel):
    """Step D output: polished final post."""
    caption: str = Field(..., min_length=10)
    alternative_captions: List[str] = Field(default_factory=list)
    hashtags: str = Field(default="")
    call_to_action: str = Field(default="")
    emojis: str = Field(default="")
    content_angle: str = Field(default="")


class ImageVariant(BaseModel):
    """A single generated visual prompt + URL + metadata."""
    id: str
    style: str
    prompt: str
    url: str
    fallback_svg_data_uri: Optional[str] = None
    seed: int


class ImagePackage(BaseModel):
    """Image prompt builder output with 3 variants and alt text."""
    primary_prompt: str
    alt_text: str
    variants: List[ImageVariant] = Field(default_factory=list)


class PostingTimeRecommendation(BaseModel):
    """Smart posting time recommendation with confidence and reasoning."""
    recommended_time: str
    recommended_day: str
    timezone: str
    confidence: Literal["high", "medium", "low"]
    reasoning: str


class SimilarityWarning(BaseModel):
    """RAG semantic duplicate / overlap report."""
    is_duplicate: bool = False
    max_similarity: float = 0.0
    threshold: float = 0.72
    matched_topic: Optional[str] = None
    matched_post_id: Optional[str] = None
    explanation: str = ""
    fresh_angles: List[str] = Field(default_factory=list)


# ------------------------------------------------------------------
# Auth & User Schemas
# ------------------------------------------------------------------
class SignupRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class ThemePreferenceRequest(BaseModel):
    theme_mode: Literal["light", "dark"] = "light"
    accent_theme: Literal["yellow", "green"] = "yellow"
    timezone: Optional[str] = None


# ------------------------------------------------------------------
# Brand Voice & Settings Schemas
# ------------------------------------------------------------------
class SettingsRequest(BaseModel):
    brand_name: str = Field(..., min_length=1, max_length=120)
    business_niche: str = Field(default="Technology")
    target_audience: str = Field(..., min_length=2, max_length=300)
    writing_tone: str = Field(default="Professional")
    posting_frequency: str = Field(default="Daily")
    preferred_time: str = Field(default="09:00")
    content_goal: str = Field(..., min_length=2, max_length=300)
    preferred_topics: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    platform: str = Field(default="All Platforms")
    brand_dos: List[str] = Field(default_factory=list)
    brand_donts: List[str] = Field(default_factory=list)
    sample_posts: List[str] = Field(default_factory=list)
    brand_colors: str = Field(default="#0E0E0E, #FACC15")
    timezone: str = Field(default="Asia/Kolkata")
    gemini_api_key_override: Optional[str] = None
    linkedin_connected: bool = False
    x_connected: bool = False


# ------------------------------------------------------------------
# Generation & Feature Requests
# ------------------------------------------------------------------
class GenerateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=500)
    platform: Optional[str] = None
    tone: Optional[str] = None
    audience: Optional[str] = None
    language: str = Field(default="English")
    length_pref: Literal["short", "medium", "long"] = "medium"
    cta_goal: Optional[str] = None
    include_hashtags: bool = True
    force_generate: bool = False
    regen_nonce: int = 0
    bypass_cache: bool = False
    custom_settings: Optional[Dict[str, Any]] = None


class RepurposeRequest(BaseModel):
    source_text: Optional[str] = None
    source_url: Optional[str] = None
    platforms: List[str] = Field(default_factory=lambda: ["LinkedIn", "Instagram", "Twitter/X", "Facebook"])
    tone: Optional[str] = None


class ContentPlanRequest(BaseModel):
    horizon: Literal["weekly", "monthly"] = "weekly"
    pillars: List[str] = Field(default_factory=list)
    posts_per_week: int = Field(default=4, ge=1, le=14)
    focus_goal: Optional[str] = None


class ABTestRequest(BaseModel):
    topic: str = Field(..., min_length=2)
    platform: str = "LinkedIn"
    tone: Optional[str] = None


class HashtagResearchRequest(BaseModel):
    topic: str
    caption: str = ""
    platform: str = "Instagram"
    count: int = Field(default=15, ge=3, le=30)


class PostCreateRequest(BaseModel):
    caption: str = ""
    alternative_captions: List[str] = Field(default_factory=list)
    hashtags: str = ""
    call_to_action: str = ""
    image_prompt: str = ""
    image_url: str = ""
    image_variants: List[Dict[str, Any]] = Field(default_factory=list)
    alt_text: str = ""
    emojis: str = ""
    platform: str = "All Platforms"
    status: str = "draft"
    topic: str = "Untitled"
    content_angle: str = ""
    language: str = "English"
    length_pref: str = "medium"
    rag_context: str = ""
    quality_scores: Optional[Dict[str, Any]] = None
    claims_to_verify: List[str] = Field(default_factory=list)
    safety_check: Optional[Dict[str, Any]] = None
    posting_time_reason: str = ""
    posting_time_confidence: str = "medium"
    tags: List[str] = Field(default_factory=list)
    ab_winner_index: Optional[int] = None
    recurrence: str = "Once"
    scheduled_at: Optional[str] = None


class PostUpdateRequest(BaseModel):
    caption: Optional[str] = None
    alternative_captions: Optional[List[str]] = None
    hashtags: Optional[str] = None
    call_to_action: Optional[str] = None
    image_prompt: Optional[str] = None
    image_url: Optional[str] = None
    image_variants: Optional[List[Dict[str, Any]]] = None
    alt_text: Optional[str] = None
    emojis: Optional[str] = None
    platform: Optional[str] = None
    status: Optional[str] = None
    topic: Optional[str] = None
    tags: Optional[List[str]] = None
    recurrence: Optional[str] = None
    scheduled_at: Optional[str] = None
    version_note: Optional[str] = None
    edited: Optional[int] = 1


class ScheduleRequest(BaseModel):
    post_id: int
    scheduled_at: str
    frequency: str = "Once"
    timezone: str = "Asia/Kolkata"


class BulkActionRequest(BaseModel):
    post_ids: List[int] = Field(..., min_length=1)
    action: Literal["approve", "review", "draft", "delete", "tag"]
    tag: Optional[str] = None


class CommentCreateRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=1000)


class MetricsCreateRequest(BaseModel):
    impressions: int = Field(ge=0, default=0)
    likes: int = Field(ge=0, default=0)
    comments: int = Field(ge=0, default=0)
    shares: int = Field(ge=0, default=0)
    clicks: int = Field(ge=0, default=0)


class TeamInviteRequest(BaseModel):
    member_email: str
    member_name: str
    role: Literal["admin", "editor", "viewer"] = "editor"
