import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { errorMessage } from '../services/api';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getPlacementDrives, getStudentProfile, updatePlacementProfile } from '../services/erpService';
import { Building, Calendar, CheckCircle2 } from 'lucide-react';

export default function Placement() {
  const [drives, setDrives] = useState([]);
  const pageList = useListPage(drives);
  const [student, setStudent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [applications, setApplications] = useState({});
  const [applying, setApplying] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(null);

  const [profileForm, setProfileForm] = useState({
    skills: '',
    resume_link: '',
    github_link: '',
    linkedin_link: '',
    preferred_roles: '',
  });

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [drivesRes, studentRes, applicationsRes] = await Promise.all([
        firstPage('/placements'),
        getStudentProfile(),
        api.get('/placements/applications'),
      ]);
      setDrives(drivesRes);
      setApplications(Object.fromEntries(applicationsRes.data.map(entry => [entry.drive_id, entry.status])));
      setStudent(studentRes);
      if (studentRes) {
        setProfileForm({
          skills: studentRes.skills || '',
          resume_link: studentRes.resume_link || '',
          github_link: studentRes.github_link || '',
          linkedin_link: studentRes.linkedin_link || '',
          preferred_roles: studentRes.preferred_roles || '',
        });
      }
    } catch (err) {
      setError(errorMessage(err, 'Could not load or update placements.'));
    } finally {
      setLoading(false);
    }
  };

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setSuccess(null);
    try {
      await updatePlacementProfile(profileForm);
      setSuccess('Placement profile successfully updated');
    } catch (err) {
      setError(errorMessage(err, 'Could not load or update placements.'));
    } finally {
      setSaving(false);
    }
  };

  const apply = async id => {
    setApplying(id);
    setError('');
    try {
      const { data } = await api.post(`/placements/${id}/apply`);
      setApplications(previous => ({ ...previous, [id]: data.status }));
    } catch (err) {
      setError(errorMessage(err, 'Could not submit your application.'));
    } finally {
      setApplying(null);
    }
  };

  const today = new Date().toLocaleDateString('en-CA');
  if (loading) return <PageContainer><LoadingSpinner message="Retrieving institutional recruitment data..." /></PageContainer>;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Corporate Relations & Placements</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Campus Recruitment & Placement Cell
        </h1>
        <p className="text-xs text-slate-400">
          Maintain your candidate readiness profile and track upcoming institutional hiring drives
        </p>
      </div>

      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
      <Card
        title="Candidate Dossier & Profile"
        subtitle="Ensure your verified portfolio, resume link, and skill competencies are current"
      >
        {success && (
          <div className="mb-4 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-lg text-xs flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleProfileSave} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Core Technical Proficiencies</label>
              <input
                type="text"
                required
                value={profileForm.skills}
                onChange={(e) => setProfileForm({ ...profileForm, skills: e.target.value })}
                placeholder="React, TypeScript, Python, MySQL, System Design..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 text-xs"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Target Roles</label>
              <input
                type="text"
                value={profileForm.preferred_roles}
                onChange={(e) => setProfileForm({ ...profileForm, preferred_roles: e.target.value })}
                placeholder="Software Development Engineer, Platform Architect..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 text-xs"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">Curriculum Vitae / Resume URL</label>
              <input
                type="url"
                value={profileForm.resume_link}
                onChange={(e) => setProfileForm({ ...profileForm, resume_link: e.target.value })}
                placeholder="https://drive.google.com/..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">GitHub Profile</label>
              <input
                type="url"
                value={profileForm.github_link}
                onChange={(e) => setProfileForm({ ...profileForm, github_link: e.target.value })}
                placeholder="https://github.com/..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 text-xs font-mono"
              />
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1.5">LinkedIn Profile</label>
              <input
                type="url"
                value={profileForm.linkedin_link}
                onChange={(e) => setProfileForm({ ...profileForm, linkedin_link: e.target.value })}
                placeholder="https://linkedin.com/in/..."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 text-xs font-mono"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 text-xs"
          >
            {saving ? 'Updating...' : 'Save Profile'}
          </button>
        </form>
      </Card>

      {/* Upcoming Placement Drives */}
      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-slate-200 pb-2">
          <h3 className="text-sm font-semibold text-slate-900">Active Recruitment Drives</h3>
          <span className="text-xs text-slate-500 font-mono">{drives.total} listings</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="col-span-full"><ListControls list={pageList} /></div>
          {pageList.items.map((d) => (
            <div key={d.id} className="p-5 bg-white border border-slate-200 rounded-xl space-y-3 shadow-xs">
              <div className="flex items-start justify-between">
                <div>
                  <h4 className="font-semibold text-slate-900 text-sm">{d.company_name}</h4>
                  <p className="text-xs text-slate-600">{d.job_role}</p>
                </div>
                <span className="font-mono font-semibold text-xs text-emerald-800 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                  {d.salary_package}
                </span>
              </div>

              <div className="p-3 bg-slate-50 rounded-lg text-xs space-y-1 text-slate-700">
                <p><strong>Eligibility:</strong> {d.eligibility_criteria}</p>
                {d.preparation_resources && (
                  <p className="text-slate-500"><strong>Preparation:</strong> {d.preparation_resources}</p>
                )}
              </div>

              <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1 border-t border-slate-100">
                <div className="flex items-center space-x-1">
                  <Calendar className="w-3.5 h-3.5 text-slate-400" />
                  <span>Drive: {d.drive_date}</span>
                </div>
                <span className="text-slate-900 font-medium">Deadline: {d.application_deadline}</span>
              </div>
              {applications[d.id] ? (
                <p className="text-xs font-medium text-emerald-700">Application {applications[d.id].toLowerCase()}</p>
              ) : d.application_deadline >= today && d.drive_date >= today ? (
                <button type="button" disabled={applying !== null} onClick={() => apply(d.id)}
                  className="rounded-lg bg-slate-900 px-3 py-2 text-xs text-white disabled:opacity-50">
                  {applying === d.id ? 'Submitting…' : 'Apply'}
                </button>
              ) : <p className="text-xs text-slate-500">Applications closed</p>}
            </div>
          ))}
        </div>
      </div>
    </PageContainer>
  );
}
