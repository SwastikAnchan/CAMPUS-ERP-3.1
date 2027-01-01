import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, ChevronRight, CalendarDays } from 'lucide-react';
import api, { errorMessage } from '../services/api';
import './Dashboards.css';

export const money = value => value == null ? '—' : '₹' + Number(value).toLocaleString('en-IN');
const overview = () => api.get('/exams/overview').then(res => res.data);

function useResource(fetcher) {
  const [state, update] = useState({});
  const [version, reload] = useState(0);
  useEffect(() => {
    let current = true;
    fetcher().then(data => {
      if (!data) throw new Error('No records');
      if (current) update({ data });
    }).catch(err => {
      if (current) update({ error: errorMessage(err, 'Could not load these records.') });
    });
    return () => { current = false; };
  }, [fetcher, version]);
  const retry = () => { update({}); reload(n => n+1); };
  const status = state.error
    ? <div className="db-empty" role="alert">{state.error} <button type="button" onClick={retry}>Try again</button></div>
    : !state.data ? <div role="status" className="db-empty">Loading…</div> : null;
  return { data: state.data, status, reload: () => reload(n=>n+1) };
}

export function DashboardPage({ load, children }) {
  const core = useResource(load);
  const extra = useResource(overview);
  return <div className="campus-db">{core.status || children(core.data, extra)}</div>;
}

export function Heading({ title, detail }) {
  const today = new Date().toLocaleDateString('en-IN',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
  return <div className="db-head"><div><h1>{title}</h1><p>{detail}</p></div>
    <span><CalendarDays size={16}/>{today}</span></div>;
}

export function Metrics({ items }) {
  return <div className="db-metrics">{items.map(([Icon,label,value,detail,to]) => {
    const contents = <><div className="db-label"><Icon size={16}/>{label}{to && <ArrowUpRight size={15}/>}</div>
      <b>{value ?? '—'}</b>{detail && <small>{detail}</small>}</>;
    return to ? <Link key={label} to={to}>{contents}</Link> : <div key={label}>{contents}</div>;
  })}</div>;
}

export function Panel({ title, action, children }) {
  return <div className="db-panel"><div className="db-title"><h2>{title}</h2>{action}</div>{children}</div>;
}

export function Actions({ items }) {
  return <Panel title="Quick actions">{items.map(([Icon,title,to]) =>
    <Link key={to} className="db-action" to={to}><Icon size={17}/>{title}<ChevronRight size={16}/></Link>)}</Panel>;
}

export function Empty({children}) { return <p className="db-empty">{children}</p>; }

export function ClassList({ items=[], faculty=false }) {
  if(!items.length) return <Empty>No classes scheduled today.</Empty>;
  return items.map((item,index) => {
    const [time, subject, room] = faculty ? [item.start+' – '+item.end,item.subject,item.room] : item.split(' · ');
    const {subject_id, period, section, branch, semester} = faculty ? item : {};
    return <div key={index} className="db-class">
      <span className="db-time">{time}</span>
      <div><strong>{subject || item}</strong><small>{faculty && 'Sem '+semester+' · Section '+section+' · '}{room && room!=='None' ? (/^\d+$/.test(room) ? 'Room '+room : room) : 'Room pending'}</small></div>
      {faculty && <Link to={'/faculty/attendance?'+new URLSearchParams({subject_id,period,section,branch,semester})}>
        {item.size===0?'No students':item.pending?'Mark attendance':'Review attendance'}
        {item.size>0 && <small>{item.marked} of {item.size} marked</small>}</Link>}
    </div>;
  });
}

export function FilterList({ items=[], empty, label }) {
  const [search,setSearch] = useState('');
  const filtered = items.filter(s=>s.toLowerCase().includes(search.toLowerCase().trim()));
  if(!items.length) return <Empty>{empty}</Empty>;
  return <><div className="db-search"><input type="search" aria-label={label} placeholder={label} value={search} onChange={e=>setSearch(e.target.value)}/></div>
    <div className="db-list">{filtered.map((line,i)=><p key={i}>{line}</p>)}{!filtered.length && <Empty>No matches found.</Empty>}</div></>;
}
