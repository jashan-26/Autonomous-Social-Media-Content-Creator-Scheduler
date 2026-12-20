import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Download,
  FileSpreadsheet,
  Repeat,
  Sparkles,
  Upload,
} from 'lucide-react';
import { apiRequest, downloadFile } from '../lib/api';
import { useToast } from '../context/ToastContext';
import type { Post } from '../types';

interface CalendarPageProps {
  onEditPost: (post: Post) => void;
}

const PLATFORM_BORDER: Record<string, string> = {
  LinkedIn: '#0A66C2',
  Instagram: '#E1306C',
  'Twitter/X': '#0E0E0E',
  Facebook: '#1877F2',
  'All Platforms': '#525252',
};

const STATUS_DOT: Record<string, string> = {
  draft: '#737373',
  review: '#D97706',
  approved: '#2563EB',
  scheduled: '#0284C7',
  published: '#16A34A',
  failed: '#DC2626',
};

export const CalendarPage: React.FC<CalendarPageProps> = ({ onEditPost }) => {
  const { pushToast } = useToast();
  const [view, setView] = useState<'month' | 'week' | 'day'>('month');
  const [cursor, setCursor] = useState(() => new Date());
  const [events, setEvents] = useState<Post[]>([]);
  const [gaps, setGaps] = useState<{ date: string; day_name: string }[]>([]);
  const [loading, setLoading] = useState(true);
  const [dragPostId, setDragPostId] = useState<number | null>(null);

  // Content Plan modal
  const [planModalOpen, setPlanModalOpen] = useState(false);
  const [planHorizon, setPlanHorizon] = useState<'weekly' | 'monthly'>('weekly');
  const [planPillars, setPlanPillars] = useState('Product Lessons, Behind the Scenes, Customer Playbooks');
  const [planPerWeek, setPlanPerWeek] = useState(4);
  const [planGenerating, setPlanGenerating] = useState(false);
  const [generatedPlan, setGeneratedPlan] = useState<any>(null);

  const loadCalendar = async () => {
    setLoading(true);
    try {
      const res = await apiRequest<{ events: Post[]; gaps: { date: string; day_name: string }[] }>('/api/calendar/events');
      setEvents(res.events || []);
      setGaps(res.gaps || []);
    } catch (err: any) {
      pushToast(err.message || 'Failed loading calendar', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCalendar();
  }, []);

  const handleDropOnDate = async (targetDateIso: string, targetHour = '09:15') => {
    if (!dragPostId) return;
    const newScheduled = `${targetDateIso}T${targetHour}:00`;
    // Optimistic update
    setEvents((prev) =>
      prev.map((p) => (p.id === dragPostId ? { ...p, scheduled_at: newScheduled, status: 'scheduled' } : p))
    );
    try {
      await apiRequest(`/api/calendar/reschedule/${dragPostId}?scheduled_at=${encodeURIComponent(newScheduled)}`, {
        method: 'PUT',
      });
      pushToast(`Rescheduled post #${dragPostId} to ${targetDateIso}`, 'success');
      loadCalendar();
    } catch (err: any) {
      pushToast(err.message, 'error');
      loadCalendar();
    } finally {
      setDragPostId(null);
    }
  };

  const handleGeneratePlan = async () => {
    setPlanGenerating(true);
    try {
      const pillars = planPillars.split(',').map((s) => s.trim()).filter(Boolean);
      const res = await apiRequest('/api/ai/content-plan', {
        method: 'POST',
        body: JSON.stringify({ horizon: planHorizon, pillars, posts_per_week: planPerWeek }),
      });
      setGeneratedPlan(res);
      pushToast('Content plan generated.', 'success');
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setPlanGenerating(false);
    }
  };

  const commitPlanToCalendar = async () => {
    if (!generatedPlan?.items?.length) return;
    try {
      for (const slot of generatedPlan.items) {
        const dateMatch = String(slot.date_label).match(/\d{4}-\d{2}-\d{2}/);
        const dateStr = dateMatch ? dateMatch[0] : new Date(Date.now() + (slot.day_offset + 1) * 86400000).toISOString().slice(0, 10);
        const schedIso = `${dateStr}T${slot.recommended_time || '09:15'}:00`;
        await apiRequest('/api/posts', {
          method: 'POST',
          body: JSON.stringify({
            topic: slot.topic,
            platform: slot.platform,
            caption: `[${slot.pillar}] ${slot.topic}\n\nAngle: ${slot.angle}`,
            status: 'scheduled',
            scheduled_at: schedIso,
            tags: [slot.pillar],
          }),
        });
      }
      pushToast(`Added ${generatedPlan.items.length} scheduled slots to your calendar.`, 'success');
      setPlanModalOpen(false);
      setGeneratedPlan(null);
      loadCalendar();
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  const handleImportCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await apiRequest<{ imported_count: number }>('/api/import/csv', {
        method: 'POST',
        body: formData,
      });
      pushToast(`Imported ${res.imported_count} posts from CSV.`, 'success');
      loadCalendar();
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  // Date helpers
  const year = cursor.getFullYear();
  const month = cursor.getMonth();
  const firstOfMonth = new Date(year, month, 1);
  const startDayOffset = firstOfMonth.getDay(); // 0=Sun
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  const monthCells: { dateIso: string; dayNum: number; inMonth: boolean }[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(year, month, 1 - startDayOffset + i);
    monthCells.push({
      dateIso: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`,
      dayNum: d.getDate(),
      inMonth: d.getMonth() === month,
    });
  }

  const weekStart = new Date(cursor);
  weekStart.setDate(cursor.getDate() - cursor.getDay());
  const weekDays = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(weekStart);
    d.setDate(weekStart.getDate() + i);
    return {
      dateIso: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`,
      label: d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' }),
    };
  });

  const activeDayIso = `${cursor.getFullYear()}-${String(cursor.getMonth() + 1).padStart(2, '0')}-${String(cursor.getDate()).padStart(2, '0')}`;

  const eventsOnDate = (dateIso: string) =>
    events.filter((p) => {
      const dt = p.scheduled_at || p.published_at || p.created_at;
      return dt && String(dt).slice(0, 10) === dateIso;
    });

  const shiftPeriod = (dir: -1 | 1) => {
    const next = new Date(cursor);
    if (view === 'month') next.setMonth(cursor.getMonth() + dir);
    else if (view === 'week') next.setDate(cursor.getDate() + dir * 7);
    else next.setDate(cursor.getDate() + dir);
    setCursor(next);
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div>
          <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            Drag &amp; Drop Rescheduling · Gap Detection
          </div>
          <h1 className="font-serif-display text-3xl font-medium mt-1">Content Calendar</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => setPlanModalOpen(true)} className="btn-accent px-3.5 py-1.5 text-xs inline-flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5" /> 1-Click Content Plan
          </button>
          <button
            onClick={() => downloadFile('/api/export/csv', 'asmcc_calendar.csv')}
            className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" /> CSV
          </button>
          <button
            onClick={() => downloadFile('/api/export/pdf', 'asmcc_calendar.pdf')}
            className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" /> PDF
          </button>
          <label className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1.5 cursor-pointer">
            <Upload className="w-3.5 h-3.5" /> Import CSV
            <input type="file" accept=".csv" className="hidden" onChange={handleImportCsv} />
          </label>
        </div>
      </div>

      {/* Gap Detection Banner */}
      {gaps.length > 0 && (
        <div className="ed-card px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" style={{ color: 'var(--warning)' }} />
            <span>
              <strong>Schedule gaps (next 7 days):</strong> No posts scheduled on{' '}
              {gaps.map((g) => g.day_name).slice(0, 4).join(', ')}
              {gaps.length > 4 ? ` (+${gaps.length - 4} more)` : ''}.
            </span>
          </div>
          <button onClick={() => setPlanModalOpen(true)} className="underline font-semibold">
            Auto-fill with Content Plan
          </button>
        </div>
      )}

      {/* Toolbar: Period & View Switcher + Legend */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button onClick={() => shiftPeriod(-1)} className="btn-ghost p-1.5" aria-label="Previous">
            <ChevronLeft className="w-4 h-4" />
          </button>
          <button onClick={() => setCursor(new Date())} className="btn-ghost px-3 py-1 text-xs">
            Today
          </button>
          <button onClick={() => shiftPeriod(1)} className="btn-ghost p-1.5" aria-label="Next">
            <ChevronRight className="w-4 h-4" />
          </button>
          <span className="text-sm font-semibold ml-2">
            {view === 'day'
              ? cursor.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
              : cursor.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}
          </span>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <div className="hidden md:flex items-center gap-3 text-[11px] font-mono-meta" style={{ color: 'var(--text-muted)' }}>
            {(['scheduled', 'published', 'approved', 'review', 'draft', 'failed'] as const).map((st) => (
              <span key={st} className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-full" style={{ background: STATUS_DOT[st] }} />
                {st}
              </span>
            ))}
          </div>

          <div className="flex p-0.5 rounded border" style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}>
            {(['month', 'week', 'day'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className="px-2.5 py-1 rounded text-xs font-medium capitalize"
                style={{
                  background: view === v ? 'var(--text)' : 'transparent',
                  color: view === v ? 'var(--bg)' : 'var(--text-secondary)',
                }}
              >
                {v}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Calendar Grid */}
      {loading ? (
        <div className="ed-skeleton h-96" />
      ) : view === 'month' ? (
        <div className="ed-card overflow-hidden">
          <div className="grid grid-cols-7 border-b text-[11px] font-mono-meta uppercase" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
            {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => (
              <div key={d} className="px-2.5 py-2 font-semibold">{d}</div>
            ))}
          </div>
          <div className="grid grid-cols-7">
            {monthCells.map((cell) => {
              const dayPosts = eventsOnDate(cell.dateIso);
              return (
                <div
                  key={cell.dateIso}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={() => handleDropOnDate(cell.dateIso)}
                  className="min-h-28 p-2 border-r border-b space-y-1 transition-colors"
                  style={{
                    borderColor: 'var(--border)',
                    opacity: cell.inMonth ? 1 : 0.42,
                    background: cell.dateIso === activeDayIso ? 'var(--surface-subtle)' : 'transparent',
                  }}
                >
                  <div className="text-[11px] font-mono-meta font-semibold">{cell.dayNum}</div>
                  {dayPosts.map((p) => (
                    <div
                      key={p.id}
                      draggable
                      onDragStart={() => setDragPostId(p.id)}
                      onClick={() => onEditPost(p)}
                      className="px-1.5 py-1 rounded text-[11px] border cursor-grab active:cursor-grabbing truncate flex items-center gap-1.5"
                      style={{
                        background: 'var(--surface)',
                        borderColor: 'var(--border)',
                        borderLeftWidth: '3px',
                        borderLeftColor: PLATFORM_BORDER[p.platform] || 'var(--text)',
                      }}
                      title={`${p.platform} · ${p.status} · ${p.topic}`}
                    >
                      <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: STATUS_DOT[p.status] || '#737373' }} />
                      <span className="truncate">{p.topic}</span>
                      {p.recurrence && p.recurrence !== 'Once' && <Repeat className="w-2.5 h-2.5 shrink-0" />}
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      ) : view === 'week' ? (
        <div className="grid md:grid-cols-7 gap-3">
          {weekDays.map((wd) => {
            const dayPosts = eventsOnDate(wd.dateIso);
            return (
              <div
                key={wd.dateIso}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => handleDropOnDate(wd.dateIso)}
                className="ed-card p-3 min-h-72 space-y-2"
              >
                <div className="text-xs font-mono-meta font-semibold pb-2 border-b" style={{ borderColor: 'var(--border)' }}>
                  {wd.label}
                </div>
                {dayPosts.length === 0 ? (
                  <div className="text-[11px] pt-4 text-center" style={{ color: 'var(--text-muted)' }}>Drop post here</div>
                ) : (
                  dayPosts.map((p) => (
                    <div
                      key={p.id}
                      draggable
                      onDragStart={() => setDragPostId(p.id)}
                      onClick={() => onEditPost(p)}
                      className="p-2 rounded border text-xs cursor-grab space-y-1"
                      style={{
                        borderColor: 'var(--border)',
                        borderLeft: `3px solid ${PLATFORM_BORDER[p.platform] || 'var(--text)'}`,
                        background: 'var(--surface-subtle)',
                      }}
                    >
                      <div className="flex items-center justify-between text-[10px] font-mono-meta">
                        <span>{p.platform}</span>
                        <span style={{ color: STATUS_DOT[p.status] }}>{p.status}</span>
                      </div>
                      <div className="font-medium line-clamp-2">{p.topic}</div>
                    </div>
                  ))
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="ed-card p-4 space-y-2">
          {['08:00', '09:00', '12:00', '15:00', '18:00', '20:00'].map((slot) => {
            const hourPrefix = slot.slice(0, 2);
            const slotPosts = eventsOnDate(activeDayIso).filter((p) => {
              const dt = p.scheduled_at || p.published_at || '';
              return dt.slice(11, 13) === hourPrefix || (slot === '09:00' && dt.slice(11, 13) === '');
            });
            return (
              <div
                key={slot}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => handleDropOnDate(activeDayIso, slot)}
                className="flex items-start gap-4 p-3 rounded border"
                style={{ borderColor: 'var(--border)' }}
              >
                <span className="font-mono-meta text-xs w-14 shrink-0 pt-1" style={{ color: 'var(--text-muted)' }}>
                  {slot}
                </span>
                <div className="flex-1 flex flex-wrap gap-2">
                  {slotPosts.length === 0 ? (
                    <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Open slot — drag a post here</span>
                  ) : (
                    slotPosts.map((p) => (
                      <button
                        key={p.id}
                        draggable
                        onDragStart={() => setDragPostId(p.id)}
                        onClick={() => onEditPost(p)}
                        className="px-3 py-1.5 rounded border text-xs text-left"
                        style={{
                          borderColor: 'var(--border)',
                          borderLeft: `3px solid ${PLATFORM_BORDER[p.platform] || 'var(--text)'}`,
                          background: 'var(--surface-subtle)',
                        }}
                      >
                        <div className="font-semibold">{p.topic}</div>
                        <div className="text-[11px] font-mono-meta" style={{ color: 'var(--text-muted)' }}>
                          {p.platform} · {p.status}
                        </div>
                      </button>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* 1-Click Content Plan Modal */}
      {planModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(14,14,14,0.5)' }}>
          <div className="ed-card w-full max-w-2xl p-6 space-y-4 max-h-[88vh] overflow-y-auto shadow-md">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--border)' }}>
              <h2 className="text-base font-bold">1-Click Editorial Content Plan</h2>
              <button onClick={() => setPlanModalOpen(false)} className="text-xs underline">Close</button>
            </div>

            <div className="grid sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Horizon</label>
                <select className="ed-input text-xs" value={planHorizon} onChange={(e) => setPlanHorizon(e.target.value as any)}>
                  <option value="weekly">Weekly (7 days)</option>
                  <option value="monthly">Monthly (4 weeks)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Posts / Week</label>
                <input
                  type="number"
                  min={1}
                  max={14}
                  className="ed-input text-xs"
                  value={planPerWeek}
                  onChange={(e) => setPlanPerWeek(Number(e.target.value))}
                />
              </div>
              <div className="flex items-end">
                <button onClick={handleGeneratePlan} disabled={planGenerating} className="btn-accent w-full py-2 text-xs">
                  {planGenerating ? 'Planning...' : 'Generate Plan'}
                </button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Content Pillars (comma-separated)</label>
              <input className="ed-input text-xs" value={planPillars} onChange={(e) => setPlanPillars(e.target.value)} />
            </div>

            {generatedPlan?.items && (
              <div className="space-y-3 pt-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold">{generatedPlan.title} ({generatedPlan.items.length} slots)</span>
                  <button onClick={commitPlanToCalendar} className="btn-primary px-3.5 py-1.5 text-xs">
                    Add All Slots to Calendar
                  </button>
                </div>
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {generatedPlan.items.map((slot: any, idx: number) => (
                    <div key={idx} className="p-3 rounded border text-xs flex items-start justify-between gap-3" style={{ borderColor: 'var(--border)' }}>
                      <div>
                        <div className="font-mono-meta text-[11px]" style={{ color: 'var(--text-muted)' }}>
                          {slot.date_label} at {slot.recommended_time} · {slot.platform} · {slot.pillar}
                        </div>
                        <div className="font-semibold mt-0.5">{slot.topic}</div>
                        <div style={{ color: 'var(--text-secondary)' }}>{slot.angle}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
