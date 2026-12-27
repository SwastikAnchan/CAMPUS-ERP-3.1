import BatchTools from '../components/common/BatchTools';
import ClassScheduleForm from './ClassScheduleForm';
import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import NMAMCSECatalog from './NMAMCSECatalog';
import React, { useEffect, useState } from 'react';
import Card from '../components/common/Card';
import PageContainer from '../components/layout/PageContainer';
import api, { errorMessage } from '../services/api';

const inputClass = 'w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900';
const buttonClass = 'rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white disabled:opacity-50';

export default function CampusManagement() {
  const [editingClass, setEditingClass] = useState(null);
  const [tab, setTab] = useState('accounts');
  const [role, setRole] = useState('STUDENT');
  const [directory, setDirectory] = useState({ students: [], faculty: [], semesters: [], classes: [] });
  const [accounts,setAccounts]=useState({});
  const [schedule,setSchedule]=useState({});
  const accountList=useListPage(accounts);
  const classList=useListPage(schedule);
  const [feedback, setFeedback] = useState(null);
  const [busy, setBusy] = useState(false);
  const [scheduleRevision, setScheduleRevision] = useState(0);

  const refresh = async () => {
    const [data, accountPage, classPage] = await Promise.all([
      api.get('/campus/directory'), firstPage('/services/directory',{collection:'people'}), firstPage('/services/directory',{collection:'classes'}),
    ]);
    setDirectory(data.data);
    setAccounts(accountPage); setSchedule(classPage);
  };

  useEffect(() => {
    refresh().catch(error => setFeedback({ error: true, text: errorMessage(error, 'Could not load campus records.') }));
  }, []);

  const update = async (method, path, data, form) => {
    setBusy(true);
    setFeedback(null);
    try {
      const { data: result } = await api.request({ method, url: `/campus/${path}`, data });
      setFeedback({ text: result.message });
      form?.reset();
      setEditingClass(null);
      if (path === 'classes' || path.startsWith('classes/')) setScheduleRevision(n => n + 1);
      try {
        await refresh();
      } catch {
        setFeedback({ error: true, text: "Saved. Refresh the page to see the latest records." });
      }
    } catch (error) {
      setFeedback({ error: true, text: errorMessage(error, 'Could not update campus records.') });
    } finally {
      setBusy(false);
    }
  };

  const people = list => list.map(person => [person.id, `${person.name} · ${person.campus_id}`]);
  const student = ['student_id', 'Student', people(directory.students.filter(person => person.active))];
  const term = ['semester_id', 'Academic term', directory.semesters.map(item => [item.id, item.label])];
  const commonAccount = [
    ['full_name', 'Full name'], ['email', 'Institutional email', 'email'],
    ['password', 'Initial password', 'password', { minLength: 12, autoComplete: 'new-password' }],
  ];
  const workflows = {
    accounts: { label: 'Accounts', button: 'Create account', fields: [
      ...commonAccount,
      ...(role === 'STUDENT' ? [
        ['enrollment_number', 'Roll number'], ['branch', 'Branch'],
        ['semester', 'Semester', 'number', { min: 1, max: 12 }], ['section', 'Section'],
      ] : [['employee_id', 'Employee ID'], ['department', 'Department'], ['designation', 'Designation']]),
    ] },
    classes: { label: 'Classes' }, batches: {label:'Academic batches & imports'},
    registrations: { label: 'Registrations', button: 'Record registration', fields: [student, term] },
    fees: { label: 'Fees', method: 'put', button: 'Save fee statement', fields: [
      student, term, ['total_fee', 'Total fee (₹)', 'number', { min: 0.01, step: 0.01 }],

    ] },
    curriculum: { label: 'CSE catalog' },
  };
  const workflow = workflows[tab];
  const submit = event => {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if (tab === 'fees' && fields.fee_heads?.trim()) {
      const pairs = fields.fee_heads.trim().split(/\r?\n/).map(line => line.split('='));
      if (pairs.some(parts => parts.length !== 2 || !parts[0].trim() || !/^\d+(?:\.\d{1,2})?$/.test(parts[1].trim()))
        || new Set(pairs.map(parts => parts[0].trim())).size !== pairs.length) {
        setFeedback({ error: true, text: 'Enter distinct fee heads as name=amount, one per line.' });
        return;
      }
      fields.fee_heads = Object.fromEntries(pairs.map(([key, value]) => [key.trim(), value.trim()]));
    } else {
      delete fields.fee_heads;
    }
    update(workflow.method || 'post', tab, tab === 'accounts' ? { ...fields, role } : fields, event.currentTarget);
  };

  return (
    <PageContainer>
      <div className="rounded-2xl bg-[#0A0D14] p-6 sm:p-8 text-white">
        <h1 className="font-editorial text-2xl font-semibold">Campus management</h1>
        <p className="mt-2 text-sm text-slate-400">Manage accounts, teaching schedules, registrations, and fees.</p>
      </div>
      <nav className="my-4 flex flex-wrap gap-2" aria-label="Campus management sections">
        {Object.entries(workflows).map(([key, item]) => (
          <button key={key} aria-pressed={tab === key} onClick={() => { setTab(key); setFeedback(null); setEditingClass(null); }}
            className={tab === key ? buttonClass : 'rounded-lg bg-slate-100 px-3 py-2 text-xs font-medium text-slate-700'}>
            {item.label}
          </button>
        ))}
      </nav>
      {feedback && <p role={feedback.error ? 'alert' : 'status'}
        className={`mb-4 rounded-lg px-4 py-3 text-sm ${feedback.error ? 'bg-rose-50 text-rose-800' : 'bg-emerald-50 text-emerald-800'}`}>
        {feedback.text}
      </p>}
      {tab==='batches'?<BatchTools directory={directory} refresh={refresh}/>:tab === 'curriculum' ? <NMAMCSECatalog /> : tab === 'classes' ? (
        <Card title={editingClass ? 'Edit class' : 'Classes'}>
          <ClassScheduleForm key={editingClass ? 'edit-' + editingClass.id : 'new-' + scheduleRevision} directory={directory} existing={editingClass} busy={busy}
            onCancel={() => setEditingClass(null)}
            onSave={fields => update(editingClass ? 'put' : 'post', editingClass ? `classes/${editingClass.id}` : 'classes', fields)} />
        </Card>
      ) : <Card title={workflow.label}>
        <form key={`${tab}-${editingClass?.id || ""}`} onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tab === 'accounts' && (
            <label className="space-y-1 text-xs font-medium text-slate-700">
              <span>Account type</span>
              <select className={inputClass} value={role} onChange={event => setRole(event.target.value)}>
                <option value="STUDENT">Student</option>
                <option value="FACULTY">Faculty</option>
              </select>
            </label>
          )}
          {workflow.fields.map(([name, label, type = 'text', props = {}]) => (
            <label key={name} className="space-y-1 text-xs font-medium text-slate-700">
              <span>{label}</span>
              {Array.isArray(type) ? (
                <select name={name} required className={inputClass} defaultValue={editingClass?.[name] ?? ""}>
                  <option value="" disabled>{type.length ? 'Select an option' : 'No options available'}</option>
                  {type.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
                </select>
              ) : (
                <input name={name} type={type} defaultValue={editingClass?.[name] ?? ""} required className={inputClass} {...props} />
              )}
            </label>
          ))}
          {tab === 'fees' && <label className="space-y-1 text-xs font-medium sm:col-span-2">
            <span>Fee heads (optional)</span>
            <textarea name="fee_heads" rows={3} className={inputClass} placeholder={'Tuition=40000\nLab=5000'} />
          </label>}
          <div className="sm:col-span-2 lg:col-span-3">
            <button disabled={busy} className={buttonClass}>{editingClass ? 'Save class changes' : workflow.button}</button>
            {editingClass && <button type="button" className="ml-3 underline text-sm" onClick={() => setEditingClass(null)}>Cancel edit</button>}
          </div>
        </form>
      </Card>}
      {tab === 'accounts' && (
        <Card title="Campus directory" className="mt-4">
          <ListControls list={accountList} />
          <ul className="divide-y divide-slate-100 text-sm">
            {accountList.items.map(person => (
              <li key={person.campus_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>{person.name}</span><span className="text-xs text-slate-500">{person.campus_id}{!person.active && ' · Disabled'}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {tab === 'classes' && (
        <Card title="Scheduled classes" className="mt-4">
          <ListControls list={classList} />
          <ul className="divide-y divide-slate-100 text-sm">
            {classList.items.map(item => (
              <li key={item.id} className="py-2">
                <div className="flex justify-between">
                  <span className="font-medium">{item.subject}</span>
                  <button type="button" className="underline" onClick={() => setEditingClass({
                    ...item, subject_name: item.subject, start: item.time,
                  })}>Edit</button>
                </div>
                <p className="text-xs text-slate-500">{item.branch} · Semester {item.semester} · Section {item.section} · {item.faculty} · {item.day} {item.time}</p>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </PageContainer>
  );
}
