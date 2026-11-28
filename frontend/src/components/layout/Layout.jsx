import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import clsx from 'clsx';
import {
  BarChart3, Bell, LayoutDashboard, ListOrdered, LogOut, Menu, Moon, PiggyBank, Plus, PlusCircle,
  RefreshCw, Settings, Sparkles, Sun, TriangleAlert, Wallet, X,
} from 'lucide-react';
import { useApp } from '../../store/AppContext';
import { useAuth } from '../../store/AuthContext';
import { fmtMoney } from '../../lib/format';
import { ProgressBar } from '../ui/Primitives';

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/add', label: 'Add Expense', icon: PlusCircle },
  { to: '/expenses', label: 'All Expenses', icon: ListOrdered },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/assistant', label: 'AI Assistant', icon: Sparkles, badge: 'AI' },
  { to: '/budget', label: 'Budget & Savings', icon: PiggyBank },
  { to: '/settings', label: 'Profile / Settings', icon: Settings },
];

const PAGE_META = {
  '/': { title: 'Dashboard', subtitle: 'Track smarter. Spend better. Save more.' },
  '/add': { title: 'Add Expense', subtitle: 'Record a new spend in a few seconds' },
  '/expenses': { title: 'All Expenses', subtitle: 'Search, filter, edit and delete records' },
  '/analytics': { title: 'Analytics', subtitle: 'Where your money actually goes' },
  '/assistant': { title: 'AI Financial Assistant', subtitle: 'Insights generated from your real data' },
  '/budget': { title: 'Budget & Savings', subtitle: 'Plan the month, protect your savings' },
  '/settings': { title: 'Profile / Settings', subtitle: 'Personalise your financial targets' },
};

function Brand({ compact = false }) {
  return (
    <Link to="/" className="group flex items-center gap-3">
      <div className="relative">
        <div className="absolute inset-0 rounded-2xl bg-accent/40 blur-md transition-opacity duration-300 group-hover:opacity-100 md:opacity-60" />
        <div className="relative grid h-10 w-10 place-items-center rounded-2xl bg-gradient-to-br from-[#FFA14F] via-[#FF8C32] to-[#F2740F] shadow-glow">
          <Wallet size={19} className="text-[#1A0F04]" strokeWidth={2.4} />
        </div>
      </div>
      {!compact && (
        <div className="leading-tight">
          <p className="text-[15px] font-semibold tracking-tight text-ink">
            SmartSpend <span className="text-accent">AI</span>
          </p>
          <p className="text-[10px] uppercase tracking-[0.16em] text-muted">Personal finance</p>
        </div>
      )}
    </Link>
  );
}

function SidebarContent({ onNavigate }) {
  const { summary, expenses, loadDemo, saving } = useApp();
  const { user, logout } = useAuth();
  const accountInitials = (user?.name || 'S')
    .split(' ')
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  const currency = summary?.currency;
  const usedPct = summary ? Math.min(summary.budget_used_pct, 100) : 0;
  const over = summary ? summary.remaining_budget < 0 : false;

  return (
    <div className="flex h-full flex-col gap-6 px-4 py-5">
      <Brand />

      <nav className="flex flex-1 flex-col gap-1">
        {NAV.map((item, i) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            style={{ animation: `slideIn .4s cubic-bezier(.16,1,.3,1) ${60 + i * 40}ms both` }}
            className={({ isActive }) =>
              clsx(
                'group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] font-medium transition-all duration-200',
                isActive
                  ? 'bg-gradient-to-r from-accent/[0.18] via-accent/[0.08] to-transparent text-ink'
                  : 'text-muted hover:bg-line/[0.06] hover:text-ink'
              )
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={clsx(
                    'absolute left-0 top-1/2 h-6 w-[3px] -translate-y-1/2 rounded-full bg-accent transition-all duration-300',
                    isActive ? 'opacity-100' : 'opacity-0 group-hover:opacity-40'
                  )}
                />
                <item.icon
                  size={17}
                  strokeWidth={2}
                  className={clsx('shrink-0 transition-colors', isActive ? 'text-accent' : 'text-muted group-hover:text-accent/80')}
                />
                <span className="flex-1 truncate">{item.label}</span>
                {item.badge && (
                  <span className="rounded-md border border-accent/30 bg-accent/10 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-accent">
                    {item.badge}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      {summary && (
        <div className="panel relative overflow-hidden p-4">
          <div className="pointer-events-none absolute -right-8 -top-10 h-24 w-24 rounded-full bg-accent/15 blur-2xl" />
          <div className="flex items-center justify-between text-[11px]">
            <span className="font-semibold uppercase tracking-[0.14em] text-muted">Budget</span>
            <span className={clsx('font-semibold', over ? 'text-danger' : 'text-accent')}>
              {Math.round(summary.budget_used_pct)}% used
            </span>
          </div>
          <p className="mt-2 text-sm font-semibold text-ink">
            {fmtMoney(Math.max(summary.remaining_budget, 0), currency)}{' '}
            <span className="text-[11px] font-normal text-muted">left</span>
          </p>
          <ProgressBar value={usedPct} tone={over ? 'danger' : 'accent'} height={6} className="mt-2.5" />
          <Link
            to="/budget"
            onClick={onNavigate}
            className="mt-3 inline-flex items-center gap-1 text-[11px] font-semibold text-accent transition hover:gap-2"
          >
            View savings plan →
          </Link>
        </div>
      )}

      {expenses.length === 0 && (
        <button
          onClick={loadDemo}
          disabled={saving}
          className="btn-ghost w-full !py-2 text-[11px]"
        >
          <Sparkles size={13} /> Load demo data
        </button>
      )}

      {user && (
        <div className="rounded-xl border border-line/[0.08] bg-line/[0.03] p-2.5">
          <div className="flex items-center gap-2.5">
            <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-[10px] font-bold text-[#1A0F04]">
              {accountInitials}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[11.5px] font-semibold text-ink">{user.name}</p>
              <p className="truncate text-[9.5px] text-muted" title={user.email}>{user.email}</p>
            </div>
            <button
              onClick={logout}
              data-testid="sign-out"
              title="Sign out"
              aria-label="Sign out"
              className="grid h-7 w-7 shrink-0 place-items-center rounded-md text-muted transition hover:bg-danger/10 hover:text-danger"
            >
              <LogOut size={13} />
            </button>
          </div>
        </div>
      )}

      <p className="px-1 text-[10px] leading-relaxed text-muted/70">
        SmartSpend AI v2.0 · multi-user · B.Tech CSE (AI/ML) project
      </p>
    </div>
  );
}

export default function Layout() {
  const { profile, theme, toggleTheme, error, refresh, loading, summary } = useApp();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const meta = PAGE_META[location.pathname] || { title: 'SmartSpend AI', subtitle: '' };

  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [open]);

  const initials = (profile?.name || 'S')
    .split(' ')
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen">
      {/* ------------------------------------------------- desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[264px] border-r border-line/[0.07] bg-surface/80 backdrop-blur-xl lg:block">
        <SidebarContent />
      </aside>

      {/* ---------------------------------------------------- mobile drawer */}
      <div className={clsx('fixed inset-0 z-50 lg:hidden', open ? 'pointer-events-auto' : 'pointer-events-none')}>
        <div
          className={clsx('absolute inset-0 bg-black/70 backdrop-blur-sm transition-opacity duration-300', open ? 'opacity-100' : 'opacity-0')}
          onClick={() => setOpen(false)}
        />
        <aside
          className={clsx(
            'absolute inset-y-0 left-0 w-[280px] border-r border-line/10 bg-surface transition-transform duration-300 ease-out',
            open ? 'translate-x-0' : '-translate-x-full'
          )}
        >
          <button
            onClick={() => setOpen(false)}
            className="absolute right-3 top-4 grid h-8 w-8 place-items-center rounded-lg border border-line/10 text-muted"
            aria-label="Close menu"
          >
            <X size={16} />
          </button>
          <SidebarContent onNavigate={() => setOpen(false)} />
        </aside>
      </div>

      {/* ------------------------------------------------------------- main */}
      <div className="lg:pl-[264px]">
        <header className="sticky top-0 z-20 border-b border-line/[0.07] bg-canvas/80 backdrop-blur-xl">
          <div className="flex items-center gap-3 px-4 py-3.5 sm:px-6 lg:px-8">
            <button
              onClick={() => setOpen(true)}
              className="grid h-9 w-9 place-items-center rounded-xl border border-line/10 text-muted transition hover:border-accent/40 hover:text-ink lg:hidden"
              aria-label="Open menu"
            >
              <Menu size={18} />
            </button>

            <div className="min-w-0 flex-1">
              <h1 className="truncate text-[15px] font-semibold tracking-tight text-ink sm:text-[16px]">
                {meta.title}
              </h1>
              <p className="hidden truncate text-[11px] text-muted sm:block">{meta.subtitle}</p>
            </div>

            {summary && (
              <div className="hidden items-center gap-2 rounded-xl border border-line/[0.08] bg-line/[0.05] px-3 py-1.5 md:flex">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-accent" />
                <span className="text-[11px] font-medium text-muted">
                  {summary.month_label} · <span className="text-ink">{fmtMoney(summary.total_spent, summary.currency)}</span> spent
                </span>
              </div>
            )}

            <button
              onClick={toggleTheme}
              className="grid h-9 w-9 place-items-center rounded-xl border border-line/10 text-muted transition hover:border-accent/40 hover:text-accent"
              title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>

            <button
              onClick={refresh}
              disabled={loading}
              className="grid h-9 w-9 place-items-center rounded-xl border border-line/10 text-muted transition hover:border-accent/40 hover:text-accent disabled:opacity-40"
              title="Refresh data"
              aria-label="Refresh data"
            >
              <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
            </button>

            <Link to="/add" className="btn-primary !px-3 !py-2 sm:!px-4">
              <Plus size={16} strokeWidth={2.6} />
              <span className="hidden sm:inline">Add Expense</span>
            </Link>

            <Link
              to="/settings"
              className="hidden h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-[11px] font-bold text-[#1A0F04] transition hover:shadow-glow sm:grid"
              title={profile?.name || 'Profile'}
            >
              {initials}
            </Link>
          </div>
        </header>

        {error && (
          <div className="mx-4 mt-4 flex items-center gap-3 rounded-xl border border-danger/30 bg-danger/10 px-4 py-3 text-xs text-danger sm:mx-6 lg:mx-8">
            <TriangleAlert size={15} />
            <span className="flex-1">{error}</span>
            <button onClick={refresh} className="font-semibold underline decoration-dotted">
              Retry
            </button>
          </div>
        )}

        <main className="mx-auto w-full max-w-[1400px] px-4 py-5 sm:px-6 sm:py-6 lg:px-8">
          <div key={location.pathname} className="page-enter">
            <Outlet />
          </div>
        </main>

        <footer className="mx-auto w-full max-w-[1400px] px-4 pb-8 pt-2 text-center text-[11px] text-muted/70 sm:px-6 lg:px-8">
          SmartSpend AI · AI-powered expense tracking &amp; savings assistant · your records are stored per account in SQLite
        </footer>
      </div>
    </div>
  );
}
