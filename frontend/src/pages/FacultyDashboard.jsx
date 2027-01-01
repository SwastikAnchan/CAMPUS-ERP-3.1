import React from 'react';
import { Link } from 'react-router-dom';
import { Users, BookOpen, Folder, Clock, ClipboardList, GraduationCap, Library, Files } from 'lucide-react';
import { getFacultyDashboard } from '../services/erpService';
import { DashboardPage, Heading, Metrics, Panel, ClassList, Actions, Empty, FilterList } from './DashboardUI';

export default function FacultyDashboard() {
  return <DashboardPage load={getFacultyDashboard}>{(d,extra)=>{
    const classes=d.today_classes||[];
    const courses=d.assigned_subjects||[];
    const pending=classes.filter(c=>c.pending).length;
    return <>
      <Heading title={d.faculty_name || 'Faculty'} detail={[d.employee_id,d.designation,d.department].filter(Boolean).join(' · ')}/>
      <Metrics items={[
        [Clock,'Classes today',classes.length,pending?pending+' awaiting attendance':'No attendance pending','/timetable'],
        [BookOpen,'Courses',courses.length,'Assigned subjects','/faculty/classes'],
        [Users,'Students',d.total_students,'Across your classes','/faculty/classes'],
        [Folder,'Materials',d.total_materials_uploaded,'Files uploaded','/faculty/materials']
      ]}/>
      <div className="db-grid">
        <div className="db-stack">
          <Panel title="Today’s classes" action={<Link to="/timetable">Full timetable →</Link>}><ClassList items={classes} faculty/></Panel>
          <Panel title="Assigned courses" action={<Link to="/faculty/classes">My classes →</Link>}>
            {courses.length ? courses.map(s=><div key={s.id} className="db-row"><div><small>{s.code}</small><strong>{s.name}</strong></div>
              <span>{s.credits==null?'Credits pending':s.credits+' credit'+(s.credits===1?'':'s')}</span></div>) : <Empty>No courses assigned yet.</Empty>}
          </Panel>
        </div>
        <div className="db-stack">
          <Actions items={[[ClipboardList,'Mark attendance','/faculty/attendance'],[GraduationCap,'Enter CIE marks','/faculty/marks'],[Library,'My classes','/faculty/classes'],[Files,'Upload materials','/faculty/materials']]}/>
          <Panel title="Low attendance" action={extra.data?.low?.length??''}>
            {extra.status || <FilterList items={extra.data.low} label="Search USN or course" empty="No attendance warnings."/>}
          </Panel>
        </div>
      </div>
    </>;
  }}</DashboardPage>;
}
