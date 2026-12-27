import { errorMessage } from '../../services/api';
import React, { useState } from 'react';
import { X, CheckCircle2, AlertCircle, ArrowRight, ArrowLeft, KeyRound } from 'lucide-react';
import CaptchaWidget from './CaptchaWidget';
import PasswordInput from './PasswordInput';
import { forgotPassword, resetPassword } from '../../services/authService';

export default function ForgotPasswordModal({ isOpen, onClose, onPasswordResetSuccess }) {
  const [step, setStep] = useState(1); // 1: Choose Channel & Enter Dest | 2: Enter Code & New Password | 3: Success
  const [destination, setDestination] = useState('');
  const [captchaId, setCaptchaId] = useState('');
  const [captchaSolution, setCaptchaSolution] = useState('');

  const [otpCode, setOtpCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [captchaVersion, setCaptchaVersion] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  if (!isOpen) return null;

  const handleSendCode = async (e) => {
    e.preventDefault();
    if (!destination.trim()) {
      setError('Please enter your registered email');
      return;
    }
    if (!captchaSolution.trim()) {
      setError('Please solve the verification challenge');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await forgotPassword({
        channel: 'EMAIL',
        destination: destination.trim(),
        captcha_id: captchaId,
        captcha_solution: captchaSolution.trim(),
      });
      setSuccessMsg(res.message);
      setStep(2);
    } catch (err) {
      setError(errorMessage(err, 'Could not request a recovery code.'));
      setCaptchaSolution('');
      setCaptchaVersion(value => value + 1);
    } finally {
      setLoading(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!otpCode.trim()) {
      setError('Please enter the recovery code');
      return;
    }
    if (newPassword.length < 12) {
      setError('Password must be at least 12 characters long');
      return;
    }
    if (!/[A-Za-z]/.test(newPassword) || !/[0-9]/.test(newPassword)) {
      setError('Include at least one letter and one number.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      await resetPassword({
        destination: destination.trim(),
        code: otpCode.trim(),
        new_password: newPassword,
      });
      setStep(3);
    } catch (err) {
      setError(errorMessage(err, 'Invalid or expired verification code.'));
    } finally {
      setLoading(false);
    }
  };

  const handleFinish = () => {
    if (onPasswordResetSuccess) {
      onPasswordResetSuccess(destination.trim(), newPassword);
    }
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs animate-fadeIn">
      <div className="w-full max-w-md bg-[#0A0D14] border border-slate-800 text-white rounded-2xl shadow-2xl p-6 sm:p-7 space-y-5 animate-scaleIn">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-800/80 pb-3.5">
          <div className="space-y-1">
            <div className="flex items-center space-x-1.5 text-xs text-slate-400 font-medium">
              <KeyRound className="w-3.5 h-3.5 text-slate-400" />
              <span>Identity Verification</span>
            </div>
            <h2 className="text-xl font-semibold tracking-tight font-editorial">
              Reset Portal Password
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 text-slate-400 hover:text-white rounded-lg transition"
            aria-label="Close"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Feedback message */}
        {error && (
          <div className="p-3 bg-rose-950/60 border border-rose-800/80 text-rose-200 rounded-lg text-xs flex items-center space-x-2">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* STEP 1: SELECT CHANNEL & DESTINATION */}
        {step === 1 && (
          <form onSubmit={handleSendCode} className="space-y-4 text-xs">
            <label className="block space-y-2">
              <span className="text-slate-400">Registered email address</span>
              <input type="email" required autoComplete="email" value={destination}
                onChange={e => setDestination(e.target.value)}
                className="w-full px-3 py-2.5 bg-slate-900 border border-slate-800 rounded-lg text-white" />
            </label>
            {/* Captcha */}
            <CaptchaWidget
              theme="dark"
              key={captchaVersion}
              onCaptchaChange={setCaptchaId}
              value={captchaSolution}
              onChange={setCaptchaSolution}
            />

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 bg-white text-slate-950 font-semibold rounded-lg hover:bg-slate-200 transition disabled:opacity-50 text-xs flex items-center justify-center space-x-2 shadow-xs"
            >
              <span>{loading ? 'Transmitting Code...' : 'Send Verification Code'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>
        )}

        {/* STEP 2: ENTER OTP & NEW PASSWORD */}
        {step === 2 && (
          <form onSubmit={handleResetPassword} className="space-y-4 text-xs">
            {successMsg && (
              <div className="p-3 bg-emerald-950/60 border border-emerald-800/80 text-emerald-200 rounded-lg text-xs flex items-center space-x-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>{successMsg}</span>
              </div>
            )}

            <div>
              <label className="block text-slate-400 mb-1.5 font-medium">
                Recovery code
              </label>
              <input
                type="text"
                maxLength={24}
                minLength={24}
                autoComplete="one-time-code"
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                spellCheck={false}
                className="w-full text-center tracking-widest font-mono text-base py-2 bg-slate-900 border border-slate-800 rounded-lg text-white focus:outline-none focus:border-slate-400"
              />
            </div>

            <div>
              <label className="block text-slate-400 mb-1.5 font-medium">New Password</label>
              <PasswordInput
                theme="dark"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new secure password (min 12 chars)"
                required
              />
            </div>

            <div>
              <label className="block text-slate-400 mb-1.5 font-medium">Confirm New Password</label>
              <PasswordInput
                theme="dark"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter password to confirm"
                required
              />
            </div>

            <div className="flex space-x-2 pt-1">
              <button
                type="button"
                onClick={() => { setStep(1); setError(null); }}
                className="px-3.5 py-2.5 bg-slate-900 hover:bg-slate-800 text-slate-300 rounded-lg font-medium transition text-xs flex items-center space-x-1"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back</span>
              </button>
              <button
                type="submit"
                disabled={loading}
                className="flex-1 py-2.5 bg-white text-slate-950 font-semibold rounded-lg hover:bg-slate-200 transition disabled:opacity-50 text-xs flex items-center justify-center space-x-2 shadow-xs"
              >
                <span>{loading ? 'Updating Credentials...' : 'Save & Update Password'}</span>
                <CheckCircle2 className="w-3.5 h-3.5" />
              </button>
            </div>
          </form>
        )}

        {/* STEP 3: SUCCESS CONFIRMATION */}
        {step === 3 && (
          <div className="py-6 text-center space-y-4">
            <div className="w-12 h-12 bg-emerald-950/80 border border-emerald-700/80 text-emerald-400 rounded-xl flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h3 className="text-lg font-semibold text-white">Password Updated</h3>
              <p className="text-xs text-slate-400 max-w-xs mx-auto">
                Your credentials have been securely refreshed. You may now authenticate with your new password.
              </p>
            </div>
            <button
              type="button"
              onClick={handleFinish}
              className="w-full py-2.5 bg-white text-slate-950 font-semibold rounded-lg hover:bg-slate-200 transition text-xs shadow-xs"
            >
              Proceed to Sign In
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
