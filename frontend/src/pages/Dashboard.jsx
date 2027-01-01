import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Wallet, Briefcase, Mail, BookOpen, FileCheck, Folder, ClipboardList, ChevronDown } from 'lucide-react';
import { getDashboardSummary } from '../services/erpService';
import api, { errorMessage } from '../services/api';
import { DashboardPage, Heading, Metrics, Actions, Panel, ClassList, Empty, money } from './DashboardUI';

function Subject({row, refresh}) {
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState('');
  const [sent,setSent] = useState(false);
  async function request(e) {
    e.preventDefault();
    const reason = e.currentTarget.elements.reason.value.trim();
    if (reason.length<3) return setMessage('Enter at least three characters.');
    if (busy || sent) return;
    setBusy(true);
    try {
      await api.post('/exams/request/'+row.id,{reason});
      setSent(true); setMessage(''); refresh();
    } catch (err) { setMessage(errorMessage(err,'Request failed. Please retry.')); }
    finally { setBusy(false); }
  }
  const provisional = ['FacultyLocked','Submitted','Approved'].includes(row.cie_review);
  return <details className="db-subject">
    <summary><strong>{row.subject}</strong>
      <span>CIE {row.cie==null?'pending':row.cie+' / '+row.maximum}{provisional && <small>Provisional</small>}</span>
      <span className="db-badge" data-flag={row.flag}>{row.attendance==null?'Pending':row.attendance+'%'} {row.attendance!=null && row.flag}</span>
      <ChevronDown size={16}/></summary>
    <div className="db-more">
      {row.attendance==null?'Attendance pending':(row.planner||[]).map(p=>
        <p key={p.target}>{p.target===75?'Above ':''}{p.target}% target · {p.need?'Attend the next '+p.need+' classes':'Can miss '+p.miss+' more'}</p>)}
      {row.approved ? <p>Condonation approved</p> : (row.request || sent) ? <p role="status">Condonation request submitted</p> :
        row.flag==='Warning' && row.attendance!=null && <form onSubmit={request}>
          <input name="reason" required minLength={3} maxLength={500} aria-label="Medical reason" placeholder="Medical reason or certificate reference"/>
          <button disabled={busy}>{busy?'Sending…':'Request medical condonation from HOD'}</button>
        </form>}
      {message && <p role="alert">{message}</p>}
    </div>
  </details>;
}

export default function Dashboard() {
  return <DashboardPage load={getDashboardSummary}>{(d,extra)=>{
    const s=d.student;
    const unpaid=d.fee_status==='UNASSIGNED';
    const notices=d.recent_notices || [];
    return <>
      <Heading title={s.full_name} detail={[s.enrollment_number,s.branch,'Semester '+s.current_semester,'Section '+s.section].filter(Boolean).join(' · ')}/>
      <Metrics items={[
        [CheckCircle2,'Attendance',d.total_classes && d.overall_attendance_percentage!=null?d.overall_attendance_percentage+'%':'—',d.total_classes?d.present_classes+' of '+d.total_classes+' attended':'No classes recorded','/attendance'],
        [Wallet,'Semester fees',unpaid?'Unassigned':d.fee_status==='PAID'?'Paid':money(d.fee_due_amount),[unpaid?'Awaiting fee structure':d.fee_status==='PAID'?'No balance due':'Balance due',d.previous_due>0?'Other terms '+money(d.previous_due):''].filter(Boolean).join(' · '),'/fees'],
        [Briefcase,'Placements',d.upcoming_placements_count,'Upcoming drives','/placement'],
        [Mail,'Messages',d.unread_messages_count,'Unread messages','/messages']
      ]}/>
      <div className="db-grid">
        <div className="db-stack">
          <Panel title="Today’s classes" action={<Link to="/timetable">Full timetable →</Link>}>{extra.status || <ClassList items={extra.data.today}/>}</Panel>
          <Panel title="Subject progress" action={<Link to="/marks">Internal marks →</Link>}>
            <div className="db-strip">CGPA <b>{s.cgpa??'—'} / 10</b> · Active backlogs <b>{s.backlogs??'—'}</b></div>
            {extra.data?.rows?.length ? extra.data.rows.map(r=><Subject key={r.id} row={r} refresh={extra.reload}/>) : <Empty>{extra.status?'Waiting for subject records.':'No subject records yet.'}</Empty>}
          </Panel>
        </div>
        <div className="db-stack">
          <Actions items={[[ClipboardList,'Subject attendance','/attendance'],[BookOpen,'Internal marks','/marks'],[Folder,'Study materials','/materials'],[FileCheck,'Digital NOC','/noc']]}/>
          <Panel title="Notices">{notices.length ? notices.map(n=><details className="db-note" key={n.id}><summary><small>{n.category} · {n.posted_date}</small><strong>{n.title}</strong><ChevronDown size={15}/></summary><p>{n.content}</p><small>Issued by {n.posted_by}</small></details>):<Empty>No recent notices.</Empty>}</Panel>
        </div>
      </div>
    </>;
  }}</DashboardPage>;
}
