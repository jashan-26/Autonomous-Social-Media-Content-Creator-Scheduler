import React, { useEffect, useState } from 'react';
import {
  Check,
  MessageSquare,
  PenSquare,
  Search,
  Send,
  Trash2,
} from 'lucide-react';
import { apiRequest } from '../lib/api';
import { useToast } from '../context/ToastContext';
import type { Post, PostComment } from '../types';

interface ContentLibraryPageProps {
  onEditPost: (post: Post) => void;
}

export const ContentLibraryPage: React.FC<ContentLibraryPageProps> = ({ onEditPost }) => {
  const { pushToast } = useToast();
  const [posts, setPosts] = useState<Post[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [platformFilter, setPlatformFilter] = useState('All');
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [activePost, setActivePost] = useState<Post | null>(null);
  const [comments, setComments] = useState<PostComment[]>([]);
  const [commentBody, setCommentBody] = useState('');

  const loadPosts = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (statusFilter) qs.set('status', statusFilter);
      if (platformFilter !== 'All') qs.set('platform', platformFilter);
      if (search.trim()) qs.set('search', search.trim());
      const res = await apiRequest<{ posts: Post[] }>(`/api/posts?${qs.toString()}`);
      setPosts(res.posts || []);
    } catch (err: any) {
      pushToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(loadPosts, 200);
    return () => clearTimeout(t);
  }, [search, statusFilter, platformFilter]);

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const runBulk = async (action: 'approve' | 'review' | 'draft' | 'delete') => {
    if (!selectedIds.length) return;
    try {
      await apiRequest('/api/posts/bulk', {
        method: 'POST',
        body: JSON.stringify({ post_ids: selectedIds, action }),
      });
      pushToast(`Bulk action '${action}' completed on ${selectedIds.length} posts.`, 'success');
      setSelectedIds([]);
      loadPosts();
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  const openInspector = async (post: Post) => {
    setActivePost(post);
    try {
      const res = await apiRequest<{ comments: PostComment[] }>(`/api/posts/${post.id}`);
      setComments(res.comments || []);
    } catch {
      setComments([]);
    }
  };

  const submitComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activePost || !commentBody.trim()) return;
    try {
      const res = await apiRequest<{ comment: PostComment }>(`/api/posts/${activePost.id}/comments`, {
        method: 'POST',
        body: JSON.stringify({ body: commentBody.trim() }),
      });
      setComments((prev) => [...prev, res.comment]);
      setCommentBody('');
    } catch (err: any) {
      pushToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="border-b pb-5" style={{ borderColor: 'var(--border)' }}>
        <div className="text-xs font-mono-meta uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
          Approval Workflow · Bulk Ops · Team Comments
        </div>
        <h1 className="font-serif-display text-3xl font-medium mt-1">Content Library</h1>
      </div>

      {/* Filters & Bulk Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative min-w-56 flex-1 max-w-sm">
            <Search className="w-4 h-4 absolute left-3 top-2.5" style={{ color: 'var(--text-muted)' }} />
            <input
              className="ed-input pl-9 text-xs"
              placeholder="Search topic, caption, hashtag..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select className="ed-input w-auto text-xs" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="draft">Draft</option>
            <option value="review">In Review</option>
            <option value="approved">Approved</option>
            <option value="scheduled">Scheduled</option>
            <option value="published">Published</option>
            <option value="failed">Failed</option>
          </select>
          <select className="ed-input w-auto text-xs" value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)}>
            <option value="All">All Platforms</option>
            <option value="LinkedIn">LinkedIn</option>
            <option value="Instagram">Instagram</option>
            <option value="Twitter/X">Twitter/X</option>
            <option value="Facebook">Facebook</option>
          </select>
        </div>

        {selectedIds.length > 0 && (
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-mono-meta mr-1">{selectedIds.length} selected:</span>
            <button onClick={() => runBulk('review')} className="btn-ghost px-2.5 py-1 text-xs">Send to Review</button>
            <button onClick={() => runBulk('approve')} className="btn-accent px-2.5 py-1 text-xs inline-flex items-center gap-1">
              <Check className="w-3 h-3" /> Approve
            </button>
            <button onClick={() => runBulk('delete')} className="btn-ghost px-2.5 py-1 text-xs" style={{ color: 'var(--danger)' }}>
              Delete
            </button>
          </div>
        )}
      </div>

      {/* Main List + Inspector */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        <div className={activePost ? 'lg:col-span-7 space-y-2.5' : 'lg:col-span-12 space-y-2.5'}>
          {loading ? (
            <div className="space-y-2.5">
              {[1, 2, 3].map((i) => <div key={i} className="ed-skeleton h-20" />)}
            </div>
          ) : posts.length === 0 ? (
            <div className="ed-card p-10 text-center text-sm" style={{ color: 'var(--text-muted)', borderStyle: 'dashed' }}>
              No posts match these filters.
            </div>
          ) : (
            posts.map((post) => (
              <div
                key={post.id}
                className="ed-card ed-card-interactive p-4 flex items-start gap-3 cursor-pointer"
                onClick={() => openInspector(post)}
                style={{ borderColor: activePost?.id === post.id ? 'var(--text)' : 'var(--border)' }}
              >
                <input
                  type="checkbox"
                  checked={selectedIds.includes(post.id)}
                  onClick={(e) => e.stopPropagation()}
                  onChange={() => toggleSelect(post.id)}
                  className="mt-1"
                  aria-label={`Select post ${post.topic}`}
                />
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-sm truncate">{post.topic}</span>
                    <div className="flex items-center gap-1.5 text-[11px] font-mono-meta">
                      {post.quality_scores?.overall && (
                        <span className="px-1.5 py-0.5 rounded border" style={{ borderColor: 'var(--border)' }}>
                          {post.quality_scores.overall}/100
                        </span>
                      )}
                      <span className="px-2 py-0.5 rounded border" style={{ borderColor: 'var(--border)' }}>
                        {post.platform}
                      </span>
                      <span
                        className="px-2 py-0.5 rounded font-semibold uppercase"
                        style={{ background: 'var(--surface-subtle)' }}
                      >
                        {post.status}
                      </span>
                    </div>
                  </div>
                  <p className="text-xs line-clamp-2" style={{ color: 'var(--text-secondary)' }}>
                    {post.caption}
                  </p>
                  {post.tags && post.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-0.5">
                      {post.tags.map((t) => (
                        <span key={t} className="text-[10px] font-mono-meta px-1.5 py-0.5 rounded border" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
                          #{t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Post Detail & Team Comments Drawer */}
        {activePost && (
          <div className="lg:col-span-5 ed-card p-5 space-y-4 sticky top-20">
            <div className="flex items-start justify-between gap-2 border-b pb-3" style={{ borderColor: 'var(--border)' }}>
              <div>
                <div className="text-[11px] font-mono-meta uppercase" style={{ color: 'var(--text-muted)' }}>
                  Post #{activePost.id} · {activePost.platform}
                </div>
                <h3 className="text-base font-bold mt-0.5">{activePost.topic}</h3>
              </div>
              <button onClick={() => setActivePost(null)} className="text-xs underline">Close</button>
            </div>

            <div className="text-sm whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto p-3 rounded border" style={{ borderColor: 'var(--border)', background: 'var(--surface-subtle)' }}>
              {activePost.caption}
            </div>

            {/* Approval Workflow Buttons */}
            <div className="flex flex-wrap gap-2">
              <button onClick={() => onEditPost(activePost)} className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1">
                <PenSquare className="w-3.5 h-3.5" /> Edit
              </button>
              {activePost.status !== 'approved' && activePost.status !== 'published' && (
                <button
                  onClick={async () => {
                    await apiRequest(`/api/posts/${activePost.id}`, {
                      method: 'PUT',
                      body: JSON.stringify({ status: 'approved' }),
                    });
                    pushToast('Post approved.', 'success');
                    loadPosts();
                    setActivePost({ ...activePost, status: 'approved' });
                  }}
                  className="btn-ghost px-3 py-1.5 text-xs inline-flex items-center gap-1"
                >
                  <Check className="w-3.5 h-3.5" /> Approve
                </button>
              )}
              {activePost.status !== 'published' && (
                <button
                  onClick={async () => {
                    await apiRequest(`/api/posts/${activePost.id}/publish`, { method: 'POST' });
                    pushToast('Published!', 'success');
                    loadPosts();
                    setActivePost({ ...activePost, status: 'published' });
                  }}
                  className="btn-accent px-3 py-1.5 text-xs inline-flex items-center gap-1"
                >
                  <Send className="w-3.5 h-3.5" /> Publish
                </button>
              )}
              <button
                onClick={async () => {
                  await apiRequest(`/api/posts/${activePost.id}`, { method: 'DELETE' });
                  pushToast('Post deleted.', 'info');
                  setActivePost(null);
                  loadPosts();
                }}
                className="btn-ghost px-2.5 py-1.5 text-xs ml-auto"
                style={{ color: 'var(--danger)' }}
                aria-label="Delete post"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* Team Comments */}
            <div className="border-t pt-3 space-y-2.5" style={{ borderColor: 'var(--border)' }}>
              <div className="text-xs font-semibold flex items-center gap-1.5">
                <MessageSquare className="w-3.5 h-3.5" /> Team Comments ({comments.length})
              </div>
              <div className="space-y-1.5 max-h-36 overflow-y-auto">
                {comments.length === 0 ? (
                  <p className="text-xs" style={{ color: 'var(--text-muted)' }}>No review comments yet.</p>
                ) : (
                  comments.map((c) => (
                    <div key={c.id} className="p-2 rounded border text-xs" style={{ borderColor: 'var(--border)' }}>
                      <span className="font-semibold">{c.author_name}: </span>
                      <span>{c.body}</span>
                    </div>
                  ))
                )}
              </div>
              <form onSubmit={submitComment} className="flex gap-2">
                <input
                  className="ed-input text-xs flex-1"
                  placeholder="Leave editorial feedback..."
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                />
                <button type="submit" className="btn-primary px-3 py-1.5 text-xs">Post</button>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
