import React, { useEffect, useState } from 'react';
import {
  ArrowUpRight,
  Calendar,
  Clock,
  PenSquare,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useToast } from '../context/ToastContext';
import type { AppPage, BrandSettings, Post } from '../types';

interface DashboardPageProps {
  onNavigate: (page: AppPage) => void;
  onQuickCreate: (topic: string) => void;
  onEditPost: (post: Post) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  onNavigate,
  onQuickCreate,
  onEditPost,
}) => {
  const [data, setData] = useState<any>(null);
  const [trends, setTrends] = useState<any[]>([]);
  const [quickTopic, setQuickTopic] = useState('');
  const [loading, setLoading] = useState(true);
  const { pushToast } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const [dashRes, trendRes] = await Promise.all([
        apiRequest('/api/dashboard'),
        apiRequest<{ trends: any[] }>('/api/ai/trends?count=4'),
      ]);
      setData(dashRes);
      setTrends(trendRes.trends || []);
    } catch (err: any) {
      pushToast(err.message || 'Failed loading dashboard', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <div key={i} className="ed-skeleton h-24" />)}
        </div>
        <div className="ed-skeleton h-40" />
      </div>
    );
  }

  const stats = data?.stats || { total: 0, scheduled: 0, published: 0, engagement_estimate: 0 };
  const upcoming: Post | null = data?.upcoming_post || null;
  const activity: any[] = data?.recent_activity || [];
  const settings: BrandSettings | null = data?.settings || null;
  const rag = data?.rag || { posts_in_memory: 0 };
  const scheduler = data?.scheduler || { running: false, job_count: 0 };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div>
          <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            Workspace Overview
          </div>
          <h1 className="font-serif-display text-3xl font-medium mt-1">
            {settings?.brand_name ? `${settings.brand_name} Editorial Desk` : 'Editorial Dashboard'}
          </h1>
        </div>
        <button onClick={() => onNavigate('create')} className="btn-accent px-4 py-2 text-sm inline-flex items-center gap-2 w-fit">
          <PenSquare className="w-4 h-4" /> New Post
        </button>
      </div>

      {/* Onboarding Banner if incomplete */}
      {!settings?.onboarding_done && (
        <div className="ed-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3" style={{ borderColor: 'var(--accent)' }}>
          <div>
            <div className="text-sm font-semibold">Complete your Brand Voice Profile</div>
            <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              Add your audience, tone, dos/don’ts, and sample posts to sharpen AI output.
            </div>
          </div>
          <button onClick={() => onNavigate('settings')} className="btn-primary px-3.5 py-1.5 text-xs shrink-0">
            Configure Brand Voice
          </button>
        </div>
      )}

      {/* 4 Stats Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Posts Created', value: stats.total, sub: `${stats.drafts || 0} drafts` },
          { label: 'Scheduled', value: stats.scheduled, sub: `${scheduler.job_count || 0} queued jobs` },
          { label: 'Published', value: stats.published, sub: `${rag.posts_in_memory || 0} in RAG` },
          { label: 'Est. Engagement', value: `${stats.engagement_estimate || 0}%`, sub: `Avg score ${stats.avg_quality || 0}/100` },
        ].map((card) => (
          <div key={card.label} className="ed-card p-4">
            <div className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>{card.label}</div>
            <div className="text-3xl font-bold font-mono-meta mt-2">{card.value}</div>
            <div className="text-[11px] font-mono-meta mt-1" style={{ color: 'var(--text-secondary)' }}>{card.sub}</div>
          </div>
        ))}
      </div>

      {/* Quick-Create Box */}
      <div className="ed-card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <div className="text-sm font-semibold flex items-center gap-2">
            <Sparkles className="w-4 h-4" /> Quick Studio Launch
          </div>
          <span className="text-[11px] font-mono-meta" style={{ color: 'var(--text-muted)' }}>
            4-STAGE AI + RAG CHECK
          </span>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (quickTopic.trim()) onQuickCreate(quickTopic.trim());
          }}
          className="flex flex-col sm:flex-row gap-2.5"
        >
          <input
            className="ed-input flex-1"
            placeholder="Enter a topic or idea (e.g. Why weekly shipping rhythms beat big launches)..."
            value={quickTopic}
            onChange={(e) => setQuickTopic(e.target.value)}
          />
          <button type="submit" disabled={!quickTopic.trim()} className="btn-accent px-5 py-2 text-sm shrink-0">
            Open in Studio
          </button>
        </form>

        {trends.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="text-xs inline-flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
              <TrendingUp className="w-3.5 h-3.5" /> Niche ideas:
            </span>
            {trends.map((t, idx) => (
              <button
                key={idx}
                onClick={() => onQuickCreate(t.topic)}
                className="text-xs px-2.5 py-1 rounded border hover:opacity-80 text-left truncate max-w-xs"
                style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}
              >
                {t.topic}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Main 2-Column Area */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
              Next Upcoming Post
            </h2>
            <button onClick={() => onNavigate('calendar')} className="text-xs inline-flex items-center gap-1 underline">
              Calendar <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {upcoming ? (
            <div className="ed-card p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-mono-meta px-2 py-0.5 rounded border" style={{ borderColor: 'var(--border)' }}>
                    {upcoming.platform}
                  </span>
                  <h3 className="text-base font-semibold mt-2">{upcoming.topic}</h3>
                </div>
                <span className="text-xs font-mono-meta inline-flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
                  <Clock className="w-3.5 h-3.5" />
                  {upcoming.scheduled_at ? new Date(upcoming.scheduled_at).toLocaleString() : '—'}
                </span>
              </div>
              <p className="text-sm leading-relaxed line-clamp-3" style={{ color: 'var(--text-secondary)' }}>
                {upcoming.caption}
              </p>
              <div className="flex items-center gap-2 pt-1">
                <button onClick={() => onEditPost(upcoming)} className="btn-ghost px-3 py-1.5 text-xs">
                  Edit in Studio
                </button>
                <button
                  onClick={async () => {
                    await apiRequest(`/api/posts/${upcoming.id}/publish`, { method: 'POST' });
                    pushToast('Post published.', 'success');
                    load();
                  }}
                  className="btn-primary px-3 py-1.5 text-xs"
                >
                  Publish Now
                </button>
              </div>
            </div>
          ) : (
            <div className="ed-card p-8 text-center space-y-3" style={{ borderStyle: 'dashed' }}>
              <Calendar className="w-7 h-7 mx-auto" style={{ color: 'var(--text-muted)' }} />
              <div className="text-sm font-semibold">No scheduled posts in the queue</div>
              <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                Create a draft in Studio or generate a 1-click weekly plan from the Calendar.
              </p>
            </div>
          )}
        </div>

        <div className="lg:col-span-5 space-y-4">
          <h2 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            Recent Activity &amp; System Health
          </h2>

          <div className="ed-card p-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between py-1 border-b" style={{ borderColor: 'var(--border)' }}>
              <span style={{ color: 'var(--text-secondary)' }}>Gemini Pipeline</span>
              <span className="font-mono-meta font-semibold" style={{ color: data?.ai_key_set ? 'var(--success)' : 'var(--warning)' }}>
                {data?.ai_key_set ? 'LIVE API' : 'OFFLINE DEMO'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1 border-b" style={{ borderColor: 'var(--border)' }}>
              <span style={{ color: 'var(--text-secondary)' }}>APScheduler Queue</span>
              <span className="font-mono-meta font-semibold" style={{ color: scheduler.running ? 'var(--success)' : 'var(--danger)' }}>
                {scheduler.running ? `ACTIVE · ${scheduler.job_count} JOBS` : 'STOPPED'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1">
              <span style={{ color: 'var(--text-secondary)' }}>ChromaDB RAG Memory</span>
              <span className="font-mono-meta font-semibold">{rag.posts_in_memory} indexed posts</span>
            </div>
          </div>

          <div className="ed-card divide-y" style={{ borderColor: 'var(--border)' }}>
            {activity.length === 0 ? (
              <div className="p-5 text-center text-xs" style={{ color: 'var(--text-muted)' }}>
                No activity yet. Create your first post to begin tracking.
              </div>
            ) : (
              activity.slice(0, 5).map((item) => (
                <div key={item.id} className="px-4 py-2.5 flex items-center justify-between gap-2 text-xs">
                  <div className="min-w-0">
                    <div className="font-medium truncate">{item.topic || 'Untitled'}</div>
                    <div className="font-mono-meta text-[11px]" style={{ color: 'var(--text-muted)' }}>
                      {item.platform} · {item.status}
                    </div>
                  </div>
                  <span className="font-mono-meta text-[11px] shrink-0" style={{ color: 'var(--text-muted)' }}>
                    #{item.id}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
