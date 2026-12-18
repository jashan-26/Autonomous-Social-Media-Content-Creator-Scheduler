export type ThemeMode = 'light' | 'dark';
export type AccentTheme = 'yellow' | 'green';

export type PostStatus = 'draft' | 'review' | 'approved' | 'scheduled' | 'published' | 'failed';

export type AppPage =
  | 'dashboard'
  | 'create'
  | 'calendar'
  | 'library'
  | 'analytics'
  | 'settings';

export interface User {
  id: number;
  email: string;
  name: string;
  role: 'admin' | 'editor' | 'viewer';
  email_verified: boolean;
  timezone: string;
  theme_mode: ThemeMode;
  accent_theme: AccentTheme;
  created_at: string;
}

export interface BrandSettings {
  brand_name: string;
  business_niche: string;
  target_audience: string;
  writing_tone: string;
  posting_frequency: string;
  preferred_time: string;
  content_goal: string;
  preferred_topics: string[];
  keywords: string[];
  platform: string;
  brand_dos: string[];
  brand_donts: string[];
  sample_posts: string[];
  brand_colors: string;
  timezone: string;
  has_custom_gemini_key?: boolean;
  linkedin_connected: boolean;
  x_connected: boolean;
  onboarding_done?: number | boolean;
}

export interface QualityScores {
  overall: number;
  hook_strength: number;
  clarity: number;
  engagement_potential: number;
  readability: number;
  brand_fit: number;
  suggestions: string[];
}

export interface SafetyCheck {
  claims_to_verify: string[];
  safety_status: 'pass' | 'caution' | 'flagged';
  safety_notes: string[];
  contains_unverified_stats: boolean;
}

export interface ImageVariant {
  id: string;
  style: string;
  prompt: string;
  url: string;
  fallback_svg_data_uri?: string;
  seed: number;
}

export interface PostingTimeInfo {
  recommended_time: string;
  recommended_day: string;
  timezone: string;
  confidence: 'high' | 'medium' | 'low';
  reasoning: string;
}

export interface SimilarityWarning {
  is_duplicate: boolean;
  max_similarity: number;
  threshold: number;
  matched_topic?: string | null;
  matched_post_id?: string | null;
  explanation: string;
  fresh_angles: string[];
}

export interface GeneratedDraft {
  topic: string;
  platform: string;
  tone: string;
  language: string;
  length_pref: string;
  caption: string;
  alternative_captions: string[];
  hashtags: string;
  call_to_action: string;
  emojis: string;
  content_angle: string;
  image_prompt: string;
  image_url: string;
  image_variants: ImageVariant[];
  alt_text: string;
  suggested_post_time: string;
  posting_time?: PostingTimeInfo;
  quality_scores?: QualityScores;
  claims_to_verify?: string[];
  safety_check?: SafetyCheck;
  critique_summary?: string;
  similarity_warning?: SimilarityWarning;
  rag_context?: string;
  generation_mode?: 'gemini' | 'offline_demo';
}

export interface Post {
  id: number;
  user_id?: number;
  caption: string;
  alternative_captions: string[];
  hashtags: string;
  call_to_action: string;
  image_prompt: string;
  image_url: string;
  image_variants: ImageVariant[];
  alt_text: string;
  emojis: string;
  platform: string;
  status: PostStatus;
  topic: string;
  content_angle: string;
  language: string;
  length_pref: string;
  quality_scores?: QualityScores | null;
  claims_to_verify: string[];
  safety_check?: SafetyCheck | null;
  posting_time_reason: string;
  posting_time_confidence: string;
  tags: string[];
  ab_winner_index?: number | null;
  recurrence: string;
  retry_count?: number;
  last_error?: string;
  created_at: string;
  updated_at?: string;
  scheduled_at?: string | null;
  published_at?: string | null;
  edited?: number;
}

export interface PostVersion {
  id: number;
  post_id: number;
  version_num: number;
  caption: string;
  hashtags: string;
  call_to_action: string;
  note: string;
  created_at: string;
}

export interface PostComment {
  id: number;
  post_id: number;
  author_name: string;
  body: string;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  kind: 'published' | 'failed' | 'upcoming' | 'info';
  post_id?: number | null;
  is_read: number;
  created_at: string;
}

export interface PublishLogItem {
  id: number;
  post_id: number;
  topic?: string;
  platform: string;
  status: string;
  response_detail: string;
  attempt: number;
  created_at: string;
}

export interface TeamMember {
  id: number;
  member_email: string;
  member_name: string;
  role: 'admin' | 'editor' | 'viewer';
  status: string;
  created_at: string;
}
