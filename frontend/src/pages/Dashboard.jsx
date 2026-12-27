import { Overview } from './SessionalMarks';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getDashboardSummary } from '../services/erpService';
import {
  CalendarCheck, CreditCard, Briefcase,
  MessageSquare, ArrowUpRight, Megaphone, ArrowRight
} from 'lucide-react';
import { Link } from 'react-router-dom';

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchDashboard();
  }, []);

  const fetchDashboard = async () => {
    try {
      setLoading(true);
      const res = await getDashboardSummary();
      setData(res);
    } catch (err) {
      setError('Unable to load dashboard records at this moment.');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving academic metrics..." /></PageContainer>;

  if (error) return (
    <PageContainer>
      <div className="p-6 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs">
        {error}
      </div>
    </PageContainer>
  );

  const { student, overall_attendance_percentage, fee_status, fee_due_amount, recent_notices } = data;

  return (
    <PageContainer>
      {/* Student Welcome Banner */}
      <div className="bg-[#0C0E12] text-white rounded-2xl p-6 sm:p-8 border border-slate-800/80 shadow-sm animate-fade-in">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <span className="text-[11px] font-mono font-medium text-slate-400 tracking-wider uppercase block">
              Enrollment: {student.enrollment_number}
            </span>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-white">
              {student.full_name}
            </h1>
            <p className="text-xs text-slate-400">
              {student.branch} • Semester {student.current_semester} • Section {student.section}
            </p>
          </div>

          <div className="flex items-center gap-6 bg-white/5 border border-white/10 p-4 rounded-xl backdrop-blur-xs shrink-0">
            <div>
              <p className="text-[10px] uppercase font-medium text-slate-400 tracking-wider">Cumulative GPA</p>
              <p className="text-2xl font-bold text-white mt-0.5">{student.cgpa} <span className="text-xs font-normal text-slate-400">/ 10</span></p>
            </div>
            <div className="w-px h-8 bg-white/15"></div>
            <div>
              <p className="text-[10px] uppercase font-medium text-slate-400 tracking-wider">Active backlogs</p>
              <p className="text-2xl font-bold text-white mt-0.5">{student.backlogs}</p>
            </div>
          </div>
        </div>
      </div>


      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 animate-slide-up stagger-1">
        <Card title="Attendance status">
          <div className="flex items-end justify-between mt-2">
            <div>
              <p className="text-3xl font-bold text-slate-900 tracking-tight">{overall_attendance_percentage}%</p>
              <p className="text-xs text-slate-500 mt-1">{data.present_classes} of {data.total_classes} attended</p>
            </div>
            <Link to="/attendance" className="p-2 text-slate-400 hover:text-slate-900 transition">
              <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        </Card>

        <Card title="Semester fees">
          <div className="flex items-end justify-between mt-2">
            <div>
              <p className="text-sm font-semibold text-slate-900 tracking-tight">
                {fee_status==='UNASSIGNED'?'Fee structure not assigned':fee_status === 'PAID' ? 'Fully settled' : 'Dues outstanding'}
              </p>
              <p className="text-xs text-slate-500 mt-1">{fee_status!=="UNASSIGNED"&&<>Balance ₹{fee_due_amount.toLocaleString("en-IN")}</>}{data.previous_due>0&&<span className="block">Other terms ₹{data.previous_due.toLocaleString("en-IN")}</span>}</p>
            </div>
            <Link to="/fees" className="p-2 text-slate-400 hover:text-slate-900 transition">
              <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        </Card>

        <Card title="Campus placements">
          <div className="flex items-end justify-between mt-2">
            <div>
              <p className="text-3xl font-bold text-slate-900 tracking-tight">{data.upcoming_placements_count}</p>
              <p className="text-xs text-slate-500 mt-1">Active corporate drives</p>
            </div>
            <Link to="/placement" className="p-2 text-slate-400 hover:text-slate-900 transition">
              <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        </Card>

        <Card title="Inbox & grievances">
          <div className="flex items-end justify-between mt-2">
            <div>
              <p className="text-3xl font-bold text-slate-900 tracking-tight">{data.unread_messages_count}</p>
              <p className="text-xs text-slate-500 mt-1">Unread administrative communications</p>
            </div>
            <Link to="/messages" className="p-2 text-slate-400 hover:text-slate-900 transition">
              <ArrowUpRight className="w-4 h-4" />
            </Link>
          </div>
        </Card>
      </div>

      {/* Notices & Shortcuts Grid */}
      <Overview />
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 animate-slide-up stagger-2">
        <div className="lg:col-span-2 space-y-4">
          <Card title="Notices" icon={Megaphone}>
            <div className="space-y-2.5">
              {recent_notices?.map((n) => (
                <div key={n.id} className="p-3.5 bg-slate-50 rounded-lg border border-slate-200/70 space-y-1 text-xs">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-slate-800">{n.title}</span>
                    <span className="text-slate-500">{n.category}</span>
                  </div>
                  <p className="text-slate-600 leading-relaxed">{n.content}</p>
                  <p className="text-[10px] text-slate-400 pt-1">Issued by {n.posted_by} • {n.posted_date}</p>
                </div>
              ))}
            </div>
          </Card>
        </div>

        <div>
          <Card title="Quick links">
            <div className="space-y-1.5 text-xs font-medium">
              <Link to="/attendance" className="flex items-center justify-between p-3 rounded-lg hover:bg-slate-50 transition text-slate-700 hover:text-slate-950 group">
                <span>Attendance by subject</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 transition" />
              </Link>
              <Link to="/noc" className="flex items-center justify-between p-3 rounded-lg hover:bg-slate-50 transition text-slate-700 hover:text-slate-950 group">
                <span>Digital NOC application</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 transition" />
              </Link>
              <Link to="/marks" className="flex items-center justify-between p-3 rounded-lg hover:bg-slate-50 transition text-slate-700 hover:text-slate-950 group">
                <span>CIE marks</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 transition" />
              </Link>
              <Link to="/materials" className="flex items-center justify-between p-3 rounded-lg hover:bg-slate-50 transition text-slate-700 hover:text-slate-950 group">
                <span>Lecture notes & question papers</span>
                <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:translate-x-0.5 transition" />
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
