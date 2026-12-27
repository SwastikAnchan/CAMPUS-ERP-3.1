import React, { useState } from 'react';
import { Lock, Eye, EyeOff } from 'lucide-react';

export default function PasswordInput({
  value,
  onChange,
  placeholder = 'Enter password',
  required = false,
  id,
  name = 'password',
  autoComplete = 'current-password',
  theme = 'dark', // 'dark' | 'light'
  className = '',
  disabled = false,
}) {
  const [showPassword, setShowPassword] = useState(false);
  const [isAnimating, setIsAnimating] = useState(false);

  const handleToggle = () => {
    setIsAnimating(true);
    setShowPassword((prev) => !prev);
    setTimeout(() => setIsAnimating(false), 250);
  };

  const isDark = theme === 'dark';

  return (
    <div className="relative group">
      <Lock
        className={`w-4 h-4 absolute left-3 top-3 transition-colors ${
          isDark ? 'text-slate-500 group-focus-within:text-slate-300' : 'text-slate-400 group-focus-within:text-slate-700'
        }`}
      />
      <input
        type={showPassword ? 'text' : 'password'}
        id={id}
        name={name}
        required={required}
        value={value}
        onChange={onChange}
        disabled={disabled}
        autoComplete={autoComplete}
        placeholder={placeholder}
        className={`w-full pl-9 pr-10 py-2.5 rounded-lg text-xs transition-all duration-200 focus:outline-none ${
          isDark
            ? 'bg-slate-900/90 border border-slate-800 text-white placeholder-slate-600 focus:border-slate-400'
            : 'bg-slate-50 border border-slate-200 text-slate-900 placeholder-slate-400 focus:bg-white focus:border-slate-400'
        } ${showPassword ? 'tracking-normal' : 'tracking-wider'} ${className}`}
      />

      <button
        type="button"
        tabIndex={-1}
        onClick={handleToggle}
        title={showPassword ? 'Hide password' : 'Show password'}
        aria-label={showPassword ? 'Hide password' : 'Show password'}
        className={`absolute right-2.5 top-2 p-1 rounded-md transition-all duration-200 ${
          isDark
            ? 'text-slate-500 hover:text-slate-200 hover:bg-slate-800'
            : 'text-slate-400 hover:text-slate-700 hover:bg-slate-200/60'
        } ${isAnimating ? 'scale-90 rotate-12' : 'scale-100 rotate-0'}`}
      >
        <span className="sr-only">{showPassword ? 'Hide password' : 'Show password'}</span>
        <div className="relative w-4 h-4 flex items-center justify-center transition-transform duration-200">
          {showPassword ? (
            <EyeOff className="w-4 h-4 transition-all duration-200 animate-scaleIn text-emerald-400" />
          ) : (
            <Eye className="w-4 h-4 transition-all duration-200 animate-scaleIn" />
          )}
        </div>
      </button>
    </div>
  );
}
