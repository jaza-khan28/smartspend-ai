import React, { useEffect } from 'react';
import { X } from 'lucide-react';
import clsx from 'clsx';

/* ------------------------------------------------------------------ surfaces */
export function Card({ className = '', hover = false, children, style, ...rest }) {
  return (
    <div
      className={clsx('card', hover && 'card-hover', 'p-5 sm:p-6', className)}
      style={style}
      {...rest}
    >
      {children}
    </div>
  );
}

export function SectionHeading({ icon: Icon, title, subtitle, action, className = '' }) {
  return (
    <div className={clsx('flex items-start justify-between gap-3', className)}>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          {Icon && (
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-accent/12 text-accent">
              <Icon size={16} />
            </span>
          )}
          <h3 className="truncate text-[15px] font-semibold tracking-tight text-ink">{title}</h3>
        </div>
        {subtitle && <p className="mt-1.5 text-xs leading-relaxed text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

/* ------------------------------------------------------------------- badges */
const TONES = {
  accent: 'border-accent/30 bg-accent/12 text-accent',
  success: 'border-cyan/30 bg-cyan/10 text-cyan',
  warning: 'border-amber/30 bg-amber/12 text-amber',
  danger: 'border-danger/35 bg-danger/12 text-danger',
  info: 'border-blue/30 bg-blue/10 text-blue',
  neutral: 'border-line/10 bg-line/[0.06] text-muted',
};

export function Badge({ tone = 'neutral', children, className = '', icon: Icon }) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold',
        TONES[tone] || TONES.neutral,
        className
      )}
    >
      {Icon && <Icon size={12} />}
      {children}
    </span>
  );
}

/* --------------------------------------------------------------- progress UI */
export function ProgressBar({ value = 0, tone = 'accent', height = 8, className = '' }) {
  const v = Math.min(Math.max(value, 0), 100);
  const fill = {
    accent: 'from-[#FFB347] via-[#FF8C32] to-[#F2740F]',
    danger: 'from-[#FF8E7F] to-[#EF5A4C]',
    info: 'from-[#7DD3FC] to-[#4C8DFF]',
    gold: 'from-[#FFE29A] to-[#FFD166]',
  }[tone] || 'from-[#FFB347] via-[#FF8C32] to-[#F2740F]';
  return (
    <div
      className={clsx('w-full overflow-hidden rounded-full bg-line/[0.08]', className)}
      style={{ height }}
      role="progressbar"
      aria-valuenow={Math.round(v)}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className={clsx('h-full rounded-full bg-gradient-to-r transition-[width] duration-700 ease-out', fill)}
        style={{ width: `${v}%` }}
      />
    </div>
  );
}

export function ProgressRing({
  value = 0, size = 116, stroke = 10, label, sublabel, tone = '#FF8C32', trackOpacity = 0.08, children,
}) {
  const v = Math.min(Math.max(value, 0), 100);
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity={trackOpacity * 2} strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={tone}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c - (v / 100) * c}
          style={{ transition: 'stroke-dashoffset 900ms cubic-bezier(0.16,1,0.3,1)' }}
        />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center leading-tight">
        {children || (
          <>
            <span className="stat-value text-xl">{label ?? `${Math.round(v)}%`}</span>
            {sublabel && <span className="mt-0.5 text-[10px] uppercase tracking-widest text-muted">{sublabel}</span>}
          </>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------- empty state */
export function EmptyState({ icon: Icon, title, message, action, compact = false }) {
  return (
    <div className={clsx('flex flex-col items-center justify-center text-center', compact ? 'py-8' : 'py-14')}>
      <div className="relative mb-4">
        <div className="absolute inset-0 animate-pulse-glow rounded-2xl bg-accent/25 blur-xl" />
        <div className="relative grid h-14 w-14 place-items-center rounded-2xl border border-accent/25 bg-accent/10 text-accent">
          {Icon && <Icon size={24} strokeWidth={1.8} />}
        </div>
      </div>
      <h4 className="text-sm font-semibold text-ink">{title}</h4>
      {message && <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-muted">{message}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Skeleton({ className = '' }) {
  return <div className={clsx('skeleton', className)} />;
}

/* -------------------------------------------------------------------- modal */
export function Modal({ open, onClose, title, subtitle, children, footer, width = 'max-w-lg' }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === 'Escape' && onClose?.();
    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = '';
    };
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-6">
      <div
        className="absolute inset-0 animate-fade-in bg-black/70 backdrop-blur-sm"
        onClick={onClose}
        aria-hidden
      />
      <div
        role="dialog"
        aria-modal="true"
        className={clsx(
          'relative w-full animate-scale-in rounded-t-3xl border border-line/10 bg-card shadow-2xl sm:rounded-3xl',
          width
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-line/[0.07] px-5 py-4 sm:px-6">
          <div>
            <h3 className="text-base font-semibold text-ink">{title}</h3>
            {subtitle && <p className="mt-1 text-xs text-muted">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="grid h-8 w-8 place-items-center rounded-lg border border-line/10 text-muted transition hover:border-accent/40 hover:text-ink"
            aria-label="Close dialog"
          >
            <X size={16} />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-y-auto px-5 py-5 sm:px-6">{children}</div>
        {footer && <div className="border-t border-line/[0.07] px-5 py-4 sm:px-6">{footer}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------- toasts */
export function ToastStack({ toasts, onDismiss, STATUS_ICONS }) {
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[calc(100vw-2rem)] max-w-sm flex-col gap-2.5 sm:bottom-6 sm:right-6">
      {toasts.map((t) => {
        const Icon = STATUS_ICONS[t.type] || STATUS_ICONS.success;
        const tone =
          t.type === 'error'
            ? 'border-danger/40 text-danger'
            : t.type === 'info'
            ? 'border-blue/40 text-blue'
            : 'border-accent/40 text-accent';
        return (
          <div
            key={t.id}
            className={clsx(
              'pointer-events-auto flex animate-slide-in-right items-start gap-3 rounded-xl border bg-card/95 px-4 py-3 shadow-lift backdrop-blur',
              tone
            )}
          >
            <Icon size={16} className="mt-0.5 shrink-0" />
            <p className="flex-1 text-xs font-medium leading-relaxed text-ink">{t.message}</p>
            <button onClick={() => onDismiss(t.id)} className="text-muted transition hover:text-ink" aria-label="Dismiss">
              <X size={14} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
