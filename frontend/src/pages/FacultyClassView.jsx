import ListControls,{firstPage,useListPage} from '../components/common/ListControls';
import { Link } from 'react-router-dom';
import React, { useState, useEffect, useRef } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import {

  getFacultyClasses,
  getTimetable
} from '../services/erpService';
import {
  Users,
  CheckSquare,
  Edit3,
  Calendar,
  CheckCircle2,
  AlertCircle,
  Clock
} from 'lucide-react';

export default function FacultyClassView() {
  const [loading, setLoading] = useState(true);
  const rosterRequest = useRef(0);

  // Selected Class Filter State
  const [subjectId,setSubjectId] = useState(null);
  const [year,setYear]=useState("");
  const [selectedBranch, setSelectedBranch] = useState('Computer Science & Engineering');
  const [selectedSemester, setSelectedSemester] = useState(null);
  const [selectedSection, setSelectedSection] = useState("");

  // Active Workspace Tab: 'ROSTER' | 'ATTENDANCE' | 'MARKS' | 'TIMETABLE'
  const [activeTab, setActiveTab] = useState('ROSTER');

  // Loaded Data
  const [presetClasses, setPresetClasses] = useState([]);
  const [students, setStudents] = useState([]);
  const [timetableSlots, setTimetableSlots] = useState([]);

  const [feedback, setFeedback] = useState(null);

  useEffect(() => {
    getFacultyClasses().then(classes => {
      const cohorts = [...new Map(classes.map(item => [
        `${item.academic_year}/${item.branch}/${item.semester}/${item.section}/${item.subject_id}`, item,
      ])).values()];
      setPresetClasses(cohorts);
      if (!cohorts.length) setLoading(false);
      if (cohorts.length) {
        const first = cohorts[0];
        setSubjectId(first.subject_id);setYear(first.academic_year);setSelectedBranch(first.branch);
        setSelectedSemester(first.semester);
        setSelectedSection(first.section);
      }
    }).catch(() => {setLoading(false); setFeedback({ type: 'error', message: 'Could not load assigned classes.' });});
  }, []);

  useEffect(() => {
    if(subjectId) fetchClassData();
  }, [selectedBranch, selectedSemester, selectedSection,year,subjectId]);

  const fetchClassData = async () => {
    const request = ++rosterRequest.current;
    setLoading(true);
    setFeedback(null);
    try {
      setStudents([]); setTimetableSlots([]);
      const [stdList, ttList] = await Promise.all([
        firstPage('/faculty-portal/students',{
          subject_id:subjectId, branch: selectedBranch,
          semester: selectedSemester,
          section: selectedSection,
        }),
        getTimetable(),
      ]);

      if (request !== rosterRequest.current) return;
      setStudents(stdList);

      const filteredTT = (ttList || []).filter(
        (t) =>
          t.subject_id === subjectId && t.branch === selectedBranch &&
          t.semester === parseInt(selectedSemester) &&
          t.section?.toLowerCase() === selectedSection.toLowerCase()
      );
      setTimetableSlots(filteredTT);

    } catch (err) {
      if (request === rosterRequest.current) {
        setFeedback({ type: 'error', message: 'Could not load the selected roster.' });
      }
    } finally {
      if (request === rosterRequest.current) setLoading(false);
    }
  };

  const handleApplyPreset = (preset) => {
    setSubjectId(preset.subject_id);setYear(preset.academic_year);setSelectedBranch(preset.branch);
    setSelectedSemester(preset.semester);
    setSelectedSection(preset.section);
  };

  const cohortParams = new URLSearchParams({
    subject_id: String(subjectId), semester: String(selectedSemester), branch: selectedBranch, section: selectedSection,
  });

  const roster=useListPage(students);
  const avgCgpa=(students.average||0).toFixed(2);
  return (
    <PageContainer>
      {/* Header Banner & Preset Bar */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              <span>Cohort Operations</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
              My classes & Roster
            </h1>
            <p className="text-xs text-slate-400 max-w-xl">
              Inspect student rosters, record daily lecture participation, submit examination grades, and review weekly schedule slots.
            </p>
          </div>

          {/* Quick Presets */}
          <div className="space-y-1.5">
            <span className="text-[10px] uppercase font-semibold text-slate-400 tracking-wider">Quick Select</span>
            <div className="flex flex-wrap gap-1.5">
              {presetClasses.map((p, idx) => {
                const active = subjectId===p.subject_id && year===p.academic_year && selectedBranch === p.branch && selectedSemester === p.semester && selectedSection === p.section;
                return (
                  <button
                    key={idx}
                    onClick={() => handleApplyPreset(p)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      active
                        ? 'bg-white text-slate-950 font-semibold'
                        : 'bg-slate-900 text-slate-400 hover:text-white'
                    }`}
                  >
                    {p.subject_name} · {p.academic_year} · {p.branch} · Sem {p.semester} · Sec {p.section}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {!loading && !presetClasses.length && <p>No classes assigned.</p>}

        {/* Aggregate Stats */}
        <div hidden={!subjectId} className={subjectId ? "grid grid-cols-3 gap-3 pt-1 text-center" : "hidden"}>
          <div className="p-3 bg-slate-900/70 border border-slate-800 rounded-xl">
            <p className="text-[10px] text-slate-400 font-medium">Students Enrolled</p>
            <p className="text-xl font-semibold text-white mt-0.5">{students.total}</p>
          </div>
          <div className="p-3 bg-slate-900/70 border border-slate-800 rounded-xl">
            <p className="text-[10px] text-slate-400 font-medium">Average CGPA</p>
            <p className="text-xl font-semibold text-emerald-400 mt-0.5">{avgCgpa}</p>
          </div>
          <div className="p-3 bg-slate-900/70 border border-slate-800 rounded-xl">
            <p className="text-[10px] text-slate-400 font-medium">Current Section</p>
            <p className="text-xl font-semibold text-white mt-0.5">Sem {selectedSemester} &bull; Sec {selectedSection}</p>
          </div>
        </div>
      </div>

      {/* Tabs Navigation */}
      <div className="flex border-b border-slate-200 gap-1 overflow-x-auto text-xs font-medium">
        {[
          { id: 'ROSTER', label: `Class roster (${students.total ?? 0})`, icon: Users },
          { id: 'ATTENDANCE', label: 'Take Attendance', icon: CheckSquare },
          { id: 'MARKS', label: 'Post Sessional Marks', icon: Edit3 },
          { id: 'TIMETABLE', label: 'Class timetable', icon: Calendar },
        ].map(tab => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`py-3 px-4 border-b-2 flex items-center space-x-2 transition ${
                active
                  ? 'border-slate-950 text-slate-950 font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-900'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {feedback && (
        <div className={`p-4 rounded-xl text-xs flex items-center space-x-2 border ${
          feedback.type === 'success' ? 'bg-emerald-50 text-emerald-900 border-emerald-200' : 'bg-rose-50 text-rose-900 border-rose-200'
        }`}>
          {feedback.type === 'success' ? <CheckCircle2 className="w-4 h-4 text-emerald-600" /> : <AlertCircle className="w-4 h-4 text-rose-600" />}
          <span>{feedback.message}</span>
        </div>
      )}

      {loading ? (
        <LoadingSpinner message="Retrieving class roster and parameters..." />
      ) : !subjectId ? null : (
        <>
          {/* TAB 1: CLASS ROSTER */}
          {activeTab === 'ROSTER' && (
            <Card
              title={`Enrolled Students — ${selectedBranch} (Sem ${selectedSemester}, Sec ${selectedSection})`}
              subtitle="Comprehensive enrollment details and current academic status"
            >
              <ListControls list={roster}/>
              {students.total > 0 ? (
                <div className="overflow-x-auto border border-slate-200 rounded-xl">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead className="bg-slate-50 text-slate-600 font-medium border-b border-slate-200">
                      <tr>
                        <th className="py-3 px-4 font-mono">Enrollment Number</th>
                        <th className="py-3 px-4 font-mono">College ID</th>
                        <th className="py-3 px-4">Student Name</th>
                        <th className="py-3 px-4">Section</th>
                        <th className="py-3 px-4 text-center">CGPA</th>
                        <th className="py-3 px-4 text-center">Backlogs</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {roster.items.map((s) => (
                        <tr key={s.id} className="hover:bg-slate-50/80 transition-colors">
                          <td className="py-3 px-4 font-mono font-medium text-slate-800">{s.enrollment_number}</td>
                          <td className="py-3 px-4 font-mono text-slate-600">{s.college_id || '—'}</td>
                          <td className="py-3 px-4 font-medium text-slate-900">{s.full_name}</td>
                          <td className="py-3 px-4 text-slate-500">Sem {s.semester} &bull; Sec {s.section}</td>
                          <td className="py-3 px-4 text-center font-mono font-semibold text-slate-900">{s.cgpa || '8.5'}</td>
                          <td className="py-3 px-4 text-center font-mono font-medium">
                            {s.backlogs > 0 ? (
                              <span className="text-rose-700">{s.backlogs}</span>
                            ) : (
                              <span className="text-slate-400">0</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="p-12 text-center text-slate-400 bg-slate-50 rounded-xl border border-slate-200 text-xs">
                  No students currently enrolled in this class filter.
                </div>
              )}
            </Card>
          )}

          {subjectId && activeTab === 'ATTENDANCE' && (
            <Card title="Class attendance">
              <Link className="underline text-sm" to={`/faculty/attendance?${cohortParams}`}>Open attendance editor</Link>
            </Card>
          )}
          {subjectId && activeTab === 'MARKS' && (
            <Card title="Class assessment marks">
              <Link className="underline text-sm" to={`/faculty/marks?${cohortParams}`}>Open marks editor</Link>
            </Card>
          )}

          {/* TAB 4: CLASS TIMETABLE */}
          {activeTab === 'TIMETABLE' && (
            <Card
              title={`Weekly Timetable — ${selectedBranch} (Sem ${selectedSemester}, Sec ${selectedSection})`}
              subtitle="Class schedule slots and room allocations"
            >
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {timetableSlots.map((slot, idx) => (
                  <div key={idx} className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-slate-900">
                        {slot.day_of_week}
                      </span>
                      <span className="font-mono text-slate-500">
                        {slot.start_time} &ndash; {slot.end_time}
                      </span>
                    </div>
                    <p className="font-semibold text-slate-900 text-xs">{slot.subject_name}</p>
                    <div className="flex items-center justify-between text-[11px] text-slate-500 pt-1 border-t border-slate-200/60">
                      <span>{slot.faculty_name}</span>
                      <span className="font-mono text-slate-700">{slot.room_number}</span>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      )}
    </PageContainer>
  );
}
