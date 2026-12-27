import React from 'react';

export default function Card({ title, subtitle, icon: Icon, children, action, className = '' }) {
  return (
    <div className={`bg-white rounded-xl border border-slate-200/70 p-5 shadow-[0_1px_3px_rgba(0,0,0,0.03)] card-interactive ${className}`}>
      {(title || Icon || action) && (
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-center gap-2.5">
            {Icon && (
              <Icon className="w-4 h-4 text-slate-500 shrink-0" strokeWidth={1.8} />
            )}
            <div>
              {title && <h3 className="font-semibold text-slate-900 text-sm tracking-tight">{title}</h3>}
              {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
            </div>
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      {children}
    </div>
  );
}
