import useUnsaved, { confirmDiscard } from "../components/common/useUnsaved";
import { useAuth } from "../context/AuthContext";
import { useSearchParams } from 'react-router-dom';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import { getFacultyClasses, getEnrolledStudents, markStudentAttendance } from '../services/erpService';
import api, { downloadFile, errorMessage } from '../services/api';

const input = 'max-w-full min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm';
const button = 'rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50';
const options = ['PRESENT', 'ABSENT', 'EXCUSED'];
const today = () => new Date().toLocaleDateString('sv-SE', {timeZone:'Asia/Kolkata'});

export default function FacultyAttendanceMarker() {
  const [params] = useSearchParams();
  const { user } = useAuth();
  const readOnly = user.role === "ADMIN";
  const [classes, setClasses] = useState([]);
  const [choice, setChoice] = useState(0);
  const [date, setDate] = useState(today);
  const [periods, setPeriods] = useState([Number(params.get('period'))||1]);
  const [students, setStudents] = useState([]);
  const [entries, setEntries] = useState({});
  const [search, setSearch] = useState("");
  const [original, setOriginal] = useState({});
  const changed = Object.keys(entries).filter(key => entries[key] !== original[key]);
  const dirty = changed.length > 0;
  useUnsaved(dirty);
  const shown = students.filter(s => (s.full_name+" "+s.enrollment_number).toLowerCase().includes(search.trim().toLowerCase()));
  const [feedback, setFeedback] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [start, setStart] = useState(today);
  const [end, setEnd] = useState(today);

  useEffect(() => {
    getFacultyClasses().then(items => {
      setClasses(items);
      const index = items.findIndex(item => item.semester === Number(params.get('semester'))
        && item.branch === params.get('branch') && item.section === params.get('section') && (!params.get('subject_id') || item.subject_id===Number(params.get('subject_id'))));
      if (index >= 0) setChoice(index);
    }).catch(error => setFeedback(errorMessage(error, 'Could not load your classes.')))
      .finally(() => setLoading(false));
  }, []);

  const selected = classes[choice];
  useEffect(() => {
    setSearch("");
    setOriginal({});
    if (!selected || !date || date > today()) {setStudents([]);setEntries({});setLoading(false);return;}
    let active = true;
    setLoading(true);
    setEntries({});
    setStudents([]);
    const params = { subject_id:selected.subject_id, branch: selected.branch, semester: selected.semester, section: selected.section };
    Promise.all([
      getEnrolledStudents(params),
      api.get('/faculty-portal/records', { params: { ...params, subject_id: selected.subject_id, class_date: date } }),
    ]).then(([roster, { data }]) => {
      if (!active) return;
      setStudents(roster);
      const saved = Object.fromEntries(data.map(row => [`${row.student_id}:${row.period}`, row.status]));
      setEntries(saved);
      setOriginal(saved);
    }).catch(error => { if (active) setFeedback(errorMessage(error, 'Could not load attendance.')); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected, date]);

  function setAll(status) {
    setEntries(previous => ({ ...previous, ...Object.fromEntries(
      shown.flatMap(student => periods.map(period => [`${student.id}:${period}`, status]))
    ) }));
  }

  async function save(event) {
    event.preventDefault();
    if (readOnly) return;
    const items = students.flatMap(student => periods.flatMap(period => {
      const key = `${student.id}:${period}`;
      const status = entries[key];
      if (status === original[key]) return [];
      return status ? [{ student_id: student.id, subject_id: selected.subject_id, class_number: period, date, status }] : [];
    }));
    if (!items.length) { setFeedback('Mark at least one attendance entry before saving.'); return; }
    if (!date || date > today()) {setFeedback("Select a valid date through today.");return;}
    if (!window.confirm(`Save ${items.length} changes for ${selected.subject_name}, section ${selected.section} on ${date}? Includes edited rows outside the search.`)) return;
    setSaving(true);
    let saved = 0;
    try {

      // Each request is atomic. Keep the result explicit if a later batch is rejected.
      for (let offset = 0; offset < items.length; offset += 500) {
        await markStudentAttendance(items.slice(offset, offset + 500));
        const committed = Object.fromEntries(items.slice(offset, offset+500).map(r => [`${r.student_id}:${r.class_number}`,r.status]));
        setOriginal(prev => ({...prev,...committed}));
        saved = Math.min(offset + 500, items.length);
        setFeedback(`Saved attendance for ${saved} selected entries.`);
      }
    } catch (error) {
      setFeedback(`${saved} changes saved. ` + errorMessage(error, 'Could not save the remaining attendance.'));
    } finally { setSaving(false); }
  }

  const report = async event => {
    event.preventDefault();
    try {
      await downloadFile('/reports/attendance/class', 'class-attendance.pdf', {
        subject_id: selected.subject_id, branch: selected.branch, semester: selected.semester,
        section: selected.section, start, end,
      });
    } catch { setFeedback('Could not download the class attendance report.'); }
  };

  return <PageContainer>
    <h1 className="font-editorial text-3xl font-semibold">{readOnly ? "Class attendance reports" : "Faculty attendance"}</h1>
    {feedback && <p role="status" className="rounded-lg bg-slate-100 p-3">{feedback}</p>}
    <Card title="Select class and date">
      <div className="flex flex-wrap items-end gap-4">
        <label className="grid min-w-0 max-w-full gap-1 text-sm">Class
          <select className={input} value={choice} disabled={!classes.length || saving}
            onChange={event => { if (dirty && !confirmDiscard()) return; setChoice(Number(event.target.value)); setFeedback(''); }}>
            {!classes.length && <option value={0}>No assigned classes</option>}
            {classes.map((item, index) => <option key={index} value={index}>
              {item.academic_year} · {item.subject_code} · {item.subject_name} · {item.branch} · Sem {item.semester} · {item.section}
            </option>)}
          </select>
        </label>
        <label className="grid gap-1 text-sm">Date<input className={input} type="date" disabled={saving} required value={date}
          max={today()} onChange={event => { if (dirty && !confirmDiscard()) return; setDate(event.target.value); setFeedback(''); }} /></label>
      </div>
      <fieldset disabled={saving} className="mt-4 flex flex-wrap gap-3">
        <legend className="mb-2 text-sm font-medium">Periods</legend>
        {Array.from({ length: 16 }, (_, index) => index + 1).map(period => <label key={period} className="flex gap-1 text-sm">
          <input type="checkbox" checked={periods.includes(period)} onChange={() => {
            if (periods.includes(period) && changed.some(k=>k.endsWith(":"+period))) {
              setFeedback("Save or discard edits before removing this period."); return;
            }
            setPeriods(values =>
            values.includes(period) ? values.filter(value => value !== period) : [...values, period].sort((a, b) => a - b)); }} />
          P{period}
        </label>)}
      </fieldset>
    </Card>
    <Card title={`Roster · ${students.length} students`}>
      {loading ? <p role="status">Loading attendance…</p> : !students.length ? <p>No students in this class.</p> :
        <form onSubmit={save} className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <input className={input} type="search" aria-label="Search roster" placeholder="Search name or USN" value={search} onChange={e=>setSearch(e.target.value)}/>
            <span className="text-sm">{shown.length} shown · {changed.length} unsaved</span>
            {dirty && <button type="button" className="text-sm underline" disabled={saving} onClick={()=>{if(confirmDiscard())setEntries(original)}}>Discard changes</button>}
          </div>
          {!shown.length && <p>No matching students.</p>}
          {!readOnly && <div className="flex flex-wrap gap-2">{options.map(status => <button type="button" key={status} className={input}
            onClick={() => setAll(status)} disabled={!shown.length || !periods.length || saving}>Mark shown {status.toLowerCase()}</button>)}</div>}
          <div className="overflow-x-auto">
            <table className="entry-table w-full text-left text-sm">
              <thead><tr><th className="p-2">Student</th>{periods.map(period => <th className="p-2" key={period}>P{period}</th>)}</tr></thead>
              <tbody>{shown.map(student => <tr key={student.id} className="border-t border-slate-100">
                <td className="p-2 min-w-36">{student.full_name} · {student.enrollment_number}</td>
                {periods.map(period => {
                  const key = `${student.id}:${period}`;
                  return <td className="p-2" key={period}><select className={input + " min-w-32"} aria-label={`${student.full_name}, period ${period}`}
                    value={entries[key] || ''} disabled={saving || readOnly} onChange={event => setEntries(previous => ({ ...previous, [key]: event.target.value }))}>
                    <option value="" disabled={!!original[key]}>Unmarked</option>{options.map(status => <option key={status}>{status}</option>)}
                  </select></td>;
                })}
              </tr>)}</tbody>
            </table>
          </div>
          {!readOnly && <button className={button} disabled={saving || !dirty || !periods.length}>{saving ? 'Saving…' : 'Save attendance'}</button>}
        </form>}
    </Card>
    {selected && <Card title="Class attendance report">
      <form onSubmit={report} className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm">From<input className={input} required type="date" value={start} onChange={event => setStart(event.target.value)} /></label>
        <label className="grid gap-1 text-sm">Through<input className={input} required type="date" min={start} value={end} onChange={event => setEnd(event.target.value)} /></label>
        <button className={button}>Download PDF</button>
      </form>
    </Card>}
  </PageContainer>;
}
