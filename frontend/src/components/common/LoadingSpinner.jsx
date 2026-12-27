import React from 'react';

export default function LoadingSpinner({ message = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4 animate-fade-in">
      <div className="relative w-8 h-8">
        <div className="absolute inset-0 rounded-full border-2 border-slate-200"></div>
        <div className="absolute inset-0 rounded-full border-2 border-slate-900 border-t-transparent animate-spin"></div>
      </div>
      <p className="text-xs font-medium text-slate-500 tracking-wide mt-3.5">{message}</p>
    </div>
  );
}
