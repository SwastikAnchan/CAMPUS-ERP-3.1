import React, { useEffect, useState } from 'react';
import { getCaptcha } from '../../services/authService';
import { RotateCw, ShieldCheck } from 'lucide-react';

export default function CaptchaWidget({ onCaptchaChange, value, onChange, theme = 'dark' }) {
  const [captchaData, setCaptchaData] = useState(null);
  const [loading, setLoading] = useState(false);

  const request = React.useRef(0);
  const [failed, setFailed] = useState(false);
  const fetchCaptcha = async () => {
    const current = ++request.current;
    onCaptchaChange?.("");
    onChange("");
    setFailed(false);
    setCaptchaData(null);
    setLoading(true);
    try {
      const data = await getCaptcha();
      if (request.current !== current) return;
      setCaptchaData(data);
      if (onCaptchaChange) {
        onCaptchaChange(data.captcha_id);
      }
    } catch (err) {
      if (request.current === current) setFailed(true);
    } finally {
      if (request.current === current) setLoading(false);
    }
  };

  useEffect(() => {
    fetchCaptcha();
    return () => { request.current++; };
  }, []);

  const isDark = theme === 'dark';

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between">
        <label className={`text-xs font-medium tracking-wide ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
          Verification challenge
        </label>
        <button
          type="button"
          onClick={fetchCaptcha}
          disabled={loading}
          className={`flex items-center gap-1.5 text-xs font-medium transition ${
            isDark ? 'text-slate-400 hover:text-white' : 'text-slate-500 hover:text-slate-900'
          }`}
        >
          <RotateCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>New challenge</span>
        </button>
      </div>

      <div className="flex items-center gap-3">
        {failed ? <p className="text-xs" role="alert">Challenge unavailable. Select refresh to retry.</p> : loading || !captchaData ? (
          <div className={`w-40 h-11 rounded-lg flex items-center justify-center text-xs animate-pulse ${
            isDark ? 'bg-slate-900 text-slate-500' : 'bg-slate-100 text-slate-400'
          }`}>
            Generating
          </div>
        ) : (
          <div className={`h-11 w-40 rounded-lg overflow-hidden border ${
            isDark ? 'border-slate-800 bg-slate-900' : 'border-slate-200 bg-white'
          }`}>
            <img src={captchaData.captcha_image} alt="Captcha verification" className="h-full w-full object-cover" />
          </div>
        )}

        <div className="relative flex-1">
          <input
            type="text"
            disabled={!captchaData || loading}
            required
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="Type code"
            maxLength={6}
            className={`w-full px-3.5 py-2.5 rounded-lg text-xs font-medium tracking-widest uppercase transition focus:outline-none ${
              isDark
                ? 'bg-slate-900/90 border border-slate-800 text-white placeholder-slate-600 focus:border-slate-400'
                : 'bg-white border border-slate-200 text-slate-900 placeholder-slate-400 focus:border-slate-900'
            }`}
          />
        </div>
      </div>
    </div>
  );
}
