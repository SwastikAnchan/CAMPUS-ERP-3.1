import { downloadFile } from '../services/api';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import {
  getAttendanceSummary,
  getDayWiseAttendance,
  getStudentSemesters,
  calculateAttendance
} from '../services/erpService';
import {
  CalendarCheck,
  Calculator,
  CheckCircle2,
  AlertTriangle,
  RefreshCw,
  History,
  Calendar,
  Layers,
  BookOpen
} from 'lucide-react';

function LabAttendance({ subjects, records }) {
  const labs = subjects.filter(s => s.has_lab);
  const periods = records.filter(r => r.is_lab);
  return <section className="rounded-xl border bg-white overflow-hidden">
    <h2 className="px-5 py-4 font-semibold text-white bg-[#123c65]">Lab attendance</h2>
    <p className="px-5 py-3 text-sm text-slate-600">
      Each marked period counts once toward subject attendance. A two-period lab appears twice.
    </p>
    {labs.length > 0 && <div className="overflow-x-auto">
      <table className="record-grid" aria-label="Lab totals">
        <thead><tr>{["Subject", "Periods", "Present", "Absent", "Excused", "Attendance"].map(
          label => <th scope="col" key={label}>{label}</th>
        )}</tr></thead>
        <tbody>{labs.map(s => <tr key={s.subject_id}>
          <th scope="row">{s.subject_name}<span className="block text-xs text-sky-800">{s.subject_code}</span></th>
          <td data-label="Periods">{s.lab_periods}</td>
          <td data-label="Present">{s.lab_present}</td>
          <td data-label="Absent">{s.lab_absent}</td>
          <td data-label="Excused">{s.lab_periods - s.lab_present - s.lab_absent}</td>
          <td data-label="Attendance">{s.lab_periods ? (100*s.lab_present/s.lab_periods).toFixed(1)+"%" : "Not marked"}</td>
        </tr>)}</tbody>
      </table>
    </div>}
    <h3 className="px-5 pt-5 font-semibold">Marked lab periods</h3>
    {!periods.length && <p className="p-5 text-sm">No lab attendance recorded for this semester.</p>}
    <ul className="divide-y px-5">{periods.map(r => <li key={r.id} className="flex flex-wrap justify-between items-center gap-2 py-3 text-sm">
      <div><strong>{r.subject_name}</strong>
        <div className="text-xs text-slate-600">{r.date} · P{r.class_number}{r.lab_batch != null && " · Batch " + r.lab_batch}</div>
      </div>
      <span className={r.status === "ABSENT" ? "text-rose-700" : "text-sky-800"}>{r.status}</span>
    </li>)}</ul>
  </section>;
}

export default function Attendance() {
  const [loading, setLoading] = useState(true);
  const [semestersList, setSemestersList] = useState([]);
  const [selectedSemester, setSelectedSemester] = useState(null);

  // Active View Tab: 'DAILY_DETAILS' | 'SUMMARY_REPORT' | 'HISTORY_TAB' | 'CALCULATOR'
  const [activeTab, setActiveTab] = useState('DAILY_DETAILS');

  // Loaded Attendance Data
  const [downloadError, setDownloadError] = useState("");
  const [summary, setSummary] = useState(null);
  const [dayWise, setDayWise] = useState([]);
  const [loadError, setLoadError] = useState("");
  const requestId = React.useRef(0);

  // Calculator Form State
  const [calcForm, setCalcForm] = useState({
    present_classes: 0,
    total_classes: 0,
    remaining_classes: 15,
    required_percentage: 0,
  });
  const [calcResult, setCalcResult] = useState(null);
  const [calcLoading, setCalcLoading] = useState(false);

  useEffect(() => {
    loadSemesters();
  }, []);

  const loadSemesters = async () => {
    try {
      setLoading(true);
      const sems = await getStudentSemesters();
      setSemestersList(sems);
      const currentSem = sems.find((s) => s.is_current) || sems[0];
      const defaultSemNum = currentSem ? currentSem.semester_number : 7;
      setSelectedSemester(defaultSemNum);
      await fetchSemesterData(defaultSemNum);
    } catch (err) {
      setLoadError('Could not load semesters. Please refresh this page.');
    } finally {
      setLoading(false);
    }
  };

  const fetchSemesterData = async (semNum) => {
    const id = ++requestId.current;
    setLoading(true);
    setLoadError("");
    setSummary(null);
    setDayWise([]);
    try {
      const [sumRes, dayRes] = await Promise.all([
        getAttendanceSummary(semNum),
        getDayWiseAttendance(semNum),
      ]);
      if (id !== requestId.current) return;
      setSummary(sumRes);
      setDayWise(dayRes);

      if (sumRes) {
        setCalcForm((prev) => ({
          ...prev,
          required_percentage: sumRes.standard,
          present_classes: sumRes.present_classes,
          total_classes: sumRes.total_classes,
        }));
      }
    } catch (err) {
      if (id === requestId.current) setLoadError("Could not load attendance. Please try again.");
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  };

  const handleSemesterChange = (semNum) => {
    setSelectedSemester(semNum);
    fetchSemesterData(semNum);
  };

  const handleRefresh = () => {
    if (selectedSemester) {
      fetchSemesterData(selectedSemester);
    }
  };

  const handleCalculate = async (e) => {
    e.preventDefault();
    setCalcLoading(true);
    try {
      const res = await calculateAttendance(calcForm);
      setCalcResult(res);
    } catch (err) {
      console.error(err);
    } finally {
      setCalcLoading(false);
    }
  };

  // Helper date formatter DD/MM/YYYY
  const formatDateStr = (dateVal) => {
    if (!dateVal) return 'N/A';
    try {
      const parts = dateVal.split('-');
      if (parts.length === 3) {
        return `${parts[2]}/${parts[1]}/${parts[0]}`;
      }
      const d = new Date(dateVal);
      const day = String(d.getDate()).padStart(2, '0');
      const month = String(d.getMonth() + 1).padStart(2, '0');
      const year = d.getFullYear();
      return `${day}/${month}/${year}`;
    } catch {
      return dateVal;
    }
  };

  // Build Date-wise matrix for Period 1 to Period 10
  const buildDateMatrix = () => {
    const datesSet = new Set(dayWise.map((r) => r.date));
    const sortedDates = Array.from(datesSet).sort((a, b) => new Date(a) - new Date(b));

    return sortedDates.map((dateStr, idx) => {
      const recordsForDate = dayWise.filter((r) => r.date === dateStr);
      const periodMap = {};
      recordsForDate.forEach((r) => {
        periodMap[r.class_number] = r;
      });

      return {
        sNo: idx + 1,
        dateStr: dateStr,
        formattedDate: formatDateStr(dateStr),
        periods: periodMap,
      };
    });
  };

  if (loading && !summary) {
    return (
      <PageContainer>
        <LoadingSpinner message="Retrieving institutional attendance records..." />
      </PageContainer>
    );
  }

  if (loadError) return <PageContainer><p role="alert">{loadError}</p>
    <button className="underline" onClick={selectedSemester ? handleRefresh : loadSemesters}>Retry</button>
  </PageContainer>;
  const matrixRows = buildDateMatrix();
  const periods=Array.from({length:Math.max(10,...dayWise.map(r=>r.class_number))},(_,i)=>i+1);
  const academicYear = semestersList.find(term => term.semester_number === selectedSemester)?.academic_year;

  return (
    <PageContainer>
      <div className="flex flex-wrap gap-3 items-center">
        {selectedSemester && <button className="rounded bg-slate-900 px-3 py-2 text-sm text-white"
          onClick={() => downloadFile('/reports/attendance/student', 'student-attendance.pdf', { semester: selectedSemester })
            .catch(() => setDownloadError('Could not download attendance.'))}>Download attendance PDF</button>}
        {summary?.total_classes > 0 && summary.overall_percentage < summary.standard &&
          <p role="status" className="rounded bg-amber-50 px-3 py-2 text-sm text-amber-800">Attendance is below {summary.standard}%. Above 75% and below 85% requires HOD medical approval. At 75% or below you are ineligible.</p>}
        {downloadError && <p role="alert">{downloadError}</p>}
      </div>

      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-7 border border-slate-800 space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-5">
          <div className="space-y-1.5">
            <div className="flex items-center space-x-2 text-xs font-semibold tracking-wide text-slate-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              <span>NMAM Institute of Technology, Nitte</span>
              {academicYear && <><span className="text-slate-600">&bull;</span><span>Academic Year {academicYear}</span></>}
            </div>
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
              Attendance register
            </h1>
            <p className="text-xs text-slate-400 max-w-xl">
              Daily periods and subject totals for semester {selectedSemester || 7}.
            </p>
          </div>

          {/* Semester Selector */}
          <div className="flex items-center space-x-3 bg-slate-900/90 px-3.5 py-2.5 rounded-xl border border-slate-800 self-start md:self-auto">
            <History className="w-4 h-4 text-slate-400 shrink-0" />
            <div className="flex flex-col">
              <span className="text-[10px] uppercase tracking-wider font-semibold text-slate-400">Academic Term</span>
              <select
                value={selectedSemester || ''}
                onChange={(e) => handleSemesterChange(parseInt(e.target.value))}
                className="bg-transparent text-xs font-semibold text-white focus:outline-none cursor-pointer pr-4"
              >
                {semestersList.map((s) => (
                  <option key={s.semester_number} value={s.semester_number} className="bg-slate-900 text-white">
                    Semester {s.semester_number} {s.is_current ? '(Current)' : `(${s.academic_year})`}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* View Mode Navigation Tabs */}
        <div className="flex flex-wrap items-center gap-1 border-t border-slate-800/80 pt-3 text-xs">
          {[
            { id: 'DAILY_DETAILS', label: 'Daily attendance', icon: Calendar },
            { id: 'LABS', label: 'Lab attendance', icon: Layers },
            { id: 'SUMMARY_REPORT', label: 'Subject Summary Report', icon: CalendarCheck },
            { id: 'HISTORY_TAB', label: 'Semester History', icon: History },
            { id: 'CALCULATOR', label: 'Eligibility Calculator', icon: Calculator },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-3.5 py-2 rounded-lg font-medium transition flex items-center space-x-2 whitespace-nowrap ${
                  active
                    ? 'bg-white text-slate-950 font-semibold shadow-xs'
                    : 'text-slate-400 hover:text-white hover:bg-slate-900'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Admin Reset Banner Notification */}
      {summary?.last_reset_event && (
        <div className="p-4 bg-emerald-950/40 border border-emerald-800/60 rounded-xl text-emerald-200 text-xs flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>
              Evaluation cycle reset for <strong>{summary.last_reset_event}</strong>. Percentages reflect active evaluation window.
            </span>
          </div>
          <span className="text-[11px] font-semibold text-emerald-300">Official Notice</span>
        </div>
      )}

      {activeTab === 'LABS' && <LabAttendance subjects={summary?.subjects || []} records={dayWise} />}
      {/* TAB 1: DAILY ATTENDANCE DETAILS MATRIX */}
      {activeTab === 'DAILY_DETAILS' && (
        <div className="border border-slate-200 rounded-2xl overflow-hidden bg-white shadow-xs">
          {/* Header Bar */}
          <div className="bg-[#0A0D14] text-white px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800">
            <div className="flex items-center space-x-2.5">
              <Calendar className="w-4 h-4 text-slate-300" />
              <span className="font-semibold text-sm">Daily attendance</span>
            </div>
            {/* Minimal Legend */}
            <div className="flex items-center space-x-3 text-xs">
              <span className="inline-flex items-center space-x-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-emerald-600 inline-block" />
                <span className="text-slate-300">Present</span>
              </span>
              <span className="inline-flex items-center space-x-1.5">
                <span className="w-2.5 h-2.5 rounded-sm bg-rose-600 inline-block" />
                <span className="text-slate-300">Absent</span>
              </span>
            </div>
          </div>

          {/* Stats Bar */}
          <div className="bg-slate-50 border-b border-slate-200 px-5 py-3 text-xs text-slate-700 grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <span className="text-slate-400 block text-[11px]">Total periods</span>
              <span className="font-semibold text-slate-900 text-sm">{summary?.total_classes || 0}</span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Periods attended</span>
              <span className="font-semibold text-emerald-700 text-sm">{summary?.present_classes || 0}</span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Periods missed</span>
              <span className="font-semibold text-rose-700 text-sm">{summary?.absent_classes || 0}</span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Aggregated Attendance</span>
              <span className="font-semibold text-slate-950 text-sm">{summary?.overall_percentage || 0}%</span>
            </div>
          </div>

          {/* Matrix Table */}
          <div className="overflow-x-auto max-h-[620px]">
            <table className="w-full text-center border-collapse text-xs">
              <thead className="bg-slate-100 text-slate-700 font-semibold text-[11px] sticky top-0 z-10 border-b border-slate-200">
                <tr>
                  <th className="py-2.5 px-3 w-12 text-center text-slate-500">#</th>
                  <th className="py-2.5 px-4 text-left whitespace-nowrap">Date</th>
                  {periods.map((p) => (
                    <th key={p} className="py-2.5 px-2 w-20 min-w-[68px]">
                      P{p}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {matrixRows.length === 0 ? (
                  <tr>
                    <td colSpan={periods.length+2} className="py-12 text-slate-400 text-center">
                      No attendance logs recorded for Semester {selectedSemester}.
                    </td>
                  </tr>
                ) : (
                  matrixRows.map((row) => (
                    <tr key={row.dateStr} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-2.5 px-2 text-slate-400 font-mono text-[11px]">
                        {row.sNo}
                      </td>
                      <td className="py-2.5 px-4 font-mono text-left font-medium text-slate-900 whitespace-nowrap">
                        {row.formattedDate}
                      </td>
                      {periods.map((pNum) => {
                        const rec = row.periods[pNum];
                        if (!rec) {
                          return (
                            <td key={pNum} className="p-1">
                              <span className="text-slate-200 text-xs">&mdash;</span>
                            </td>
                          );
                        }
                        if(rec.status==="EXCUSED")return <td key={pNum} className="text-blue-800 text-xs">{rec.subject_code}{rec.is_lab && " · Lab"} · Exc.</td>;
                        const isPresent = rec.status === 'PRESENT';
                        return (
                          <td key={pNum} className="p-1 font-mono">
                            <div
                              className={`w-full py-1.5 px-1 rounded-md text-[10px] font-semibold text-center truncate ${
                                isPresent
                                  ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                                  : 'bg-rose-50 text-rose-800 border border-rose-200'
                              }`}
                              title={`${rec.subject_code} - ${rec.subject_name} (${rec.status})`}
                            >
                              {rec.subject_code}{rec.is_lab && <span className="block">Lab {rec.lab_batch}</span>}
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 2: SUMMARY REPORT */}
      {activeTab === 'SUMMARY_REPORT' && (
        <div className="border border-slate-200 rounded-2xl overflow-hidden bg-white shadow-xs">
          <div className="bg-[#0A0D14] text-white px-5 py-3.5 flex items-center justify-between border-b border-slate-800">
            <span className="font-semibold text-sm">Subject Attendance Breakdown</span>
            <button
              onClick={handleRefresh}
              className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-xs font-medium flex items-center space-x-1.5 transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Refresh</span>
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-100 text-slate-700 font-semibold text-[11px] border-b border-slate-200">
                <tr>
                  <th className="py-3 px-3.5 text-center w-12 text-slate-500">#</th>
                  <th className="py-3 px-4">Subject</th>
                  <th className="py-3 px-3.5 text-center">Code</th>
                  <th className="py-3 px-3.5 text-center whitespace-nowrap">Commencement</th>
                  <th className="py-3 px-3.5 text-center whitespace-nowrap">Last Updated</th>
                  <th className="py-3 px-3.5 text-center w-16">Total</th>
                  <th className="py-3 px-3.5 text-center w-16">Present</th>
                  <th className="py-3 px-3.5 text-center w-16">Absent</th>
                  <th className="py-3 px-4 text-right w-28">Participation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {summary?.subjects?.map((sub, idx) => (
                  <tr key={sub.subject_id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-3.5 text-center text-slate-400 font-mono">
                      {idx + 1}
                    </td>
                    <td className="py-3 px-4 font-medium text-slate-900">
                      {sub.subject_name}
                      {sub.has_lab && <button className="block mt-1 text-xs text-sky-800 underline" onClick={() => setActiveTab("LABS")}>
                        {sub.lab_periods ? `Lab ${sub.lab_present}/${sub.lab_periods} present · Other periods ${sub.total_classes - sub.lab_periods}` : "Lab attendance not marked"}
                      </button>}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-slate-600">
                      {sub.subject_code}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-slate-500">
                      {formatDateStr(sub.lecture_start)}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-slate-500">
                      {formatDateStr(sub.lecture_updated)}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-slate-800">
                      {sub.total_classes}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-emerald-700 font-medium">
                      {sub.present_classes}
                    </td>
                    <td className="py-3 px-3.5 text-center font-mono text-rose-700">
                      {sub.absent_classes}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <span className={`font-mono font-semibold text-xs ${
                        sub.percentage >= summary.standard ? 'text-emerald-700' : 'text-rose-700'
                      }`}>
                        {sub.percentage.toFixed(2)}%
                      </span>
                      <progress aria-label={sub.subject_name + " attendance"} value={sub.percentage} max="100"
                        className={`block ml-auto mt-1 w-20 h-1.5 ${sub.percentage >= summary.standard ? 'accent-emerald-600' : 'accent-rose-600'}`} />
                      {sub.total_classes > 0 && sub.percentage < summary.standard &&
                        <span className="block text-xs text-rose-800">{sub.present_classes*100<=sub.total_classes*summary.critical?"Ineligible · ≤75%":"Medical review required"}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: PREVIOUS SEMESTERS HISTORY */}
      {activeTab === 'HISTORY_TAB' && (
        <div className="space-y-6">
          <Card
            title="Archived Semester Attendance"
            subtitle="Historical subject attendance and participation metrics across completed academic terms"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 bg-slate-50 border border-slate-200 rounded-xl mb-6">
              <div className="space-y-0.5">
                <span className="text-xs font-semibold text-slate-900">Select Academic Semester</span>
                <p className="text-[11px] text-slate-500">Browse historical subject breakdown</p>
              </div>

              <select
                value={selectedSemester || ''}
                onChange={(e) => handleSemesterChange(parseInt(e.target.value))}
                className="px-3.5 py-2 bg-white border border-slate-300 rounded-lg text-xs font-semibold text-slate-800 focus:outline-none"
              >
                {semestersList.map((sem) => (
                  <option key={sem.semester_number} value={sem.semester_number}>
                    Semester {sem.semester_number} {sem.is_current ? '(Current)' : `(${sem.academic_year})`}
                  </option>
                ))}
              </select>
            </div>

            <div className="border border-slate-200 rounded-xl overflow-hidden bg-white mb-6">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="bg-slate-100 text-slate-700 font-semibold text-[11px] border-b border-slate-200">
                    <tr>
                      <th className="py-3 px-3.5 text-center w-12 text-slate-500">#</th>
                      <th className="py-3 px-3.5 w-32 font-mono">Code</th>
                      <th className="py-3 px-4">Subject</th>
                      <th className="py-3 px-3.5 text-center w-24">Conducted</th>
                      <th className="py-3 px-3.5 text-center w-24">Attended</th>
                      <th className="py-3 px-3.5 text-center w-24">Absent</th>
                      <th className="py-3 px-4 text-right w-28">Percentage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {!summary?.subjects || summary.subjects.length === 0 ? (
                      <tr>
                        <td colSpan={7} className="py-10 text-center text-slate-400">
                          No attendance records found for Semester {selectedSemester}.
                        </td>
                      </tr>
                    ) : (
                      summary.subjects.map((sub, idx) => (
                        <tr key={sub.subject_id} className="hover:bg-slate-50/80 transition-colors">
                          <td className="py-3 px-3.5 text-center text-slate-400 font-mono">{idx + 1}</td>
                          <td className="py-3 px-3.5 font-mono text-slate-600">{sub.subject_code}</td>
                          <td className="py-3 px-4 font-medium text-slate-900">{sub.subject_name}</td>
                          <td className="py-3 px-3.5 text-center font-mono text-slate-700">{sub.total_classes}</td>
                          <td className="py-3 px-3.5 text-center font-mono text-emerald-700 font-medium">{sub.present_classes}</td>
                          <td className="py-3 px-3.5 text-center font-mono text-rose-700">{sub.absent_classes}</td>
                          <td className="py-3 px-4 text-right">
                            <span
                              className={`font-mono font-semibold text-xs ${
                                sub.percentage >= summary.standard ? 'text-emerald-700' : 'text-rose-700'
                              }`}
                            >
                              {sub.percentage.toFixed(2)}%
                            </span>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Overall summary card */}
            <div className="bg-[#0A0D14] text-white rounded-xl p-5 border border-slate-800">
              <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-800 text-xs">
                <span className="font-semibold text-slate-300">
                  Semester {selectedSemester} Aggregate
                </span>
                <span className="text-slate-400">
                  {semestersList.find((s) => s.semester_number === selectedSemester)?.academic_year || ''}
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-center">
                <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                  <p className="text-[11px] font-medium text-slate-400">Aggregate Percentage</p>
                  <p className="text-2xl font-semibold mt-1 text-white">
                    {summary?.overall_percentage || 0}%
                  </p>
                </div>

                <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                  <p className="text-[11px] font-medium text-slate-400">Total Lectures</p>
                  <p className="text-2xl font-semibold mt-1 text-white">
                    {summary?.total_classes || 0}
                  </p>
                </div>

                <div className="p-3 bg-slate-900 rounded-lg border border-slate-800">
                  <p className="text-[11px] font-medium text-slate-400">Classes Attended</p>
                  <p className="text-2xl font-semibold mt-1 text-emerald-400">
                    {summary?.present_classes || 0}
                  </p>
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* TAB 4: ATTENDANCE ELIGIBILITY CALCULATOR */}
      {activeTab === 'CALCULATOR' && (
        <Card
          title="Attendance Eligibility Calculator"
          subtitle="Choose a target. Your dashboard shows both attendance thresholds for each subject."
        >
          <label className="mb-3 block text-sm">Target attendance
            <select className="mx-3 p-2 rounded border" value={calcForm.required_percentage}
              onChange={event=>{setCalcResult(null); setCalcForm({...calcForm,required_percentage:Number(event.target.value)})}}>
              <option value={summary?.standard}>{summary?.standard}% standard</option>
              <option value={summary?.critical}>Above {summary?.critical}% with HOD medical approval</option>
            </select>
          </label>
          <form onSubmit={handleCalculate} className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1.5">Classes Attended</label>
              <input
                type="number"
                min="0"
                required
                value={calcForm.present_classes}
                onChange={(e) => setCalcForm({ ...calcForm, present_classes: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg font-mono focus:outline-none focus:border-slate-400"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1.5">Total periods</label>
              <input
                type="number"
                min="1"
                required
                value={calcForm.total_classes}
                onChange={(e) => setCalcForm({ ...calcForm, total_classes: parseInt(e.target.value) || 1 })}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg font-mono focus:outline-none focus:border-slate-400"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1.5">Remaining Scheduled</label>
              <input
                type="number"
                min="0"
                required
                value={calcForm.remaining_classes}
                onChange={(e) => setCalcForm({ ...calcForm, remaining_classes: parseInt(e.target.value) || 0 })}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg font-mono focus:outline-none focus:border-slate-400"
              />
            </div>
            <div>
              <button
                type="submit"
                disabled={calcLoading}
                className="w-full py-2.5 bg-[#0A0D14] hover:bg-slate-800 text-white text-xs font-medium rounded-lg transition"
              >
                {calcLoading ? 'Calculating...' : 'Run Simulation'}
              </button>
            </div>
          </form>

          {calcResult && (
            <div className={`mt-5 p-4 rounded-xl border text-xs ${
              calcResult.is_possible ? 'bg-emerald-50/60 border-emerald-200 text-emerald-950' : 'bg-rose-50/60 border-rose-200 text-rose-950'
            }`}>
              <div className="flex items-start space-x-3">
                {calcResult.is_possible ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                )}
                <div className="space-y-1">
                  <p className="font-semibold">{calcResult.message}</p>
                  <p className="text-slate-600">
                    Current Attendance: <strong className="text-slate-900">{calcResult.current_percentage}%</strong> &bull; Maximum Achievable: <strong className="text-slate-900">{calcResult.max_possible_percentage}%</strong>
                  </p>
                  {calcResult.required_additional_classes > 0 && (
                    <p className="font-medium text-slate-900">
                      Minimum required attendance: {calcResult.required_additional_classes} consecutive classes.
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}
        </Card>
      )}
    </PageContainer>
  );
}
