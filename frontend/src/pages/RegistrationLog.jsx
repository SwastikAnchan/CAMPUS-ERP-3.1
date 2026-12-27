import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getRegistrationHistory } from '../services/erpService';
import { CheckCircle2 } from 'lucide-react';

export default function RegistrationLog() {
  const [records, setRecords] = useState([]);
  const list = useListPage(records);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    firstPage('/registration')
      .then(setRecords)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving academic registration records..." /></PageContainer>;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Matriculation Registry</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Semester Registration Archives
        </h1>
        <p className="text-xs text-slate-400">
          Official enrollment verification, registration numbers, and administrative approval certificates
        </p>
      </div>

      <Card
        title="Institutional Enrollment Registry"
        subtitle="Chronological log of verified semester enrollments"
      >
        <div>
          <ListControls list={list} />
          <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Semester</th>
                <th className="py-3 px-4">Academic Session</th>
                <th className="py-3 px-4 font-mono">Registration Number</th>
                <th className="py-3 px-4">Filing Date</th>
                <th className="py-3 px-4">Administrative Notes</th>
                <th className="py-3 px-4 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {list.items.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/80 transition-colors">
                  <td className="py-3 px-4 font-semibold text-slate-900">Semester {r.semester_number}</td>
                  <td className="py-3 px-4 text-slate-600">{r.academic_year}</td>
                  <td className="py-3 px-4 font-mono font-medium text-slate-800">{r.registration_number}</td>
                  <td className="py-3 px-4 text-slate-500 font-mono">{r.registration_date}</td>
                  <td className="py-3 px-4 text-slate-600">{r.remarks || 'Standard Clearance'}</td>
                  <td className="py-3 px-4 text-right">
                    <span className="font-semibold text-xs text-emerald-700">
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </div>
      </Card>
    </PageContainer>
  );
}
