const emptyEntries={};
import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { errorMessage } from '../services/api';
import React, { useState, useEffect } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { publishPlacementDrive, getAllPlacementDrives, deletePlacementDrive } from '../services/erpService';
import { CheckCircle2, Trash2 } from 'lucide-react';

export default function AdminPlacementPublisher() {
  const [applications, setApplications] = useState(null);
  const appList=useListPage(applications?.entries||emptyEntries);
  const [drives, setDrives] = useState([]);
  const list = useListPage(drives);
  const [loading, setLoading] = useState(true);

  const [form, setForm] = useState({
    company_name: '',
    job_role: '',
    eligibility_criteria: '',
    drive_date: '',
    application_deadline: '',
    salary_package: '',
    preparation_resources: '',
  });
  const [publishing, setPublishing] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [success, setSuccess] = useState(null);

  useEffect(() => {
    fetchDrives();
  }, []);

  const fetchDrives = async () => {
    setLoading(true);
    try {
      const data = await firstPage('/admin-portal/placements/all');
      setDrives(data);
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
      await publishPlacementDrive(form);
      setSuccess('Corporate recruitment drive published successfully');
      setForm({
        company_name: '', job_role: '', eligibility_criteria: '',
        drive_date: '', application_deadline: '', salary_package: '', preparation_resources: ''
      });
      fetchDrives();
    } catch {
      alert('Failed to publish placement drive.');
    } finally {
      setPublishing(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Revoke and delete this recruitment posting?')) return;
    setDeletingId(id);
    try {
      await deletePlacementDrive(id);
      fetchDrives();
    } catch {
      alert('Failed to delete placement drive.');
    } finally {
      setDeletingId(null);
    }
  };

  const loadApplications = async (drive) => {
    try {
      const data = await firstPage(`/placements/${drive.id}/applications`);
      setApplications({ drive, entries: data });
    } catch (error) {
      window.alert(errorMessage(error, 'Could not load applications.'));
    }
  };

  const review = async (id, status) => {
    const drive = applications.drive;
    try {
      await api.patch(`/placements/applications/${id}`, { status });
      await loadApplications(drive);
    } catch (error) {
      window.alert(errorMessage(error, 'Could not save application status.'));
    }
  };

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Placement Management</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Corporate Recruitment Publisher
        </h1>
        <p className="text-xs text-slate-400">
          Configure on-campus recruitment events, eligibility parameters, and application deadlines
        </p>
      </div>

      {/* Placement Publisher Form */}
      <Card
        title="Create Recruitment Listing"
        subtitle="Publish institutional hiring opportunity to eligible student consoles"
      >
        {success && (
          <div className="mb-4 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs font-medium">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Corporate Entity</label>
              <input
                type="text"
                required
                value={form.company_name}
                onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                placeholder="e.g. Google India / Microsoft"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <div>
              <label className="block text-slate-700 mb-1.5">Designated Role</label>
              <input
                type="text"
                required
                value={form.job_role}
                onChange={(e) => setForm({ ...form, job_role: e.target.value })}
                placeholder="Software Development Engineer"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <div>
              <label className="block text-slate-700 mb-1.5">Compensation Package</label>
              <input
                type="text"
                required
                value={form.salary_package}
                onChange={(e) => setForm({ ...form, salary_package: e.target.value })}
                placeholder="₹24.0 LPA"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Recruitment Date</label>
              <input
                type="date"
                required
                value={form.drive_date}
                onChange={(e) => setForm({ ...form, drive_date: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <div>
              <label className="block text-slate-700 mb-1.5">Filing Deadline</label>
              <input
                type="date"
                required
                value={form.application_deadline}
                onChange={(e) => setForm({ ...form, application_deadline: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Eligibility Rubric</label>
              <textarea
                required
                rows={2}
                value={form.eligibility_criteria}
                onChange={(e) => setForm({ ...form, eligibility_criteria: e.target.value })}
                placeholder="CGPA >= 7.5, zero active backlogs, B.Tech CSE / IT..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <div>
              <label className="block text-slate-700 mb-1.5">Preparation Guidance</label>
              <textarea
                rows={2}
                value={form.preparation_resources}
                onChange={(e) => setForm({ ...form, preparation_resources: e.target.value })}
                placeholder="Core Data Structures, System Design, SQL and problem sets..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={publishing}
            className="px-5 py-2.5 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 text-xs"
          >
            {publishing ? 'Publishing...' : 'Publish Listing'}
          </button>
        </form>
      </Card>

      {/* Published Drives Table */}
      <Card
        title="Active Hiring Opportunities"
        subtitle="Manage and revoke active corporate listings"
      >
        {loading ? (
          <LoadingSpinner message="Retrieving placement drive records..." />
        ) : drives.total > 0 ? (
          <div>
            <ListControls list={list} />
            <div className="overflow-x-auto border border-slate-200 rounded-xl">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Entity</th>
                  <th className="py-3 px-4">Designation</th>
                  <th className="py-3 px-4">Package</th>
                  <th className="py-3 px-4">Eligibility Criteria</th>
                  <th className="py-3 px-4">Drive Date</th>
                  <th className="py-3 px-4">Deadline</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {list.items.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-semibold text-slate-900">{d.company_name}</td>
                    <td className="py-3 px-4 text-slate-700">{d.job_role}</td>
                    <td className="py-3 px-4 font-mono font-medium text-emerald-700">{d.salary_package}</td>
                    <td className="py-3 px-4 text-slate-600 max-w-xs truncate">{d.eligibility_criteria}</td>
                    <td className="py-3 px-4 font-mono text-slate-500">{d.drive_date}</td>
                    <td className="py-3 px-4 font-mono text-rose-700 font-medium">{d.application_deadline}</td>
                    <td className="py-3 px-4 text-right">
                      <button type="button" className="mr-2 text-xs font-medium text-slate-700 underline"
                        onClick={() => loadApplications(d)}>Applicants</button>
                      <button
                        disabled={deletingId === d.id}
                        onClick={() => handleDelete(d.id)}
                        className="p-1.5 text-slate-400 hover:text-rose-600 rounded-md transition"
                        title="Delete Placement Drive"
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
            No active recruitment drives currently published.
          </div>
        )}
      </Card>
      {applications && (
        <Card title={`Applications for ${applications.drive.company_name}`}>
          <ListControls list={appList}/>
          {!applications.entries.total && <p className="text-xs text-slate-500">No applications received.</p>}
          <ul className="divide-y divide-slate-100 text-sm">
            {appList.items.map(entry => (
              <li key={entry.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>{entry.name} · {entry.campus_id}</span>
                <select aria-label={`Status for ${entry.name}`} value={entry.status}
                  onChange={event => review(entry.id, event.target.value)}
                  className="rounded border border-slate-200 bg-white p-1.5 text-xs">
                  {['SUBMITTED', 'SHORTLISTED', 'REJECTED', 'SELECTED'].map(status =>
                    <option key={status} value={status}>{status}</option>)}
                </select>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </PageContainer>
  );
}
