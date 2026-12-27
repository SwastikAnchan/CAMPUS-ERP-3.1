import { Overview } from './SessionalMarks';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getFacultyDashboard } from '../services/erpService';
import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function FacultyDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    getFacultyDashboard()
      .then(setData)
      .catch((err) => {
        setError(err.response?.data?.detail || 'Failed to load faculty portal data.');
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving faculty workspace..." /></PageContainer>;

  if (error || !data) {
    return (
      <PageContainer>
        <div className="p-6 bg-white border border-rose-200 text-rose-800 rounded-xl space-y-3">
          <p className="font-semibold text-sm">{error || 'Unable to load faculty dashboard.'}</p>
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

      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              <span>Employee ID &bull; {data?.employee_id || 'FAC-01'}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
              {data?.faculty_name || 'Faculty Member'}
            </h1>
            <p className="text-xs text-slate-400">
              {data?.designation || 'Faculty'} &bull; {data?.department || 'Department of Engineering'}
            </p>
          </div>

          <div className="flex items-center space-x-6 bg-slate-900/90 px-5 py-3.5 rounded-xl border border-slate-800">
            <div>
              <p className="text-[10px] uppercase font-semibold text-slate-400 tracking-wider">Assigned Courses</p>
              <p className="text-2xl font-semibold text-white mt-0.5">{data?.assigned_subjects?.length || 0}</p>
            </div>
            <div className="w-px h-8 bg-slate-800" />
            <div>
              <p className="text-[10px] uppercase font-semibold text-slate-400 tracking-wider">Materials Published</p>
              <p className="text-2xl font-semibold text-emerald-400 mt-0.5">{data?.total_materials_uploaded || 0}</p>
            </div>
          </div>
        </div>
      </div>

      <Card title="Today’s classes">
        {data.today_classes?.length ? <ul className="divide-y divide-slate-100 text-sm">
          {data.today_classes.map((item, index) => <li className="py-2 flex flex-wrap justify-between gap-2" key={index}>
            <span>{item.start}–{item.end} · {item.subject} · Sem {item.semester} · Section {item.section} · {item.room}</span>
            <Link className="text-blue-800 underline" to={'/faculty/attendance?'+new URLSearchParams({subject_id:item.subject_id,period:item.period,section:item.section,branch:item.branch,semester:item.semester})}>{item.marked}/{item.size} · {item.size===0?'No students':item.pending?'Mark attendance':'Review attendance'}</Link>
          </li>)}
        </ul> : <p className="text-sm text-slate-600">No classes scheduled today.</p>}
      </Card>
      <Overview />
      {/* Action Management Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            title: 'My classes',
            desc: 'Browse student cohorts, section rosters, and aggregate marks',
            link: '/faculty/classes',
            action: 'View classes',
          },
          {
            title: 'Attendance Registry',
            desc: 'Record lecture attendance and manage daily rosters',
            link: '/faculty/attendance',
            action: 'Record Attendance',
          },
          {
            title: 'CIE marks',
            desc: 'Enter continuous assessment and laboratory marks',
            link: '/faculty/marks',
            action: 'Input Scores',
          },
          {
            title: 'Study materials',
            desc: 'Publish lecture slides, reference papers, and problem sets',
            link: '/faculty/materials',
            action: 'Upload Resource',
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

      {/* Assigned Subjects Overview */}
      <Card
        title="Assigned courses"
        subtitle="Active courses assigned for evaluation and instruction this term"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
          {data.assigned_subjects?.map((sub) => (
            <div key={sub.id} className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-1.5 hover:bg-slate-50/80 transition-colors">
              <span className="font-mono text-xs text-slate-600 font-medium block">
                {sub.code}
              </span>
              <p className="font-semibold text-slate-900 text-sm">{sub.name}</p>
              <p className="text-xs text-slate-500">{sub.credits} Academic Credits</p>
            </div>
          ))}
        </div>
      </Card>
    </PageContainer>
  );
}
