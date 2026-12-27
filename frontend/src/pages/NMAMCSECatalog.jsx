import React, { useEffect, useState } from 'react';
import Card from '../components/common/Card';
import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import api, { errorMessage } from '../services/api';

const selectStyle = 'rounded border border-slate-300 bg-white p-2 text-sm';
const emptyPage = {};
const views = [
  ['scheme', 'Semester courses'],
  ['PEC', 'Professional electives'],
  ['OEC', 'Open electives'],
  ['faculty', 'Faculty directory'],
];

export default function NMAMCSECatalog() {
  const [data, setData] = useState(null);
  const [view, setView] = useState('scheme');
  const [semester, setSemester] = useState(1);
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState('');
  const faculty = view === 'faculty';
  useEffect(() => {
    let live = true;
    setData(null);
    setError('');
    const params = faculty ? {collection:'faculty'} : {collection:'courses',
      scheme:view==='scheme'?semester:view};
    firstPage('/campus/nmam-cse', params).then(result => {if(live)setData(result)})
      .catch(problem => {if(live)setError(errorMessage(problem, 'Could not load the CSE catalog.'))});
    return () => {live=false};
  },[view,semester]);
  const list=useListPage(data || emptyPage);

  async function openProfile(id) {
    try {
      const response = await api.get(`/campus/nmam-cse/faculty/${id}`);
      setProfile(response.data);
    } catch (problem) {
      setError(errorMessage(problem, 'Could not load the faculty profile.'));
    }
  }

  return <>
    <Card title="NMAMIT Computer Science & Engineering" subtitle="2024–28 teaching scheme and published faculty directory">
      <div className="mb-4 flex flex-wrap gap-3">
        <label className="grid gap-1 text-sm">Show
          <select className={selectStyle} value={view} onChange={event => {
            setView(event.target.value);
            setProfile(null);
            list.filter('');
          }}>
            {views.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
          </select>
        </label>
        {view === 'scheme' && <label className="grid gap-1 text-sm">Semester
          <select className={selectStyle} value={semester} onChange={event => {
            setSemester(Number(event.target.value));
            list.filter('');
          }}>
            {Array.from({ length: 7 }, (_, index) => index + 1).map(number =>
              <option key={number} value={number}>{number}</option>)}
          </select>
        </label>}
      </div>
      {error && <p role="alert" className="mb-3 text-rose-700">{error}</p>}
      {!data && !error && <p role="status">Loading catalog…</p>}
      {data && <>
        <ListControls list={list} label={faculty ? 'Search faculty' : 'Search courses'} />
        {!list.items.length && <p className="text-sm">No matching records.</p>}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50"><tr>
              {(faculty ? ['Name', 'Designation', 'Professional email', 'Profile'] :
                ['Course code', 'Course', 'Type', 'Details']).map(label => <th className="p-2" key={label}>{label}</th>)}
            </tr></thead>
            <tbody>
              {list.items.map(row => faculty ? <tr className="border-t border-slate-100" key={row.id}>
                <td className="p-2">{row.name}</td><td className="p-2">{row.designation}</td>
                <td className="p-2">{row.email}</td>
                <td className="p-2"><button className="underline" onClick={() => openProfile(row.id)}>View profile</button></td>
              </tr> : <tr className="border-t border-slate-100" key={row.id}>
                <td className="p-2">{row.code || 'Choice / uncoded'}</td><td className="p-2">{row.title}</td>
                <td className="p-2">{row.group ? `${row.category} · Group ${row.group}` : row.category}</td>
                <td className="p-2">
                  {row.academic_year && <span>{row.academic_year} · {row.credits ?? '—'} credits · </span>}
                  PDF p. {row.pdf_page}
                  {(row.notes || row.eligibility_notes?.length > 0) && <p className="mt-1 text-slate-600">
                    {row.notes || row.eligibility_notes.join(' ')}
                  </p>}
                </td>
              </tr>)}
            </tbody>
          </table>
        </div>
      </>}
    </Card>
    {profile && <Card title={profile.name} subtitle={profile.designation} action={
      <button className="underline text-sm" onClick={() => setProfile(null)}>Close</button>
    }>
      <p className="mb-2 text-sm">{profile.email}{profile.joining_date && ` · Joined ${profile.joining_date}`}</p>
      <a className="text-sm underline" href={profile.profile_url} target="_blank" rel="noreferrer">Official department page</a>
      {Object.entries(profile.sections).map(([heading, value]) => <details className="border-t border-slate-100 py-2 text-sm" key={heading}>
        <summary className="cursor-pointer font-medium">{heading}</summary>
        <ul className="list-disc pl-5 mt-2 space-y-1">{value.entries.map((entry, index) => <li key={index}>{entry}</li>)}</ul>
        {value.links.map(link => <a className="break-all underline block" key={link} href={link}
          target="_blank" rel="noreferrer">{link}</a>)}
      </details>)}
    </Card>}
  </>;
}
