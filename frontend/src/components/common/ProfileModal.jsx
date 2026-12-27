import React, { useState, useEffect } from 'react';
import {
  X,
  Mail,
  Phone,
  BookOpen,
  Layers,
  Calendar,
  Award,
  Check,
  Copy,
  KeyRound,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  AlertCircle
} from 'lucide-react';
import { getUserInitials, getUserDisplayName, getUserAccountLabel } from '../../utils/userUtils';
import { getStudentProfile } from '../../services/erpService';
import { getCurrentUser, changePassword } from '../../services/authService';
import PasswordInput from './PasswordInput';

export default function ProfileModal({ isOpen, onClose, user }) {
  const [copiedField, setCopiedField] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(false);

  // Change Password State
  const [showPasswordChange, setShowPasswordChange] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [pwLoading, setPwLoading] = useState(false);
  const [pwError, setPwError] = useState('');
  const [pwSuccess, setPwSuccess] = useState('');

  useEffect(() => {
    if (isOpen) {
      loadLiveProfile();
    }
  }, [isOpen]);

  const loadLiveProfile = async () => {
    setLoading(true);
    try {
      if (user?.role === 'STUDENT') {
        const data = await getStudentProfile();
        if (data) {
          setProfile(data);
        }
      } else {
        const meData = await getCurrentUser();
        if (meData) {
          setProfile(meData);
        }
      }
    } catch (err) {
      console.warn('Could not fetch live profile:', err);
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen || !user) return null;

  const handleCopy = (text, fieldName) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedField(fieldName);
    setTimeout(() => setCopiedField(null), 2000);
  };

  const isStudent = user.role === 'STUDENT';
  const isFaculty = user.role === 'FACULTY';

  const effectiveData = profile || user;

  const initials = getUserInitials(effectiveData);
  const displayName = effectiveData.full_name || getUserDisplayName(effectiveData);
  
  const currentSem = effectiveData.current_semester ?? effectiveData.semester ?? user.current_semester ?? user.semester ?? 1;
  const yearNumber = Math.ceil(currentSem / 2);
  
  const branchName = effectiveData.branch || user.branch || 'Engineering';
  const branchShort = branchName.includes('(') ? branchName.split('(')[0].trim() : (branchName.toLowerCase().includes('computer') ? 'CSE' : branchName);
  const accountLabel = isStudent ? `Student • ${branchShort} (Year ${yearNumber})` : getUserAccountLabel(effectiveData);

  const collegeId = effectiveData.college_id || user.college_id || (effectiveData.id ? `NMAM26${String(effectiveData.id).padStart(4, '0')}` : 'NMAM260001');
  const rollNumber = effectiveData.enrollment_number || effectiveData.roll_number || user.enrollment_number || user.roll_number || user.identifier || user.username;
  const email = effectiveData.email || user.email || 'N/A';
  const phone = effectiveData.phone || user.phone;
  const section = effectiveData.section ? `Section ${effectiveData.section}` : (user.section ? `Section ${user.section}` : 'Section A');
  const semesterStr = `Semester ${currentSem}`;
  const academicYear = `Year ${yearNumber} (B.Tech)`;

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwError('');
    setPwSuccess('');

    if (newPassword !== confirmNewPassword) {
      setPwError('New passwords do not match.');
      return;
    }
    if (newPassword.length < 6) {
      setPwError('New password must be at least 6 characters.');
      return;
    }

    setPwLoading(true);
    try {
      const res = await changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPwSuccess(res?.message || 'Password updated successfully.');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
      setTimeout(() => {
        setShowPasswordChange(false);
        setPwSuccess('');
      }, 2500);
    } catch (err) {
      setPwError(err.response?.data?.detail || 'Failed to change password. Please verify your current password.');
    } finally {
      setPwLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-xs animate-fade-in">
      <div 
        className="bg-white w-full max-w-md rounded-2xl shadow-xl border border-slate-200 overflow-hidden text-slate-900 animate-scale-in"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Editorial Profile Header */}
        <div className="bg-[#0A0D14] p-6 text-white relative">
          <button
            onClick={onClose}
            className="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
            aria-label="Close profile"
          >
            <X className="w-4 h-4" />
          </button>

          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-xl bg-white/10 text-white flex items-center justify-center text-xl font-bold shrink-0 tracking-wide border border-white/10">
              {initials}
            </div>

            <div className="min-w-0 flex-1">
              <span className="text-[11px] font-medium tracking-wider uppercase text-slate-400 block mb-1">
                {user.role} profile
              </span>
              <h3 className="text-base font-bold truncate leading-tight">{displayName}</h3>
              <p className="text-xs text-slate-300 truncate mt-0.5">{accountLabel}</p>
            </div>
          </div>
        </div>

        {/* Profile Content Body */}
        <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          {/* Key ID Cards */}
          <div className="grid grid-cols-2 gap-3">
            {/* College ID */}
            <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-200/70">
              <div className="flex items-center justify-between text-slate-500 mb-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider">College ID</span>
                <button
                  onClick={() => handleCopy(collegeId, 'college_id')}
                  title="Copy college ID"
                  className="text-slate-400 hover:text-slate-900 transition"
                >
                  {copiedField === 'college_id' ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
              </div>
              <p className="font-mono font-bold text-xs sm:text-sm text-slate-900">
                {collegeId}
              </p>
            </div>

            {/* University Roll No / Employee ID */}
            <div className="bg-slate-50 p-3.5 rounded-xl border border-slate-200/70">
              <div className="flex items-center justify-between text-slate-500 mb-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider">
                  {isStudent ? 'Roll number' : 'Employee ID'}
                </span>
                <button
                  onClick={() => handleCopy(rollNumber, 'roll_number')}
                  title="Copy identifier"
                  className="text-slate-400 hover:text-slate-900 transition"
                >
                  {copiedField === 'roll_number' ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
              </div>
              <p className="font-mono font-bold text-xs sm:text-sm text-slate-900 truncate">
                {rollNumber}
              </p>
            </div>
          </div>

          {/* Details Table */}
          <div className="bg-slate-50 rounded-xl border border-slate-200/70 divide-y divide-slate-200/70">
            {/* Email */}
            <div className="p-3.5 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 text-slate-500">
                <Mail className="w-3.5 h-3.5 shrink-0" />
                <span className="text-xs font-medium">Email</span>
              </div>
              <span className="text-xs font-semibold text-slate-900 truncate max-w-[200px]" title={email}>
                {email}
              </span>
            </div>

            {/* Phone */}
            {phone && (
              <div className="p-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 text-slate-500">
                  <Phone className="w-3.5 h-3.5 shrink-0" />
                  <span className="text-xs font-medium">Phone number</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-slate-900 font-mono">
                    {phone}
                  </span>
                  <button
                    onClick={() => handleCopy(phone, 'phone')}
                    title="Copy phone"
                    className="text-slate-400 hover:text-slate-900 transition"
                  >
                    {copiedField === 'phone' ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>
            )}

            {/* Branch / Department */}
            <div className="p-3.5 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 text-slate-500">
                <BookOpen className="w-3.5 h-3.5 shrink-0" />
                <span className="text-xs font-medium">{isStudent ? 'Department' : 'Department'}</span>
              </div>
              <span className="text-xs font-semibold text-slate-900 text-right">
                {branchName}
              </span>
            </div>

            {isStudent && (
              <>
                <div className="p-3.5 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 text-slate-500">
                    <Layers className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-medium">Section</span>
                  </div>
                  <span className="text-xs font-semibold text-slate-900">
                    {section}
                  </span>
                </div>

                <div className="p-3.5 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 text-slate-500">
                    <Calendar className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-medium">Current semester</span>
                  </div>
                  <span className="text-xs font-semibold text-slate-900">
                    {semesterStr}
                  </span>
                </div>

                <div className="p-3.5 flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 text-slate-500">
                    <Award className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-medium">Academic stage</span>
                  </div>
                  <span className="text-xs font-semibold text-slate-900">
                    {academicYear}
                  </span>
                </div>
              </>
            )}

            {isFaculty && (
              <div className="p-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 text-slate-500">
                  <Award className="w-3.5 h-3.5 shrink-0" />
                  <span className="text-xs font-medium">Designation</span>
                </div>
                <span className="text-xs font-semibold text-slate-900">
                  {effectiveData.designation || 'Professor'}
                </span>
              </div>
            )}
          </div>

          {/* Change Password Collapsible Section */}
          <div className="border border-slate-200/80 rounded-xl overflow-hidden bg-slate-50/50">
            <button
              type="button"
              onClick={() => {
                setShowPasswordChange(!showPasswordChange);
                setPwError('');
                setPwSuccess('');
              }}
              className="w-full p-3.5 flex items-center justify-between text-left hover:bg-slate-100/70 transition"
            >
              <div className="flex items-center gap-2.5 text-slate-800">
                <KeyRound className="w-4 h-4 text-slate-600" />
                <span className="text-xs font-semibold">Change account password</span>
              </div>
              {showPasswordChange ? (
                <ChevronUp className="w-4 h-4 text-slate-500" />
              ) : (
                <ChevronDown className="w-4 h-4 text-slate-500" />
              )}
            </button>

            {showPasswordChange && (
              <form onSubmit={handleChangePassword} className="p-3.5 pt-1 space-y-3 border-t border-slate-200/70 animate-slide-down">
                {pwError && (
                  <div className="p-2.5 bg-rose-50 border border-rose-200 rounded-lg text-rose-700 text-xs flex items-center gap-2">
                    <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                    <span>{pwError}</span>
                  </div>
                )}
                {pwSuccess && (
                  <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-700 text-xs flex items-center gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    <span>{pwSuccess}</span>
                  </div>
                )}

                <div>
                  <label className="block text-[11px] font-medium text-slate-600 mb-1">Current password</label>
                  <PasswordInput
                    theme="light"
                    required
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    placeholder="Enter current password"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">New password</label>
                    <PasswordInput
                      theme="light"
                      required
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="At least 6 characters"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">Confirm new password</label>
                    <PasswordInput
                      theme="light"
                      required
                      value={confirmNewPassword}
                      onChange={(e) => setConfirmNewPassword(e.target.value)}
                      placeholder="Re-enter new password"
                    />
                  </div>
                </div>

                <div className="flex justify-end pt-1">
                  <button
                    type="submit"
                    disabled={pwLoading}
                    className="px-3.5 py-2 bg-slate-900 text-white font-medium text-xs rounded-lg hover:bg-slate-800 disabled:opacity-50 transition btn-interactive"
                  >
                    {pwLoading ? 'Updating password...' : 'Update password'}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="p-4 bg-slate-50 border-t border-slate-200/70 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-900 text-white font-medium text-xs rounded-lg hover:bg-slate-800 transition btn-interactive"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
