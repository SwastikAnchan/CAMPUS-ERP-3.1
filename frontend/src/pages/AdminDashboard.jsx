import { Overview } from './SessionalMarks';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getAdminDashboard, resetAttendanceCycle } from '../services/erpService';
import { ArrowUpRight, RotateCcw, CheckCircle2 } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    getAdminDashboard()
      .then(setData)
      .catch((err) => setError(err.response?.data?.detail || 'Failed to load executive metrics.'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving executive management metrics..." /></PageContainer>;

  if (error || !data) {
    return (
      <PageContainer>
        <div className="p-6 bg-white border border-rose-200 text-rose-800 rounded-xl space-y-3">
          <p className="font-semibold text-sm">{error || 'Unable to load administration dashboard.'}</p>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-[#0A0D14] hover:bg-slate-800 text-white rounded-lg text-xs font-medium transition"
          >
            Retry
          </button>
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      <Overview />
      <Card title="Pending student applications">
        <Link to="/admin/operations" className="text-sm underline">{data.pending_student_applications} awaiting review</Link>
      </Card>
      {/* Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-5 bg-white border border-slate-200 rounded-xl space-y-1 shadow-xs">
          <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Enrolled Students</span>
          <p className="text-2xl font-semibold text-slate-900 font-mono">{data.total_students}</p>
          <p className="text-xs text-slate-400">Active roster</p>
        </div>

        <div className="p-5 bg-white border border-slate-200 rounded-xl space-y-1 shadow-xs">
          <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Faculty</span>
          <p className="text-2xl font-semibold text-slate-900 font-mono">{data.total_faculty}</p>
          <p className="text-xs text-slate-400">Academic staff</p>
        </div>

        <div className="p-5 bg-white border border-slate-200 rounded-xl space-y-1 shadow-xs flex flex-col justify-between">
          <div>
            <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Pending NOCs</span>
            <p className="text-2xl font-semibold text-amber-700 font-mono">{data.pending_noc_applications}</p>
            <p className="text-xs text-slate-400">Awaiting dean review</p>
          </div>
          <Link to="/admin/noc-review" className="text-xs font-medium text-slate-900 hover:text-indigo-600 inline-flex items-center space-x-1 pt-2">
            <span>Review petitions</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="p-5 bg-white border border-slate-200 rounded-xl space-y-1 shadow-xs">
          <span className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Tuition Realized</span>
          <p className="text-2xl font-semibold text-emerald-700 font-mono">₹{data.total_fee_collected?.toLocaleString()}</p>
          <p className="text-xs text-slate-400">Receivable: ₹{data.total_fee_due?.toLocaleString()}</p>
        </div>
      </div>

      {/* Quick Action Navigation */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[
          {
            title: 'Review NOC Clearances',
            desc: 'Review and approve industrial training and off-campus clearance applications',
            link: '/admin/noc-review',
            action: 'Examine Dossiers',
          },
          {
            title: 'Publish Institutional Notices',
            desc: 'Broadcast administrative updates and examination schedules to student consoles',
            link: '/admin/notices',
            action: 'Issue Circular',
          },
          {
            title: 'Recruitment Drive Management',
            desc: 'Post corporate campus hiring drives, eligibility rubrics, and deadlines',
            link: '/admin/placements',
            action: 'Configure Drive',
          },
        ].map((item, idx) => (
          <div key={idx} className="p-5 bg-white border border-slate-200 rounded-xl space-y-3 flex flex-col justify-between hover:border-slate-300 transition-colors shadow-xs">
            <div className="space-y-1">
              <h3 className="font-semibold text-slate-900 text-sm">{item.title}</h3>
              <p className="text-xs text-slate-500 leading-relaxed">{item.desc}</p>
            </div>
            <Link
              to={item.link}
              className="inline-flex items-center justify-between w-full pt-3 border-t border-slate-100 text-xs font-medium text-slate-900 hover:text-indigo-600 transition"
            >
              <span>{item.action}</span>
              <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        ))}
      </div>

      {/* Attendance Cycle Reset */}
      <AdminAttendanceResetPanel />
    </PageContainer>
  );
}

function AdminAttendanceResetPanel() {
  const [resetType, setResetType] = useState('SESSIONAL_1');
  const [effectiveDate, setEffectiveDate] = useState(new Date().toISOString().split('T')[0]);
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
      subtitle="Executive control to reset the attendance cycle post-examinations"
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
              <option value="SESSIONAL_1">Post Sessional 1 Reset</option>
              <option value="SESSIONAL_2">Post Sessional 2 Reset</option>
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
            <span>{submitting ? 'Executing...' : 'Trigger Cycle Reset'}</span>
          </button>
        </div>
      </form>
    </Card>
  );
}
