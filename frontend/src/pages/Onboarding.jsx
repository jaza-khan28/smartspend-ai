import React, { useState } from 'react';
import clsx from 'clsx';
import {
  ArrowRight, Check, CircleCheck, CirclePlus, Loader2, Sparkles, TriangleAlert, Wallet,
} from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../store/AuthContext';
import { useApp } from '../store/AppContext';
import { fmtMoney } from '../lib/format';

const CURRENCIES = ['INR', 'USD', 'EUR', 'GBP'];

/**
 * First run for a brand-new account. Every field starts empty/zero — no demo
 * income, no demo budget, no demo expenses. Whatever is typed here is saved to
 * this user's row in `user_settings` and drives every page afterwards.
 */
export default function Onboarding() {
  const { profile, user, refreshProfile, logout } = useAuth();
  const app = useApp();
  const [form, setForm] = useState({
    income: '',
    budget: '',
    savings: '',
    currency: profile?.currency || 'INR',
    demo: false,
  });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [serverError, setServerError] = useState('');

  const set = (k, v) => {
    setForm((f) => ({ ...f, [k]: v }));
    setErrors((e) => ({ ...e, [k]: undefined }));
    setServerError('');
  };

  const perDay = Number(form.budget) > 0 ? Math.round(Number(form.budget) / 30) : 0;

  const save = async (skip = false) => {
    if (busy) return;
    const err = {};
    if (!skip) {
      if (form.budget !== '' && Number(form.budget) < 0) err.budget = 'Budget cannot be negative';
      if (form.income !== '' && Number(form.income) < 0) err.income = 'Income cannot be negative';
      if (form.savings !== '' && Number(form.savings) < 0) err.savings = 'Savings goal cannot be negative';
      setErrors(err);
      if (Object.keys(err).length) return;
    }
    setBusy(true);
    setServerError('');
    try {
      await api.updateProfile({
        name: profile?.name || user?.name || 'Student',
        monthly_income: skip || form.income === '' ? 0 : Number(form.income),
        monthly_budget: skip || form.budget === '' ? 0 : Number(form.budget),
        savings_target: skip || form.savings === '' ? 0 : Number(form.savings),
        currency: form.currency,
      });
      if (form.demo) {
        await api.loadDemo(2);
      }
      await refreshProfile();
      if (app?.refresh) await app.refresh();
    } catch (e) {
      setServerError(e.message || 'Could not save your financial profile.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-canvas">
      <div className="pointer-events-none absolute -left-24 top-10 h-[380px] w-[380px] rounded-full bg-accent/[0.12] blur-[120px]" />
      <div className="relative mx-auto flex min-h-screen w-full max-w-[1080px] flex-col justify-center gap-8 px-5 py-10 lg:flex-row lg:items-center lg:gap-14">
        {/* ------------------------------------------------------- narrative */}
        <div className="flex-1">
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-[#FFA14F] via-[#FF8C32] to-[#F2740F] shadow-glow">
              <Wallet size={19} className="text-[#1A0F04]" strokeWidth={2.4} />
            </div>
            <div className="leading-tight">
              <p className="text-[15px] font-semibold tracking-tight text-ink">
                SmartSpend <span className="text-accent">AI</span>
              </p>
              <p className="text-[10px] uppercase tracking-[0.16em] text-muted">Personal finance</p>
            </div>
          </div>

          <p className="mt-9 inline-flex items-center gap-1.5 rounded-full border border-accent/30 bg-accent/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-accent">
            <Sparkles size={11} /> Step 3 of 3 · your numbers
          </p>
          <h1 className="mt-3 max-w-md text-[30px] font-semibold leading-[1.15] tracking-tight text-ink">
            Let&apos;s set up your financial profile
          </h1>
          <p className="mt-3 max-w-md text-[12.5px] leading-relaxed text-muted">
            Your account is created and verified on the server. Nothing is pre-filled — enter your own
            income, budget and savings goal, and every dashboard number, chart and AI answer will be
            calculated from them.
          </p>

          <div className="mt-7 max-w-md space-y-2.5">
            <div className="flex items-center gap-3 rounded-xl border border-cyan/25 bg-cyan/[0.07] px-3.5 py-2.5">
              <CircleCheck size={16} className="shrink-0 text-cyan" />
              <div>
                <p className="text-[12px] font-semibold text-ink">Account created</p>
                <p className="text-[10.5px] text-muted">{user?.email}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 rounded-xl border border-accent/30 bg-accent/[0.08] px-3.5 py-2.5">
              <CirclePlus size={16} className="shrink-0 text-accent" />
              <div>
                <p className="text-[12px] font-semibold text-ink">Set your numbers</p>
                <p className="text-[10.5px] text-muted">Income · budget · savings goal — editable any time in Settings</p>
              </div>
            </div>
            <div className="flex items-center gap-3 rounded-xl border border-line/[0.08] bg-line/[0.04] px-3.5 py-2.5">
              <CirclePlus size={16} className="shrink-0 text-muted" />
              <div>
                <p className="text-[12px] font-semibold text-ink">Record expenses</p>
                <p className="text-[10.5px] text-muted">Charts, budget tracking and AI insights fill in as you go</p>
              </div>
            </div>
          </div>
        </div>

        {/* ------------------------------------------------------------ form */}
        <div className="w-full max-w-[440px]">
          <div className="card p-6">
            <h2 className="text-[17px] font-semibold tracking-tight text-ink">Your monthly numbers</h2>
            <p className="mt-1 text-[11.5px] leading-relaxed text-muted">
              Start at zero — leaving a field empty simply keeps it at 0.
            </p>

            {serverError && (
              <div className="mt-4 flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-[11.5px] text-danger">
                <TriangleAlert size={13} className="mt-0.5 shrink-0" /> {serverError}
              </div>
            )}

            <div className="mt-5 grid gap-3.5 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="ob-income">Monthly income</label>
                <input
                  id="ob-income" type="number" min="0" step="1" inputMode="numeric"
                  className="input" placeholder="0" value={form.income}
                  onChange={(e) => set('income', e.target.value)}
                />
                {errors.income && <p className="mt-1 text-[10.5px] text-danger">{errors.income}</p>}
              </div>
              <div>
                <label className="label" htmlFor="ob-budget">Monthly budget</label>
                <input
                  id="ob-budget" type="number" min="0" step="1" inputMode="numeric"
                  className="input" placeholder="0" value={form.budget}
                  onChange={(e) => set('budget', e.target.value)}
                />
                {errors.budget && <p className="mt-1 text-[10.5px] text-danger">{errors.budget}</p>}
              </div>
              <div>
                <label className="label" htmlFor="ob-savings">Savings goal</label>
                <input
                  id="ob-savings" type="number" min="0" step="1" inputMode="numeric"
                  className="input" placeholder="0" value={form.savings}
                  onChange={(e) => set('savings', e.target.value)}
                />
                {errors.savings && <p className="mt-1 text-[10.5px] text-danger">{errors.savings}</p>}
              </div>
              <div>
                <label className="label" htmlFor="ob-currency">Currency</label>
                <select
                  id="ob-currency" className="input" value={form.currency}
                  onChange={(e) => set('currency', e.target.value)}
                >
                  {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
            </div>

            <p className="mt-3 text-[10.5px] text-muted" id="ob-perday">
              {perDay > 0
                ? `That is about ${fmtMoney(perDay, form.currency)} per day across a 30-day month.`
                : 'Enter a budget to see your daily allowance.'}
            </p>

            <label
              className={clsx(
                'mt-4 flex cursor-pointer items-start gap-2.5 rounded-xl border px-3 py-2.5 transition',
                form.demo ? 'border-accent/40 bg-accent/[0.08]' : 'border-line/[0.09] bg-line/[0.03] hover:border-line/20'
              )}
            >
              <input
                type="checkbox" id="ob-demo" checked={form.demo}
                onChange={(e) => set('demo', e.target.checked)}
                className="mt-0.5 h-3.5 w-3.5 accent-[#FF8C32]"
              />
              <span>
                <span className="block text-[11.5px] font-semibold text-ink">Also load 2 months of demo expenses</span>
                <span className="block text-[10px] leading-relaxed text-muted">
                  Optional — sample records you can edit or delete. Left unticked, the tracker starts completely empty.
                </span>
              </span>
            </label>

            <button id="ob-save" onClick={() => save(false)} disabled={busy} className="btn-primary mt-5 w-full !py-2.5">
              {busy ? <Loader2 size={15} className="animate-spin" /> : <ArrowRight size={15} />}
              Save & open dashboard
            </button>
            <div className="mt-2 flex items-center justify-between gap-2">
              <button
                id="ob-skip"
                onClick={() => save(true)}
                disabled={busy}
                className="text-[11px] font-semibold text-muted transition hover:text-ink"
              >
                Skip for now
              </button>
              <button
                onClick={logout}
                className="text-[11px] font-semibold text-muted transition hover:text-ink"
              >
                Sign out
              </button>
            </div>

            <p className="mt-3 flex items-start gap-1.5 text-[10px] leading-relaxed text-muted/80">
              <Check size={11} className="mt-0.5 shrink-0 text-cyan" />
              Saved to your account on the server — you can change these values any time in Profile / Settings.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
