import React from 'react';
import clsx from 'clsx';
import { InsightIcon } from '../../lib/icons';

const STYLES = {
  danger: { wrap: 'border-danger/25 bg-danger/[0.07]', icon: 'bg-danger/15 text-danger', metric: 'border-danger/30 text-danger' },
  warning: { wrap: 'border-amber/25 bg-amber/[0.06]', icon: 'bg-amber/15 text-amber', metric: 'border-amber/30 text-amber' },
  success: { wrap: 'border-cyan/20 bg-cyan/[0.05]', icon: 'bg-cyan/15 text-cyan', metric: 'border-cyan/30 text-cyan' },
  info: { wrap: 'border-blue/20 bg-blue/[0.05]', icon: 'bg-blue/15 text-blue', metric: 'border-blue/30 text-blue' },
  tip: { wrap: 'border-accent/25 bg-accent/[0.06]', icon: 'bg-accent/15 text-accent', metric: 'border-accent/30 text-accent' },
};

export default function InsightCard({ insight, index = 0, compact = false }) {
  const s = STYLES[insight.type] || STYLES.info;
  return (
    <div
      className={clsx('group relative overflow-hidden rounded-xl border p-3.5 transition-all duration-300 hover:-translate-y-0.5', s.wrap)}
      style={{ animation: `fadeUp .5s cubic-bezier(.16,1,.3,1) ${80 + index * 55}ms both` }}
    >
      <div className="flex gap-3">
        <span className={clsx('grid h-8 w-8 shrink-0 place-items-center rounded-lg transition-transform duration-300 group-hover:scale-110', s.icon)}>
          <InsightIcon name={insight.icon} size={15} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-[12.5px] font-semibold leading-snug text-ink">{insight.title}</h4>
            {insight.metric && !compact && (
              <span className={clsx('rounded-md border px-1.5 py-0.5 text-[10px] font-bold', s.metric)}>{insight.metric}</span>
            )}
          </div>
          <p className="mt-1 text-[11.5px] leading-relaxed text-muted">{insight.message}</p>
        </div>
      </div>
    </div>
  );
}
