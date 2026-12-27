import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getNocApplications, submitNocApplication, getStudentProfile } from '../services/erpService';
import { CheckCircle2, ShieldAlert, AlertCircle } from 'lucide-react';

export default function NocApplication() {
  const [student, setStudent] = useState(null);
  const [applications, setApplications] = useState([]);
  const pageList = useListPage(applications);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const [form, setForm] = useState({
    application_type: 'Industrial Training / Internship NOC',
    reason: '',
  });
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    fetchNocData();
  }, []);

  const fetchNocData = async () => {
    try {
      setLoading(true);
      const [profRes, appsRes] = await Promise.all([
        getStudentProfile(),
        firstPage('/noc'),
      ]);
      setStudent(profRes);
      setApplications(appsRes);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSuccess(null);
    try {
      await submitNocApplication(form);
      setSuccess('NOC Application submitted successfully');
      setForm({ application_type: 'Industrial Training / Internship NOC', reason: '' });
      fetchNocData();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit NOC application.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Checking NOC eligibility and records..." /></PageContainer>;

  const isEligible = student?.current_semester >= 7;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Institutional Clearances</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          No Objection Certificate (NOC) Requests
        </h1>
        <p className="text-xs text-slate-400">
          Formal clearance petitions for industrial internships, higher study certifications, and official off-campus training
        </p>
      </div>

      {/* Eligibility Notice Banner */}
      <div className={`p-5 rounded-xl border flex items-start space-x-3.5 ${
        isEligible
          ? 'bg-emerald-50/50 border-emerald-200 text-emerald-950'
          : 'bg-amber-50/50 border-amber-200 text-amber-950'
      }`}>
        {isEligible ? (
          <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
        ) : (
          <ShieldAlert className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        )}
        <div className="space-y-1">
          <h3 className="font-semibold text-xs">
            {isEligible ? 'Eligible for NOC Applications' : 'Eligibility Threshold Pending'}
          </h3>
          <p className="text-xs text-slate-600">
            Institutional guidelines require matriculation in <strong>Semester 7 or above</strong> to file internship or industrial NOC requests. Your active profile indicates <strong>Semester {student?.current_semester}</strong>.
          </p>
        </div>
      </div>

      {/* Submission Form */}
      {isEligible && (
        <Card
          title="Submit New Application"
          subtitle="Complete the formal petition form for departmental and dean review"
        >
          {error && (
            <div className="mb-4 p-3.5 bg-rose-50 border border-rose-200 text-rose-800 rounded-lg text-xs flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          {success && (
            <div className="mb-4 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Application Category</label>
              <select
                value={form.application_type}
                onChange={(e) => setForm({ ...form, application_type: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              >
                <option value="Industrial Training / Internship NOC">Industrial Training / Internship NOC</option>
                <option value="Higher Studies Entrance NOC">Higher Studies Entrance NOC</option>
                <option value="Passport / Visa Verification NOC">Passport / Visa Verification NOC</option>
                <option value="Project Off-Campus Training NOC">Project Off-Campus Training NOC</option>
              </select>
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Justification & Sponsoring Entity</label>
              <textarea
                required
                rows={3}
                value={form.reason}
                onChange={(e) => setForm({ ...form, reason: e.target.value })}
                placeholder="Include company name, designated internship dates, project domain, or admission references..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2.5 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50"
            >
              {submitting ? 'Submitting Petition...' : 'Submit to Head of Department'}
            </button>
          </form>
        </Card>
      )}

      {/* Applications List */}
      <Card
        title="Application Records"
        subtitle="Tracking history of submitted clearances and administrative responses"
      >
        {applications.total === 0 ? (
          <p className="text-xs text-slate-400 text-center py-8">No formal NOC applications recorded</p>
        ) : (
          <>
<ListControls list={pageList} />
            <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Application Category</th>
                  <th className="py-3 px-4">Filing Date</th>
                  <th className="py-3 px-4">Justification</th>
                  <th className="py-3 px-4">Institutional Remarks</th>
                  <th className="py-3 px-4 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {pageList.items.map((app) => (
                  <tr key={app.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-semibold text-slate-900">{app.application_type}</td>
                    <td className="py-3 px-4 text-slate-500 font-mono">{new Date(app.applied_at).toLocaleDateString()}</td>
                    <td className="py-3 px-4 text-slate-700 max-w-xs truncate">{app.reason}</td>
                    <td className="py-3 px-4 text-slate-600">{app.remarks || 'Pending Review'}</td>
                    <td className="py-3 px-4 text-right">
                      <span className={`font-semibold text-xs ${
                        app.status === 'APPROVED' ? 'text-emerald-700' :
                        app.status === 'REJECTED' ? 'text-rose-700' : 'text-amber-700'
                      }`}>
                        {app.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
            </>
        )}
      </Card>
    </PageContainer>
  );
}
