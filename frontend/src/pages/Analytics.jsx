import React, { useMemo } from 'react';
import clsx from 'clsx';
import {
  ArrowDownRight, ArrowUpRight, BarChart3, CalendarDays, CalendarRange, Clock, LineChart,
  PieChart, Receipt, TrendingUp, Wallet,
} from 'lucide-react';
import { useApp } from '../store/AppContext';
import { categoryColor, fmtDate, fmtMoney } from '../lib/format';
import { CategoryIcon } from '../lib/icons';
import MonthSelect from '../components/ui/MonthSelect';
import { Card, EmptyState, SectionHeading, Skeleton } from '../components/ui/Primitives';
import {
  CategoryTrendLines, DailyTrend, MonthlyBars, WeeklyCompareBars,
} from '../components/charts/Charts';

function MiniStat({ label, value, sub, tone = 'text-ink', icon: Icon }) {
  return (
    <div className="panel flex items-start gap-2.5 p-3.5">
      {Icon && (
        <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-accent/10 text-accent">
          <Icon size={13} />
        </span>
      )}
      <div className="min-w-0">
        <p className="text-[10px] uppercase tracking-[0.12em] text-muted">{label}</p>
        <p className={clsx('stat-value mt-0.5 text-[15px]', tone)}>{value}</p>
        {sub && <p className="mt-0.5 text-[10px] text-muted">{sub}</p>}
      </div>
    </div>
  );
}

export default function Analytics() {
  const { summary, loading, currency } = useApp();

  const derived = useMemo(() => {
    if (!summary) return null;
    const s = summary;
    const catTrend = s.category_breakdown.map((c) => ({
      label: c.category.length > 9 ? `${c.category.slice(0, 8)}…` : c.category,
      current: c.total,
      previous: c.prev_total,
      category: c.category,
    }));
    const activeDays = s.daily_series.filter((d) => d.day <= (s.days_elapsed || s.days_in_month));
    const noSpend = activeDays.filter((d) => d.total === 0).length;
    const trimLeading = (series, min = 3) => {
      let start = 0;
      while (start < series.length - min && !series[start].total) start += 1;
      return series.slice(start);
    };
    return {
      catTrend,
      noSpend,
      avgTicket: s.transactions ? s.total_spent / s.transactions : 0,
      biggest: s.top_expenses?.[0],
      peakDay: s.largest_day,
      monthlySeries: trimLeading(s.monthly_series, 3),
      weeklySeries: trimLeading(s.weekly_series, 4),
    };
  }, [summary]);

  if (loading && !summary) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 rounded-2xl" />
        <Skeleton className="h-72 rounded-2xl" />
        <div className="grid gap-4 lg:grid-cols-2">
          <Skeleton className="h-64 rounded-2xl" />
          <Skeleton className="h-64 rounded-2xl" />
        </div>
      </div>
    );
  }
  if (!summary || !derived) return null;

  const s = summary;
  const cur = currency || s.currency;
  const isEmpty = s.expense_count_total === 0 || s.transactions === 0;

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* header strip */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-ink">
            <BarChart3 size={17} className="text-accent" /> Spending analytics
          </h2>
          <p className="mt-0.5 text-[11.5px] text-muted">
            {s.month_label} · {s.transactions} transaction(s) · {fmtMoney(s.total_spent, cur)} total
          </p>
        </div>
        <div className="flex items-center gap-2">
          <MonthSelect />
          <span className="hidden items-center gap-1.5 rounded-xl border border-line/[0.08] px-3 py-2 text-[11px] text-muted sm:flex">
            <Clock size={12} /> live from stored records
          </span>
        </div>
      </div>

      {isEmpty ? (
        <Card>
          <EmptyState
            icon={BarChart3}
            title={`No spending data for ${s.month_label}`}
            message="Analytics is generated from your stored expenses. Add a record or switch to another month to see charts."
          />
        </Card>
      ) : (
        <>
          {/* KPI strip */}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MiniStat label="Avg / day" value={fmtMoney(s.avg_daily, cur)} sub={`${s.days_elapsed} days elapsed`} icon={Clock} />
            <MiniStat label="Avg per transaction" value={fmtMoney(derived.avgTicket, cur)} sub={`${s.transactions} records`} icon={Receipt} />
            <MiniStat
              label="No-spend days"
              value={`${derived.noSpend} of ${s.days_elapsed || s.days_in_month}`}
              sub="zero-spend days this month"
              icon={CalendarRange}
            />
            <MiniStat
              label="Projected month-end"
              value={fmtMoney(s.projected_spend, cur)}
              sub={s.projected_spend > s.monthly_budget ? 'over budget' : 'within budget'}
              tone={s.projected_spend > s.monthly_budget ? 'text-danger' : 'text-accent'}
              icon={TrendingUp}
            />
          </div>

          {/* daily trend */}
          <Card hover>
            <SectionHeading
              icon={LineChart}
              title="Daily spending trend"
              subtitle={`Every day of ${s.month_label} · peak day ${derived.peakDay ? `${derived.peakDay.day} (${fmtMoney(derived.peakDay.total, cur)})` : '—'}`}
              action={
                <div className="hidden text-right sm:block">
                  <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Month total</p>
                  <p className="stat-value text-sm">{fmtMoney(s.total_spent, cur)}</p>
                </div>
              }
            />
            <div className="mt-4">
              <DailyTrend data={s.daily_series} currency={cur} height={250} />
            </div>
          </Card>

          {/* category + weekly comparison */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card hover>
              <SectionHeading
                icon={PieChart}
                title="Category breakdown"
                subtitle={`Compared with ${s.prev_month_label}${s.prev_total ? ` (${fmtMoney(s.prev_total, cur)})` : ''}`}
              />
              <div className="mt-4 space-y-3">
                {s.category_breakdown.filter((c) => c.total > 0 || c.prev_total > 0).map((c, i) => (
                  <div key={c.category} style={{ animation: `fadeUp .45s cubic-bezier(.16,1,.3,1) ${i * 40}ms both` }}>
                    <div className="flex items-center gap-2.5">
                      <span
                        className="grid h-7 w-7 shrink-0 place-items-center rounded-lg"
                        style={{ background: `${categoryColor(c.category)}1f`, color: categoryColor(c.category) }}
                      >
                        <CategoryIcon category={c.category} size={13} />
                      </span>
                      <span className="flex-1 truncate text-[12px] text-ink">{c.category}</span>
                      {c.change_pct !== null && (
                        <span
                          className={clsx(
                            'inline-flex items-center gap-0.5 rounded-md px-1 py-0.5 text-[10px] font-semibold',
                            c.change_pct > 0 ? 'bg-danger/12 text-danger' : 'bg-cyan/12 text-cyan'
                          )}
                        >
                          {c.change_pct > 0 ? <ArrowUpRight size={10} /> : <ArrowDownRight size={10} />}
                          {Math.abs(c.change_pct)}%
                        </span>
                      )}
                      <span className="w-16 text-right text-[12px] font-semibold text-ink">{fmtMoney(c.total, cur)}</span>
                    </div>
                    <div className="mt-1.5 flex items-center gap-2 pl-9">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-line/[0.08]">
                        <div
                          className="h-full rounded-full transition-[width] duration-700"
                          style={{ width: `${Math.max(c.pct, 1.5)}%`, background: categoryColor(c.category) }}
                        />
                      </div>
                      <span className="w-9 text-right text-[10px] text-muted">{c.pct}%</span>
                    </div>
                  </div>
                ))}
                {s.category_breakdown.length === 0 && (
                  <p className="py-6 text-center text-xs text-muted">No category data for this month.</p>
                )}
              </div>
            </Card>

            <Card hover>
              <SectionHeading
                icon={CalendarDays}
                title="Week by week"
                subtitle="Last 8 weeks (Monday–Sunday) · current week highlighted"
              />
              <div className="mt-4">
                <WeeklyCompareBars data={derived.weeklySeries} currency={cur} height={228} />
              </div>
              <div className="mt-2 grid grid-cols-2 gap-3 border-t border-line/[0.07] pt-3 text-[11px]">
                <div>
                  <p className="text-muted">Current week</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {fmtMoney(derived.weeklySeries[derived.weeklySeries.length - 1]?.total || 0, cur)}
                  </p>
                </div>
                <div>
                  <p className="text-muted">Previous week</p>
                  <p className="mt-0.5 font-semibold text-ink">
                    {fmtMoney(derived.weeklySeries[derived.weeklySeries.length - 2]?.total || 0, cur)}
                  </p>
                </div>
              </div>
            </Card>
          </div>

          {/* month over month + category trend */}
          <div className="grid gap-4 lg:grid-cols-2">
            <Card hover>
              <SectionHeading
                icon={BarChart3}
                title="Month over month"
                subtitle="Total spending across the last 6 months"
              />
              <div className="mt-4">
                <MonthlyBars data={derived.monthlySeries} currency={cur} height={220} />
              </div>
            </Card>

            <Card hover>
              <SectionHeading
                icon={TrendingUp}
                title="Category trend"
                subtitle="This month vs last month, by category"
              />
              <div className="mt-4">
                <CategoryTrendLines data={derived.catTrend} currency={cur} height={220} />
              </div>
              <div className="mt-2 flex items-center gap-4 text-[10.5px] text-muted">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-4 rounded-full bg-accent" /> This month
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-4 rounded-full bg-blue" /> Last month
                </span>
              </div>
            </Card>
          </div>

          {/* weekday pattern + top expenses */}
          <div className="grid gap-4 lg:grid-cols-3">
            <Card hover>
              <SectionHeading
                icon={CalendarRange}
                title="Weekday pattern"
                subtitle="Which days drain your wallet"
              />
              <div className="mt-4 space-y-2">
                {s.weekday_pattern.map((d, i) => {
                  const max = Math.max(...s.weekday_pattern.map((x) => x.total), 1);
                  return (
                    <div key={d.label} className="flex items-center gap-2.5">
                      <span className="w-8 text-[11px] font-medium text-muted">{d.label}</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-line/[0.08]">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-[#FFD166] to-[#FF8C32] transition-[width] duration-700"
                          style={{ width: `${(d.total / max) * 100}%`, animationDelay: `${i * 50}ms` }}
                        />
                      </div>
                      <span className="w-16 text-right text-[11px] font-semibold text-ink">{fmtMoney(d.total, cur)}</span>
                    </div>
                  );
                })}
              </div>
            </Card>

            <Card className="lg:col-span-2" hover>
              <SectionHeading
                icon={Wallet}
                title="Top expenses this month"
                subtitle="The five biggest single transactions"
              />
              <div className="mt-3 divide-y divide-line/[0.06]">
                {(s.top_expenses || []).map((e, i) => (
                  <div key={e.id ?? i} className="flex items-center gap-3 py-2.5">
                    <span className="grid h-6 w-6 shrink-0 place-items-center rounded-md bg-line/[0.06] text-[10px] font-bold text-muted">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[12px] font-medium text-ink">{e.name}</p>
                      <p className="text-[10px] text-muted">{e.category} · {fmtDate(e.date)}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-[12px] font-semibold text-ink">{fmtMoney(e.amount, cur)}</p>
                      <p className="text-[10px] text-muted">
                        {Math.round((e.amount / (s.monthly_budget || 1)) * 100)}% of budget
                      </p>
                    </div>
                  </div>
                ))}
                {(!s.top_expenses || s.top_expenses.length === 0) && (
                  <p className="py-6 text-center text-xs text-muted">Nothing recorded in this month.</p>
                )}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
