import React from 'react';
import { CalendarRange, ChevronDown } from 'lucide-react';
import { useApp } from '../../store/AppContext';

export default function MonthSelect({ className = '', includeAll = false }) {
  const { month, changeMonth, months } = useApp();
  const options = [
    ...(includeAll ? [{ value: '', label: 'All time' }] : [{ value: '', label: 'This month' }]),
    ...months.map((m) => ({ value: m.value, label: m.label })),
  ];
  const hasCurrent = options.some((o) => o.value === month);
  return (
    <div className={`relative inline-flex items-center ${className}`}>
      <CalendarRange size={14} className="pointer-events-none absolute left-3 text-accent" />
      <ChevronDown size={14} className="pointer-events-none absolute right-3 text-muted" />
      <select
        value={hasCurrent ? month : ''}
        onChange={(e) => changeMonth(e.target.value)}
        className="cursor-pointer appearance-none rounded-xl border border-line/[0.1] bg-surface/80 py-2 pl-9 pr-9 text-xs font-semibold text-ink transition hover:border-accent/40 focus:border-accent/60 focus:outline-none focus:ring-4 focus:ring-accent/10"
        aria-label="Select month"
      >
        {options.map((o) => (
          <option key={`${o.value}-${o.label}`} value={o.value} className="bg-surface text-ink">
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}
