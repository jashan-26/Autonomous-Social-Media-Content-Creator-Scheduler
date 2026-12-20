import React, { useState } from 'react';
import {
  ArrowRight,
  Calendar,
  Check,
  Layers,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Zap,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { PlatformPreview } from '../components/PlatformPreview';

interface LandingPageProps {
  onGetStarted: () => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onGetStarted }) => {
  const { theme, accent, toggleTheme, setAccent } = useTheme();
  const [previewPlatform, setPreviewPlatform] = useState<'LinkedIn' | 'Instagram' | 'Twitter/X'>('LinkedIn');

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navigation */}
      <header className="border-b sticky top-0 z-30" style={{ background: 'var(--bg)', borderColor: 'var(--border)' }}>
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div
              className="w-7 h-7 rounded-md flex items-center justify-center font-bold text-xs"
              style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
            >
              A
            </div>
            <div>
              <span className="font-bold tracking-tight text-base">ASMCC</span>
              <span className="hidden sm:inline text-xs ml-2" style={{ color: 'var(--text-muted)' }}>
                Autonomous Social Media Content Creator
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden sm:flex items-center gap-1.5 mr-2 px-2 py-1 rounded border" style={{ borderColor: 'var(--border)' }}>
              <button
                onClick={() => setAccent('yellow')}
                className="w-3.5 h-3.5 rounded-full"
                style={{ background: '#FACC15', outline: accent === 'yellow' ? '2px solid var(--text)' : 'none', outlineOffset: '1px' }}
                aria-label="Mono + Yellow"
              />
              <button
                onClick={() => setAccent('green')}
                className="w-3.5 h-3.5 rounded-full"
                style={{ background: '#16A34A', outline: accent === 'green' ? '2px solid var(--text)' : 'none', outlineOffset: '1px' }}
                aria-label="Mono + Green"
              />
              <span className="w-px h-3.5 mx-1" style={{ background: 'var(--border)' }} />
              <button onClick={toggleTheme} className="p-0.5" aria-label="Toggle light/dark">
                {theme === 'light' ? <Moon className="w-3.5 h-3.5" /> : <Sun className="w-3.5 h-3.5" />}
              </button>
            </div>

            <button onClick={onGetStarted} className="btn-accent px-4 py-1.5 text-sm">
              Get Started
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 pt-16 pb-16">
        <div className="grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div
              className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-mono-meta border"
              style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}
            >
              <span className="w-2 h-2 rounded-full" style={{ background: 'var(--accent)' }} />
              MULTI-STAGE EDITORIAL AI · RAG MEMORY · AUTO-QUEUE
            </div>
            <h1 className="font-serif-display text-4xl sm:text-5xl lg:text-6xl font-medium tracking-tight leading-[1.08]">
              Write once in your voice. Publish everywhere on time.
            </h1>
            <p className="text-base sm:text-lg leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              ASMCC (Autonomous Social Media Content Creator) replaces generic AI drafts with a four-stage critique pipeline,
              semantic topic deduplication, live network previews, and an automated scheduling queue.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                onClick={onGetStarted}
                className="btn-accent px-5 py-2.5 text-sm inline-flex items-center gap-2"
              >
                Get Started <ArrowRight className="w-4 h-4" />
              </button>
            </div>
            <div className="pt-2 flex flex-wrap gap-6 text-xs font-mono-meta" style={{ color: 'var(--text-muted)' }}>
              <span>✓ 4-STEP CRITIQUE PIPELINE</span>
              <span>✓ CHROMADB DEDUPLICATION</span>
              <span>✓ DRAG &amp; DROP CALENDAR</span>
            </div>
          </div>

          {/* Interactive Mock Preview */}
          <div className="lg:col-span-6">
            <div className="ed-card p-4 sm:p-5 space-y-4">
              <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: 'var(--border)' }}>
                <div className="flex items-center gap-1.5">
                  {(['LinkedIn', 'Instagram', 'Twitter/X'] as const).map((plat) => (
                    <button
                      key={plat}
                      onClick={() => setPreviewPlatform(plat)}
                      className="px-2.5 py-1 rounded text-xs font-medium transition-colors"
                      style={{
                        background: previewPlatform === plat ? 'var(--text)' : 'transparent',
                        color: previewPlatform === plat ? 'var(--bg)' : 'var(--text-muted)',
                      }}
                    >
                      {plat}
                    </button>
                  ))}
                </div>
                <span
                  className="font-mono-meta text-[11px] px-2 py-0.5 rounded font-semibold"
                  style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
                >
                  SCORE 91/100
                </span>
              </div>
              <PlatformPreview
                platform={previewPlatform}
                brandName="ASMCC"
                caption={
                  previewPlatform === 'Twitter/X'
                    ? 'Most teams don’t have a content volume problem—they have a clarity bottleneck. Write 1 sharp teardown, critique the hook, then ship across 4 feeds.'
                    : 'Most teams don’t have a content volume problem—they have a voice consistency bottleneck.\n\nBefore writing a single word, our editorial pipeline checks semantic overlap against your past 90 days, drafts 3 hooks, and audits claims before scheduling.'
                }
                hashtags={previewPlatform === 'Twitter/X' ? '#ContentOps' : '#ContentStrategy #EditorialAI #ProductMarketing'}
                cta="Which step in your publishing workflow takes the longest?"
              />
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="border-y py-14" style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}>
        <div className="max-w-6xl mx-auto px-4 sm:px-6">
          <div className="mb-8">
            <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
              Workflow
            </div>
            <h2 className="font-serif-display text-3xl font-medium mt-1">How ASMCC works</h2>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                step: '01',
                title: 'Define Brand Voice & Memory',
                desc: 'Store your audience, tone, dos & don’ts, and sample posts in ChromaDB so every draft sounds unmistakably yours.',
              },
              {
                step: '02',
                title: 'Multi-Stage Critique & Score',
                desc: 'Research an angle, generate 3 variations, self-critique against a 5-point rubric, flag unverified claims, and build 3 image options.',
              },
              {
                step: '03',
                title: 'Schedule, Review & Measure',
                desc: 'Drag-and-drop onto a gap-aware calendar with approval states, retry queues, and performance feedback into RAG.',
              },
            ].map((item) => (
              <div key={item.step} className="p-5 rounded-lg border" style={{ borderColor: 'var(--border)', background: 'var(--bg)' }}>
                <div className="font-mono-meta text-xs font-bold px-2 py-0.5 rounded inline-block" style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}>
                  {item.step}
                </div>
                <h3 className="text-base font-semibold mt-3">{item.title}</h3>
                <p className="text-sm mt-1.5 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  {item.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-16">
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {[
            { icon: <Sparkles className="w-4 h-4" />, title: '4-Stage Gemini Pipeline', desc: 'Angle brief → Draft → Rubric critique → Revision with strict Pydantic JSON schemas.' },
            { icon: <Layers className="w-4 h-4" />, title: 'Semantic Deduplication', desc: 'ChromaDB warns you when a topic overlaps past posts and suggests fresh angles.' },
            { icon: <Calendar className="w-4 h-4" />, title: 'Drag-and-Drop Calendar', desc: 'Month, week, and day views with gap detection, recurrence, and CSV/PDF export.' },
            { icon: <ShieldCheck className="w-4 h-4" />, title: 'Fact & Safety Guardrails', desc: 'Extracts claims to verify, prevents fabricated statistics, and enforces brand don’ts.' },
            { icon: <Zap className="w-4 h-4" />, title: 'URL Repurposing & A/B Tests', desc: 'Turn any blog link into native posts for LinkedIn, Instagram, X, and Facebook.' },
            { icon: <Check className="w-4 h-4" />, title: 'Approval & Team Roles', desc: 'Draft → Review → Approved → Scheduled states with comments and Admin/Editor/Viewer roles.' },
          ].map((f) => (
            <div key={f.title} className="ed-card p-5 space-y-2">
              <div className="w-8 h-8 rounded border flex items-center justify-center" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
                {f.icon}
              </div>
              <h3 className="text-sm font-semibold">{f.title}</h3>
              <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Simple CTA Section */}
      <section className="border-t py-14" style={{ borderColor: 'var(--border)', background: 'var(--surface)' }}>
        <div className="max-w-3xl mx-auto px-4 sm:px-6 text-center space-y-5">
          <h2 className="font-serif-display text-3xl font-medium">Ready to publish with clarity?</h2>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            Free to use. Start creating in seconds.
          </p>
          <div className="flex justify-center gap-3 pt-1">
            <button
              onClick={onGetStarted}
              className="btn-accent px-6 py-2.5 text-sm inline-flex items-center gap-2"
            >
              Get Started <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </section>

      <footer className="border-t py-6 px-6 text-center text-xs" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
        ASMCC · Autonomous Social Media Content Creator
      </footer>
    </div>
  );
};
