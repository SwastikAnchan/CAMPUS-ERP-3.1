import { errorMessage } from '../services/api';
import React, { useEffect, useState } from 'react';
import PageContainer from '../components/layout/PageContainer';
import Card from '../components/common/Card';
import LoadingSpinner from '../components/common/LoadingSpinner';
import { uploadMaterialFile, getFacultyClasses } from '../services/erpService';
import {
  Upload, CheckCircle2, Link2, FileText,
  Paperclip, X, AlertCircle
} from 'lucide-react';

export default function FacultyUploadMaterial() {
  const [classes, setClasses] = useState([]);
  const [classIndex, setClassIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState('FILE');

  // Form State
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [materialType, setMaterialType] = useState('NOTE');
  const [dueDate, setDueDate] = useState('');
  const [externalLink, setExternalLink] = useState('');

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [feedback, setFeedback] = useState(null);

  useEffect(() => {
    getFacultyClasses()
      .then(setClasses)
      .catch(error => setFeedback({ type: 'error', message: errorMessage(error, 'Could not load your classes.') }))
      .finally(() => setLoading(false));
  }, []);

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleRemoveFile = () => {
    setSelectedFile(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cohort = classes[classIndex];
    if (!cohort) {
      setFeedback({ type: 'error', message: 'Select an assigned class.' });
      return;
    }
    if (mode === 'FILE' && !selectedFile) {
      setFeedback({ type: 'error', message: 'Please select a file to upload.' });
      return;
    }
    if (mode === 'LINK' && !externalLink) {
      setFeedback({ type: 'error', message: 'Please specify an external URL.' });
      return;
    }

    setUploading(true);
    setFeedback(null);

    try {
      const formData = new FormData();
      formData.append('title', title);
      formData.append('subject_code', cohort.subject_code);
      formData.append('subject_name', cohort.subject_name);
      formData.append('material_type', materialType);
      if (description) formData.append('description', description);
      formData.append('target_year', cohort.year);
      formData.append('semester_number', cohort.semester);
      formData.append('target_branch', cohort.branch);
      formData.append('target_section', cohort.section);
      if (dueDate) formData.append('due_date', dueDate);
      if (mode === 'LINK' && externalLink) formData.append('external_link', externalLink);
      if (mode === 'FILE' && selectedFile) formData.append('file', selectedFile);

      const res = await uploadMaterialFile(formData);
      setFeedback({
        type: 'success',
        message: `${res.message || 'Material uploaded successfully.'} Published to Student Repository.`
      });

      setTitle('');
      setDescription('');
      setSelectedFile(null);
      setExternalLink('');
      setDueDate('');
    } catch (err) {
      setFeedback({
        type: 'error',
        message: errorMessage(err, 'Failed to upload material.')
      });
    } finally {
      setUploading(false);
    }
  };

  if (loading) return <PageContainer><LoadingSpinner message="Retrieving upload interface..." /></PageContainer>;

  return (
    <PageContainer>
      {/* Editorial Header */}
      <div className="bg-[#0A0D14] text-white rounded-2xl p-6 sm:p-8 border border-slate-800 space-y-2">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-400">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          <span>Curricular Distribution</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Upload Academic Materials
        </h1>
        <p className="text-xs text-slate-400">
          Publish lecture slides, reference documentation, and homework problem sheets to student cohorts
        </p>
      </div>

      <Card
        title="Resource Details & Target Cohort"
        subtitle="Configure target branches and upload materials in PDF or web reference formats"
      >
        {feedback && (
          <div className={`mb-5 p-3.5 rounded-lg text-xs flex items-center space-x-2.5 border transition ${
            feedback.type === 'success'
              ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
              : 'bg-rose-50 text-rose-900 border-rose-200'
          }`}>
            {feedback.type === 'success' ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            ) : (
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
            )}
            <span>{feedback.message}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5 text-xs font-medium">
          {/* Row 1: Title & Subject */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Resource Title *</label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. CS701 — Lecture 12: Neural Network Architectures"
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:bg-white focus:outline-none focus:border-slate-400 transition"
              />
            </div>

            <label className="space-y-1">
              <span className="text-slate-700">Assigned class</span>
              <select value={classIndex} onChange={event => setClassIndex(Number(event.target.value))}
                required className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
                {!classes.length && <option value="">No classes assigned</option>}
                {classes.map((item, index) => (
                  <option key={`${item.subject_id}/${item.branch}/${item.semester}/${item.section}`} value={index}>
                    {item.subject_name} · {item.branch} · Sem {item.semester} · Section {item.section}
                  </option>
                ))}
              </select>
            </label>
          </div>

          {/* Classification & Due Date */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-slate-700 mb-1.5">Resource Classification</label>
              <select
                value={materialType}
                onChange={(e) => setMaterialType(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-slate-400"
              >
                <option value="NOTE">Lecture Notes & Slides</option>
                <option value="PYQ">Previous Year Questions (PYQs)</option>
                <option value="ASSIGNMENT">Assignment / Problem Set</option>
                <option value="CONTEST_PREP">Problem Sheet</option>
                <option value="REFERENCE_LINK">Reference Documentation</option>
                <option value="ANNOUNCEMENT">Curricular Announcement</option>
              </select>
            </div>

            <div>
              <label className="block text-slate-700 mb-1.5">Submission Deadline (Optional)</label>
              <input
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-slate-400"
              />
            </div>
          </div>

          {/* FILE OR LINK PICKER */}
          <div>
            <label className="block text-slate-700 mb-1.5">Resource Format</label>
            <div className="flex space-x-2 mb-3">
              <button
                type="button"
                onClick={() => setMode('FILE')}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border transition text-xs font-medium ${
                  mode === 'FILE'
                    ? 'bg-[#0A0D14] text-white border-slate-900'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                <Paperclip className="w-3.5 h-3.5" />
                <span>Upload PDF</span>
              </button>

              <button
                type="button"
                onClick={() => setMode('LINK')}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border transition text-xs font-medium ${
                  mode === 'LINK'
                    ? 'bg-[#0A0D14] text-white border-slate-900'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                <Link2 className="w-3.5 h-3.5" />
                <span>External Link (Google Drive, GitHub)</span>
              </button>
            </div>

            {mode === 'FILE' ? (
              <div className="p-5 bg-slate-50 border border-dashed border-slate-300 rounded-xl hover:border-slate-400 transition text-center">
                <input
                  type="file"
                  id="material-file-upload"
                  onChange={handleFileChange}
                  accept=".pdf,application/pdf"
                  className="hidden"
                />

                {selectedFile ? (
                  <div className="flex items-center justify-between p-3 bg-white border border-slate-200 rounded-lg shadow-xs">
                    <div className="flex items-center space-x-2.5 text-left">
                      <FileText className="w-5 h-5 text-slate-700 shrink-0" />
                      <div>
                        <p className="font-semibold text-slate-900 text-xs">{selectedFile.name}</p>
                        <p className="text-[10px] text-slate-400">{(selectedFile.size / 1024 / 1024).toFixed(2)} MB</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={handleRemoveFile}
                      className="p-1 text-slate-400 hover:text-rose-600 rounded-md transition"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ) : (
                  <label htmlFor="material-file-upload" className="cursor-pointer block py-3">
                    <Upload className="w-6 h-6 text-slate-400 mx-auto mb-1.5" />
                    <p className="text-xs font-medium text-slate-800">
                      Select document from your workstation
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      PDF up to 10 MB
                    </p>
                  </label>
                )}
              </div>
            ) : (
              <div>
                <label className="block text-slate-600 mb-1">External Resource URL *</label>
                <input
                  type="url"
                  required={mode === 'LINK'}
                  value={externalLink}
                  onChange={(e) => setExternalLink(e.target.value)}
                  placeholder="https://drive.google.com/... or https://github.com/..."
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-slate-400 font-mono text-xs"
                />
              </div>
            )}
          </div>

          <div>
            <label className="block text-slate-700 mb-1.5">Description & Student Instructions</label>
            <textarea
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Outline chapter scope, problem breakdown or submission instructions..."
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:border-slate-400 text-xs"
            />
          </div>

          <button
            type="submit"
            disabled={uploading || !classes.length}
            className="px-5 py-2.5 bg-[#0A0D14] hover:bg-slate-800 text-white font-medium rounded-lg transition disabled:opacity-50 flex items-center space-x-2 text-xs"
          >
            <Upload className="w-3.5 h-3.5" />
            <span>{uploading ? 'Publishing...' : 'Publish to Student Hub'}</span>
          </button>
        </form>
      </Card>
    </PageContainer>
  );
}
