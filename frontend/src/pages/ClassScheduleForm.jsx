import React, { useState } from 'react';

const input = 'w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900';
const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const periods = Array.from({ length: 16 }, (_, index) => index + 1);
const sections = Array.from('ABCDEFGHIJKLMNOPQRSTUVWXYZ');

function Field({ label, children }) {
  return <label className="space-y-1 text-xs font-medium text-slate-700">
    <span>{label}</span>
    {children}
  </label>;
}

function Filter({ label, value, options, onChange }) {
  return <Field label={label}>
    <select className={input} value={value} onChange={event => onChange(event.target.value)}>
      <option value="">Any {label.toLowerCase()}</option>
      {options.map(option => <option key={option}>{option}</option>)}
    </select>
  </Field>;
}

export default function ClassScheduleForm({ directory, existing, busy, onCancel, onSave }) {
  const { subjects = [], branches = [], classes = [], faculty = [], students = [] } = directory;
  const [instructorId, setInstructorId] = useState(String(existing?.faculty_id ?? ''));
  const [subjectId, setSubjectId] = useState(String(existing?.subject_id ?? ''));
  const [filters, setFilters] = useState({
    academic_year: existing?.academic_year ?? '',
    semester: String(existing?.semester ?? ''),
    branch: existing?.branch ?? '',
  });
  const [custom, setCustom] = useState(false);
  const [day, setDay] = useState(existing?.day ?? '');
  const [period, setPeriod] = useState(String(existing?.period ?? ''));
  const [start, setStart] = useState(existing?.start ?? '');
  const [end, setEnd] = useState(existing?.end ?? '');

  const instructor = faculty.find(person => String(person.id) === instructorId);
  const subject = subjects.find(course => String(course.id) === subjectId);
  const matches = new Set(instructor?.published_subject_matches);
  const instructorClasses = classes.filter(slot => String(slot.faculty_id) === instructorId);
  const assigned = new Set(instructorClasses.map(slot => slot.subject_id));
  const courses = subjects.filter(course =>
    Object.entries(filters).every(([field, value]) => !value || String(course[field]) === value));
  const options = field => [...new Set(subjects.map(course => course[field]))];
  const group = course => assigned.has(course.id) ? 'Scheduled for this instructor'
    : matches.has(course.code) ? 'Matches published teaching profile' : 'Other catalog subjects';
  const groupNames = ['Scheduled for this instructor', 'Matches published teaching profile', 'Other catalog subjects'];

  const matchingSections = new Set([
    ...students.filter(person => person.branch === subject?.branch && person.semester === subject?.semester),
    ...classes.filter(slot => slot.subject_id === subject?.id),
  ].map(item => item.section));
  const rooms = [...new Set([...instructorClasses, ...classes].map(slot => slot.room).filter(Boolean))];
  const times = [...new Map(classes.filter(slot => String(slot.period) === period && slot.day === day)
    .map(slot => [slot.time + '–' + slot.end, slot])).entries()];

  const changeFilter = (key, value) => {
    setFilters(previous => ({ ...previous, [key]: value }));
    setSubjectId('');
  };

  const submit = event => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if (custom) {
      onSave(fields);
    } else if (subject) {
      onSave({ ...fields, subject_id: subject.id, academic_year: subject.academic_year, semester: subject.semester,
        branch: subject.branch, subject_code: subject.code, subject_name: subject.name, credits: subject.credits });
    }
  };

  return <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
    <Field label="Instructor">
      <select name="faculty_id" required className={input} value={instructorId}
        onChange={event => {
          setInstructorId(event.target.value);
          if (!existing) setSubjectId('');
        }}>
        <option value="">Choose an instructor</option>
        {faculty.filter(person => person.schedulable ?? person.active).map(person =>
          <option key={person.id} value={person.id}>{person.name} · {person.campus_id}</option>)}
      </select>
    </Field>
    <div className="self-end sm:col-span-1 lg:col-span-2">
      <button type="button" className="text-sm underline" onClick={() => setCustom(!custom)}>
        {custom ? 'Choose an existing subject' : 'Create a new subject'}
      </button>
    </div>
    {custom ? <>
      <Field label="Academic year"><input className={input} name="academic_year" placeholder="2026-2027" pattern="[0-9]{4}-[0-9]{4}" required /></Field>
      <Field label="Semester"><select className={input} name="semester" defaultValue="" required>
        <option value="">Choose semester</option>
        {periods.slice(0, 12).map(number => <option key={number}>{number}</option>)}
      </select></Field>
      <Field label="Branch"><select className={input} name="branch" defaultValue="" required>
        <option value="">Choose branch</option>
        {branches.map(branch => <option key={branch}>{branch}</option>)}
      </select></Field>
      <Field label="Subject code"><input className={input} name="subject_code" required /></Field>
      <Field label="Subject name"><input className={input} name="subject_name" required /></Field>
      <Field label="Credits"><input className={input} name="credits" type="number" min="0" max="20" defaultValue="3" required /></Field>
    </> : <>
      <Filter label="Academic year" value={filters.academic_year} options={options('academic_year')}
        onChange={value => changeFilter('academic_year', value)} />
      <Filter label="Semester" value={filters.semester} options={options('semester').sort((a, b) => a - b)}
        onChange={value => changeFilter('semester', value)} />
      <Filter label="Branch" value={filters.branch} options={options('branch').sort()}
        onChange={value => changeFilter('branch', value)} />
      <div className="lg:col-span-2">
        <Field label="Subject">
          <select className={input} value={subjectId} required onChange={event => setSubjectId(event.target.value)}>
            <option value="">{courses.length ? 'Choose a subject' : 'No subjects match. Change the filters.'}</option>
            {groupNames.map(name => {
              const items = courses.filter(course => group(course) === name);
              return items.length > 0 && <optgroup key={name} label={name}>
                {items.map(course => <option key={course.id} value={course.id}>
                  {course.code} · {course.name} · Sem {course.semester} · {course.academic_year}
                </option>)}
              </optgroup>;
            })}
          </select>
        </Field>
        {subject && <p className="mt-1 text-xs text-slate-600">{subject.branch} · Semester {subject.semester} · {subject.academic_year} · {subject.credits} credits</p>}
        {instructor && !subject && <p className="mt-1 text-xs text-slate-600">Teaching profile matches are suggestions. Confirm the instructor’s current assignment.</p>}
      </div>
    </>}
    <Field label="Section">
      <select className={input} name="section" defaultValue={existing?.section ?? ''} required>
        <option value="">Choose section</option>
        {sections.map(section => <option key={section} value={section}>{section}{matchingSections.has(section) ? ' · Existing cohort' : ''}</option>)}
      </select>
    </Field>
    <Field label="Day">
      <select className={input} name="day" value={day} required onChange={event => setDay(event.target.value)}>
        <option value="">Choose day</option>{days.map(item => <option key={item}>{item}</option>)}
      </select>
    </Field>
    <Field label="Period">
      <select className={input} name="period" value={period} required onChange={event => setPeriod(event.target.value)}>
        <option value="">Choose period</option>{periods.map(item => <option key={item}>{item}</option>)}
      </select>
    </Field>
    {times.length > 0 && <Field label="Use existing period times">
      <select className={input} value={start + '–' + end} onChange={event => {
        const slot = times.find(([label]) => label === event.target.value)?.[1];
        if (slot) { setStart(slot.time); setEnd(slot.end); }
      }}>
        <option value="">Choose a time range</option>
        {times.map(([label]) => <option key={label}>{label}</option>)}
      </select>
    </Field>}
    <Field label="Start time">
      <input name="start" className={input} type="time" value={start} required onChange={event => setStart(event.target.value)} />
    </Field>
    <Field label="End time">
      <input name="end" className={input} type="time" value={end} required onChange={event => setEnd(event.target.value)} />
    </Field>
    <Field label="Room">
      <input name="room" className={input} list="scheduled-rooms" defaultValue={existing?.room ?? ''} required />
      <datalist id="scheduled-rooms">{rooms.map(room => <option key={room} value={room} />)}</datalist>
    </Field>
    <div className="sm:col-span-2 lg:col-span-3">
      <button disabled={busy || (!custom && !subject)} className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white disabled:opacity-50">
        {existing ? 'Save class changes' : 'Add class'}
      </button>
      {existing && <button type="button" className="ml-3 text-sm underline" onClick={onCancel}>Cancel edit</button>}
    </div>
  </form>;
}
