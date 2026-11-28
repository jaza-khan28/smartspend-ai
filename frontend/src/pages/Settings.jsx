import React, { useEffect, useState } from 'react';
import clsx from 'clsx';
import {
  BadgeCheck, Bot, Check, Database, Download, Info, KeyRound, LogOut, Moon, Palette,
  RotateCcw, Save, Settings as SettingsIcon, ShieldCheck, Sparkles, Sun, Trash2, TriangleAlert,
  User, UserX,
} from 'lucide-react';
import { api } from '../lib/api';
import { useApp } from '../store/AppContext';
import { useAuth } from '../store/AuthContext';
import { fmtDate, fmtMoney } from '../lib/format';
import { Spinner } from '../lib/icons';
import { Card, Modal, SectionHeading } from '../components/ui/Primitives';

const CURRENCIES = [
  { value: 'INR', label: 'INR ₹ Indian Rupee' },
  { value: 'USD', label: 'USD $ US Dollar' },
  { value: 'EUR', label: 'EUR € Euro' },
  { value: 'GBP', label: 'GBP £ Pound' },
];

export default function Settings() {
  const {
    profile, currency, expenses, summary, saveProfile, saving, theme, toggleTheme,
    loadDemo, resetData, notify, meta, exportCsv,
  } = useApp();
  const { user, logout } = useAuth();
  const [pwOpen, setPwOpen] = useState(false);
  const [pwForm, setPwForm] = useState({ current: '', next: '', confirm: '' });
  const [pwError, setPwError] = useState('');
  const [pwBusy, setPwBusy] = useState(false);
  const [delOpen, setDelOpen] = useState(false);
  const [delPw, setDelPw] = useState('');
  const [delError, setDelError] = useState('');
  const [delBusy, setDelBusy] = useState(false);
  const [form, setForm] = useState(() => ({
    name: profile?.name || '',
    monthly_income: profile?.monthly_income != null ? String(profile.monthly_income) : '',
    monthly_budget: profile ? String(profile.monthly_budget) : '',
    savings_target: profile ? String(profile.savings_target) : '',
    currency: profile?.currency || 'INR',
  }));
  const [errors, setErrors] = useState({});
  const [confirmClear, setConfirmClear] = useState(false);
  const [confirmDemo, setConfirmDemo] = useState(false);

  // keep the inputs in sync with the server profile (first load + after save)
  useEffect(() => {
    if (!profile) return;
    setForm({
      name: profile.name || '',
      monthly_income: profile.monthly_income != null ? String(profile.monthly_income) : '',
      monthly_budget: String(profile.monthly_budget ?? ''),
      savings_target: String(profile.savings_target ?? ''),
      currency: profile.currency || 'INR',
    });
  }, [profile]);

  const set = (k, v) => {
    setForm((f) => ({ ...f, [k]: v }));
    setErrors((e) => ({ ...e, [k]: undefined }));
  };

  const submit = async (e) => {
    e.preventDefault();
    const err = {};
    if (!form.name.trim()) err.name = 'Name is required';
    if (form.monthly_budget !== '' && Number(form.monthly_budget) < 0) err.monthly_budget = 'Budget cannot be negative';
    if (form.savings_target !== '' && Number(form.savings_target) < 0) err.savings_target = 'Cannot be negative';
    if (form.monthly_income !== '' && Number(form.monthly_income) < 0) err.monthly_income = 'Cannot be negative';
    setErrors(err);
    if (Object.keys(err).length) return;
    await saveProfile({
      name: form.name.trim(),
      monthly_income: form.monthly_income === '' ? 0 : Number(form.monthly_income),
      monthly_budget: form.monthly_budget === '' ? 0 : Number(form.monthly_budget),
      savings_target: Number(form.savings_target) || 0,
      currency: form.currency,
    });
  };

  const initials = form.name
    .split(' ')
    .map((w) => w[0])
    .join('')
    .slice(0, 2)
    .toUpperCase() || 'S';

  const exportAll = () => exportCsv({});

  const submitPassword = async (e) => {
    e.preventDefault();
    setPwError('');
    if (pwForm.next.length < 8 || !/\d/.test(pwForm.next)) {
      setPwError('New password needs at least 8 characters and one number.');
      return;
    }
    if (pwForm.next !== pwForm.confirm) {
      setPwError('New passwords do not match.');
      return;
    }
    setPwBusy(true);
    try {
      await api.changePassword({ current_password: pwForm.current, new_password: pwForm.next });
      setPwOpen(false);
      setPwForm({ current: '', next: '', confirm: '' });
      notify('Password updated — use it next time you sign in', 'success');
    } catch (err) {
      setPwError(err.message || 'Could not update the password.');
    } finally {
      setPwBusy(false);
    }
  };

  const submitDelete = async () => {
    setDelError('');
    setDelBusy(true);
    try {
      await api.deleteAccount(delPw);
      setDelOpen(false);
      await logout();
    } catch (err) {
      setDelError(err.message || 'Could not delete the account.');
    } finally {
      setDelBusy(false);
    }
  };

  return (
    <div className="space-y-4 sm:space-y-5">
      <div className="grid gap-4 lg:grid-cols-3">
        {/* -------------------------------------------------------- profile */}
        <Card className="lg:col-span-2">
          <SectionHeading
            icon={User}
            title="Profile & financial details"
            subtitle="Used across the dashboard, budget planner and AI suggestions"
          />
          <form onSubmit={submit} className="mt-5 space-y-4">
            <div className="flex items-center gap-4">
              <div className="grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-base font-bold text-[#1A0F04] shadow-glow">
                {initials}
              </div>
              <div>
                <p className="text-[13px] font-semibold text-ink">{form.name || 'Your name'}</p>
                <p className="text-[11px] text-muted">
                  {expenses.length} record(s) · joined {profile ? fmtDate(profile.created_at?.slice(0, 10), { withYear: true }) : '—'}
                </p>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label" htmlFor="s-name">Full name *</label>
                <input
                  id="s-name"
                  className={clsx('input', errors.name && 'border-danger/60')}
                  value={form.name}
                  maxLength={60}
                  onChange={(e) => set('name', e.target.value)}
                />
                {errors.name && <p className="mt-1 text-[11px] text-danger">{errors.name}</p>}
              </div>

              <div>
                <label className="label" htmlFor="s-budget">Monthly budget *</label>
                <input
                  id="s-budget"
                  type="number"
                  min="1"
                  step="1"
                  className={clsx('input', errors.monthly_budget && 'border-danger/60')}
                  value={form.monthly_budget}
                  onChange={(e) => set('monthly_budget', e.target.value)}
                />
                {errors.monthly_budget && <p className="mt-1 text-[11px] text-danger">{errors.monthly_budget}</p>}
              </div>

              <div>
                <label className="label" htmlFor="s-income">Monthly income <span className="normal-case tracking-normal text-muted/70">(optional)</span></label>
                <input
                  id="s-income"
                  type="number"
                  min="0"
                  step="1"
                  placeholder="Monthly take-home"
                  className="input"
                  value={form.monthly_income}
                  onChange={(e) => set('monthly_income', e.target.value)}
                />
                {errors.monthly_income && <p className="mt-1 text-[11px] text-danger">{errors.monthly_income}</p>}
              </div>

              <div>
                <label className="label" htmlFor="s-savings">Monthly savings target</label>
                <input
                  id="s-savings"
                  type="number"
                  min="0"
                  step="1"
                  className="input"
                  value={form.savings_target}
                  onChange={(e) => set('savings_target', e.target.value)}
                />
                {errors.savings_target && <p className="mt-1 text-[11px] text-danger">{errors.savings_target}</p>}
              </div>

              <div>
                <label className="label" htmlFor="s-currency">Currency</label>
                <select
                  id="s-currency"
                  className="input"
                  value={form.currency}
                  onChange={(e) => set('currency', e.target.value)}
                >
                  {CURRENCIES.map((c) => (
                    <option key={c.value} value={c.value} className="bg-surface text-ink">{c.label}</option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 pt-1">
              <p className="text-[10.5px] leading-relaxed text-muted">
                Income is optional and only used to enrich savings advice.
              </p>
              <button type="submit" id="s-save" disabled={saving} className="btn-primary !py-2 !text-xs">
                {saving ? <Spinner size={13} /> : <Save size={13} />} Save details
              </button>
            </div>
          </form>
        </Card>

        {/* ----------------------------------------------------- appearance */}
        <div className="space-y-4">
          <Card hover>
            <SectionHeading icon={Palette} title="Appearance" subtitle="Dark theme is tuned for long analytics sessions" />
            <div className="mt-4 grid grid-cols-2 gap-2.5">
              {[
                { id: 'dark', label: 'Dark', icon: Moon, colors: ['#0B0B0D', '#202024', '#FF8C32'] },
                { id: 'light', label: 'Light', icon: Sun, colors: ['#F6F6F7', '#FFFFFF', '#EA7016'] },
              ].map((opt) => {
                const active = theme === opt.id;
                return (
                  <button
                    key={opt.id}
                    onClick={() => { if (!active) toggleTheme(); }}
                    className={clsx(
                      'group rounded-xl border p-3 text-left transition-all duration-200',
                      active ? 'border-accent/50 bg-accent/10' : 'border-line/[0.09] hover:border-line/20'
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <opt.icon size={15} className={active ? 'text-accent' : 'text-muted'} />
                      {active && <Check size={13} className="text-accent" />}
                    </div>
                    <div className="mt-2.5 flex gap-1">
                      {opt.colors.map((c) => (
                        <span key={c} className="h-4 flex-1 rounded-sm border border-black/20" style={{ background: c }} />
                      ))}
                    </div>
                    <p className={clsx('mt-2 text-[11px] font-semibold', active ? 'text-ink' : 'text-muted')}>{opt.label} mode</p>
                  </button>
                );
              })}
            </div>
          </Card>

          <Card hover>
            <SectionHeading icon={Sparkles} title="AI engine" subtitle="Transparent about how answers are produced" />
            <div className="mt-3 space-y-2 text-[11px]">
              <div className="flex items-center justify-between rounded-lg border border-line/[0.08] px-3 py-2">
                <span className="text-muted">Active engine</span>
                <span className="font-semibold text-ink">{meta?.ai?.engine || 'rule-based'}</span>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-line/[0.08] px-3 py-2">
                <span className="text-muted">LLM API key</span>
                <span className={clsx('font-semibold', meta?.ai?.llm?.available ? 'text-cyan' : 'text-amber')}>
                  {meta?.ai?.llm?.available ? `configured · ${meta.ai.llm.model}` : 'not configured'}
                </span>
              </div>
              <p className="flex gap-1.5 rounded-lg bg-line/[0.05] px-3 py-2 leading-relaxed text-muted">
                <Info size={13} className="mt-0.5 shrink-0 text-accent" />
                Every reply is labelled with its source. Without an API key the built-in rule-based engine analyses your real SQLite records — no numbers are invented.
              </p>
            </div>
          </Card>
        </div>
      </div>


      {/* -------------------------------------------------- account & security */}
      <Card>
        <SectionHeading
          icon={ShieldCheck}
          title="Account & security"
          subtitle="The session, password and account this app is signed in as"
        />
        <div className="mt-4 grid gap-3 lg:grid-cols-2">
          <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-4">
            <div className="flex items-center gap-3">
              <div className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-[13px] font-bold text-[#1A0F04]">
                {initials}
              </div>
              <div className="min-w-0">
                <p className="truncate text-[13px] font-semibold text-ink">{profile?.name || user?.name}</p>
                <p className="truncate text-[11px] text-muted">{user?.email || profile?.email}</p>
              </div>
            </div>
            <div className="mt-3 space-y-1.5 text-[10.5px]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">User ID</span>
                <span className="truncate font-mono text-ink">{user?.id || '—'}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">Account created</span>
                <span className="text-ink">{profile ? fmtDate(profile.created_at?.slice(0, 10), { withYear: true }) : '—'}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">Password</span>
                <span className="text-ink">scrypt hash · never stored in plain text</span>
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-4">
            <p className="text-[12px] font-semibold text-ink">Session</p>
            <p className="mt-1 text-[10.5px] leading-relaxed text-muted">
              You stay signed in on this device until you sign out or the server-side session expires (30 days).
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button onClick={() => { setPwOpen((v) => !v); setPwError(''); }} className="btn-ghost !py-2 !text-xs">
                <KeyRound size={13} /> Change password
              </button>
              <button onClick={logout} className="btn-ghost !py-2 !text-xs">
                <LogOut size={13} /> Sign out
              </button>
              <button onClick={() => { setDelOpen(true); setDelError(''); }} className="btn-danger !py-2 !text-xs">
                <UserX size={13} /> Delete account
              </button>
            </div>

            {pwOpen && (
              <form onSubmit={submitPassword} className="mt-3 space-y-2 rounded-lg border border-line/[0.08] p-3">
                {[
                  { k: 'current', label: 'Current password' },
                  { k: 'next', label: 'New password' },
                  { k: 'confirm', label: 'Confirm new password' },
                ].map((f) => (
                  <div key={f.k}>
                    <label className="label" htmlFor={`pw-${f.k}`}>{f.label}</label>
                    <input
                      id={`pw-${f.k}`}
                      type="password"
                      className="input !py-2 text-[12px]"
                      autoComplete={f.k === 'current' ? 'current-password' : 'new-password'}
                      value={pwForm[f.k]}
                      onChange={(e) => setPwForm((p) => ({ ...p, [f.k]: e.target.value }))}
                    />
                  </div>
                ))}
                {pwError && <p className="text-[10.5px] text-danger">{pwError}</p>}
                <div className="flex items-center gap-2">
                  <button type="submit" disabled={pwBusy} className="btn-primary !py-1.5 !text-[11px]">
                    {pwBusy ? <Spinner size={12} /> : <Save size={12} />} Update password
                  </button>
                  <button type="button" onClick={() => setPwOpen(false)} className="text-[11px] text-muted hover:text-ink">
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </Card>

      <Modal
        open={delOpen}
        onClose={() => setDelOpen(false)}
        title="Delete this account?"
        subtitle="Your profile, settings and every expense will be removed from the database."
        width="max-w-md"
        footer={(
          <div className="flex justify-end gap-2">
            <button onClick={() => setDelOpen(false)} className="btn-ghost !py-2 !text-xs">Cancel</button>
            <button onClick={submitDelete} disabled={delBusy || !delPw} className="btn-danger !py-2 !text-xs">
              {delBusy ? <Spinner size={13} /> : <UserX size={13} />} Delete permanently
            </button>
          </div>
        )}
      >
        <div className="space-y-3">
          <p className="text-[12px] leading-relaxed text-muted">
            This cannot be undone. Confirm with your password to continue.
          </p>
          <input
            type="password"
            className="input !py-2 text-[12px]"
            placeholder="Your password"
            value={delPw}
            onChange={(e) => setDelPw(e.target.value)}
            autoComplete="current-password"
          />
          {delError && <p className="text-[11px] text-danger">{delError}</p>}
        </div>
      </Modal>

      {/* --------------------------------------------------------- data card */}
      <Card>
        <SectionHeading
          icon={Database}
          title="Data & privacy"
          subtitle="Every record is stored in SQLite and linked to your user id — nobody else can read it"
        />
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
            <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Records stored</p>
            <p className="stat-value mt-1 text-lg">{expenses.length}</p>
            <p className="mt-0.5 text-[10px] text-muted">across {summary?.months_available?.length || 0} month(s)</p>
          </div>
          <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
            <p className="text-[10px] uppercase tracking-[0.14em] text-muted">This month total</p>
            <p className="stat-value mt-1 text-lg">{fmtMoney(summary?.total_spent || 0, currency)}</p>
            <p className="mt-0.5 text-[10px] text-muted">{summary?.transactions || 0} transactions</p>
          </div>
          <div className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
            <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Budget used</p>
            <p className="stat-value mt-1 text-lg">{Math.round(summary?.budget_used_pct || 0)}%</p>
            <p className="mt-0.5 text-[10px] text-muted">of {fmtMoney(summary?.monthly_budget || 0, currency)}</p>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <button onClick={() => setConfirmDemo(true)} className="btn-ghost !py-2 !text-xs">
            <Sparkles size={13} /> Load demo data (3 months)
          </button>
          <button onClick={exportAll} className="btn-ghost !py-2 !text-xs">
            <Download size={13} /> Export all as CSV
          </button>
          <button onClick={() => setConfirmClear(true)} className="btn-danger !py-2 !text-xs">
            <Trash2 size={13} /> Clear all expenses
          </button>
        </div>
        <p className="mt-3 flex items-start gap-1.5 text-[10.5px] leading-relaxed text-muted">
          <TriangleAlert size={12} className="mt-0.5 shrink-0 text-amber" />
          Loading demo data replaces your current records. Clearing removes every expense permanently — the budget and
          profile stay untouched.
        </p>
      </Card>

      {/* ------------------------------------------------------------- about */}
      <Card>
        <SectionHeading icon={Info} title="About this project" subtitle="SmartSpend AI · B.Tech CSE (AI/ML) mini-project" />
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { title: 'Frontend', detail: 'React 18 · Vite · Tailwind CSS · Recharts · Lucide' },
            { title: 'Backend', detail: 'FastAPI + bearer-token auth, scrypt password hashing' },
            { title: 'Database', detail: 'SQLite — users, sessions, settings and expenses (per user id)' },
            { title: 'AI layer', detail: 'Rule-based financial engine + optional LLM adapter' },
          ].map((x) => (
            <div key={x.title} className="rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
              <div className="flex items-center gap-1.5">
                <BadgeCheck size={13} className="text-accent" />
                <p className="text-[11px] font-semibold text-ink">{x.title}</p>
              </div>
              <p className="mt-1.5 text-[10.5px] leading-relaxed text-muted">{x.detail}</p>
            </div>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2 text-[10.5px] text-muted">
          <span className="inline-flex items-center gap-1 rounded-md border border-line/10 px-2 py-1"><Bot size={11} /> assistant: /api/ai/chat</span>
          <span className="inline-flex items-center gap-1 rounded-md border border-line/10 px-2 py-1"><Database size={11} /> REST: /api/expenses</span>
          <span className="inline-flex items-center gap-1 rounded-md border border-line/10 px-2 py-1"><SettingsIcon size={11} /> v2.0.0</span>
        </div>
      </Card>

      {/* ------------------------------------------------------------ modals */}
      <Modal
        open={confirmClear}
        onClose={() => setConfirmClear(false)}
        title="Clear all expenses?"
        subtitle="This permanently deletes every stored record."
        width="max-w-md"
        footer={
          <div className="flex justify-end gap-2">
            <button onClick={() => setConfirmClear(false)} className="btn-ghost !py-2 !text-xs">Cancel</button>
            <button
              onClick={async () => { await resetData(); setConfirmClear(false); }}
              disabled={saving}
              className="btn-danger !py-2 !text-xs"
            >
              {saving ? <Spinner size={13} /> : <Trash2 size={13} />} Yes, delete all
            </button>
          </div>
        }
      >
        <p className="text-[12px] leading-relaxed text-muted">
          You are about to delete <span className="font-semibold text-ink">{expenses.length} expense record(s)</span>. Dashboard
          totals, charts and AI insights will reset to zero. Your profile, budget and savings target remain unchanged.
        </p>
      </Modal>

      <Modal
        open={confirmDemo}
        onClose={() => setConfirmDemo(false)}
        title="Load demo data?"
        subtitle="Replaces your current expenses with a realistic 2-month dataset."
        width="max-w-md"
        footer={
          <div className="flex justify-end gap-2">
            <button onClick={() => setConfirmDemo(false)} className="btn-ghost !py-2 !text-xs">Cancel</button>
            <button
              onClick={async () => { await loadDemo(); setConfirmDemo(false); }}
              disabled={saving}
              className="btn-primary !py-2 !text-xs"
            >
              {saving ? <Spinner size={13} /> : <Sparkles size={13} />} Load demo data
            </button>
          </div>
        }
      >
        <p className="text-[12px] leading-relaxed text-muted">
          The demo dataset contains roughly 90 transactions across {fmtDate(new Date().toISOString().slice(0, 10))} and the
          previous month, spread over all eight categories. It is generated by the backend and stored like real records, so
          you can edit or delete any of them. Current records will be removed.
        </p>
        <div className="mt-3 flex items-center gap-2 rounded-lg border border-amber/25 bg-amber/[0.07] px-3 py-2 text-[10.5px] text-amber">
          <RotateCcw size={12} /> Tip: export a CSV first if you want to keep your current data.
        </div>
      </Modal>
    </div>
  );
}
