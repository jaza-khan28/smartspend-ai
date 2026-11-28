import React from 'react';
import clsx from 'clsx';
import { ArrowDownRight, ArrowUpRight } from 'lucide-react';
import useCountUp from '../../hooks/useCountUp';
import { ProgressBar } from './Primitives';

/**
 * Dashboard KPI card. `value` is animated; `format` renders the final string.
 */
export default function StatCard({
  label, value, format = (v) => Math.round(v).toLocaleString('en-IN'), icon: Icon,
  tone = 'accent', delta, deltaLabel, footer, progress, progressTone, hint, delay = 0, className = '',
}) {
  const animated = useCountUp(value, 850);
  const toneMap = {
    accent: { bg: 'bg-accent/12', text: 'text-accent', ring: 'group-hover:shadow-glow' },
    amber: { bg: 'bg-amber/12', text: 'text-amber' },
    gold: { bg: 'bg-gold/12', text: 'text-gold' },
    cyan: { bg: 'bg-cyan/12', text: 'text-cyan' },
    blue: { bg: 'bg-blue/12', text: 'text-blue' },
    danger: { bg: 'bg-danger/12', text: 'text-danger' },
  }[tone] || { bg: 'bg-accent/12', text: 'text-accent' };

  return (
    <div
      className={clsx('card card-hover group overflow-hidden p-5', className)}
      style={{ animation: `fadeUp .55s cubic-bezier(.16,1,.3,1) ${delay}ms both` }}
    >
      <div className="pointer-events-none absolute -right-10 -top-12 h-28 w-28 rounded-full bg-accent/10 opacity-0 blur-2xl transition-opacity duration-500 group-hover:opacity-100" />
      <div className="flex items-start justify-between gap-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-muted">{label}</p>
        {Icon && (
          <span className={clsx('grid h-9 w-9 shrink-0 place-items-center rounded-xl transition-transform duration-300 group-hover:scale-110', toneMap.bg, toneMap.text)}>
            <Icon size={16} strokeWidth={2} />
          </span>
        )}
      </div>

      <div className="mt-3 flex items-end gap-2">
        <span className="stat-value text-[26px] leading-none sm:text-[28px]">{format(animated)}</span>
      </div>

      {delta !== undefined && delta !== null && (
        <div className="mt-2.5 flex items-center gap-1.5">
          <span
            className={clsx(
              'inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-[11px] font-semibold',
              delta >= 0 ? 'bg-danger/12 text-danger' : 'bg-cyan/12 text-cyan'
            )}
          >
            {delta >= 0 ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
            {Math.abs(delta)}%
          </span>
          <span className="truncate text-[11px] text-muted">{deltaLabel}</span>
        </div>
      )}

      {progress !== undefined && (
        <div className="mt-3.5">
          <ProgressBar value={progress} tone={progressTone || (progress > 100 ? 'danger' : tone === 'accent' ? 'accent' : tone)} height={6} />
        </div>
      )}

      {footer && <div className="mt-2.5 text-[11px] leading-relaxed text-muted">{footer}</div>}
      {hint && <div className="mt-1 text-[11px] text-muted/80">{hint}</div>}
    </div>
  );
}
