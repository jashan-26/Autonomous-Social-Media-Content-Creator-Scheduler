import React, { useEffect, useState } from 'react';
import { CheckCircle2, Key, Palette, Save, Trash2, Users } from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import type { BrandSettings, TeamMember } from '../types';

export const SettingsPage: React.FC = () => {
  const { theme, accent, setTheme, setAccent } = useTheme();
  const { pushToast } = useToast();

  const [brandName, setBrandName] = useState('');
  const [niche, setNiche] = useState('Technology');
  const [audience, setAudience] = useState('');
  const [tone, setTone] = useState('Professional');
  const [frequency, setFrequency] = useState('Daily');
  const [preferredTime, setPreferredTime] = useState('09:15');
  const [contentGoal, setContentGoal] = useState('');
  const [platform, setPlatform] = useState('LinkedIn');
  const [topicsRaw, setTopicsRaw] = useState('');
  const [keywordsRaw, setKeywordsRaw] = useState('');
  const [dosRaw, setDosRaw] = useState('');
  const [dontsRaw, setDontsRaw] = useState('');
  const [samplesRaw, setSamplesRaw] = useState('');
  const [brandColors, setBrandColors] = useState('#0E0E0E, #FACC15');
  const [timezone, setTimezone] = useState('Asia/Kolkata');
  const [geminiKey, setGeminiKey] = useState('');
  const [hasCustomKey, setHasCustomKey] = useState(false);
  const [linkedinConnected, setLinkedinConnected] = useState(false);
  const [xConnected, setXConnected] = useState(false);
  const [oauthStatus, setOauthStatus] = useState<any>(null);

  const [team, setTeam] = useState<TeamMember[]>([]);
  const [inviteName, setInviteName] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<'admin' | 'editor' | 'viewer'>('editor');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([
      apiRequest<{ settings: BrandSettings | null }>('/api/settings'),
      apiRequest('/api/integrations'),
      apiRequest<{ members: TeamMember[] }>('/api/team'),
    ])
      .then(([setRes, intRes, teamRes]) => {
        const s = setRes.settings;
        if (s) {
          setBrandName(s.brand_name || '');
          setNiche(s.business_niche || 'Technology');
          setAudience(s.target_audience || '');
          setTone(s.writing_tone || 'Professional');
          setFrequency(s.posting_frequency || 'Daily');
          setPreferredTime(s.preferred_time || '09:15');
          setContentGoal(s.content_goal || '');
          setPlatform(s.platform || 'LinkedIn');
          setTopicsRaw((s.preferred_topics || []).join(', '));
          setKeywordsRaw((s.keywords || []).join(', '));
          setDosRaw((s.brand_dos || []).join(', '));
          setDontsRaw((s.brand_donts || []).join(', '));
          setSamplesRaw((s.sample_posts || []).join('\n---\n'));
          setBrandColors(s.brand_colors || '#0E0E0E, #FACC15');
          setTimezone(s.timezone || 'Asia/Kolkata');
          setHasCustomKey(Boolean(s.has_custom_gemini_key));
          setLinkedinConnected(Boolean(s.linkedin_connected));
          setXConnected(Boolean(s.x_connected));
        }
        setOauthStatus(intRes);
        setTeam(teamRes.members || []);
      })
      .catch(() => {});
  }, []);

  const splitCsv = (raw: string) => raw.split(',').map((s) => s.trim()).filter(Boolean);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!brandName.trim() || !audience.trim() || !contentGoal.trim()) {
      pushToast('Brand Name, Target Audience, and Content Goal are required.', 'error');
      return;
    }
    setSaving(true);
    try {
      await apiRequest('/api/settings', {
        method: 'POST',
        body: JSON.stringify({
          brand_name: brandName.trim(),
          business_niche: niche,
          target_audience: audience.trim(),
          writing_tone: tone,
          posting_frequency: frequency,
          preferred_time: preferredTime,
          content_goal: contentGoal.trim(),
          platform,
          preferred_topics: splitCsv(topicsRaw),
          keywords: splitCsv(keywordsRaw),
          brand_dos: splitCsv(dosRaw),
          brand_donts: splitCsv(dontsRaw),
          sample_posts: samplesRaw.split(/\n---\n/).map((s) => s.trim()).filter(Boolean),
          brand_colors: brandColors,
          timezone,
          gemini_api_key_override: geminiKey.trim() || undefined,
          linkedin_connected: linkedinConnected,
          x_connected: xConnected,
        }),
      });
      if (geminiKey.trim()) {
        setHasCustomKey(true);
        setGeminiKey('');
      }
      pushToast('Brand Voice Profile & settings saved to ChromaDB.', 'success');
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteName.trim() || !inviteEmail.trim()) return;
    try {
      const res = await apiRequest<{ member: TeamMember }>('/api/team', {
        method: 'POST',
        body: JSON.stringify({ member_name: inviteName, member_email: inviteEmail, role: inviteRole }),
      });
      setTeam((prev) => [...prev.filter((m) => m.id !== res.member.id), res.member]);
      setInviteName('');
      setInviteEmail('');
      pushToast('Team member updated.', 'success');
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          Brand Voice · Themes · API Keys · Team
        </div>
        <h1 className="font-serif-display text-3xl font-medium mt-1">Settings</h1>
      </div>

      {/* Theme & Accent Switcher */}
      <div className="ed-card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Palette className="w-4 h-4" /> Appearance &amp; Accent Token
        </div>
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="space-y-2">
            <div className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Surface Mode</div>
            <div className="grid grid-cols-2 gap-2">
              {(['light', 'dark'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setTheme(m)}
                  className="py-2 px-3 rounded border text-xs font-semibold capitalize"
                  style={{
                    borderColor: theme === m ? 'var(--text)' : 'var(--border)',
                    background: theme === m ? 'var(--surface-subtle)' : 'transparent',
                  }}
                >
                  {m} Mode
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-2">
            <div className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Single Accent Theme</div>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setAccent('yellow')}
                className="py-2 px-3 rounded border text-xs font-semibold inline-flex items-center justify-center gap-2"
                style={{
                  borderColor: accent === 'yellow' ? 'var(--text)' : 'var(--border)',
                  background: accent === 'yellow' ? 'var(--surface-subtle)' : 'transparent',
                }}
              >
                <span className="w-3 h-3 rounded-full" style={{ background: '#FACC15' }} /> Mono + Yellow
              </button>
              <button
                type="button"
                onClick={() => setAccent('green')}
                className="py-2 px-3 rounded border text-xs font-semibold inline-flex items-center justify-center gap-2"
                style={{
                  borderColor: accent === 'green' ? 'var(--text)' : 'var(--border)',
                  background: accent === 'green' ? 'var(--surface-subtle)' : 'transparent',
                }}
              >
                <span className="w-3 h-3 rounded-full" style={{ background: '#16A34A' }} /> Mono + Green
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Brand Voice Profile Form */}
      <form onSubmit={handleSave} className="ed-card p-5 space-y-5">
        <h2 className="text-sm font-semibold">Brand Voice Profile (Injected Into Every Prompt &amp; ChromaDB)</h2>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Brand Name *</label>
            <input className="ed-input" value={brandName} onChange={(e) => setBrandName(e.target.value)} placeholder="ASMSC Brand" required />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Industry / Niche</label>
            <select className="ed-input" value={niche} onChange={(e) => setNiche(e.target.value)}>
              {['Technology', 'Startup', 'E-commerce', 'Finance', 'Education', 'Health & Wellness', 'Art & Design', 'Other'].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Target Audience *</label>
            <input className="ed-input" value={audience} onChange={(e) => setAudience(e.target.value)} placeholder="Startup founders and product engineers" required />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Primary Writing Tone</label>
            <select className="ed-input" value={tone} onChange={(e) => setTone(e.target.value)}>
              {['Professional', 'Casual', 'Educational', 'Storytelling', 'Conversational', 'Humorous'].map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold mb-1">Content Goal *</label>
          <input className="ed-input" value={contentGoal} onChange={(e) => setContentGoal(e.target.value)} placeholder="Build editorial authority and drive qualified demos" required />
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Brand Do’s (comma-separated)</label>
            <input className="ed-input" value={dosRaw} onChange={(e) => setDosRaw(e.target.value)} placeholder="Use concrete numbers, Keep sentences short" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Brand Don’ts (comma-separated)</label>
            <input className="ed-input" value={dontsRaw} onChange={(e) => setDontsRaw(e.target.value)} placeholder="No hype emojis, No 'game-changer'" />
          </div>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Preferred Topics</label>
            <input className="ed-input" value={topicsRaw} onChange={(e) => setTopicsRaw(e.target.value)} placeholder="Product velocity, AI evals, engineering culture" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Brand Keywords</label>
            <input className="ed-input" value={keywordsRaw} onChange={(e) => setKeywordsRaw(e.target.value)} placeholder="clarity, workflow, shipping" />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold mb-1">Sample Brand Posts (separate multiple posts with a line containing ---)</label>
          <textarea className="ed-input min-h-24 text-xs" value={samplesRaw} onChange={(e) => setSamplesRaw(e.target.value)} placeholder="Paste 1-3 sample posts that represent your ideal voice..." />
        </div>

        <div className="grid sm:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-semibold mb-1">Default Platform</label>
            <select className="ed-input text-xs" value={platform} onChange={(e) => setPlatform(e.target.value)}>
              {['LinkedIn', 'Instagram', 'Twitter/X', 'Facebook', 'All Platforms'].map((p) => (
                <option key={p} value={p}>{p}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Frequency</label>
            <select className="ed-input text-xs" value={frequency} onChange={(e) => setFrequency(e.target.value)}>
              {['Daily', 'Weekly', 'Monthly', 'Custom'].map((f) => <option key={f} value={f}>{f}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Preferred Time</label>
            <input type="time" className="ed-input text-xs" value={preferredTime} onChange={(e) => setPreferredTime(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Timezone</label>
            <select className="ed-input text-xs" value={timezone} onChange={(e) => setTimezone(e.target.value)}>
              {['Asia/Kolkata', 'UTC', 'America/New_York', 'America/Los_Angeles', 'Europe/London', 'Asia/Singapore'].map((tz) => (
                <option key={tz} value={tz}>{tz}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid sm:grid-cols-2 gap-4 pt-2 border-t" style={{ borderColor: 'var(--border)' }}>
          <div>
            <label className="block text-xs font-semibold mb-1 inline-flex items-center gap-1.5">
              <Key className="w-3.5 h-3.5" /> Gemini API Key Override
            </label>
            <input
              type="password"
              className="ed-input text-xs"
              placeholder={hasCustomKey ? '•••••••• (custom key saved; enter to replace)' : 'Optional: AIza... (or set GEMINI_API_KEY in .env)'}
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
            />
            <div className="text-[11px] mt-1" style={{ color: 'var(--text-muted)' }}>
              Env Gemini key status: {oauthStatus?.gemini_configured || hasCustomKey ? 'Configured' : 'Offline demo mode'}
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Brand Visual Colors (for Image Prompt Builder)</label>
            <input className="ed-input text-xs font-mono-meta" value={brandColors} onChange={(e) => setBrandColors(e.target.value)} />
          </div>
        </div>

        {/* Connected Accounts (OAuth + Mock Mode) */}
        <div className="pt-2 border-t space-y-2.5" style={{ borderColor: 'var(--border)' }}>
          <div className="text-xs font-semibold">Connected Publishing Channels</div>
          <div className="grid sm:grid-cols-2 gap-3 text-xs">
            <label className="p-3 rounded border flex items-center justify-between cursor-pointer" style={{ borderColor: 'var(--border)' }}>
              <div>
                <div className="font-semibold">LinkedIn OAuth</div>
                <div style={{ color: 'var(--text-muted)' }}>
                  Mode: {oauthStatus?.oauth?.linkedin?.mode || 'mock'}
                </div>
              </div>
              <input type="checkbox" checked={linkedinConnected} onChange={(e) => setLinkedinConnected(e.target.checked)} />
            </label>
            <label className="p-3 rounded border flex items-center justify-between cursor-pointer" style={{ borderColor: 'var(--border)' }}>
              <div>
                <div className="font-semibold">Twitter / X OAuth</div>
                <div style={{ color: 'var(--text-muted)' }}>
                  Mode: {oauthStatus?.oauth?.x?.mode || 'mock'}
                </div>
              </div>
              <input type="checkbox" checked={xConnected} onChange={(e) => setXConnected(e.target.checked)} />
            </label>
          </div>
        </div>

        <button type="submit" disabled={saving} className="btn-accent px-5 py-2.5 text-sm inline-flex items-center gap-2">
          <Save className="w-4 h-4" /> {saving ? 'Saving...' : 'Save Brand Profile'}
        </button>
      </form>

      {/* Team Collaboration */}
      <div className="ed-card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Users className="w-4 h-4" /> Team Collaboration &amp; Roles
        </div>
        <form onSubmit={handleInvite} className="grid sm:grid-cols-4 gap-2.5">
          <input className="ed-input text-xs" placeholder="Teammate name" value={inviteName} onChange={(e) => setInviteName(e.target.value)} />
          <input className="ed-input text-xs" type="email" placeholder="email@company.com" value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} />
          <select className="ed-input text-xs" value={inviteRole} onChange={(e) => setInviteRole(e.target.value as any)}>
            <option value="editor">Editor</option>
            <option value="viewer">Viewer</option>
            <option value="admin">Admin</option>
          </select>
          <button type="submit" className="btn-primary px-3 py-2 text-xs">Add / Update Role</button>
        </form>

        {team.length > 0 && (
          <div className="divide-y border rounded" style={{ borderColor: 'var(--border)' }}>
            {team.map((m) => (
              <div key={m.id} className="px-3.5 py-2.5 flex items-center justify-between text-xs">
                <div>
                  <span className="font-semibold">{m.member_name}</span>{' '}
                  <span style={{ color: 'var(--text-muted)' }}>({m.member_email})</span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-mono-meta uppercase px-2 py-0.5 rounded border" style={{ borderColor: 'var(--border)' }}>
                    {m.role}
                  </span>
                  <button
                    onClick={async () => {
                      await apiRequest(`/api/team/${m.id}`, { method: 'DELETE' });
                      setTeam((prev) => prev.filter((x) => x.id !== m.id));
                    }}
                    className="p-1 hover:opacity-75"
                    style={{ color: 'var(--danger)' }}
                    aria-label="Remove member"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
