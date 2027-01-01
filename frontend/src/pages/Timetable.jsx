import { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { useAuth } from '../context/AuthContext';
import { getStudentProfile, getTimetable } from '../services/erpService';
import api, { errorMessage } from '../services/api';

const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const action = 'rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50';

function labEntry(block) {
  return {
    id: `lab-${block.id}`, day_of_week: block.day, start_time: block.start, end_time: block.end,
    subject_name: block.subject, subject_code: block.code,
    lab: `${block.section}${block.batch}`, semester: block.semester, section: block.section,
    period_number: block.period, room_number: block.room, faculty_name: block.instructors.join(' / '),
  };
}

function ProfessionalElectives({ groups, reload }) {
  const [selection, setSelection] = useState(['', '']);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const chosen = groups.map(group => group.find(option => option.chosen)).filter(Boolean);

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      await api.post('/timetable/professional-electives', { group_1: selection[0], group_2: selection[1] });
      reload();
    } catch (failure) {
      setError(errorMessage(failure, 'Could not save your electives.'));
    } finally {
      setSaving(false);
    }
  }

  return <Card title="Professional electives">
    {chosen.length ? <p>{chosen.map(option => option.name).join(' · ')}</p> :
      <form onSubmit={save} className="flex flex-wrap items-end gap-3">
        {groups.map((group, index) => <label className="grid gap-1 text-sm" key={group[0].code}>
          Group {index + 1}
          <select required disabled={saving} className="rounded-lg border px-3 py-2"
            value={selection[index]} onChange={event => setSelection(values => values.map((value, i) => i === index ? event.target.value : value))}>
            <option value="">Choose a course</option>
            {group.map(option => <option key={option.code} value={option.code}>{option.name}</option>)}
          </select>
        </label>)}
        <button className={action} disabled={saving || selection.some(value => !value)}>
          {saving ? 'Saving…' : 'Save electives'}
        </button>
        {error && <p role="alert">{error}</p>}
      </form>}
  </Card>;
}

export default function Timetable() {
  const { user } = useAuth();
  const [schedule, setSchedule] = useState(null);
  const [day, setDay] = useState('week');
  const [revision, setRevision] = useState(0);
  const reload = () => setRevision(value => value + 1);

  useEffect(() => {
    let active = true;
    const isStudent = user.role === 'STUDENT';
    Promise.allSettled([
      getTimetable(),
      api.get('/academic/labs'),
      isStudent ? getStudentProfile() : null,
      isStudent ? api.get('/timetable/professional-electives') : null,
    ]).then(([classes, labs, profile, electives]) => {
      if (!active) return;
      setSchedule({
        slots: [
          ...(classes.status === 'fulfilled' ? classes.value : []),
          ...(labs.status === 'fulfilled' ? labs.value.data.blocks.map(labEntry) : []),
        ],
        profile: profile.status === 'fulfilled' ? profile.value : null,
        electives: electives.status === 'fulfilled' ? electives.value?.data : null,
        errors: [
          classes.status === 'rejected' ? 'classes' : '',
          labs.status === 'rejected' ? 'labs' : '',
          electives.status === 'rejected' ? 'electives' : '',
        ].filter(Boolean),
      });
    });
    return () => { active = false; };
  }, [user.id, user.role, revision]);

  if (!schedule) return <PageContainer><LoadingSpinner message="Loading timetable…" /></PageContainer>;
  const { slots: liveSlots, profile, electives, errors } = schedule;
  const slots = electives?.official
    ? [...(electives.active ? liveSlots : []), ...electives.entries]
    : liveSlots;

  return <PageContainer>
    <h1 className="font-editorial text-3xl font-semibold">Weekly timetable</h1>
    {profile && <p>Semester {profile.current_semester} · {profile.branch} · Section {profile.section}</p>}
    {electives?.official && <div role="status" className="rounded-lg border p-3 text-sm space-y-1">
      <strong>Semester VI · 2026–2027</strong>
      {!electives.active && <p>Department timetable preview. Attendance and coursework still use the previous schedule until activation.</p>}
      {electives.needs_choice && <p>Cloud, Web or IoT group unconfirmed. Contact your department for your group and room.</p>}
      {electives.needs_lab && <p>One or more lab batches are unassigned. Contact your department.</p>}
    </div>}
    {electives?.available && <ProfessionalElectives groups={electives.groups} reload={reload} />}
    {errors.length > 0 && <div role="alert" className="flex items-center gap-3">
      <p>Could not load {errors.join(', ')}.</p><button className={action} onClick={reload}>Try again</button>
    </div>}
    <div role="group" aria-label="Timetable day" className="flex flex-wrap gap-2">
      {[['week', 'All week'], ...days.map(value => [value, value.slice(0, 3)])].map(([value, label]) =>
        <button key={value} type="button" aria-pressed={value === day}
          className={value === day ? action : 'rounded-lg border px-3 py-2 text-sm'}
          onClick={() => setDay(value)}>{label}</button>)}
    </div>
    {(day === 'week' ? days : [day]).map(weekday => {
      const daily = slots.filter(slot => slot.day_of_week === weekday).sort((a, b) =>
        a.start_time.localeCompare(b.start_time) || a.period_number - b.period_number
      );
      if (!daily.length && day === 'week') return null;
      return <Card title={weekday} key={weekday}>
        {daily.length ? <div className="overflow-x-auto">
          <table className="record-grid">
            <thead><tr><th scope="col">Time</th><th scope="col">Class</th><th className="p-2">Subject</th><th className="p-2">Lecturer</th><th className="p-2">Room</th></tr></thead>
            <tbody>{daily.map(slot => <tr className="border-t border-slate-200" key={slot.id}>
              <th scope="row">{slot.start_time} – {slot.end_time}<div className="text-xs text-slate-500">Period {slot.period_number}</div></th>
              <td data-label="Class"><span>Sem {slot.semester} · Section {slot.section}</span></td>
              <td data-label="Subject" style={{whiteSpace:"normal"}}><div><strong>{slot.subject_name}</strong>
                <div className="text-xs">{slot.subject_code}{slot.lab && ` · Lab ${slot.lab}`}</div></div></td>
              <td data-label="Lecturer" style={{whiteSpace:"normal"}}>{slot.faculty_name}</td>
              <td data-label="Room">{slot.room_number}</td>
            </tr>)}</tbody>
          </table>
        </div> : <p>No sessions scheduled.</p>}
      </Card>;
    })}
    {day === 'week' && !slots.some(slot => days.includes(slot.day_of_week)) && <p>No sessions scheduled this week.</p>}
  </PageContainer>;
}
