import React, { useState } from 'react';
import clsx from 'clsx';
import {
  ArrowRight, Check, Eye, EyeOff, Loader2, LockKeyhole, Mail, ShieldCheck,
  Sparkles, TriangleAlert, User, Wallet,
} from 'lucide-react';
import { useAuth } from '../store/AuthContext';

const CURRENCIES = ['INR', 'USD', 'EUR', 'GBP'];

function BrandPanel() {
  return (
    <div className="relative hidden overflow-hidden lg:flex lg:w-[46%] lg:flex-col lg:justify-between lg:p-10">
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.35]"
        style={{
          backgroundImage:
            'linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)',
          backgroundSize: '44px 44px',
          maskImage: 'radial-gradient(ellipse at 20% 20%, black, transparent 75%)',
        }}
      />
      <div className="pointer-events-none absolute -left-24 top-1/3 h-72 w-72 rounded-full bg-accent/20 blur-[110px]" />

      <div className="relative">
        <div className="flex items-center gap-3">
          <div className="relative">
            <div className="absolute inset-0 rounded-2xl bg-accent/40 blur-md" />
            <div className="relative grid h-11 w-11 place-items-center rounded-2xl bg-gradient-to-br from-[#FFA14F] via-[#FF8C32] to-[#F2740F] shadow-glow">
              <Wallet size={20} className="text-[#1A0F04]" strokeWidth={2.4} />
            </div>
          </div>
          <div className="leading-tight">
            <p className="text-[16px] font-semibold tracking-tight text-ink">
              SmartSpend <span className="text-accent">AI</span>
            </p>
            <p className="text-[10px] uppercase tracking-[0.16em] text-muted">Personal finance</p>
          </div>
        </div>

        <h2 className="mt-12 max-w-sm text-[34px] font-semibold leading-[1.12] tracking-tight text-ink">
          Your money data,
          <br />
          <span className="text-accent">locked to you.</span>
        </h2>
        <p className="mt-4 max-w-sm text-[13px] leading-relaxed text-muted">
          Every expense, budget and AI insight is stored against your own account on the server —
          nobody else who signs in can see it.
        </p>

        <div className="mt-9 max-w-sm space-y-3">
          {[
            { icon: LockKeyhole, title: 'Passwords are hashed, never stored', text: 'scrypt with a unique random salt per account.' },
            { icon: ShieldCheck, title: 'Server-side session tokens', text: 'Only a SHA-256 fingerprint is kept in the database.' },
            { icon: Sparkles, title: 'AI reads only your records', text: 'Insights are computed from your own stored expenses.' },
          ].map((f) => (
            <div key={f.title} className="flex items-start gap-3 rounded-xl border border-line/[0.08] bg-line/[0.04] px-3.5 py-3">
              <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-accent/12 text-accent">
                <f.icon size={15} />
              </span>
              <div>
                <p className="text-[12px] font-semibold text-ink">{f.title}</p>
                <p className="mt-0.5 text-[10.5px] leading-relaxed text-muted">{f.text}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <p className="relative text-[10.5px] leading-relaxed text-muted/70">
        SmartSpend AI · B.Tech CSE (AI/ML) mini-project · FastAPI + SQLite
      </p>
    </div>
  );
}

function Field({ id, label, icon: Icon, hint, error, children }) {
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      <div className="relative">
        {Icon && <Icon size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />}
        {children}
      </div>
      {error ? (
        <p className="mt-1.5 flex items-center gap-1 text-[10.5px] text-danger">
          <TriangleAlert size={11} /> {error}
        </p>
      ) : hint ? (
        <p className="mt-1.5 text-[10.5px] text-muted">{hint}</p>
      ) : null}
    </div>
  );
}

function PasswordInput({ id, value, onChange, autoComplete, placeholder, onEnter }) {
  const [shown, setShown] = useState(false);
  return (
    <div className="relative">
      <LockKeyhole size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
      <input
        id={id}
        type={shown ? 'text' : 'password'}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && onEnter) onEnter(); }}
        autoComplete={autoComplete}
        placeholder={placeholder}
        className="input !pl-9 !pr-10"
      />
      <button
        type="button"
        onClick={() => setShown((s) => !s)}
        className="absolute right-2.5 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded text-muted transition hover:text-ink"
        aria-label={shown ? 'Hide password' : 'Show password'}
      >
        {shown ? <EyeOff size={14} /> : <Eye size={14} />}
      </button>
    </div>
  );
}

export default function Auth() {
  const { login, register, notice, setNotice } = useAuth();
  const [mode, setMode] = useState('login');
  const [form, setForm] = useState({ name: '', email: '', password: '', confirm: '', currency: 'INR' });
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [busy, setBusy] = useState(false);

  const set = (k, v) => {
    setForm((f) => ({ ...f, [k]: v }));
    setErrors((e) => ({ ...e, [k]: undefined }));
    setServerError('');
  };

  const switchMode = (next) => {
    setMode(next);
    setErrors({});
    setServerError('');
    setNotice('');
    setForm((f) => ({ ...f, password: '', confirm: '' }));
  };

  const validate = () => {
    const err = {};
    if (!form.email.trim()) err.email = 'Email is required';
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(form.email.trim())) err.email = 'Enter a valid email address';
    if (!form.password) err.password = 'Password is required';
    if (mode === 'signup') {
      if (!form.name.trim()) err.name = 'Your name is required';
      if (form.password && form.password.length < 8) err.password = 'Use at least 8 characters and include a number';
      else if (form.password && !/\d/.test(form.password)) err.password = 'Include at least one number';
      if (form.password !== form.confirm) err.confirm = 'Passwords do not match';
    }
    setErrors(err);
    return Object.keys(err).length === 0;
  };

  const submit = async (e) => {
    e.preventDefault();
    if (busy || !validate()) return;
    setBusy(true);
    setServerError('');
    try {
      if (mode === 'login') {
        await login(form.email.trim(), form.password);
      } else {
        await register({
          name: form.name.trim(),
          email: form.email.trim().toLowerCase(),
          password: form.password,
          currency: form.currency,
        });
      }
      // AuthProvider flips the app into the onboarding / dashboard view.
    } catch (err) {
      const message = err.message || 'Something went wrong';
      setServerError(message);
      if (err.status === 409) {
        setErrors({ email: 'That email is already registered — sign in instead.' });
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-canvas">
      <div className="pointer-events-none absolute -right-32 -top-32 h-[420px] w-[420px] rounded-full bg-accent/[0.12] blur-[120px]" />
      <div className="relative mx-auto flex min-h-screen w-full max-w-[1180px] flex-col lg:flex-row">
        <BrandPanel />

        <div className="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
          <div className="w-full max-w-[420px]">
            {/* mobile brand */}
            <div className="mb-7 flex items-center gap-2.5 lg:hidden">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] shadow-glow">
                <Wallet size={18} className="text-[#1A0F04]" strokeWidth={2.4} />
              </div>
              <div className="leading-tight">
                <p className="text-[15px] font-semibold tracking-tight text-ink">
                  SmartSpend <span className="text-accent">AI</span>
                </p>
                <p className="text-[9.5px] uppercase tracking-[0.16em] text-muted">Personal finance</p>
              </div>
            </div>

            <div className="card p-6 sm:p-7">
              <div className="mb-5 grid grid-cols-2 gap-1 rounded-xl border border-line/[0.08] bg-line/[0.04] p-1">
                {[
                  { id: 'login', label: 'Sign in' },
                  { id: 'signup', label: 'Create account' },
                ].map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => switchMode(t.id)}
                    className={clsx(
                      'rounded-lg px-3 py-2 text-[12px] font-semibold transition-all duration-200',
                      mode === t.id
                        ? 'bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-[#1A0F04] shadow-glow'
                        : 'text-muted hover:text-ink'
                    )}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <h1 className="text-[19px] font-semibold tracking-tight text-ink">
                {mode === 'login' ? 'Welcome back' : 'Create your account'}
              </h1>
              <p className="mt-1 text-[11.5px] leading-relaxed text-muted">
                {mode === 'login'
                  ? 'Use the email and password you registered with — your expenses and settings are waiting.'
                  : 'One account keeps your expenses, budgets and AI insights separate from everyone else.'}
              </p>

              {(serverError || notice) && (
                <div
                  className={clsx(
                    'mt-4 flex items-start gap-2 rounded-xl border px-3 py-2.5 text-[11.5px] leading-relaxed',
                    serverError ? 'border-danger/30 bg-danger/10 text-danger' : 'border-cyan/30 bg-cyan/10 text-cyan'
                  )}
                >
                  <TriangleAlert size={13} className="mt-0.5 shrink-0" />
                  <span>{serverError || notice}</span>
                </div>
              )}

              <form onSubmit={submit} className="mt-5 space-y-3.5" noValidate>
                {mode === 'signup' && (
                  <Field id="a-name" label="Full name" icon={User} error={errors.name}>
                    <input
                      id="a-name"
                      className="input !pl-9"
                      value={form.name}
                      onChange={(e) => set('name', e.target.value)}
                      autoComplete="name"
                      placeholder="Your name"
                    />
                  </Field>
                )}

                <Field id="a-email" label="Email address" icon={Mail} error={errors.email}>
                  <input
                    id="a-email"
                    type="email"
                    className="input !pl-9"
                    value={form.email}
                    onChange={(e) => set('email', e.target.value)}
                    autoComplete="email"
                    placeholder="you@gmail.com"
                    inputMode="email"
                  />
                </Field>

                <Field
                  id="a-password"
                  label="Password"
                  error={errors.password}
                  hint={mode === 'signup' ? 'At least 8 characters, with a letter and a number.' : undefined}
                >
                  <PasswordInput
                    id="a-password"
                    value={form.password}
                    onChange={(v) => set('password', v)}
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    placeholder="••••••••"
                    onEnter={submit}
                  />
                </Field>

                {mode === 'signup' && (
                  <>
                    <Field id="a-confirm" label="Confirm password" error={errors.confirm}>
                      <PasswordInput
                        id="a-confirm"
                        value={form.confirm}
                        onChange={(v) => set('confirm', v)}
                        autoComplete="new-password"
                        placeholder="••••••••"
                        onEnter={submit}
                      />
                    </Field>
                    <Field id="a-currency" label="Currency">
                      <select
                        id="a-currency"
                        className="input"
                        value={form.currency}
                        onChange={(e) => set('currency', e.target.value)}
                      >
                        {CURRENCIES.map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </Field>
                  </>
                )}

                <button type="submit" id="a-submit" className="btn-primary w-full !py-2.5" disabled={busy}>
                  {busy ? <Loader2 size={15} className="animate-spin" /> : <ArrowRight size={15} />}
                  {mode === 'login' ? 'Sign in' : 'Create account'}
                </button>
              </form>

              <p className="mt-4 flex items-start gap-1.5 rounded-lg border border-amber/25 bg-amber/[0.07] px-3 py-2 text-[10.5px] leading-relaxed text-amber">
                <TriangleAlert size={12} className="mt-0.5 shrink-0" />
                <span>
                  Email verification is <strong>not configured</strong> in this build — there is no SMTP gateway,
                  so no verification code is sent or displayed and accounts are active immediately.
                </span>
              </p>

              <div className="mt-3 flex items-center gap-1.5 text-[10.5px] text-muted">
                <Check size={11} className="text-cyan" />
                Passwords are hashed with scrypt; your data never leaves your account.
              </div>
            </div>

            <p className="mt-4 text-center text-[10px] text-muted/70">
              SmartSpend AI v2.0 · multi-user build · FastAPI + SQLite
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
