import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import React, { useState, useEffect } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { postNotice, getNotices, deleteNotice } from '../services/erpService';
import { CheckCircle2, Trash2 } from 'lucide-react';

export default function AdminNoticePublisher() {
  const [notices, setNotices] = useState([]);
  const list = useListPage(notices);
  const [loading, setLoading] = useState(true);

  const [form, setForm] = useState({
    title: '',
    content: '',
    category: 'ACADEMIC',
  });
  const [publishing, setPublishing] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [success, setSuccess] = useState(null);

  useEffect(() => {
    fetchNotices();
  }, []);

  const fetchNotices = async () => {
    setLoading(true);
    try {
      const data = await firstPage('/admin-portal/notices');
      setNotices(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setPublishing(true);
    setSuccess(null);
    try {
      await postNotice(form);
      setSuccess('Notice published successfully across student and faculty portals');
      setForm({ title: '', content: '', category: 'ACADEMIC' });
      fetchNotices();
    } catch {
      alert('Failed to publish notice.');
    } finally {
      setPublishing(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Revoke and delete this circular?')) return;
    setDeletingId(id);
    try {
      await deleteNotice(id);
      fetchNotices();
    } catch {
      alert('Failed to delete notice.');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Institutional Dispatch</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Campus Circulars & Bulletins
        </h1>
        <p className="text-xs text-slate-400">
          Broadcast academic schedules, institutional circulars, and departmental advisories
        </p>
      </div>

      {/* Notice Publisher Form */}
      <Card
        title="Issue New Announcement"
        subtitle="Publish to authenticated student and faculty dashboard feeds"
      >
        {success && (
          <div className="mb-4 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs font-medium">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Announcement Title</label>
              <input
                type="text"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Schedule for Final Examination Cycle"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>
            <div>
              <label className="block text-slate-700 mb-1.5">Category</label>
              <select
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              >
                <option value="ACADEMIC">ACADEMIC</option>
                <option value="EXAM">EXAMINATION</option>
                <option value="PLACEMENT">PLACEMENT</option>
                <option value="GENERAL">GENERAL</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-slate-700 mb-1.5">Circular Content</label>
            <textarea
              required
              rows={3}
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
              placeholder="Outline specific instructions, relevant dates, or links..."
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
            />
          </div>

          <button
            type="submit"
            disabled={publishing}
            className="px-5 py-2.5 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 text-xs"
          >
            {publishing ? 'Publishing...' : 'Broadcast Notice'}
          </button>
        </form>
      </Card>

      {/* Previously Published Notices Table */}
      <Card
        title="Active Circular Archives"
        subtitle="Manage and revoke past campus communications"
      >
        {loading ? (
          <LoadingSpinner message="Retrieving circular archives..." />
        ) : notices.total > 0 ? (
          <div>
            <ListControls list={list} />
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Title</th>
                  <th className="py-3 px-4">Synopsis</th>
                  <th className="py-3 px-4">Origin</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {list.items.map((n) => (
                  <tr key={n.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-mono text-slate-500">{n.posted_date}</td>
                    <td className="py-3 px-4 font-semibold text-slate-700 text-[11px] uppercase tracking-wide">
                      {n.category || 'NOTICE'}
                    </td>
                    <td className="py-3 px-4 font-semibold text-slate-900">{n.title}</td>
                    <td className="py-3 px-4 text-slate-600 max-w-xs truncate">{n.content}</td>
                    <td className="py-3 px-4 text-slate-500">{n.posted_by || 'Administration'}</td>
                    <td className="py-3 px-4 text-right">
                      <button
                        disabled={deletingId === n.id}
                        onClick={() => handleDelete(n.id)}
                        className="p-1.5 text-slate-400 hover:text-rose-600 rounded-md transition"
                        title="Delete Notice"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </div>
        ) : (
          <div className="p-12 text-center text-slate-400 bg-slate-50 rounded-xl border border-slate-200 text-xs">
            No active circulars found in the ledger.
          </div>
        )}
      </Card>
    </PageContainer>
  );
}
