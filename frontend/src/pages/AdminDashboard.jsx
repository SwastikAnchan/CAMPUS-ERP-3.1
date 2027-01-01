import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Users, GraduationCap, Wallet, Receipt, Megaphone, Briefcase, RotateCcw, CheckCircle2, ChevronRight, ChevronDown } from 'lucide-react';
import Card from '../components/common/Card';
import { getAdminDashboard, resetAttendanceCycle } from '../services/erpService';
import { DashboardPage, Heading, Metrics, Panel, Actions, FilterList, Empty, money } from './DashboardUI';

export default function AdminDashboard() {
  return <DashboardPage load={getAdminDashboard}>{(d,extra)=>{
    const trends=Object.entries(extra.data?.trend||{}).sort(([a],[b])=>a.localeCompare(b));
    return <>
      <Heading title="Campus overview" detail="Admissions, fees and attendance"/>
      <Metrics items={[
        [Users,'Students',d.total_students,'Registered students'],
        [GraduationCap,'Faculty',d.total_faculty,'Faculty profiles'],
        [Wallet,'Fees collected',money(d.total_fee_collected),'Payments received'],
        [Receipt,'Fees due',money(d.total_fee_due),'Outstanding balance']
      ]}/>
      <div className="db-grid">
        <div className="db-stack">
          <Panel title="Awaiting review">
            {[[d.pending_student_applications??extra.data?.pending,'Student applications','/admin/operations'],[d.pending_noc_applications,'NOC applications','/admin/noc-review']].map(([count,title,to])=>
              <Link key={to} className="db-action" to={to}><b className="db-count">{count??'—'}</b>{title}<ChevronRight size={16}/></Link>)}
          </Panel>
          <Panel title="Recent attendance" action="Present (%)">
            {extra.status || (trends.length ? <div className="db-bars">{trends.map(([day,pct])=>
              <div key={day}><time dateTime={day}>{new Date(day+'T12:00:00').toLocaleDateString('en-IN',{day:'numeric',month:'short',weekday:'short'})}</time>
                <progress aria-label={day} max="100" value={pct}/><strong>{pct}%</strong></div>)}</div> : <Empty>No attendance recorded.</Empty>)}
          </Panel>
        </div>
        <div className="db-stack">
          <Actions items={[[Megaphone,'Publish notices','/admin/notices'],[Briefcase,'Manage placements','/admin/placements']]}/>
          <Panel title="Condonation requests" action={extra.data?.requests?.length??''}>
            {extra.data ? <FilterList items={extra.data.requests} label="Search USN or course" empty="No pending requests."/> : <Empty>Waiting for review records.</Empty>}
          </Panel>
        </div>
      </div>
      <details className="db-panel db-reset"><summary>Attendance cycle settings <ChevronDown size={17}/></summary><AdminAttendanceResetPanel/></details>
    </>;
  }}</DashboardPage>;
}
function AdminAttendanceResetPanel() {
  const [resetType, setResetType] = useState('SESSIONAL_1');
  const [effectiveDate, setEffectiveDate] = useState(new Date().toLocaleDateString('sv-SE'));
  const [remarks, setRemarks] = useState('Official administrative attendance reset following sessional exams.');
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState(null);

  const handleResetSubmit = async (e) => {
    e.preventDefault();
    if (!window.confirm(`Trigger administrative attendance reset for ${resetType}? Student percentage calculations will recalculate starting from ${effectiveDate}.`)) {
      return;
    }
    setSubmitting(true);
    setMessage(null);
    try {
      const res = await resetAttendanceCycle({
        reset_type: resetType,
        effective_date: effectiveDate,
        remarks: remarks,
      });
      setMessage({ type: 'success', text: res.message || 'Attendance cycle recalculation executed successfully.' });
    } catch {
      setMessage({ type: 'error', text: 'Failed to execute attendance reset.' });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card
      title="Attendance Cycle Recalculation"
      subtitle="Choose when attendance percentages should start recalculating."
    >
      {message && (
        <div className={`mb-4 p-3.5 rounded-lg text-xs flex items-center space-x-2 border ${
          message.type === 'success' ? 'bg-emerald-50 text-emerald-900 border-emerald-200' : 'bg-rose-50 text-rose-900 border-rose-200'
        }`}>
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{message.text}</span>
        </div>
      )}

      <form onSubmit={handleResetSubmit} className="space-y-4 text-xs font-medium">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-slate-700 mb-1.5">Evaluation Event</label>
            <select
              value={resetType}
              onChange={(e) => setResetType(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:outline-none focus:border-slate-400"
            >
              <option value="SESSIONAL_1">After MSE 1</option>
              <option value="SESSIONAL_2">After MSE 2</option>
              <option value="SEMESTER_FINAL">Post Semester Final Reset</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-700 mb-1.5">Effective Date</label>
            <input
              type="date"
              required
              value={effectiveDate}
              onChange={(e) => setEffectiveDate(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:outline-none focus:border-slate-400"
            />
          </div>

          <div>
            <label className="block text-slate-700 mb-1.5">Administrative Order Remarks</label>
            <input
              type="text"
              required
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:outline-none focus:border-slate-400"
              placeholder="e.g. Sessional 1 evaluation complete"
            />
          </div>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2">
          <p className="text-[11px] text-slate-400">
            Note: Past logs remain immutable in database audit logs.
          </p>
          <button
            type="submit"
            disabled={submitting}
            className="px-4 py-2 bg-rose-700 hover:bg-rose-800 text-white font-medium rounded-lg transition disabled:opacity-50 flex items-center space-x-1.5 self-start sm:self-auto text-xs"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>{submitting ? 'Executing...' : 'Reset attendance cycle'}</span>
          </button>
        </div>
      </form>
    </Card>
  );
}
