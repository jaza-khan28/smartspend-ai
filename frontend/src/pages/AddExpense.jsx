import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import clsx from 'clsx';
import { ArrowRight, CheckCircle2, Lightbulb, ListOrdered, Plus, Sparkles, Wallet } from 'lucide-react';
import { useApp } from '../store/AppContext';
import { fmtMoney, relativeDay, categoryColor } from '../lib/format';
import { CategoryIcon } from '../lib/icons';
import ExpenseForm from '../components/expenses/ExpenseForm';
import { Card, EmptyState, ProgressBar, SectionHeading } from '../components/ui/Primitives';

export default function AddExpense() {
  const { addExpense, saving, summary, currency, expenses } = useApp();
  const [formKey, setFormKey] = useState(0);
  const [lastSaved, setLastSaved] = useState(null);

  const handleSubmit = async (values) => {
    try {
      const created = await addExpense(values);
      setLastSaved(created);
      setFormKey((k) => k + 1);
    } catch {
      /* toast already shows the validation error from the API */
    }
  };

  const todaySpent = summary?.today_spent ?? 0;
  const dailyLimit = summary?.daily_limit ?? 0;
  const todayPct = dailyLimit ? Math.min((todaySpent / dailyLimit) * 100, 100) : 0;

  return (
    <div className="grid gap-4 lg:grid-cols-3 lg:gap-5">
      <div className="lg:col-span-2">
        <Card>
          <SectionHeading
            icon={Plus}
            title="Record a new expense"
            subtitle="Fields marked * are required. Amounts are stored in your profile currency."
          />

          {lastSaved && (
            <div className="mt-4 flex animate-scale-in items-start gap-3 rounded-xl border border-cyan/25 bg-cyan/[0.06] px-3.5 py-3">
              <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-cyan" />
              <div className="min-w-0 flex-1 text-[11.5px] leading-relaxed text-muted">
                <span className="font-semibold text-ink">
                  {lastSaved.name} · {fmtMoney(lastSaved.amount, currency)} added.
                </span>{' '}
                Dashboard, charts and AI insights have been recalculated from your saved records.
              </div>
              <button
                onClick={() => setLastSaved(null)}
                className="shrink-0 text-[11px] font-semibold text-accent hover:underline"
              >
                Dismiss
              </button>
            </div>
          )}

          <div className="mt-5">
            <ExpenseForm key={formKey} onSubmit={handleSubmit} submitting={saving} submitLabel="Add expense" />
          </div>
        </Card>
      </div>

      <div className="space-y-4">
        <Card hover>
          <SectionHeading icon={Wallet} title="Today at a glance" subtitle={summary ? summary.month_label : ''} />
          <div className="mt-4 rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
            <div className="flex items-end justify-between">
              <div>
                <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Spent today</p>
                <p className="stat-value mt-1 text-lg">{fmtMoney(todaySpent, currency)}</p>
              </div>
              <p className="text-[11px] text-muted">
                limit <span className="font-semibold text-ink">{fmtMoney(dailyLimit, currency)}</span>
              </p>
            </div>
            <ProgressBar value={todayPct} tone={todayPct > 100 ? 'danger' : 'accent'} height={6} className="mt-3" />
            <p className="mt-2 text-[10.5px] text-muted">
              {todaySpent > dailyLimit
                ? `You are ${fmtMoney(todaySpent - dailyLimit, currency)} over today's suggested limit.`
                : `${fmtMoney(Math.max(dailyLimit - todaySpent, 0), currency)} left for today.`}
            </p>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <div className="rounded-lg border border-line/[0.08] px-3 py-2">
              <p className="text-[10px] uppercase tracking-wider text-muted">Month spent</p>
              <p className="mt-0.5 text-[12px] font-semibold text-ink">{fmtMoney(summary?.total_spent || 0, currency)}</p>
            </div>
            <div className="rounded-lg border border-line/[0.08] px-3 py-2">
              <p className="text-[10px] uppercase tracking-wider text-muted">Remaining</p>
              <p className={clsx('mt-0.5 text-[12px] font-semibold', (summary?.remaining_budget ?? 0) < 0 ? 'text-danger' : 'text-ink')}>
                {fmtMoney(summary?.remaining_budget || 0, currency)}
              </p>
            </div>
          </div>
        </Card>

        <Card hover>
          <SectionHeading icon={Lightbulb} title="Quick tips" subtitle="Small habits, real savings" />
          <ul className="mt-3 space-y-2.5 text-[11.5px] leading-relaxed text-muted">
            {[
              'Record spends the same day — memory fades faster than receipts.',
              'Use the description field for names of shops or apps; it makes search work.',
              'Log even ₹20 spends — small leaks sink the budget quietly.',
              'Pick the closest category instead of "Others" to keep insights sharp.',
            ].map((tip) => (
              <li key={tip} className="flex gap-2">
                <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-accent" />
                {tip}
              </li>
            ))}
          </ul>
          <Link to="/assistant" className="btn-ghost mt-4 w-full !py-2 !text-[11px]">
            <Sparkles size={13} /> Get personalised advice
          </Link>
        </Card>

        <Card hover>
          <SectionHeading
            icon={ListOrdered}
            title="Just added"
            subtitle="Latest three records"
            action={<Link to="/expenses" className="text-[11px] font-semibold text-accent hover:underline">All</Link>}
          />
          <div className="mt-3 space-y-1.5">
            {expenses.length === 0 && <EmptyState icon={ListOrdered} compact title="Nothing yet" message="Your first expense will appear here." />}
            {expenses.slice(0, 3).map((e) => (
              <div key={e.id} className="flex items-center gap-2.5 rounded-lg px-1.5 py-2 transition hover:bg-line/[0.06]">
                <span
                  className="grid h-7 w-7 shrink-0 place-items-center rounded-lg"
                  style={{ background: `${categoryColor(e.category)}1f`, color: categoryColor(e.category) }}
                >
                  <CategoryIcon category={e.category} size={13} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[11.5px] font-medium text-ink">{e.name}</p>
                  <p className="text-[10px] text-muted">{relativeDay(e.date)}</p>
                </div>
                <span className="text-[11.5px] font-semibold text-ink">−{fmtMoney(e.amount, currency)}</span>
              </div>
            ))}
          </div>
          <Link to="/dashboard" className="mt-3 inline-flex items-center gap-1 text-[11px] font-semibold text-accent hover:gap-2">
            Back to dashboard <ArrowRight size={12} />
          </Link>
        </Card>
      </div>
    </div>
  );
}
