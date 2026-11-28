import React, { useEffect, useMemo, useState } from 'react';
import clsx from 'clsx';
import {
  ArrowDownRight, ArrowUpRight, Calculator, Check, Gauge, PiggyBank, Save, Target,
  TrendingUp, Wallet,
} from 'lucide-react';
import { api } from '../lib/api';
import { useApp } from '../store/AppContext';
import { fmtMoney } from '../lib/format';
import { Spinner } from '../lib/icons';
import StatCard from '../components/ui/StatCard';
import { Card, ProgressBar, ProgressRing, SectionHeading, Skeleton } from '../components/ui/Primitives';

export default function Budget() {
  const { profile, summary, currency, saveProfile, saving, loading } = useApp();
  const cur = currency || 'INR';
  const [form, setForm] = useState({ monthly_budget: '', savings_target: '', monthly_income: '' });
  const [plan, setPlan] = useState(null);
  const [cut, setCut] = useState(15);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    if (profile) {
      setForm({
        monthly_budget: String(profile.monthly_budget ?? ''),
        savings_target: String(profile.savings_target ?? ''),
        monthly_income: profile.monthly_income != null ? String(profile.monthly_income) : '',
      });
      setDirty(false);
    }
  }, [profile]);

  useEffect(() => {
    api.dailyPlan().then(setPlan).catch(() => {});
  }, [profile?.monthly_budget]);

  const s = summary;
  const top = s?.top_category;
  const whatIf = useMemo(() => {
    if (!s || !top) return null;
    const saving = Math.round((top.total * cut) / 100);
    return {
      saving,
      newTotal: Math.round(s.total_spent - saving),
      newProjected: Math.round(s.projected_spend - saving),
      newRemaining: Math.round(s.remaining_budget + saving),
    };
  }, [s, top, cut]);

  const onSubmit = async (e) => {
    e.preventDefault();
    const budget = Number(form.monthly_budget);
    if (!form.monthly_budget || Number.isNaN(budget) || budget <= 0) return;
    await saveProfile({
      name: profile.name,
      monthly_income: form.monthly_income === '' ? null : Number(form.monthly_income),
      monthly_budget: budget,
      savings_target: Number(form.savings_target) || 0,
      currency: profile.currency,
    });
    setDirty(false);
  };

  if (loading && !summary) return <Skeleton className="h-96 rounded-2xl" />;
  if (!s) return null;

  const utilization = Math.min(s.budget_used_pct, 100);

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* KPI row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Monthly budget" value={s.monthly_budget} format={(v) => fmtMoney(v, cur)} icon={Target} tone="blue" />
        <StatCard
          label="Spent so far"
          value={s.total_spent}
          format={(v) => fmtMoney(v, cur)}
          icon={Wallet}
          tone="accent"
          progress={utilization}
          footer={<span>{Math.round(s.budget_used_pct)}% of budget used</span>}
        />
        <StatCard
          label="Remaining"
          value={Math.abs(s.remaining_budget)}
          format={(v) => `${s.remaining_budget < 0 ? '−' : ''}${fmtMoney(v, cur)}`}
          icon={Gauge}
          tone={s.remaining_budget < 0 ? 'danger' : 'cyan'}
          footer={<span>{fmtMoney(plan?.daily_limit || 0, cur)}/day for {s.days_remaining} day(s)</span>}
        />
        <StatCard
          label="Savings target"
          value={s.savings_target}
          format={(v) => fmtMoney(v, cur)}
          icon={PiggyBank}
          tone="gold"
          progress={s.savings_progress_pct}
          progressTone="gold"
          footer={<span>{s.savings_progress_pct}% covered by unspent budget</span>}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* savings progress */}
        <Card hover>
          <SectionHeading icon={PiggyBank} title="Savings progress" subtitle={`${s.month_label} · target ${fmtMoney(s.savings_target, cur)}`} />
          <div className="mt-4 flex items-center gap-4">
            <ProgressRing value={s.savings_progress_pct} size={120} stroke={11} tone="#FFD166" sublabel="of goal">
              <div className="text-center">
                <p className="stat-value text-[20px] leading-none">{s.savings_progress_pct}%</p>
                <p className="mt-1 text-[9px] uppercase tracking-[0.16em] text-muted">of goal</p>
              </div>
            </ProgressRing>
            <div className="min-w-0 flex-1 space-y-2 text-[11.5px]">
              <div className="flex justify-between gap-2">
                <span className="text-muted">Unspent budget</span>
                <span className="font-semibold text-ink">{fmtMoney(Math.max(s.remaining_budget, 0), cur)}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-muted">Target</span>
                <span className="font-semibold text-ink">{fmtMoney(s.savings_target, cur)}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-muted">Gap to goal</span>
                <span className={clsx('font-semibold', s.remaining_budget >= s.savings_target ? 'text-cyan' : 'text-amber')}>
                  {fmtMoney(Math.max(s.savings_target - Math.max(s.remaining_budget, 0), 0), cur)}
                </span>
              </div>
              <p className="pt-1 text-[10.5px] leading-relaxed text-muted">
                {s.remaining_budget >= s.savings_target
                  ? 'Your target is already protected — every extra saving strengthens it.'
                  : `Trim about ${fmtMoney(Math.max(s.savings_target - Math.max(s.remaining_budget, 0), 0) / Math.max(s.days_remaining, 1), cur)}/day to reach the goal.`}
              </p>
            </div>
          </div>
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-line/[0.07] bg-surface/50 px-3 py-2.5">
            <PiggyBank size={13} className="mt-0.5 shrink-0 text-gold" />
            <p className="text-[10.5px] leading-relaxed text-muted">
              Anything left of your budget when the month ends counts as savings. Progress above is calculated as{' '}
              <span className="text-ink">unspent budget ÷ savings target</span> — it can never exceed 100%.
            </p>
          </div>
        </Card>

        {/* budget editor */}
        <Card hover className="lg:col-span-2">
          <SectionHeading
            icon={Save}
            title="Update your financial plan"
            subtitle="Changes recalculate the remaining budget, daily limits and every AI insight"
          />
          <form onSubmit={onSubmit} className="mt-4 grid gap-3 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="b-budget">Monthly budget *</label>
              <input
                id="b-budget"
                type="number"
                min="1"
                step="1"
                className="input"
                value={form.monthly_budget}
                onChange={(e) => { setForm((f) => ({ ...f, monthly_budget: e.target.value })); setDirty(true); }}
              />
            </div>
            <div>
              <label className="label" htmlFor="b-savings">Savings target</label>
              <input
                id="b-savings"
                type="number"
                min="0"
                step="1"
                className="input"
                value={form.savings_target}
                onChange={(e) => { setForm((f) => ({ ...f, savings_target: e.target.value })); setDirty(true); }}
              />
            </div>
            <div>
              <label className="label" htmlFor="b-income">Monthly income</label>
              <input
                id="b-income"
                type="number"
                min="0"
                step="1"
                placeholder="Optional"
                className="input"
                value={form.monthly_income}
                onChange={(e) => { setForm((f) => ({ ...f, monthly_income: e.target.value })); setDirty(true); }}
              />
            </div>
            <div className="sm:col-span-3 flex flex-wrap items-center justify-between gap-3">
              <p className="text-[10.5px] text-muted">
                {dirty ? 'Unsaved changes — save to update the dashboard.' : 'Your plan is up to date.'}
              </p>
              <button type="submit" disabled={saving || !dirty} className="btn-primary !py-2 !text-xs">
                {saving ? <Spinner size={13} /> : <Check size={13} />} Save plan
              </button>
            </div>
          </form>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
              <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Budget pace</p>
              <div className="mt-2.5 space-y-2.5">
                <div>
                  <div className="flex justify-between text-[10.5px]">
                    <span className="text-muted">Budget used</span>
                    <span className="font-semibold text-ink">{Math.round(s.budget_used_pct)}%</span>
                  </div>
                  <ProgressBar value={s.budget_used_pct} height={6} tone={s.budget_used_pct > 100 ? 'danger' : 'accent'} className="mt-1" />
                </div>
                <div>
                  <div className="flex justify-between text-[10.5px]">
                    <span className="text-muted">Month elapsed</span>
                    <span className="font-semibold text-ink">{Math.round(s.time_elapsed_pct)}%</span>
                  </div>
                  <ProgressBar value={s.time_elapsed_pct} height={6} tone="info" className="mt-1" />
                </div>
              </div>
              <p className="mt-2.5 text-[10.5px] leading-relaxed text-muted">
                {s.on_track
                  ? 'Spending is behind the calendar — comfortable position.'
                  : 'Spending is running ahead of the calendar. Keep the daily limit to recover.'}
              </p>
            </div>
            <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
              <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Daily plan</p>
              <p className="stat-value mt-2 text-lg text-accent">{fmtMoney(plan?.daily_limit || 0, cur)}<span className="ml-1 text-[10px] font-normal text-muted">/day</span></p>
              <div className="mt-2 space-y-1 text-[10.5px] text-muted">
                <p>Remaining: <span className="font-semibold text-ink">{fmtMoney(plan?.remaining || 0, cur)}</span></p>
                <p>Days left: <span className="font-semibold text-ink">{plan?.days_remaining ?? s.days_remaining}</span></p>
                <p>Today available: <span className="font-semibold text-accent">{fmtMoney(plan?.today_available || 0, cur)}</span></p>
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* what-if simulator + category caps */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card hover>
          <SectionHeading
            icon={Calculator}
            title="What-if savings simulator"
            subtitle={top ? `Trim your biggest category (${top.category}) and see the impact` : 'Add expenses to unlock the simulator'}
          />
          {top && whatIf ? (
            <div className="mt-4">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-muted">Cut {cut}% from {top.category} ({fmtMoney(top.total, cur)})</span>
                <span className="rounded-md border border-accent/30 px-1.5 py-0.5 text-[10px] font-bold text-accent">
                  saves {fmtMoney(whatIf.saving, cur)}
                </span>
              </div>
              <input
                type="range"
                min="5"
                max="40"
                step="5"
                value={cut}
                onChange={(e) => setCut(Number(e.target.value))}
                className="mt-3 h-1.5 w-full cursor-pointer appearance-none rounded-full bg-line/10 accent-[#FF8C32]"
                style={{ accentColor: '#FF8C32' }}
                aria-label="Percentage cut"
              />
              <div className="mt-1 flex justify-between text-[9.5px] text-muted"><span>5%</span><span>40%</span></div>

              <div className="mt-4 grid grid-cols-3 gap-2">
                {[
                  { label: 'New month spend', value: fmtMoney(whatIf.newTotal, cur) },
                  { label: 'New projection', value: fmtMoney(whatIf.newProjected, cur) },
                  { label: 'New remaining', value: fmtMoney(whatIf.newRemaining, cur) },
                ].map((x) => (
                  <div key={x.label} className="rounded-lg border border-line/[0.08] bg-surface/60 px-2.5 py-2">
                    <p className="text-[9.5px] uppercase tracking-wider text-muted">{x.label}</p>
                    <p className="mt-0.5 text-[12px] font-semibold text-ink">{x.value}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-[10.5px] leading-relaxed text-muted">
                A {cut}% cut on {top.category.toLowerCase()} is roughly {fmtMoney((top.total * cut) / 100 / Math.max(s.days_remaining, 1), cur)} less per day for the rest of the month,
                taking your projected month-end spend to {fmtMoney(whatIf.newProjected, cur)}
                {whatIf.newProjected <= s.monthly_budget ? ' — inside your budget.' : ` — still ${fmtMoney(whatIf.newProjected - s.monthly_budget, cur)} over budget.`}
              </p>
            </div>
          ) : (
            <p className="mt-4 rounded-xl border border-dashed border-line/10 px-3 py-6 text-center text-[11px] text-muted">
              Record at least one expense to run simulations.
            </p>
          )}
        </Card>

        <Card hover>
          <SectionHeading
            icon={TrendingUp}
            title="Suggested category caps"
            subtitle="Per-day limits based on your current mix (20% trimmed)"
          />
          <div className="mt-4 space-y-2.5">
            {(plan?.category_caps || []).length === 0 && (
              <p className="py-6 text-center text-[11px] text-muted">No category data yet.</p>
            )}
            {(plan?.category_caps || []).map((c) => (
              <div key={c.category} className="flex items-center justify-between rounded-lg border border-line/[0.07] px-3 py-2">
                <div className="min-w-0">
                  <p className="truncate text-[11.5px] font-medium text-ink">{c.category}</p>
                  <p className="text-[10px] text-muted">{c.share_pct}% of your spending</p>
                </div>
                <span className="text-[11.5px] font-semibold text-accent">{fmtMoney(c.daily_cap, cur)}/day</span>
              </div>
            ))}
          </div>
          <div className="mt-3 flex items-center justify-between rounded-lg bg-line/[0.05] px-3 py-2 text-[10.5px] text-muted">
            <span>Month over month</span>
            <span className="inline-flex items-center gap-1 font-semibold text-ink">
              {s.month_change_pct === null ? 'no baseline' : (
                <>
                  {s.month_change_pct > 0 ? <ArrowUpRight size={11} className="text-danger" /> : <ArrowDownRight size={11} className="text-cyan" />}
                  {Math.abs(s.month_change_pct)}% vs {s.prev_month_label}
                </>
              )}
            </span>
          </div>
        </Card>
      </div>
    </div>
  );
}
