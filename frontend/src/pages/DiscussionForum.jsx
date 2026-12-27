import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { errorMessage } from '../services/api';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getForumPosts, createForumPost } from '../services/erpService';
import { MessageCircle, Plus } from 'lucide-react';

export default function DiscussionForum() {
  const [posts, setPosts] = useState([]);
  const list = useListPage(posts);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({ title: '', content: '' });
  const [error, setError] = useState('');
  const [posting, setPosting] = useState(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    fetchPosts();
  }, []);

  const fetchPosts = async () => {
    try {
      setLoading(true);
      const res = await firstPage('/forum');
      setPosts(res);
    } catch (err) {
      setError(errorMessage(err, 'Could not load or update the forum.'));
    } finally {
      setLoading(false);
    }
  };

  const handleCreatePost = async (e) => {
    e.preventDefault();
    setCreating(true);
    try {
      await createForumPost(form);
      setForm({ title: '', content: '' });
      fetchPosts();
    } catch (err) {
      setError(errorMessage(err, 'Could not load or update the forum.'));
    } finally {
      setCreating(false);
    }
  };

  const handleComment = async (event, postId) => {
    event.preventDefault();
    const form = event.currentTarget;
    setPosting(postId);
    setError('');
    try {
      await api.post(`/forum/${postId}/comments`, { content: new FormData(form).get('content') });
      await fetchPosts();
      form.reset();
    } catch (err) {
      setError(errorMessage(err, 'Could not post your reply.'));
    } finally {
      setPosting(null);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving departmental discourse..." /></PageContainer>;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Academic Dialogue</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Campus Discourse Forum
        </h1>
        <p className="text-xs text-slate-400">
          Peer knowledge exchange, technical problem resolution, and collaborative research inquiries
        </p>
      </div>

      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <Card
        title="Start a Discussion"
        subtitle="Post a technical inquiry, academic query, or collaborative topic"
      >
        <form onSubmit={handleCreatePost} className="space-y-4 text-xs">
          <div>
            <label className="block font-medium text-slate-700 mb-1.5">Topic Title</label>
            <input
              type="text"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Concise, descriptive topic headline..."
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
            />
          </div>
          <div>
            <label className="block font-medium text-slate-700 mb-1.5">Discussion Content</label>
            <textarea
              required
              rows={3}
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
              placeholder="Elaborate your query, share reference links or describe the problem..."
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
            />
          </div>
          <button
            type="submit"
            disabled={creating}
            className="px-4 py-2 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 text-xs flex items-center space-x-1.5"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{creating ? 'Publishing...' : 'Publish Topic'}</span>
          </button>
        </form>
      </Card>

      {/* Community Posts */}
      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-slate-200 pb-2">
          <h3 className="text-sm font-semibold text-slate-900">Recent Inquiries & Exchanges</h3>
          <span className="text-xs text-slate-500 font-mono">{posts.total} topics</span>
        </div>

        <div className="col-span-full"><ListControls list={list} /></div>
        {list.items.map((p) => (
          <div key={p.id} className="p-5 bg-white border border-slate-200 rounded-xl space-y-3 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
              <div className="flex items-center space-x-2.5">
                <div className="w-6 h-6 rounded-md bg-slate-100 text-slate-800 flex items-center justify-center font-semibold text-xs">
                  {p.author_name ? p.author_name[0].toUpperCase() : 'U'}
                </div>
                <span className="font-semibold text-xs text-slate-900">{p.author_name}</span>
              </div>
              <span className="text-slate-400 font-mono text-[11px]">{new Date(p.created_at).toLocaleDateString()}</span>
            </div>

            <h4 className="font-semibold text-slate-900 text-sm">{p.title}</h4>
            <p className="text-xs text-slate-600 leading-relaxed">{p.content}</p>

            {/* Comments Thread */}
            {p.comments && p.comments.length > 0 && (
              <div className="pt-3 border-t border-slate-100 space-y-2">
                <div className="flex items-center space-x-1 text-slate-500 text-xs font-medium">
                  <MessageCircle className="w-3.5 h-3.5 text-slate-400" />
                  <span>Responses ({p.comments.length})</span>
                </div>
                {p.comments.map((c) => (
                  <div key={c.id} className="p-3 bg-slate-50 rounded-lg text-xs space-y-1">
                    <div className="flex justify-between text-[11px] text-slate-500">
                      <span className="font-medium text-slate-800">{c.author_name}</span>
                      <span className="font-mono">{new Date(c.created_at).toLocaleDateString()}</span>
                    </div>
                    <p className="text-slate-600 leading-relaxed">{c.content}</p>
                  </div>
                ))}
              </div>
            )}
            <form onSubmit={event => handleComment(event, p.id)} className="flex items-end gap-2">
              <label className="flex-1 text-xs font-medium text-slate-700">
                Reply
                <input name="content" required maxLength={5000}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs" />
              </label>
              <button disabled={posting !== null} className="rounded-lg bg-slate-900 px-3 py-2 text-xs text-white">
                {posting === p.id ? 'Posting…' : 'Post reply'}
              </button>
            </form>
          </div>
        ))}
      </div>
    </PageContainer>
  );
}
