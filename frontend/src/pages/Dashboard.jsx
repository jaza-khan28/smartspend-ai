import React from 'react';
import { Link } from 'react-router-dom';
import clsx from 'clsx';
import {
  ArrowUpRight, CalendarDays, ChevronRight, Clock, Gauge, ListOrdered, PieChart, Plus,
  Receipt, Sparkles, Target, TrendingDown, TrendingUp, Wallet,
} from 'lucide-react';
import { useApp } from '../store/AppContext';
import { fmtDate, fmtMoney, categoryColor, relativeDay } from '../lib/format';
import { CategoryIcon } from '../lib/icons';
import StatCard from '../components/ui/StatCard';
import MonthSelect from '../components/ui/MonthSelect';
import InsightCard from '../components/ai/InsightCard';
import { Card, EmptyState, ProgressBar, ProgressRing, SectionHeading, Skeleton } from '../components/ui/Primitives';
import { SpendingDonut, WeeklyBars } from '../components/charts/Charts';

function greeting() {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

function DashboardSkeleton() {
  return (
    <div className="space-y-5">
      <Skeleton className="h-40 w-full rounded-2xl" />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32 rounded-2xl" />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Skeleton className="h-72 rounded-2xl lg:col-span-2" />
        <Skeleton className="h-72 rounded-2xl" />
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { summary, expenses, loading, currency, profile, loadDemo, saving } = useApp();

  if (loading && !summary) return <DashboardSkeleton />;
  if (!summary) return null;

  const s = summary;
  const currencyCode = currency || s.currency;
  const over = s.remaining_budget < 0;
  const topCats = s.category_breakdown.filter((c) => c.total > 0).slice(0, 5);
  const weekTotal = s.weekly.reduce((a, b) => a + b.total, 0);
  const recent = s.recent_expenses || [];
  const isEmpty = s.expense_count_total === 0;

  return (
    <div className="space-y-5 sm:space-y-6">
      {/* ------------------------------------------- financial setup prompt */}
      {!s.has_budget && (
        <div className="card flex flex-wrap items-center gap-3 border-accent/30 p-4">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-accent/12 text-accent">
            <Target size={17} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-[13px] font-semibold text-ink">Set up your financial profile</p>
            <p className="mt-0.5 text-[11px] leading-relaxed text-muted">
              Your income, budget and savings goal are still 0, so every calculation shows zero.
              Add them once and the dashboard, budget planner and AI assistant all come to life.
            </p>
          </div>
          <Link to="/settings" className="btn-primary !py-2 !text-xs">
            <Plus size={13} /> Add my numbers
          </Link>
        </div>
      )}

      {/* ------------------------------------------------------------ hero */}
      <section className="card relative overflow-hidden p-5 sm:p-6">
        <div className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              'linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)',
            backgroundSize: '44px 44px',
            maskImage: 'radial-gradient(ellipse at 20% 0%, black, transparent 72%)',
            WebkitMaskImage: 'radial-gradient(ellipse at 20% 0%, black, transparent 72%)',
          }}
        />
        <div className="pointer-events-none absolute -right-16 -top-24 h-64 w-64 animate-pulse-glow rounded-full bg-accent/15 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-accent/25 bg-accent/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.16em] text-accent">
                <Sparkles size={11} /> AI insights live
              </span>
              <span className="inline-flex items-center gap-1.5 text-[11px] text-muted">
                <CalendarDays size={12} /> {fmtDate(s.today)}
              </span>
              <MonthSelect />
            </div>
            <h2 className="mt-3 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
              {greeting()}, <span className="gradient-text">{profile?.name || 'there'}</span>
            </h2>
            <p className="mt-1.5 max-w-xl text-[12.5px] leading-relaxed text-muted">
              {isEmpty ? (
                <>
                  <span className="font-semibold text-ink">Welcome to SmartSpend AI!</span>{' '}
                  Start by setting up your financial profile and adding your first expense.
                </>
              ) : (
                <>
                  You have spent <span className="font-semibold text-ink">{fmtMoney(s.total_spent, currencyCode)}</span> of{' '}
                  <span className="font-semibold text-ink">{fmtMoney(s.monthly_budget, currencyCode)}</span> in {s.month_label} —{' '}
                  {over ? (
                    <span className="font-semibold text-danger">{fmtMoney(Math.abs(s.remaining_budget), currencyCode)} over budget</span>
                  ) : (
                    <span className="font-semibold text-accent">{fmtMoney(s.remaining_budget, currencyCode)} still available</span>
                  )}{' '}
                  for {s.days_remaining} more day{s.days_remaining === 1 ? '' : 's'}.
                </>
              )}
            </p>

            <div className="mt-4 flex flex-wrap items-center gap-2.5">
              <Link to="/add" className="btn-primary">
                <Plus size={16} strokeWidth={2.6} /> Add expense
              </Link>
              <Link to="/assistant" className="btn-ghost">
                <Sparkles size={15} /> Ask SmartSpend AI
              </Link>
              {isEmpty && (
                <button onClick={loadDemo} disabled={saving} className="btn-ghost">
                  Load demo data
                </button>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-5 sm:gap-6">
            <div className="relative">
              <ProgressRing
                value={Math.min(s.budget_used_pct, 100)}
                size={128}
                stroke={11}
                tone={over ? '#EF5A4C' : '#FF8C32'}
              >
                <div className="text-center">
                  <p className="stat-value text-[22px] leading-none">{Math.round(s.budget_used_pct)}%</p>
                  <p className="mt-1 text-[9px] uppercase tracking-[0.16em] text-muted">budget used</p>
                </div>
              </ProgressRing>
            </div>
            <div className="space-y-2.5 text-[11px]">
              <div className="flex items-center gap-2 text-muted">
                <span className={clsx('h-1.5 w-1.5 rounded-full', s.on_track ? 'bg-cyan' : 'bg-amber')} />
                {s.on_track ? 'On track' : 'Ahead of pace'}
              </div>
              <div className="flex items-center gap-2 text-muted">
                <Clock size={12} /> {s.days_remaining} days left
              </div>
              <div className="flex items-center gap-2 text-muted">
                <Gauge size={12} /> {fmtMoney(s.daily_limit, currencyCode)}/day limit
              </div>
              <Link to="/analytics" className="inline-flex items-center gap-1 font-semibold text-accent transition hover:gap-2">
                Analytics <ArrowUpRight size={12} />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* --------------------------------------------------------- stat grid */}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Total money spent"
          value={s.total_spent}
          format={(v) => fmtMoney(v, currencyCode)}
          icon={Wallet}
          tone="accent"
          delay={20}
          delta={s.month_change_pct ?? undefined}
          deltaLabel={`vs ${s.prev_month_label}`}
          footer={<span>{s.transactions} transaction{s.transactions === 1 ? '' : 's'} in {s.month_label}</span>}
        />
        <StatCard
          label="Monthly budget"
          value={s.monthly_budget}
          format={(v) => fmtMoney(v, currencyCode)}
          icon={Target}
          tone="blue"
          delay={80}
          progress={Math.min(s.budget_used_pct, 100)}
          progressTone={over ? 'danger' : 'info'}
          footer={
            <span>
              {Math.round(s.budget_used_pct)}% used · {Math.round(s.time_elapsed_pct)}% of month elapsed
            </span>
          }
        />
        <StatCard
          label="Remaining budget"
          value={Math.abs(s.remaining_budget)}
          format={(v) => `${over ? '−' : ''}${fmtMoney(v, currencyCode)}`}
          icon={over ? TrendingUp : TrendingDown}
          tone={over ? 'danger' : 'cyan'}
          delay={140}
          progress={over ? 100 : 100 - s.budget_used_pct}
          progressTone={over ? 'danger' : 'accent'}
          footer={
            <span>
              {over
                ? `Over budget by ${fmtMoney(Math.abs(s.remaining_budget), currencyCode)}`
                : `${fmtMoney(s.daily_limit, currencyCode)}/day for ${s.days_remaining} day(s)`}
            </span>
          }
        />
        <StatCard
          label="Total transactions"
          value={s.transactions}
          format={(v) => Math.round(v).toLocaleString('en-IN')}
          icon={ListOrdered}
          tone="amber"
          delay={200}
          footer={
            <span>
              Avg {fmtMoney(s.transactions ? s.total_spent / s.transactions : 0, currencyCode)} per expense
            </span>
          }
        />
      </section>

      {/* ------------------------------------------------ charts (2 columns) */}
      <section className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2" hover>
          <SectionHeading
            icon={TrendingUp}
            title="Weekly spending"
            subtitle="Day-by-day spend over the last 7 days"
            action={
              <div className="text-right">
                <p className="text-[10px] uppercase tracking-[0.14em] text-muted">7-day total</p>
                <p className="stat-value text-sm">{fmtMoney(weekTotal, currencyCode)}</p>
              </div>
            }
          />
          <div className="mt-4">
            <WeeklyBars data={s.weekly} currency={currencyCode} />
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3 border-t border-line/[0.07] pt-3 sm:grid-cols-4">
            {[
              { label: 'Avg / day', value: fmtMoney(s.avg_daily, currencyCode) },
              { label: 'Highest day', value: fmtMoney(s.largest_day?.total || 0, currencyCode) },
              { label: 'Projected month', value: fmtMoney(s.projected_spend, currencyCode) },
              { label: 'Daily limit', value: fmtMoney(s.daily_limit, currencyCode) },
            ].map((x) => (
              <div key={x.label}>
                <p className="text-[10px] uppercase tracking-[0.12em] text-muted">{x.label}</p>
                <p className="mt-0.5 text-[12.5px] font-semibold text-ink">{x.value}</p>
              </div>
            ))}
          </div>

          <div className="mt-3.5 space-y-2 border-t border-line/[0.07] pt-3">
            <div>
              <div className="flex items-center justify-between text-[10.5px]">
                <span className="text-muted">Budget used</span>
                <span className="font-semibold text-ink">{Math.round(s.budget_used_pct)}%</span>
              </div>
              <ProgressBar
                value={Math.min(s.budget_used_pct, 100)}
                height={5}
                tone={s.budget_used_pct > 100 ? 'danger' : 'accent'}
                className="mt-1"
              />
            </div>
            <div>
              <div className="flex items-center justify-between text-[10.5px]">
                <span className="text-muted">Month elapsed</span>
                <span className="font-semibold text-ink">{Math.round(s.time_elapsed_pct)}%</span>
              </div>
              <ProgressBar value={s.time_elapsed_pct} height={5} tone="info" className="mt-1" />
            </div>
            <p className="pt-0.5 text-[10px] leading-relaxed text-muted">
              {s.on_track
                ? 'You are spending slower than the month is passing — a comfortable position.'
                : 'You are spending faster than the month is passing — hold the daily limit to recover.'}
            </p>
          </div>
        </Card>

        <Card hover>
          <SectionHeading
            icon={PieChart}
            title="Spending breakdown"
            subtitle={`${s.category_breakdown.filter((c) => c.total > 0).length} categories in ${s.month_label}`}
          />
          <div className="mt-2">
            <SpendingDonut
              data={s.category_breakdown.map((c) => ({ ...c, color: categoryColor(c.category) }))}
              currency={currencyCode}
              total={s.total_spent}
              size={200}
            />
          </div>
          <div className="mt-3 space-y-2">
            {topCats.length === 0 && <p className="py-3 text-center text-xs text-muted">Add an expense to see the split.</p>}
            {topCats.map((c) => (
              <div key={c.category} className="group flex items-center gap-2.5">
                <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: categoryColor(c.category) }} />
                <span className="flex-1 truncate text-[11.5px] text-muted transition group-hover:text-ink">{c.category}</span>
                <span className="text-[11.5px] font-semibold text-ink">{fmtMoney(c.total, currencyCode)}</span>
                <span className="w-9 text-right text-[10.5px] text-muted">{c.pct}%</span>
              </div>
            ))}
          </div>
          <Link
            to="/analytics"
            className="mt-4 flex items-center justify-between rounded-lg border border-line/[0.08] px-3 py-2 text-[11px] font-semibold text-muted transition hover:border-accent/30 hover:text-accent"
          >
            Full analytics <ChevronRight size={13} />
          </Link>
        </Card>
      </section>

      {/* --------------------------------------- AI insights + recent expenses */}
      <section className="grid gap-4 lg:grid-cols-3">
        <Card className="flex flex-col lg:col-span-2" hover>
          <SectionHeading
            icon={Sparkles}
            title="AI financial insights"
            subtitle={
              isEmpty
                ? 'Add expenses so the engine has something to analyse'
                : `Analysed from ${s.expense_count_total} stored expense records · rule-based engine`
            }
            action={
              <Link to="/assistant" className="btn-ghost !px-3 !py-1.5 !text-[11px]">
                Open assistant <ArrowUpRight size={12} />
              </Link>
            }
          />
          <div className="mt-4 grid flex-1 gap-2.5">
            {(s.insights || []).slice(0, 4).map((insight, i) => (
              <InsightCard key={insight.id} insight={insight} index={i} />
            ))}
            {(!s.insights || s.insights.length === 0) && (
              <EmptyState icon={Sparkles} title="No insights yet" message="Record a few expenses and the engine will start finding patterns." compact />
            )}
          </div>
          <Link
            to="/assistant"
            className="group mt-4 flex items-center justify-between rounded-lg border border-line/[0.08] px-3 py-2.5 text-[11px] font-semibold text-muted transition hover:border-accent/30 hover:text-accent"
          >
            <span className="flex items-center gap-1.5">
              <Sparkles size={12} /> Ask SmartSpend AI anything about your spending
            </span>
            <ArrowUpRight size={13} className="transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
          </Link>
        </Card>

        <Card hover className="flex flex-col">
          <SectionHeading
            icon={Receipt}
            title="Recent expenses"
            subtitle="Latest recorded transactions"
            action={<Link to="/expenses" className="text-[11px] font-semibold text-accent hover:underline">View all</Link>}
          />
          <div className="mt-3 flex-1 space-y-1.5">
            {recent.length === 0 && (
              <EmptyState
                icon={Receipt}
                compact
                title="No expenses recorded"
                message="Your expenses will appear here as soon as you add them."
                action={
                  <Link to="/add" className="btn-primary !py-2 !text-[11px]">
                    <Plus size={13} /> Add expense
                  </Link>
                }
              />
            )}
            {recent.slice(0, 6).map((e, i) => (
              <div
                key={e.id}
                className="group flex items-center gap-2.5 rounded-xl px-2 py-2 transition-colors hover:bg-line/[0.06]"
                style={{ animation: `fadeUp .45s cubic-bezier(.16,1,.3,1) ${i * 45}ms both` }}
              >
                <span
                  className="grid h-8 w-8 shrink-0 place-items-center rounded-lg"
                  style={{ background: `${categoryColor(e.category)}1f`, color: categoryColor(e.category) }}
                >
                  <CategoryIcon category={e.category} size={14} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[12px] font-medium text-ink">{e.name}</p>
                  <p className="truncate text-[10.5px] text-muted">{e.category} · {relativeDay(e.date)}</p>
                </div>
                <span className="shrink-0 text-[12px] font-semibold text-ink">−{fmtMoney(e.amount, currencyCode)}</span>
              </div>
            ))}
          </div>
          <div className="mt-3 border-t border-line/[0.07] pt-3">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-muted">Savings target progress</span>
              <span className="font-semibold text-ink">{s.savings_progress_pct}%</span>
            </div>
            <ProgressBar value={s.savings_progress_pct} height={6} className="mt-2" />
            <p className="mt-2 text-[10.5px] text-muted">
              {fmtMoney(Math.max(s.remaining_budget, 0), currencyCode)} unspent of {fmtMoney(s.savings_target, currencyCode)} goal
            </p>
          </div>
        </Card>
      </section>
    </div>
  );
}
