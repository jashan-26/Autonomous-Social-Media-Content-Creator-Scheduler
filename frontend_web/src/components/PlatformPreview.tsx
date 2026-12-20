import React, { useEffect, useState } from 'react';
import {
  Bookmark,
  Heart,
  MessageCircle,
  MoreHorizontal,
  Repeat2,
  Send,
  Share2,
  ThumbsUp,
} from 'lucide-react';

interface PlatformPreviewProps {
  platform: 'Instagram' | 'LinkedIn' | 'Twitter/X' | 'Facebook';
  brandName: string;
  caption: string;
  hashtags: string;
  cta: string;
  imageUrl?: string;
  fallbackSvg?: string;
  altText?: string;
}

export const PlatformPreview: React.FC<PlatformPreviewProps> = ({
  platform,
  brandName,
  caption,
  hashtags,
  cta,
  imageUrl,
  fallbackSvg,
  altText,
}) => {
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [imageUrl]);
  const initials = (brandName || 'CS')
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => s[0]?.toUpperCase() || '')
    .join('');

  const handle = `@${(brandName || 'asmcc').toLowerCase().replace(/[^a-z0-9]/g, '')}`;
  const fullBody = [caption, cta].filter(Boolean).join('\n\n');
  const activeSrc = imgFailed && fallbackSvg ? fallbackSvg : imageUrl || fallbackSvg;

  if (platform === 'Twitter/X') {
    const xText = [caption, hashtags].filter(Boolean).join(' ').slice(0, 280);
    return (
      <div className="ed-card p-4 max-w-md mx-auto">
        <div className="flex items-start gap-3">
          <div
            className="w-10 h-10 rounded-full flex items-center justify-center font-bold text-xs shrink-0"
            style={{ background: 'var(--text)', color: 'var(--bg)' }}
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 truncate">
                <span className="font-semibold text-sm truncate">{brandName || 'ASMCC'}</span>
                <span className="text-xs font-mono-meta truncate" style={{ color: 'var(--text-muted)' }}>
                  {handle} · now
                </span>
              </div>
              <MoreHorizontal className="w-4 h-4 shrink-0" style={{ color: 'var(--text-muted)' }} />
            </div>
            <p className="mt-1.5 text-sm whitespace-pre-wrap leading-relaxed break-words">{xText}</p>
            {activeSrc && (
              <div className="mt-3 rounded-lg overflow-hidden border" style={{ borderColor: 'var(--border)' }}>
                <img
                  src={activeSrc}
                  alt={altText || 'Post visual'}
                  onError={() => setImgFailed(true)}
                  className="w-full h-48 object-cover"
                />
              </div>
            )}
            <div className="mt-3 flex items-center justify-between text-xs pr-6" style={{ color: 'var(--text-muted)' }}>
              <span className="inline-flex items-center gap-1.5"><MessageCircle className="w-3.5 h-3.5" /> 14</span>
              <span className="inline-flex items-center gap-1.5"><Repeat2 className="w-3.5 h-3.5" /> 28</span>
              <span className="inline-flex items-center gap-1.5"><Heart className="w-3.5 h-3.5" /> 142</span>
              <span className="inline-flex items-center gap-1.5"><Bookmark className="w-3.5 h-3.5" /> 19</span>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (platform === 'Instagram') {
    return (
      <div className="ed-card max-w-md mx-auto overflow-hidden">
        <div className="px-3.5 py-2.5 flex items-center justify-between border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-2.5">
            <div
              className="w-8 h-8 rounded-full flex items-center justify-center font-bold text-xs"
              style={{ background: 'var(--accent)', color: 'var(--accent-fg)' }}
            >
              {initials}
            </div>
            <div>
              <div className="text-xs font-semibold leading-tight">{handle.replace('@', '')}</div>
              <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Sponsored preview</div>
            </div>
          </div>
          <MoreHorizontal className="w-4 h-4" style={{ color: 'var(--text-muted)' }} />
        </div>

        <div className="aspect-[4/3] w-full overflow-hidden border-b" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
          {activeSrc ? (
            <img
              src={activeSrc}
              alt={altText || 'Instagram post visual'}
              onError={() => setImgFailed(true)}
              className="w-full h-full object-cover"
            />
          ) : (
            <div className="w-full h-full flex items-center justify-center text-xs" style={{ color: 'var(--text-muted)' }}>
              Visual asset preview
            </div>
          )}
        </div>

        <div className="p-3.5 space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3.5">
              <Heart className="w-4 h-4" />
              <MessageCircle className="w-4 h-4" />
              <Send className="w-4 h-4" />
            </div>
            <Bookmark className="w-4 h-4" />
          </div>
          <div className="text-xs font-semibold">1,284 likes</div>
          <div className="text-xs leading-relaxed whitespace-pre-wrap">
            <span className="font-semibold mr-1.5">{handle.replace('@', '')}</span>
            {fullBody}
          </div>
          {hashtags && (
            <div className="text-xs font-mono-meta" style={{ color: 'var(--text-muted)' }}>
              {hashtags}
            </div>
          )}
        </div>
      </div>
    );
  }

  if (platform === 'Facebook') {
    return (
      <div className="ed-card max-w-md mx-auto overflow-hidden">
        <div className="p-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div
              className="w-9 h-9 rounded-full flex items-center justify-center font-bold text-xs"
              style={{ background: 'var(--text)', color: 'var(--bg)' }}
            >
              {initials}
            </div>
            <div>
              <div className="text-sm font-semibold">{brandName || 'ASMCC'}</div>
              <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Just now · Public</div>
            </div>
          </div>
          <MoreHorizontal className="w-4 h-4" style={{ color: 'var(--text-muted)' }} />
        </div>
        <div className="px-3.5 pb-3 text-sm leading-relaxed whitespace-pre-wrap">
          {fullBody}
          {hashtags && <div className="mt-2 text-xs font-mono-meta" style={{ color: 'var(--text-muted)' }}>{hashtags}</div>}
        </div>
        {activeSrc && (
          <img
            src={activeSrc}
            alt={altText || 'Facebook visual'}
            onError={() => setImgFailed(true)}
            className="w-full h-52 object-cover border-y"
            style={{ borderColor: 'var(--border)' }}
          />
        )}
        <div className="px-4 py-2.5 flex items-center justify-around text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
          <span className="inline-flex items-center gap-1.5"><ThumbsUp className="w-3.5 h-3.5" /> Like</span>
          <span className="inline-flex items-center gap-1.5"><MessageCircle className="w-3.5 h-3.5" /> Comment</span>
          <span className="inline-flex items-center gap-1.5"><Share2 className="w-3.5 h-3.5" /> Share</span>
        </div>
      </div>
    );
  }

  // LinkedIn (Default)
  return (
    <div className="ed-card max-w-md mx-auto overflow-hidden">
      <div className="p-4 pb-2 flex items-start justify-between">
        <div className="flex items-center gap-2.5">
          <div
            className="w-10 h-10 rounded-md flex items-center justify-center font-bold text-xs"
            style={{ background: 'var(--text)', color: 'var(--bg)' }}
          >
            {initials}
          </div>
          <div>
            <div className="text-sm font-semibold">{brandName || 'ASMCC'}</div>
            <div className="text-[11px]" style={{ color: 'var(--text-muted)' }}>Editorial Voice · 1m</div>
          </div>
        </div>
        <MoreHorizontal className="w-4 h-4" style={{ color: 'var(--text-muted)' }} />
      </div>
      <div className="px-4 py-2 text-sm leading-relaxed whitespace-pre-wrap">
        {fullBody}
        {hashtags && <div className="mt-2.5 text-xs font-mono-meta" style={{ color: 'var(--text-muted)' }}>{hashtags}</div>}
      </div>
      {activeSrc && (
        <div className="mt-1 border-t" style={{ borderColor: 'var(--border)' }}>
          <img
            src={activeSrc}
            alt={altText || 'LinkedIn post visual'}
            onError={() => setImgFailed(true)}
            className="w-full h-52 object-cover"
          />
        </div>
      )}
      <div className="px-4 py-2.5 border-t flex items-center justify-between text-xs font-medium" style={{ borderColor: 'var(--border)', color: 'var(--text-secondary)' }}>
        <span className="inline-flex items-center gap-1.5"><ThumbsUp className="w-3.5 h-3.5" /> Like</span>
        <span className="inline-flex items-center gap-1.5"><MessageCircle className="w-3.5 h-3.5" /> Comment</span>
        <span className="inline-flex items-center gap-1.5"><Repeat2 className="w-3.5 h-3.5" /> Repost</span>
        <span className="inline-flex items-center gap-1.5"><Send className="w-3.5 h-3.5" /> Send</span>
      </div>
    </div>
  );
};
