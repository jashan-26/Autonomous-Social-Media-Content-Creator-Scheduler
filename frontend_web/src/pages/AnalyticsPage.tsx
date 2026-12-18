import React, { useEffect, useState } from 'react';
import { BarChart3, PlusCircle } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useToast } from '../context/ToastContext';
import type { Post, PublishLogItem } from '../types';

export const AnalyticsPage: React.FC = () => {
  const { pushToast } = useToast();
  const [analytics, setAnalytics] = useState<any>(null);
  const [logs, setLogs] = useState<PublishLogItem[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [loading, setLoading] = useState(true);

  // Manual metrics feedback form (feeds back into RAG)
  const [metricPostId, setMetricPostId] = useState<string>('');
  const [impressions, setImpressions] = useState(1200);
  const [likes, setLikes] = useState(64);
  const [comments, setComments] = useState(11);
  const [shares, setShares] = useState(8);
  const [clicks, setClicks] = useState(29);

  const load = async () => {
    setLoading(true);
    try {
      const [ana, logRes, postRes] = await Promise.all([
        apiRequest('/api/analytics'),
        apiRequest<{ logs: PublishLogItem[] }>('/api/publish-logs'),
        apiRequest<{ posts: Post[] }>('/api/posts'),
      ]);
      setAnalytics(ana);
      setLogs(logRes.logs || []);
      setPosts(postRes.posts || []);
      if (postRes.posts?.length && !metricPostId) {
        setMetricPostId(String(postRes.posts[0].id));
      }
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitMetrics = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!metricPostId) return;
    try {
      await apiRequest(`/api/posts/${metricPostId}/metrics`, {
        method: 'POST',
        body: JSON.stringify({ impressions, likes, comments, shares, clicks }),
      });
      pushToast('Metrics saved & fed back into RAG memory!', 'success');
      load();
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <div key={i} className="ed-skeleton h-24" />)}
        </div>
        <div className="ed-skeleton h-72" />
      </div>
    );
  }

  const days: string[] = analytics?.days || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const buckets: string[] = analytics?.buckets || ['06-11', '11-15', '15-19', '19-23'];
  const heatmap: Record<string, Record<string, number>> = analytics?.heatmap || {};
  const topicEntries = Object.entries(analytics?.topic_distribution || {}) as [string, number][];
  const platformEntries = Object.entries(analytics?.platform_distribution || {}) as [string, number][];
  const metricsList: any[] = analytics?.metrics || [];

  return (
    <div className="space-y-6">
      <div className="border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          Performance Feedback Loop · Best Times Heatmap
        </div>
        <h1 className="font-serif-display text-3xl font-medium mt-1">Analytics</h1>
      </div>

      {/* Top KPI Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: 'Total Posts', value: analytics?.total_posts ?? 0 },
          { label: 'Total Impressions', value: (analytics?.total_impressions ?? 0).toLocaleString() },
          { label: 'Avg Engagement Rate', value: `${analytics?.avg_engagement_rate ?? 0}%` },
          { label: 'Avg AI Quality Score', value: `${analytics?.avg_quality_score ?? 0}/100` },
        ].map((k) => (
          <div key={k.label} className="ed-card p-4">
            <div className="text-xs" style={{ color: 'var(--text-muted)' }}>{k.label}</div>
            <div className="text-2xl font-bold font-mono-meta mt-1.5">{k.value}</div>
          </div>
        ))}
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-12 gap-6">
        {/* Best Times Heatmap */}
        <div className="lg:col-span-7 ed-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Best Posting Windows Heatmap</h2>
            <span className="text-[11px] font-mono-meta" style={{ color: 'var(--text-muted)' }}>SCORE / ACTIVITY</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr>
                  <th className="text-left py-1.5 font-mono-meta" style={{ color: 'var(--text-muted)' }}>Window</th>
                  {days.map((d) => (
                    <th key={d} className="text-center py-1.5 font-mono-meta" style={{ color: 'var(--text-muted)' }}>{d}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {buckets.map((b) => (
                  <tr key={b}>
                    <td className="py-1.5 pr-3 font-mono-meta" style={{ color: 'var(--text-secondary)' }}>{b}</td>
                    {days.map((d) => {
                      const val = heatmap[d]?.[b] || 0;
                      const opacity = val === 0 ? 0.08 : Math.min(1, 0.25 + (val / 100) * 0.75);
                      return (
                        <td key={d} className="p-1">
                          <div
                            className="h-8 rounded flex items-center justify-center font-mono-meta text-[11px] border"
                            style={{
                              borderColor: 'var(--border)',
                              background: val > 0 ? 'var(--accent)' : 'var(--surface-subtle)',
                              opacity: val > 0 ? opacity : 0.7,
                              color: val > 0 ? 'var(--accent-fg)' : 'var(--text-muted)',
                            }}
                            title={`${d} ${b}: ${val}`}
                          >
                            {val > 0 ? val : '·'}
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Platform & Topic Distribution */}
        <div className="lg:col-span-5 ed-card p-5 space-y-5">
          <div className="space-y-3">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <BarChart3 className="w-4 h-4" /> Platform Mix
            </h2>
            {platformEntries.length === 0 ? (
              <p className="text-xs" style={{ color: 'var(--text-muted)' }}>Create posts to populate platform breakdown.</p>
            ) : (
              platformEntries.map(([plat, count]) => {
                const pct = Math.round((count / Math.max(analytics.total_posts, 1)) * 100);
                return (
                  <div key={plat} className="space-y-1 text-xs">
                    <div className="flex justify-between font-mono-meta">
                      <span>{plat}</span>
                      <span>{count} ({pct}%)</span>
                    </div>
                    <div className="h-2 rounded-full overflow-hidden" style={{ background: 'var(--surface-subtle)' }}>
                      <div className="h-full rounded-full" style={{ width: `${pct}%`, background: 'var(--text)' }} />
                    </div>
                  </div>
                );
              })
            )}
          </div>

          <div className="border-t pt-4 space-y-2" style={{ borderColor: 'var(--border)' }}>
            <h3 className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
              Top Covered Topics
            </h3>
            {topicEntries.slice(0, 5).map(([t, c]) => (
              <div key={t} className="flex items-center justify-between text-xs">
                <span className="truncate pr-3">{t}</span>
                <span className="font-mono-meta font-semibold">{c}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Record Real / Observed Performance -> Feeds Back Into RAG */}
      <div className="grid lg:grid-cols-12 gap-6">
        <form onSubmit={submitMetrics} className="lg:col-span-6 ed-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <PlusCircle className="w-4 h-4" /> Log Post Metrics (RAG Learning Loop)
            </h2>
          </div>
          <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
            Entering observed impressions and engagement updates the post’s performance score in ChromaDB so future drafts learn from your winners.
          </p>

          <div>
            <label className="block text-xs font-semibold mb-1">Select Post</label>
            <select className="ed-input text-xs" value={metricPostId} onChange={(e) => setMetricPostId(e.target.value)}>
              {posts.map((p) => (
                <option key={p.id} value={p.id}>
                  #{p.id} · {p.platform} · {p.topic}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-5 gap-2">
            {[
              ['Impr.', impressions, setImpressions],
              ['Likes', likes, setLikes],
              ['Comm.', comments, setComments],
              ['Shares', shares, setShares],
              ['Clicks', clicks, setClicks],
            ].map(([lbl, val, setter]: any) => (
              <div key={lbl}>
                <label className="block text-[11px] font-semibold mb-1">{lbl}</label>
                <input
                  type="number"
                  min={0}
                  className="ed-input text-xs font-mono-meta px-2"
                  value={val}
                  onChange={(e) => setter(Number(e.target.value))}
                />
              </div>
            ))}
          </div>

          <button type="submit" disabled={!metricPostId} className="btn-accent px-4 py-2 text-xs">
            Save Metrics &amp; Update RAG Score
          </button>

          {metricsList.length > 0 && (
            <div className="pt-2 border-t space-y-1.5 text-xs" style={{ borderColor: 'var(--border)' }}>
              <div className="font-semibold">Recent Metric Logs</div>
              {metricsList.slice(0, 4).map((m) => (
                <div key={m.id} className="flex justify-between font-mono-meta text-[11px]">
                  <span>Post #{m.post_id} ({m.platform})</span>
                  <span>{m.impressions} impr · {m.engagement_rate}% ER</span>
                </div>
              ))}
            </div>
          )}
        </form>

        {/* Publish Logs */}
        <div className="lg:col-span-6 ed-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Publish &amp; Queue Audit Log</h2>
          {logs.length === 0 ? (
            <p className="text-xs py-6 text-center" style={{ color: 'var(--text-muted)' }}>
              No publish dispatches recorded yet.
            </p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto">
              {logs.map((l) => (
                <div key={l.id} className="p-2.5 rounded border text-xs space-y-0.5" style={{ borderColor: 'var(--border)' }}>
                  <div className="flex items-center justify-between font-mono-meta text-[11px]">
                    <span>Post #{l.post_id} · {l.platform} · Attempt {l.attempt}</span>
                    <span style={{ color: l.status === 'failed' ? 'var(--danger)' : 'var(--success)' }}>
                      {l.status.toUpperCase()}
                    </span>
                  </div>
                  <div style={{ color: 'var(--text-secondary)' }}>{l.response_detail}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
