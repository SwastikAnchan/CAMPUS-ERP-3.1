import { Link } from 'react-router-dom';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import api, { downloadFile, errorMessage } from '../services/api';

const input = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
const button = 'rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50';
const tabs = { applications: 'Student applications', fees: 'Fee payments', students: 'Students & reports', audit: 'Audit log' };

export default function AdminOperations() {
  const [tab, setTab] = useState('applications');
  const [decision, setDecision] = useState('PENDING');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [records, setRecords] = useState({ items: [], total: 0 });
  const [selected, setSelected] = useState(null);
  const [refresh, setRefresh] = useState(0);
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const limit = 15;

  useEffect(() => {
    const controller = new AbortController();
    const path = tab === 'applications' ? '/auth/applications' : `/campus/${tab}`;
    setLoading(true);
    const timer = setTimeout(() => api.get(path, { signal: controller.signal, params: { status: decision, search, page, limit } }).then(({ data }) => {
      if (!controller.signal.aborted) {
        const lastPage = Math.max(1, Math.ceil(data.total / limit));
        if (page > lastPage) setPage(lastPage);
        else setRecords(data);
      }
    }).catch(error => {
      if (!controller.signal.aborted) setFeedback(errorMessage(error, 'Could not load these records.'));
    }).finally(() => { if (!controller.signal.aborted) setLoading(false); }), 180);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [tab, decision, search, page, refresh]);

  async function action(method, path, data) {
    setSaving(true);
    setFeedback('');
    try {
      const response = await api.request({ method, url: path, data });
      setFeedback(response.data.message);
      setSelected(null);
      setRefresh(value => value + 1);
    } catch (error) {
      setFeedback(errorMessage(error, 'Could not save the change.'));
    } finally {
      setSaving(false);
    }
  }

  function download(path, filename, params) {
    downloadFile(path, filename, params).catch(() => setFeedback('Could not download the requested file.'));
  }

  const switchTab = key => { setTab(key); setPage(1); setSearch(''); setSelected(null); setFeedback(''); };
  const submit = (event, onSave) => {
    event.preventDefault();
    onSave(Object.fromEntries(new FormData(event.currentTarget)));
  };

  return <PageContainer>
    <h1 className="font-editorial text-3xl font-semibold">Admissions, payments & reports</h1>
    <nav className="flex flex-wrap gap-2" aria-label="Admin operations">
      {Object.entries(tabs).map(([key, label]) => <button key={key} aria-pressed={tab === key}
        className={tab === key ? button : input} onClick={() => switchTab(key)}>{label}</button>)}
    </nav>
    {tab === 'students' && <div className="flex flex-wrap gap-4 text-sm">
      <Link to="/faculty/attendance" className="underline">Class attendance reports</Link>
      <Link to="/admin/academic" className="underline">Manage academic settings</Link>
    </div>}
    {feedback && <p role="status" className="rounded-lg bg-slate-100 p-3">{feedback}</p>}
    <Card title={tabs[tab]}>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {<input aria-label={tab === 'audit' ? 'Search by actor or action' : 'Search by name or USN'}
          placeholder={tab === 'audit' ? 'Search by actor or action' : 'Search by name or USN'} className={input}
          value={search} onChange={event => { setSearch(event.target.value); setPage(1); }} />}
        {tab === 'applications' && <select aria-label="Application status" className={input} value={decision}
          onChange={event => { setDecision(event.target.value); setPage(1); setSelected(null); }}>
          {['PENDING', 'APPROVED', 'REJECTED'].map(status => <option key={status}>{status}</option>)}
        </select>}
        {tab === 'applications' && <button className={button} onClick={()=>download('/auth/applications?'+new URLSearchParams({export:true,status:decision,search}), 'applications.csv')}>Export CSV</button>}
        {tab !== 'applications' && <button className={button} onClick={() => {
          const endpoint = { students: 'directory', fees: 'fees', audit: 'audit' }[tab];
          download(`/campus/${endpoint}.csv`, `${endpoint}.csv`);
        }}>Export CSV</button>}
      </div>
      {loading ? <p role="status">Loading…</p> : !records.items.length ? <p>No matching records.</p> : (
        <ul className="divide-y divide-slate-100 text-sm">
          {records.items.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            {tab === 'applications' && <><span>{item.full_name} · {item.usn} · {item.status}{item.resubmission_count > 0 && <strong> · Resubmitted</strong>}</span>
              <button className={button} onClick={() => setSelected(item)}>Review</button></>}
            {tab === 'fees' && <><div><p>{item.student} · {item.usn} · {item.term}</p>
              <p>Paid ₹{item.paid} · Balance ₹{item.balance}</p>
              {item.payments.map(payment => <button className="underline mr-2" key={payment.id}
                onClick={() => download(`/fees/payments/${payment.id}/receipt`, 'fee-receipt.pdf')}>₹{payment.amount} receipt</button>)}</div>
              {Number(item.balance) > 0 && <button className={button} onClick={() => setSelected(item)}>Record payment</button>}</>}
            {tab === 'students' && <><span>{item.name} · {item.usn} · Sem {item.semester} · {item.section} · {item.active ? 'Active' : 'Disabled'}</span>
              <button className={button} onClick={() => setSelected(item)}>Manage</button></>}
            {tab === 'audit' && <span>{new Date(item.created_at).toLocaleString()} · {item.actor} · {item.action} · {item.target}</span>}
          </li>)}
        </ul>
      )}
      <div className="mt-4 flex items-center gap-3 text-sm">
        <button className={input} disabled={page === 1 || loading} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page} · {records.total} records</span>
        <button className={input} disabled={page * limit >= records.total || loading} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </Card>
    {selected && <Card title={selected.full_name || selected.student || selected.name} action={
      <button className={input} onClick={() => setSelected(null)}>Close</button>
    }>
      {tab === 'applications' && <>
        <dl className="grid gap-2 text-sm sm:grid-cols-2 mb-4">
          {Object.entries({ email: selected.email, usn: selected.usn, ...selected.details, reason: selected.reason })
            .filter(([, value]) => value).map(([label, value]) =>
              <div className="rounded bg-slate-50 p-2" key={label}><dt className="capitalize text-slate-500">{label.replaceAll('_', ' ')}</dt><dd>{value}</dd></div>)}
        </dl>
        {selected.has_photo && <button className={input} onClick={() => download(`/auth/applications/${selected.id}/photo`, 'student-photo.jpg')}>Download photo</button>}
        {selected.status === 'PENDING' && <div className="mt-3 flex flex-wrap gap-3">
          <button className={button} disabled={saving} onClick={() => action('patch', `/auth/applications/${selected.id}`, { status: 'APPROVED', expected_resubmissions: selected.resubmission_count })}>Approve account</button>
          <form className="flex flex-wrap gap-2" onSubmit={event => submit(event, data => action('patch', `/auth/applications/${selected.id}`, { ...data, status: 'REJECTED', expected_resubmissions: selected.resubmission_count }))}>
            <input className={input} name="reason" required maxLength={600} placeholder="Reason for rejection" aria-label="Reason for rejection" />
            <button className={button} disabled={saving}>Reject</button>
          </form>
        </div>}
      </>}
      {tab === 'fees' && <form className="flex flex-wrap gap-3" onSubmit={event => submit(event, data => action('post', '/campus/payments', { ...data, fee_id: selected.id }))}>
        <label>Amount (₹)<input name="amount" type="number" className={input} required min="0.01" max={selected.balance} step="0.01" /></label>
        <label>Payment reference<input name="reference" className={input} minLength={3} maxLength={80} required /></label>
        <label>Mode <select name="mode" className={input}>{['CASH', 'UPI', 'CARD', 'BANK_TRANSFER', 'CHEQUE'].map(mode => <option key={mode}>{mode}</option>)}</select></label>
        <button className={button} disabled={saving}>Save payment</button>
      </form>}
      {tab === 'students' && <div className="space-y-4">
        <form key={selected.id} className="flex flex-wrap gap-3" onSubmit={event => submit(event, data => action('patch', `/campus/students/${selected.id}/cohort`, data))}>
          <label>Branch <input name="branch" className={input} defaultValue={selected.branch} required /></label>
          <label>Semester <input name="semester" type="number" className={input} min={1} max={12} defaultValue={selected.semester} required /></label>
          <label>Section <input name="section" className={input} defaultValue={selected.section} required /></label>
          <button className={button} disabled={saving}>Update cohort</button>
        </form>
        <div className="flex flex-wrap gap-2">
          <button className={input} onClick={() => download('/reports/marksheet', 'marksheet.pdf', { student_id: selected.id, semester: selected.semester })}>Marksheet PDF</button>
          <button className={input} onClick={() => download('/reports/attendance/student', 'student-attendance.pdf', { student_id: selected.id, semester: selected.semester })}>Attendance PDF</button>
          <button className={input} disabled={saving} onClick={() => action('patch', `/campus/accounts/${selected.user_id}/status`, { active: !selected.active })}>
            {selected.active ? 'Disable account' : 'Enable account'}
          </button>
        </div>
      </div>}
    </Card>}
  </PageContainer>;
}
