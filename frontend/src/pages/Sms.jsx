import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { errorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getMessages, sendMessage, getMessageRecipients } from '../services/erpService';
import { Send, CheckCircle2 } from 'lucide-react';

export default function Sms() {
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const pageList = useListPage(messages);
  const [recipients, setRecipients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({
    receiver_username: '',
    subject: '',
    content: '',
    is_grievance: false,
  });
  const [sending, setSending] = useState(false);
  const [success, setSuccess] = useState(null);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [msgsRes, recRes] = await Promise.all([
        firstPage('/messages'),
        getMessageRecipients(),
      ]);
      setMessages(msgsRes);
      setRecipients(recRes);
      if (recRes.length > 0) {
        setForm(prev => ({ ...prev, receiver_username: recRes[0].username }));
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    setSending(true);
    setSuccess(null);
    try {
      await sendMessage(form);
      setSuccess(form.is_grievance ? 'Grievance ticket filed successfully' : 'Communication dispatched successfully');
      setForm(prev => ({ ...prev, subject: '', content: '', is_grievance: false }));
      fetchData();
    } catch (err) {
      console.error(err);
    } finally {
      setSending(false);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving institutional correspondences..." /></PageContainer>;

  const updateMessage = async (id, action, data) => {
    try {
      await api.patch(`/messages/${id}/${action}`, data);
      setMessages(await firstPage('/messages'));
    } catch (error) {
      window.alert(errorMessage(error, 'Could not update the message.'));
    }
  };

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Official Dispatch</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Institutional Messaging & Grievances
        </h1>
        <p className="text-xs text-slate-400">
          Direct confidential communications with faculty mentors, department heads, and dean offices
        </p>
      </div>

      {/* Compose Form */}
      <Card
        title="Compose Official Communication"
        subtitle="Submit a formal memorandum or flag an administrative grievance for review"
      >
        {success && (
          <div className="mb-4 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSend} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Official Recipient</label>
              <select
                value={form.receiver_username}
                onChange={(e) => setForm({ ...form, receiver_username: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-800 focus:bg-white focus:outline-none focus:border-slate-400"
              >
                {recipients.map((r, idx) => (
                  <option key={r.username + '_' + idx} value={r.username}>
                    {r.label || `${r.username} (${r.role})`}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Subject</label>
              <input
                type="text"
                required
                value={form.subject}
                onChange={(e) => setForm({ ...form, subject: e.target.value })}
                placeholder="Topic or grievance subject..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>
          </div>

          <div>
            <label className="block font-medium text-slate-700 mb-1.5">Communication Body</label>
            <textarea
              required
              rows={3}
              value={form.content}
              onChange={(e) => setForm({ ...form, content: e.target.value })}
              placeholder="State your query, concern or official matter in detail..."
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
            />
          </div>

          <div className="flex items-center space-x-2 py-1">
            <input
              type="checkbox"
              id="is_grievance"
              checked={form.is_grievance}
              onChange={(e) => setForm({ ...form, is_grievance: e.target.checked })}
              className="rounded border-slate-300 text-slate-900 focus:ring-slate-900"
            />
            <label htmlFor="is_grievance" className="font-medium text-slate-700 cursor-pointer text-xs">
              File as a formal grievance with the selected administrator
            </label>
          </div>

          <button
            type="submit"
            disabled={sending}
            className="px-4 py-2 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 inline-flex items-center space-x-2 text-xs"
          >
            <Send className="w-3.5 h-3.5" />
            <span>{sending ? 'Dispatching...' : 'Dispatch Communication'}</span>
          </button>
        </form>
      </Card>

      {/* Messages Inbox */}
      <Card
        title="Correspondence Dossier"
        subtitle="Received responses and active grievance ticket statuses"
      >
        <ListControls list={pageList} />
        <div className="space-y-3">
          {messages.total === 0 ? (
            <p className="text-xs text-slate-400 text-center py-8">No correspondence recorded in this ledger</p>
          ) : (
            pageList.items.map((m) => (
              <div key={m.id} className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2">
                    <span className="font-semibold text-slate-900 text-xs">{m.subject}</span>
                    {m.is_grievance && (
                      <span className="font-mono text-[10px] text-rose-700 font-semibold uppercase">
                        [{m.grievance_status || 'FILED'}]
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">{new Date(m.created_at).toLocaleDateString()}</span>
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{m.content}</p>
                <div className="text-[11px] text-slate-500 pt-1 border-t border-slate-200/60">
                  Origin: <span className="font-medium text-slate-900">{m.sender_name}</span>
                </div>
                {m.receiver_id === (user.id ?? user.user_id) && (
                  <div className="flex flex-wrap items-center gap-3">
                    {!m.is_read && <button type="button" className="text-xs font-medium text-slate-700 underline"
                      onClick={() => updateMessage(m.id, 'read')}>Mark as read</button>}
                    {m.is_grievance && user.role === 'ADMIN' && (
                      <label className="flex items-center gap-2 text-xs">
                        Status
                        <select value={m.grievance_status} className="rounded border border-slate-300 bg-white p-1"
                          onChange={event => updateMessage(m.id, 'grievance', { status: event.target.value })}>
                          {['OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'].map(status =>
                            <option key={status} value={status}>{status.replaceAll('_', ' ')}</option>)}
                        </select>
                      </label>
                    )}
                  </div>
                )}

              </div>
            ))
          )}
        </div>
      </Card>
    </PageContainer>
  );
}
