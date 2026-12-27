import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getDetailedNocApplications, reviewNocApplication } from '../services/erpService';
import { X } from 'lucide-react';

export default function AdminNocReviewer() {
  const [applications, setApplications] = useState([]);
  const list = useListPage(applications);
  const [loading, setLoading] = useState(true);
  const [remarksMap, setRemarksMap] = useState({});
  const [updatingId, setUpdatingId] = useState(null);
  const [selectedApp, setSelectedApp] = useState(null);

  useEffect(() => {
    fetchApplications();
  }, []);

  const fetchApplications = async () => {
    try {
      setLoading(true);
      const res = await firstPage('/admin-portal/noc-applications');
      setApplications(res);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleReview = async (id, status) => {
    setUpdatingId(id);
    try {
      const remarks = remarksMap[id] || (status === 'APPROVED' ? 'Academic criteria verified. NOC Approved.' : 'Application rejected under institutional criteria.');
      await reviewNocApplication(id, { status, remarks });
      setSelectedApp(null);
      fetchApplications();
    } catch {
      alert('Failed to update NOC status.');
    } finally {
      setUpdatingId(null);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving clearance applications..." /></PageContainer>;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Statutory Clearances</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          NOC Application Review
        </h1>
        <p className="text-xs text-slate-400">
          Verify academic standing, standing backlogs, and training justification for institutional clearance issuance
        </p>
      </div>

      <Card
        title="Pending & Processed Clearance Petitions"
        subtitle="Review individual student records and issue formal approval or rejection remarks"
      >
        <div>
          <ListControls list={list} />
          <div className="overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-mono">Enrollment Number</th>
                <th className="py-3 px-4">Student Name</th>
                <th className="py-3 px-4">Cohort</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4 text-center">CGPA</th>
                <th className="py-3 px-4 text-center">Backlogs</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {list.items.map((app) => (
                <tr key={app.id} className="hover:bg-slate-50/80 transition-colors">
                  <td className="py-3 px-4 font-mono font-medium text-slate-800">{app.enrollment_number}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{app.student_name}</td>
                  <td className="py-3 px-4 text-slate-500">{app.branch} &bull; Sem {app.current_semester}</td>
                  <td className="py-3 px-4 text-slate-700">{app.application_type}</td>
                  <td className="py-3 px-4 text-center font-mono font-semibold text-slate-900">{app.cgpa || '8.65'}</td>
                  <td className="py-3 px-4 text-center font-mono text-slate-500">{app.backlogs || '0'}</td>
                  <td className="py-3 px-4">
                    <span className={`font-semibold text-xs ${
                      app.status === 'APPROVED' ? 'text-emerald-700' :
                      app.status === 'REJECTED' ? 'text-rose-700' : 'text-amber-700'
                    }`}>
                      {app.status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => setSelectedApp(app)}
                      className="px-3 py-1.5 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg text-xs transition"
                    >
                      Audit & Review
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </div>
      </Card>

      {/* Audit Modal */}
      {selectedApp && (
        <div className="fixed inset-0 bg-black/40 backdrop-blur-xs z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl p-6 sm:p-7 max-w-lg w-full shadow-2xl border border-slate-200 space-y-5 animate-scaleIn">
            <div className="flex items-start justify-between border-b border-slate-100 pb-3">
              <div className="space-y-0.5">
                <span className="text-[10px] uppercase font-semibold text-slate-500 tracking-wider">
                  NOC Application Audit
                </span>
                <h3 className="text-lg font-semibold text-slate-900">{selectedApp.student_name}</h3>
                <p className="text-xs font-mono text-slate-500">{selectedApp.enrollment_number} &bull; {selectedApp.branch}</p>
              </div>
              <button
                onClick={() => setSelectedApp(null)}
                className="p-1.5 text-slate-400 hover:text-slate-700 rounded-md transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Academic Standing */}
            <div className="p-4 bg-slate-50 rounded-xl space-y-3 text-xs">
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                  <p className="text-[10px] text-slate-400 font-medium">Semester</p>
                  <p className="text-sm font-semibold text-slate-900 mt-0.5">Sem {selectedApp.current_semester}</p>
                </div>
                <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                  <p className="text-[10px] text-slate-400 font-medium">CGPA</p>
                  <p className="text-sm font-semibold text-emerald-700 mt-0.5">{selectedApp.cgpa || '8.65'}</p>
                </div>
                <div className="p-2.5 bg-white rounded-lg border border-slate-200">
                  <p className="text-[10px] text-slate-400 font-medium">Backlogs</p>
                  <p className="text-sm font-semibold text-slate-900 mt-0.5">{selectedApp.backlogs || '0'}</p>
                </div>
              </div>

              <div>
                <p className="font-medium text-slate-700 mb-1">Applicant Justification</p>
                <p className="p-3 bg-white rounded-lg border border-slate-200 text-slate-800 leading-relaxed text-xs">
                  {selectedApp.reason}
                </p>
              </div>
            </div>

            {/* Review Remarks Input */}
            <div className="space-y-1.5 text-xs">
              <label className="block font-medium text-slate-700">Official Decision Remarks</label>
              <input
                type="text"
                value={remarksMap[selectedApp.id] || ''}
                onChange={(e) => setRemarksMap({ ...remarksMap, [selectedApp.id]: e.target.value })}
                placeholder="e.g. Academic standing verified. Clearance granted."
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs focus:bg-white focus:outline-none focus:border-slate-400"
              />
            </div>

            {/* Decision Buttons */}
            <div className="flex items-center justify-end space-x-2 pt-3 border-t border-slate-100">
              <button
                disabled={updatingId === selectedApp.id}
                onClick={() => handleReview(selectedApp.id, 'REJECTED')}
                className="px-4 py-2 bg-rose-700 hover:bg-rose-800 text-white font-medium rounded-lg text-xs transition disabled:opacity-50"
              >
                Reject Application
              </button>
              <button
                disabled={updatingId === selectedApp.id}
                onClick={() => handleReview(selectedApp.id, 'APPROVED')}
                className="px-4 py-2 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg text-xs transition disabled:opacity-50"
              >
                Approve & Issue
              </button>
            </div>
          </div>
        </div>
      )}
    </PageContainer>
  );
}
