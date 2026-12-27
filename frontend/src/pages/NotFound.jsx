import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle } from 'lucide-react';

export default function NotFound() {
  return (
    <div className="min-h-screen bg-[#0A0D14] text-white flex flex-col items-center justify-center p-6 text-center space-y-4">
      <div className="w-12 h-12 rounded-xl bg-slate-900 border border-slate-800 flex items-center justify-center text-slate-400">
        <AlertCircle className="w-6 h-6" />
      </div>
      <div className="space-y-1">
        <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight font-editorial">
          Module Not Found
        </h1>
        <p className="text-xs text-slate-400 max-w-sm">
          The requested institutional endpoint or curriculum module is not registered on this server.
        </p>
      </div>
      <Link
        to="/dashboard"
        className="px-4 py-2 bg-white text-slate-950 text-xs font-semibold rounded-lg hover:bg-slate-100 transition shadow-xs"
      >
        Return to Academic Console
      </Link>
    </div>
  );
}
