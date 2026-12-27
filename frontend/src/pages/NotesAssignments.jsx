import ListControls, { firstPage, useListPage } from '../components/common/ListControls';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { getAcademicMaterials, downloadAcademicMaterial } from '../services/erpService';
import { useAuth } from '../context/AuthContext';
import {
  BookMarked, Download, ExternalLink, FileText, Calendar,
  User, Search, Code, Compass, Megaphone
} from 'lucide-react';

const CATEGORIES = [
  { id: 'ALL', label: 'All Resources' },
  { id: 'NOTE', label: 'Lecture Notes' },
  { id: 'PYQ', label: 'Question Papers (PYQ)' },
  { id: 'ASSIGNMENT', label: 'Assignments' },
  { id: 'CONTEST_PREP', label: 'Problem Sets' },
  { id: 'REFERENCE_LINK', label: 'References' },
  { id: 'ANNOUNCEMENT', label: 'Notices' },
];

export default function NotesAssignments() {
  const { user } = useAuth();
  const [materials, setMaterials] = useState([]);
  const list = useListPage(materials);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedYear, setSelectedYear] = useState('');

  const fetchMaterials = () => {
    setLoading(true);
    setError('');
    const params = {};
    if (selectedYear) params.year = parseInt(selectedYear);
    if (filter !== 'ALL') params.material_type = filter;
    if (searchQuery) params.search = searchQuery;

    firstPage('/academic-materials', params)
      .then(setMaterials)
      .catch(() => setError('Could not load academic materials.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchMaterials();
  }, [filter, selectedYear]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    fetchMaterials();
  };

  const handleDownload = async (material) => {
    try {
      const blob = await downloadAcademicMaterial(material.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${material.title}.pdf`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setError('Could not download this file.');
    }
  };

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-3">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Curricular Repository</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Academic Knowledge & Study Hub
        </h1>
        <p className="text-xs text-slate-400 max-w-xl">
          Curated course syllabi, past examinations, technical problem sets, and faculty lecture archives.
        </p>
      </div>

      <Card
        title="Study Materials Repository"
        subtitle="Search and filter class resources published for your academic department"
      >
        {/* Search & Year Selector */}
        <div className="flex flex-col md:flex-row gap-3 mb-6">
          <form onSubmit={handleSearchSubmit} className="flex-1 relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by subject code, topic or keywords..."
              className="w-full pl-10 pr-24 py-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs font-medium focus:bg-white focus:border-slate-400 focus:outline-none transition"
            />
            <button
              type="submit"
              className="absolute right-1.5 top-1.5 px-3 py-1.5 bg-[#0A0D14] hover:bg-slate-800 text-white rounded-md text-xs font-medium transition"
            >
              Search
            </button>
          </form>

          <div className="flex items-center space-x-2">
            <span className="text-xs font-medium text-slate-500">Year:</span>
            <select
              value={selectedYear}
              onChange={(e) => setSelectedYear(e.target.value)}
              className="px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg text-xs font-medium text-slate-700 focus:outline-none cursor-pointer"
            >
              <option value="">All Cohorts</option>
              <option value="1">1st Year</option>
              <option value="2">2nd Year</option>
              <option value="3">3rd Year</option>
              <option value="4">4th Year</option>
            </select>
          </div>
        </div>

        {/* Category Tabs */}
        <div className="flex flex-wrap gap-1.5 mb-6 text-xs">
          {CATEGORIES.map(cat => {
            const active = filter === cat.id;
            return (
              <button
                key={cat.id}
                onClick={() => setFilter(cat.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                  active
                    ? 'bg-[#0A0D14] text-white shadow-xs'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {cat.label}
              </button>
            );
          })}
        </div>

        {error && <p role="alert" className="mb-3 text-xs text-rose-700">{error}</p>}
        {loading ? (
          <LoadingSpinner message="Filtering academic resources..." />
        ) : materials.total === 0 ? (
          <div className="text-center py-12 bg-slate-50 rounded-xl border border-slate-100">
            <BookMarked className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p className="text-xs font-medium text-slate-700">No study materials found for this filter</p>
            <p className="text-[11px] text-slate-400 mt-0.5">Select a different category or clear the search criteria</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="col-span-full"><ListControls list={list} /></div>
        {list.items.map((m) => {
              const resourceUrl = [m.external_link, m.file_path].find(url => /^https?:\/\//i.test(url || ''));
              const hasFile = m.file_path?.startsWith('/uploads/');
              return (
                <div
                  key={m.id}
                  className="p-5 rounded-xl border border-slate-200 bg-white hover:border-slate-300 transition duration-150 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500 mb-2">
                      <span className="font-semibold text-slate-700 uppercase tracking-wider text-[10px]">
                        {m.material_type.replace('_', ' ')}
                      </span>
                      <span>
                        {m.target_year ? `Year ${m.target_year}` : 'All Cohorts'}
                        {m.target_section ? ` &bull; Sec ${m.target_section}` : ''}
                      </span>
                    </div>

                    <h3 className="text-sm font-semibold text-slate-900 leading-snug mb-1">
                      {m.title}
                    </h3>
                    <p className="text-xs font-mono text-slate-600 mb-2">
                      {m.subject_code} &bull; {m.subject_name}
                    </p>

                    {m.description && (
                      <p className="text-xs text-slate-600 mb-4 line-clamp-2 leading-relaxed bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                        {m.description}
                      </p>
                    )}
                  </div>

                  <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                    <span className="truncate max-w-[160px]">{m.uploaded_by_name}</span>

                    <div className="flex flex-wrap gap-2">
                      {resourceUrl && (
                        <a href={resourceUrl} target="_blank" rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 rounded-lg">
                          <ExternalLink className="w-3.5 h-3.5" /> Open resource
                        </a>
                      )}
                      {hasFile && (
                        <button type="button" onClick={() => handleDownload(m)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-900 text-white rounded-lg">
                          <Download className="w-3.5 h-3.5" /> Download PDF
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </PageContainer>
  );
}
