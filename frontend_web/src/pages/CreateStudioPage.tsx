import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Hash,
  History,
  Image as ImageIcon,
  Link2,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Send,
  ShieldAlert,
  Sparkles,
  Split,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useToast } from '../context/ToastContext';
import { PlatformPreview } from '../components/PlatformPreview';
import type {
  BrandSettings,
  GeneratedDraft,
  ImageVariant,
  Post,
  PostStatus,
  PostVersion,
  SimilarityWarning,
} from '../types';

interface CreateStudioPageProps {
  initialTopic?: string;
  editingPost?: Post | null;
  onClearEditing: () => void;
  onSaved: () => void;
}

const PLATFORMS = ['LinkedIn', 'Instagram', 'Twitter/X', 'Facebook'] as const;
const PLATFORM_LIMITS: Record<string, number> = {
  LinkedIn: 3000,
  Instagram: 2200,
  'Twitter/X': 280,
  Facebook: 63206,
};
const QUICK_EMOJIS = ['✨', '📌', '💡', '🚀', '📈', '→', '•', '✓'];

export const CreateStudioPage: React.FC<CreateStudioPageProps> = ({
  initialTopic,
  editingPost,
  onClearEditing,
  onSaved,
}) => {
  const { pushToast } = useToast();
  const [studioMode, setStudioMode] = useState<'single' | 'repurpose' | 'ab'>('single');

  // Left-panel inputs
  const [topic, setTopic] = useState(initialTopic || '');
  const [platform, setPlatform] = useState<'LinkedIn' | 'Instagram' | 'Twitter/X' | 'Facebook'>('LinkedIn');
  const [tone, setTone] = useState('Professional');
  const [audience, setAudience] = useState('');
  const [language, setLanguage] = useState('English');
  const [lengthPref, setLengthPref] = useState<'short' | 'medium' | 'long'>('medium');
  const [ctaGoal, setCtaGoal] = useState('');
  const [includeHashtags, setIncludeHashtags] = useState(true);

  // Repurpose & A/B states
  const [repurposeUrl, setRepurposeUrl] = useState('');
  const [repurposeText, setRepurposeText] = useState('');
  const [repurposedItems, setRepurposedItems] = useState<any[]>([]);
  const [abResult, setAbResult] = useState<any>(null);

  // Brand settings & similarity check
  const [brandSettings, setBrandSettings] = useState<BrandSettings | null>(null);
  const [similarity, setSimilarity] = useState<SimilarityWarning | null>(null);

  // Generated / Active editor state + undo/redo stack
  const [draft, setDraft] = useState<GeneratedDraft | null>(null);
  const [caption, setCaption] = useState('');
  const [undoStack, setUndoStack] = useState<string[]>([]);
  const [redoStack, setRedoStack] = useState<string[]>([]);
  const [hashtags, setHashtags] = useState('');
  const [cta, setCta] = useState('');
  const [altText, setAltText] = useState('');
  const [selectedVarIdx, setSelectedVarIdx] = useState(0);
  const [selectedImageIdx, setSelectedImageIdx] = useState(0);
  const [previewPlatform, setPreviewPlatform] = useState<'LinkedIn' | 'Instagram' | 'Twitter/X' | 'Facebook'>('LinkedIn');
  const [approvalStatus, setApprovalStatus] = useState<PostStatus>('draft');
  const [tagsInput, setTagsInput] = useState('');

  // Scheduling controls
  const [schedDate, setSchedDate] = useState(() => {
    const d = new Date(Date.now() + 86400000);
    return d.toISOString().slice(0, 10);
  });
  const [schedTime, setSchedTime] = useState('09:15');
  const [recurrence, setRecurrence] = useState('Once');

  // Versioning, hashtags research & loading
  const [versions, setVersions] = useState<PostVersion[]>([]);
  const [hashtagResearch, setHashtagResearch] = useState<any>(null);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenNonce, setRegenNonce] = useState(1);

  useEffect(() => {
    apiRequest<{ settings: BrandSettings | null }>('/api/settings')
      .then((res) => {
        if (res.settings) {
          setBrandSettings(res.settings);
          setAudience((prev) => prev || res.settings!.target_audience || '');
          setTone((prev) => prev || res.settings!.writing_tone || 'Professional');
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (initialTopic) setTopic(initialTopic);
  }, [initialTopic]);

  useEffect(() => {
    if (!editingPost) return;
    setTopic(editingPost.topic || '');
    const p = (PLATFORMS.includes(editingPost.platform as any) ? editingPost.platform : 'LinkedIn') as any;
    setPlatform(p);
    setPreviewPlatform(p);
    setCaption(editingPost.caption || '');
    setHashtags(editingPost.hashtags || '');
    setCta(editingPost.call_to_action || '');
    setAltText(editingPost.alt_text || '');
    setApprovalStatus(editingPost.status || 'draft');
    setTagsInput((editingPost.tags || []).join(', '));
    setRecurrence(editingPost.recurrence || 'Once');
    setDraft({
      topic: editingPost.topic,
      platform: editingPost.platform,
      tone: 'Professional',
      language: editingPost.language || 'English',
      length_pref: editingPost.length_pref || 'medium',
      caption: editingPost.caption,
      alternative_captions: editingPost.alternative_captions?.length
        ? editingPost.alternative_captions
        : [editingPost.caption],
      hashtags: editingPost.hashtags,
      call_to_action: editingPost.call_to_action,
      emojis: editingPost.emojis,
      content_angle: editingPost.content_angle,
      image_prompt: editingPost.image_prompt,
      image_url: editingPost.image_url,
      image_variants: editingPost.image_variants || [],
      alt_text: editingPost.alt_text || '',
      suggested_post_time: editingPost.scheduled_at ? editingPost.scheduled_at.slice(11, 16) : '09:15',
      quality_scores: editingPost.quality_scores || undefined,
      claims_to_verify: editingPost.claims_to_verify || [],
      safety_check: editingPost.safety_check || undefined,
    });
    apiRequest<{ versions: PostVersion[] }>(`/api/posts/${editingPost.id}`)
      .then((res) => setVersions(res.versions || []))
      .catch(() => {});
  }, [editingPost]);

  // Debounced RAG similarity check on topic
  useEffect(() => {
    if (topic.trim().length < 5) {
      setSimilarity(null);
      return;
    }
    const timer = setTimeout(() => {
      apiRequest<SimilarityWarning>(`/api/ai/check-similarity?topic=${encodeURIComponent(topic.trim())}`, {
        method: 'POST',
      })
        .then(setSimilarity)
        .catch(() => {});
    }, 450);
    return () => clearTimeout(timer);
  }, [topic]);

  const applyCaptionEdit = (nextCaption: string) => {
    setUndoStack((prev) => [...prev.slice(-25), caption]);
    setRedoStack([]);
    setCaption(nextCaption);
  };

  const handleUndo = () => {
    if (!undoStack.length) return;
    const prev = undoStack[undoStack.length - 1];
    setUndoStack((s) => s.slice(0, -1));
    setRedoStack((s) => [...s, caption]);
    setCaption(prev);
  };

  const handleRedo = () => {
    if (!redoStack.length) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((s) => s.slice(0, -1));
    setUndoStack((s) => [...s, caption]);
    setCaption(next);
  };

  const handleGenerate = async () => {
    if (!topic.trim()) return;
    setGenerating(true);
    const isRegen = Boolean(draft);
    const nextNonce = isRegen ? regenNonce + 1 : regenNonce;
    if (isRegen) setRegenNonce(nextNonce);
    try {
      const res = await apiRequest<{ data: GeneratedDraft }>('/api/ai/generate', {
        method: 'POST',
        body: JSON.stringify({
          topic: topic.trim(),
          platform,
          tone,
          audience: audience || brandSettings?.target_audience || 'Professionals',
          language,
          length_pref: lengthPref,
          cta_goal: ctaGoal || undefined,
          include_hashtags: includeHashtags,
          regen_nonce: nextNonce,
          bypass_cache: isRegen,
        }),
      });
      const d = res.data;
      setDraft(d);
      setCaption(d.caption);
      setUndoStack([]);
      setRedoStack([]);
      setHashtags(d.hashtags || '');
      setCta(d.call_to_action || '');
      setAltText(d.alt_text || '');
      setSelectedVarIdx(0);
      setSelectedImageIdx(0);
      setPreviewPlatform(platform);
      if (d.suggested_post_time) setSchedTime(d.suggested_post_time);
      if (d.similarity_warning) setSimilarity(d.similarity_warning);
      pushToast(
        d.generation_mode === 'offline_demo'
          ? 'Generated with offline demo engine (add Gemini key in Settings for live AI).'
          : 'Post generated via 4-stage Gemini critique pipeline.',
        'success'
      );
    } catch (err: any) {
      pushToast(err.message || 'Generation failed', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerateImages = async () => {
    const nextNonce = regenNonce + 1;
    setRegenNonce(nextNonce);
    try {
      const res = await apiRequest<{ variants: ImageVariant[]; alt_text: string; primary_prompt: string }>(
        `/api/ai/regenerate-images?topic=${encodeURIComponent(topic)}&caption=${encodeURIComponent(caption.slice(0, 180))}&nonce=${nextNonce}`,
        { method: 'POST' }
      );
      setDraft((prev) =>
        prev
          ? {
              ...prev,
              image_variants: res.variants,
              image_url: res.variants[0]?.url || prev.image_url,
              image_prompt: res.primary_prompt,
              alt_text: res.alt_text,
            }
          : prev
      );
      setAltText(res.alt_text);
      setSelectedImageIdx(0);
      pushToast('Generated 3 fresh visual variants.', 'success');
    } catch (err: any) {
      pushToast(err.message || 'Image regeneration failed', 'error');
    }
  };

  const handleResearchHashtags = async () => {
    try {
      const res = await apiRequest('/api/ai/hashtags', {
        method: 'POST',
        body: JSON.stringify({ topic: topic || 'content strategy', caption, platform, count: 15 }),
      });
      setHashtagResearch(res);
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  const handleRepurpose = async () => {
    setGenerating(true);
    try {
      const res = await apiRequest<{ posts: any[] }>('/api/ai/repurpose', {
        method: 'POST',
        body: JSON.stringify({
          source_url: repurposeUrl.trim() || undefined,
          source_text: repurposeText.trim() || undefined,
          platforms: [...PLATFORMS],
          tone,
        }),
      });
      setRepurposedItems(res.posts || []);
      pushToast(`Repurposed into ${res.posts?.length || 0} platform drafts.`, 'success');
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleABGenerate = async () => {
    if (!topic.trim()) return;
    setGenerating(true);
    try {
      const res = await apiRequest('/api/ai/ab-test', {
        method: 'POST',
        body: JSON.stringify({ topic: topic.trim(), platform, tone }),
      });
      setAbResult(res);
      pushToast('A/B test variants generated.', 'success');
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setGenerating(false);
    }
  };

  const persistPost = async (targetStatus: PostStatus) => {
    if (!caption.trim()) {
      pushToast('Write or generate a caption first.', 'error');
      return;
    }
    setSaving(true);
    try {
      const activeImg = draft?.image_variants?.[selectedImageIdx];
      const scheduledIso =
        targetStatus === 'scheduled' ? `${schedDate}T${schedTime}:00` : null;
      const tags = tagsInput
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);

      const payload = {
        topic: topic.trim() || 'Untitled',
        platform,
        caption,
        alternative_captions: draft?.alternative_captions || [caption],
        hashtags,
        call_to_action: cta,
        image_prompt: activeImg?.prompt || draft?.image_prompt || '',
        image_url: activeImg?.url || draft?.image_url || '',
        image_variants: draft?.image_variants || [],
        alt_text: altText,
        emojis: draft?.emojis || '',
        content_angle: draft?.content_angle || '',
        language,
        length_pref: lengthPref,
        quality_scores: draft?.quality_scores || null,
        claims_to_verify: draft?.claims_to_verify || [],
        safety_check: draft?.safety_check || null,
        posting_time_reason: draft?.posting_time?.reasoning || '',
        posting_time_confidence: draft?.posting_time?.confidence || 'medium',
        tags,
        recurrence,
        status: targetStatus,
        scheduled_at: scheduledIso,
      };

      let savedId = editingPost?.id;
      if (savedId) {
        await apiRequest(`/api/posts/${savedId}`, {
          method: 'PUT',
          body: JSON.stringify({ ...payload, version_note: `Saved as ${targetStatus}` }),
        });
      } else {
        const res = await apiRequest<{ post_id: number }>('/api/posts', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        savedId = res.post_id;
      }

      if (targetStatus === 'published' && savedId) {
        await apiRequest(`/api/posts/${savedId}/publish`, { method: 'POST' });
      } else if (targetStatus === 'scheduled' && savedId && scheduledIso) {
        await apiRequest('/api/schedule', {
          method: 'POST',
          body: JSON.stringify({
            post_id: savedId,
            scheduled_at: scheduledIso,
            frequency: recurrence,
            timezone: brandSettings?.timezone || 'Asia/Kolkata',
          }),
        });
      }

      pushToast(`Post ${targetStatus === 'scheduled' ? 'scheduled' : targetStatus}!`, 'success');
      onClearEditing();
      onSaved();
    } catch (err: any) {
      pushToast(err.message || 'Save failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  const activeImg = draft?.image_variants?.[selectedImageIdx];
  const charLimit = PLATFORM_LIMITS[platform] || 2200;
  const charPct = Math.min(100, Math.round((caption.length / charLimit) * 100));

  return (
    <div className="space-y-6">
      {/* Header & Mode Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div>
          <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            {editingPost ? `Editing Post #${editingPost.id}` : 'Multi-Stage Generation'}
          </div>
          <h1 className="font-serif-display text-3xl font-medium mt-1">Studio</h1>
        </div>

        <div className="flex items-center gap-1 p-1 rounded-md border w-fit" style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}>
          {[
            { id: 'single', label: 'Single Post', icon: <Sparkles className="w-3.5 h-3.5" /> },
            { id: 'repurpose', label: 'Repurpose URL/Text', icon: <Link2 className="w-3.5 h-3.5" /> },
            { id: 'ab', label: 'A/B Test', icon: <Split className="w-3.5 h-3.5" /> },
          ].map((m) => (
            <button
              key={m.id}
              onClick={() => setStudioMode(m.id as any)}
              className="px-3 py-1.5 rounded text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
              style={{
                background: studioMode === m.id ? 'var(--text)' : 'transparent',
                color: studioMode === m.id ? 'var(--bg)' : 'var(--text-secondary)',
              }}
            >
              {m.icon}
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* Mode 2: Content Repurposing */}
      {studioMode === 'repurpose' && (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 ed-card p-5 space-y-4 h-fit">
            <h2 className="text-sm font-semibold">Turn 1 Blog URL or Note into 4 Platform Posts</h2>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Article / Blog URL</label>
              <input
                className="ed-input"
                placeholder="https://example.com/blog/shipping-fast"
                value={repurposeUrl}
                onChange={(e) => setRepurposeUrl(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Or Paste Source Text / Transcript</label>
              <textarea
                className="ed-input min-h-36"
                placeholder="Paste newsletter issue, release notes, or rough bullet points..."
                value={repurposeText}
                onChange={(e) => setRepurposeText(e.target.value)}
              />
            </div>
            <button
              onClick={handleRepurpose}
              disabled={generating || (!repurposeUrl.trim() && !repurposeText.trim())}
              className="btn-accent w-full py-2.5 text-sm"
            >
              {generating ? 'Repurposing...' : 'Generate Posts for All Platforms'}
            </button>
          </div>

          <div className="lg:col-span-7 space-y-4">
            {repurposedItems.length === 0 ? (
              <div className="ed-card p-10 text-center text-sm" style={{ color: 'var(--text-muted)', borderStyle: 'dashed' }}>
                Repurposed drafts for LinkedIn, Instagram, X, and Facebook will appear here.
              </div>
            ) : (
              repurposedItems.map((item, idx) => (
                <div key={idx} className="ed-card p-4 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono-meta font-semibold px-2 py-0.5 rounded" style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}>
                      {item.platform}
                    </span>
                    <button
                      onClick={() => {
                        setStudioMode('single');
                        setPlatform(item.platform);
                        setPreviewPlatform(item.platform);
                        setTopic(item.hook_note || 'Repurposed insight');
                        setCaption(item.caption);
                        setHashtags(item.hashtags || '');
                        setCta(item.call_to_action || '');
                      }}
                      className="btn-ghost px-3 py-1 text-xs"
                    >
                      Open in Editor →
                    </button>
                  </div>
                  <p className="text-sm whitespace-pre-wrap">{item.caption}</p>
                  <div className="text-xs font-mono-meta" style={{ color: 'var(--text-muted)' }}>{item.hashtags}</div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* Mode 3: A/B Variant Generator */}
      {studioMode === 'ab' && (
        <div className="ed-card p-5 space-y-5">
          <div className="grid sm:grid-cols-4 gap-3 items-end">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold mb-1.5">Topic to Test</label>
              <input className="ed-input" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g. Async standups for remote engineers" />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1.5">Platform</label>
              <select className="ed-input" value={platform} onChange={(e) => setPlatform(e.target.value as any)}>
                {PLATFORMS.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </div>
            <button onClick={handleABGenerate} disabled={generating || !topic.trim()} className="btn-accent py-2 px-4 text-sm">
              {generating ? 'Testing...' : 'Generate A/B Pair'}
            </button>
          </div>

          {abResult && (
            <div className="space-y-4">
              <div className="p-3.5 rounded-md border flex flex-wrap items-center justify-between gap-2" style={{ borderColor: 'var(--accent)', background: 'var(--accent-soft)' }}>
                <div className="text-xs">
                  <strong>Recommended Winner: Variant {abResult.recommended_winner}</strong> — {abResult.winner_reason}
                </div>
                <span className="font-mono-meta text-xs font-semibold">{abResult.predicted_lift}</span>
              </div>
              <div className="grid md:grid-cols-2 gap-4">
                {(['A', 'B'] as const).map((letter) => {
                  const text = letter === 'A' ? abResult.variant_a : abResult.variant_b;
                  const isWinner = abResult.recommended_winner === letter;
                  return (
                    <div key={letter} className="ed-card p-4 space-y-3" style={{ borderColor: isWinner ? 'var(--text)' : 'var(--border)' }}>
                      <div className="flex items-center justify-between">
                        <span className="font-mono-meta text-xs font-bold">VARIANT {letter}</span>
                        {isWinner && (
                          <span className="text-[11px] font-mono-meta px-2 py-0.5 rounded font-semibold" style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}>
                            RECOMMENDED
                          </span>
                        )}
                      </div>
                      <p className="text-sm whitespace-pre-wrap leading-relaxed">{text}</p>
                      <button
                        onClick={() => {
                          setStudioMode('single');
                          setCaption(text);
                        }}
                        className="btn-ghost px-3 py-1.5 text-xs"
                      >
                        Use Variant {letter} in Studio
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Mode 1: Single Post Create Studio (Split Left Inputs / Right Live Preview & Critique) */}
      {studioMode === 'single' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          {/* LEFT PANEL: Inputs & Controls */}
          <div className="lg:col-span-5 space-y-4">
            <div className="ed-card p-5 space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1.5" htmlFor="studio-topic">Topic or Core Idea *</label>
                <textarea
                  id="studio-topic"
                  className="ed-input min-h-20"
                  placeholder="e.g. How small product teams avoid burnout during release weeks"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                />
              </div>

              {/* RAG Semantic Duplicate Warning */}
              {similarity && similarity.is_duplicate && (
                <div
                  className="p-3 rounded-md border text-xs space-y-2"
                  style={{ background: 'var(--warning-bg)', borderColor: 'var(--warning)', color: 'var(--text)' }}
                >
                  <div className="font-semibold flex items-center gap-1.5" style={{ color: 'var(--warning)' }}>
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    Similar Topic Detected ({Math.round(similarity.max_similarity * 100)}% match)
                  </div>
                  <p style={{ color: 'var(--text-secondary)' }}>{similarity.explanation}</p>
                  {similarity.fresh_angles.length > 0 && (
                    <div className="space-y-1 pt-1">
                      <div className="font-mono-meta text-[10px] uppercase">Try a fresh angle:</div>
                      {similarity.fresh_angles.map((ang, i) => (
                        <button
                          key={i}
                          type="button"
                          onClick={() => setTopic(ang)}
                          className="block w-full text-left px-2 py-1 rounded border text-[11px] hover:opacity-80"
                          style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}
                        >
                          {ang}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Platform</label>
                  <select
                    className="ed-input"
                    value={platform}
                    onChange={(e) => {
                      const p = e.target.value as any;
                      setPlatform(p);
                      setPreviewPlatform(p);
                    }}
                  >
                    {PLATFORMS.map((p) => <option key={p} value={p}>{p}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Tone</label>
                  <select className="ed-input" value={tone} onChange={(e) => setTone(e.target.value)}>
                    {['Professional', 'Casual', 'Educational', 'Storytelling', 'Conversational', 'Humorous', 'Inspirational', 'Promotional'].map((t) => (
                      <option key={t} value={t}>{t}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Audience</label>
                  <input
                    className="ed-input"
                    placeholder="e.g. SaaS founders"
                    value={audience}
                    onChange={(e) => setAudience(e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Language</label>
                  <select className="ed-input" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    {['English', 'Spanish', 'French', 'German', 'Hindi', 'Portuguese'].map((l) => (
                      <option key={l} value={l}>{l}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 items-center">
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Length</label>
                  <select className="ed-input" value={lengthPref} onChange={(e) => setLengthPref(e.target.value as any)}>
                    <option value="short">Short &amp; Punchy</option>
                    <option value="medium">Medium</option>
                    <option value="long">Long-Form</option>
                  </select>
                </div>
                <label className="flex items-center gap-2 text-xs font-medium pt-5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeHashtags}
                    onChange={(e) => setIncludeHashtags(e.target.checked)}
                  />
                  Include Hashtags
                </label>
              </div>

              <div>
                <label className="block text-xs font-semibold mb-1.5">Call-to-Action Goal</label>
                <input
                  className="ed-input"
                  placeholder="e.g. Invite replies or drive newsletter clicks"
                  value={ctaGoal}
                  onChange={(e) => setCtaGoal(e.target.value)}
                />
              </div>

              <button
                onClick={handleGenerate}
                disabled={generating || !topic.trim()}
                className="btn-accent w-full py-2.5 text-sm inline-flex items-center justify-center gap-2"
              >
                <Sparkles className="w-4 h-4" />
                {generating ? 'Running 4-Stage Pipeline...' : draft ? 'Regenerate Post' : 'Generate with AI Pipeline'}
              </button>
            </div>

            {/* Quality Score & Guardrails Card */}
            {draft?.quality_scores && (
              <div className="ed-card p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono-meta uppercase tracking-wider font-semibold">Quality Audit</span>
                  <span
                    className="font-mono-meta text-sm font-bold px-2.5 py-0.5 rounded"
                    style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
                  >
                    {draft.quality_scores.overall}/100
                  </span>
                </div>

                <div className="space-y-2 text-xs">
                  {[
                    ['Hook Strength', draft.quality_scores.hook_strength],
                    ['Clarity', draft.quality_scores.clarity],
                    ['Engagement', draft.quality_scores.engagement_potential],
                    ['Readability', draft.quality_scores.readability],
                    ['Brand Fit', draft.quality_scores.brand_fit],
                  ].map(([label, val]) => (
                    <div key={String(label)} className="space-y-1">
                      <div className="flex justify-between font-mono-meta text-[11px]">
                        <span>{label}</span>
                        <span>{val}</span>
                      </div>
                      <div className="h-1.5 rounded-full overflow-hidden" style={{ background: 'var(--surface-subtle)' }}>
                        <div className="h-full rounded-full" style={{ width: `${val}%`, background: 'var(--text)' }} />
                      </div>
                    </div>
                  ))}
                </div>

                {draft.quality_scores.suggestions?.length > 0 && (
                  <div className="pt-2 border-t space-y-1 text-xs" style={{ borderColor: 'var(--border)' }}>
                    <div className="font-semibold">Editorial Suggestions</div>
                    {draft.quality_scores.suggestions.map((s, i) => (
                      <div key={i} style={{ color: 'var(--text-secondary)' }}>• {s}</div>
                    ))}
                  </div>
                )}

                {/* Fact / Safety Guardrails */}
                <div className="pt-2 border-t space-y-2 text-xs" style={{ borderColor: 'var(--border)' }}>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold inline-flex items-center gap-1.5">
                      <ShieldAlert className="w-3.5 h-3.5" /> Safety &amp; Claims Check
                    </span>
                    <span
                      className="font-mono-meta text-[11px] uppercase"
                      style={{ color: draft.safety_check?.safety_status === 'pass' ? 'var(--success)' : 'var(--warning)' }}
                    >
                      {draft.safety_check?.safety_status || 'pass'}
                    </span>
                  </div>
                  {(draft.claims_to_verify || []).length > 0 ? (
                    <div className="p-2 rounded border" style={{ borderColor: 'var(--warning)', background: 'var(--warning-bg)' }}>
                      <div className="font-semibold mb-1">Claims to verify before publishing:</div>
                      {draft.claims_to_verify!.map((c, i) => <div key={i}>• {c}</div>)}
                    </div>
                  ) : (
                    <div className="inline-flex items-center gap-1.5" style={{ color: 'var(--text-muted)' }}>
                      <CheckCircle2 className="w-3.5 h-3.5" /> No unverified numeric claims detected.
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* RIGHT PANEL: Live Previews, Inline Editor, Image Variants, Schedule */}
          <div className="lg:col-span-7 space-y-5">
            {generating ? (
              <div className="ed-card p-6 space-y-4">
                <div className="ed-skeleton h-6 w-48" />
                <div className="ed-skeleton h-52 w-full" />
                <div className="ed-skeleton h-28 w-full" />
              </div>
            ) : (
              <>
                {/* Live Multi-Platform Preview */}
                <div className="ed-card p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3" style={{ borderColor: 'var(--border)' }}>
                    <span className="text-xs font-mono-meta uppercase tracking-wider font-semibold">
                      Live Network Preview
                    </span>
                    <div className="flex items-center gap-1">
                      {PLATFORMS.map((p) => (
                        <button
                          key={p}
                          onClick={() => setPreviewPlatform(p)}
                          className="px-2.5 py-1 rounded text-xs font-medium"
                          style={{
                            background: previewPlatform === p ? 'var(--text)' : 'transparent',
                            color: previewPlatform === p ? 'var(--bg)' : 'var(--text-muted)',
                          }}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  </div>

                  <PlatformPreview
                    platform={previewPlatform}
                    brandName={brandSettings?.brand_name || 'ASMCC'}
                    caption={caption || 'Your generated or drafted caption will preview live here across Instagram, LinkedIn, X, and Facebook.'}
                    hashtags={hashtags}
                    cta={cta}
                    imageUrl={activeImg?.url}
                    fallbackSvg={activeImg?.fallback_svg_data_uri}
                    altText={altText}
                  />
                </div>

                {/* Inline Rich Editor + 3 Variations */}
                <div className="ed-card p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold">Inline Editor</h3>
                    <div className="flex items-center gap-1.5">
                      <button onClick={handleUndo} disabled={!undoStack.length} className="btn-ghost p-1.5" title="Undo">
                        <RotateCcw className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={handleRedo} disabled={!redoStack.length} className="btn-ghost p-1.5" title="Redo">
                        <RotateCw className="w-3.5 h-3.5" />
                      </button>
                      <span
                        className="font-mono-meta text-xs px-2 py-0.5 rounded border"
                        style={{
                          borderColor: caption.length > charLimit ? 'var(--danger)' : 'var(--border)',
                          color: caption.length > charLimit ? 'var(--danger)' : 'var(--text-muted)',
                        }}
                      >
                        {caption.length}/{charLimit} ({charPct}%)
                      </span>
                    </div>
                  </div>

                  {/* 3 Variations Pills */}
                  {draft?.alternative_captions && draft.alternative_captions.length > 1 && (
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Variations:</span>
                      {draft.alternative_captions.map((altCap, idx) => (
                        <button
                          key={idx}
                          onClick={() => {
                            setSelectedVarIdx(idx);
                            applyCaptionEdit(altCap);
                          }}
                          className="px-2.5 py-1 rounded text-xs font-medium border"
                          style={{
                            borderColor: selectedVarIdx === idx ? 'var(--text)' : 'var(--border)',
                            background: selectedVarIdx === idx ? 'var(--surface-subtle)' : 'transparent',
                          }}
                        >
                          Option {idx + 1}
                        </button>
                      ))}
                    </div>
                  )}

                  <textarea
                    className="ed-input min-h-40 font-normal leading-relaxed"
                    value={caption}
                    onChange={(e) => applyCaptionEdit(e.target.value)}
                    placeholder="Write or refine your caption..."
                  />

                  {/* Quick Emoji Picker */}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1">
                      <span className="text-xs mr-1" style={{ color: 'var(--text-muted)' }}>Quick insert:</span>
                      {QUICK_EMOJIS.map((em) => (
                        <button
                          key={em}
                          type="button"
                          onClick={() => applyCaptionEdit(`${caption}${caption && !caption.endsWith(' ') ? ' ' : ''}${em}`)}
                          className="px-2 py-0.5 text-xs rounded border hover:opacity-80"
                          style={{ borderColor: 'var(--border)' }}
                        >
                          {em}
                        </button>
                      ))}
                    </div>
                    <button onClick={handleResearchHashtags} type="button" className="btn-ghost px-2.5 py-1 text-xs inline-flex items-center gap-1">
                      <Hash className="w-3.5 h-3.5" /> Suggest Hashtags
                    </button>
                  </div>

                  {hashtagResearch && (
                    <div className="p-3 rounded border text-xs space-y-2" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
                      <div className="font-semibold">Click any tag to append:</div>
                      <div className="flex flex-wrap gap-1.5">
                        {[...(hashtagResearch.broad || []), ...(hashtagResearch.niche || []), ...(hashtagResearch.long_tail || [])].map((tag: string, i: number) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() => setHashtags((h) => (h.includes(tag) ? h : `${h} ${tag}`.trim()))}
                            className="px-2 py-0.5 rounded border font-mono-meta"
                            style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}
                          >
                            {tag}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold mb-1">Hashtags</label>
                      <input className="ed-input font-mono-meta text-xs" value={hashtags} onChange={(e) => setHashtags(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Call-to-Action</label>
                      <input className="ed-input text-xs" value={cta} onChange={(e) => setCta(e.target.value)} />
                    </div>
                  </div>

                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold mb-1">Tags (comma-separated)</label>
                      <input className="ed-input text-xs" placeholder="product, launch, q4" value={tagsInput} onChange={(e) => setTagsInput(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Workflow Status</label>
                      <select className="ed-input text-xs" value={approvalStatus} onChange={(e) => setApprovalStatus(e.target.value as PostStatus)}>
                        <option value="draft">Draft</option>
                        <option value="review">In Review</option>
                        <option value="approved">Approved</option>
                      </select>
                    </div>
                  </div>
                </div>

                {/* 3 Image Variants + Alt Text */}
                {draft?.image_variants && draft.image_variants.length > 0 && (
                  <div className="ed-card p-5 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold inline-flex items-center gap-2">
                        <ImageIcon className="w-4 h-4" /> Visual Variants (No-Text Prompt Builder)
                      </span>
                      <button onClick={handleRegenerateImages} className="btn-ghost px-2.5 py-1 text-xs inline-flex items-center gap-1.5">
                        <RefreshCw className="w-3.5 h-3.5" /> Regenerate 3
                      </button>
                    </div>
                    <div className="grid grid-cols-3 gap-3">
                      {draft.image_variants.map((variant, idx) => (
                        <button
                          key={variant.id}
                          type="button"
                          onClick={() => setSelectedImageIdx(idx)}
                          className="rounded-md overflow-hidden border text-left transition-all"
                          style={{
                            borderColor: selectedImageIdx === idx ? 'var(--text)' : 'var(--border)',
                            outline: selectedImageIdx === idx ? '2px solid var(--accent)' : 'none',
                          }}
                        >
                          <img
                            src={variant.url}
                            alt={variant.style}
                            onError={(e) => {
                              if (variant.fallback_svg_data_uri) {
                                (e.currentTarget as HTMLImageElement).src = variant.fallback_svg_data_uri;
                              }
                            }}
                            className="w-full h-24 object-cover"
                          />
                          <div className="px-2 py-1 text-[11px] font-medium truncate">{variant.style}</div>
                        </button>
                      ))}
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">WCAG Alt Text</label>
                      <input className="ed-input text-xs" value={altText} onChange={(e) => setAltText(e.target.value)} />
                    </div>
                  </div>
                )}

                {/* Smart Posting Time + Schedule / Save / Publish */}
                <div className="ed-card p-5 space-y-4">
                  {draft?.posting_time && (
                    <div className="p-3 rounded border text-xs space-y-1" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
                      <div className="flex items-center justify-between">
                        <span className="font-semibold inline-flex items-center gap-1.5">
                          <CalendarClock className="w-3.5 h-3.5" />
                          Recommended Slot: {draft.posting_time.recommended_day} at {draft.posting_time.recommended_time} ({draft.posting_time.timezone})
                        </span>
                        <span className="font-mono-meta uppercase px-2 py-0.5 rounded" style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}>
                          {draft.posting_time.confidence} confidence
                        </span>
                      </div>
                      <p style={{ color: 'var(--text-secondary)' }}>{draft.posting_time.reasoning}</p>
                    </div>
                  )}

                  <div className="grid sm:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs font-semibold mb-1">Schedule Date</label>
                      <input type="date" className="ed-input text-xs" value={schedDate} onChange={(e) => setSchedDate(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Time</label>
                      <input type="time" className="ed-input text-xs" value={schedTime} onChange={(e) => setSchedTime(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold mb-1">Recurrence</label>
                      <select className="ed-input text-xs" value={recurrence} onChange={(e) => setRecurrence(e.target.value)}>
                        <option value="Once">Once</option>
                        <option value="Daily">Daily</option>
                        <option value="Weekly">Weekly</option>
                        <option value="Monthly">Monthly</option>
                      </select>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2.5 pt-1">
                    <button onClick={() => persistPost(approvalStatus)} disabled={saving} className="btn-ghost px-4 py-2 text-sm">
                      Save as {approvalStatus.charAt(0).toUpperCase() + approvalStatus.slice(1)}
                    </button>
                    <button onClick={() => persistPost('scheduled')} disabled={saving} className="btn-primary px-4 py-2 text-sm inline-flex items-center gap-1.5">
                      <CalendarClock className="w-4 h-4" /> Schedule Post
                    </button>
                    <button onClick={() => persistPost('published')} disabled={saving} className="btn-accent px-4 py-2 text-sm inline-flex items-center gap-1.5 ml-auto">
                      <Send className="w-4 h-4" /> Publish Now
                    </button>
                  </div>
                </div>

                {/* Version History */}
                {versions.length > 0 && (
                  <div className="ed-card p-4 space-y-2">
                    <div className="text-xs font-semibold flex items-center gap-1.5">
                      <History className="w-3.5 h-3.5" /> Version History ({versions.length})
                    </div>
                    <div className="space-y-1.5 max-h-40 overflow-y-auto">
                      {versions.map((v) => (
                        <div key={v.id} className="flex items-center justify-between text-xs p-2 rounded border" style={{ borderColor: 'var(--border)' }}>
                          <div className="truncate pr-3">
                            <span className="font-mono-meta font-semibold">v{v.version_num}</span> · {v.note} ·{' '}
                            <span style={{ color: 'var(--text-muted)' }}>{v.caption.slice(0, 60)}...</span>
                          </div>
                          <button
                            onClick={() => {
                              applyCaptionEdit(v.caption);
                              setHashtags(v.hashtags || '');
                              setCta(v.call_to_action || '');
                              pushToast(`Restored v${v.version_num}`, 'info');
                            }}
                            className="btn-ghost px-2 py-0.5 text-[11px] shrink-0"
                          >
                            Restore
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
