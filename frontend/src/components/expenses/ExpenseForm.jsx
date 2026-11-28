import React, { useEffect, useMemo, useState } from 'react';
import clsx from 'clsx';
import { CalendarDays, Check, CircleDollarSign, IndianRupee, Save, X } from 'lucide-react';
import { CATEGORIES, CATEGORY_META, todayISO } from '../../lib/format';
import { CategoryIcon, Spinner } from '../../lib/icons';
import { useApp } from '../../store/AppContext';

const emptyForm = () => ({ name: '', amount: '', category: 'Food', date: todayISO(), description: '' });

export default function ExpenseForm({ initial = null, onSubmit, onCancel, submitting = false, submitLabel }) {
  const { currency } = useApp();
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (initial) {
      setForm({
        name: initial.name || '',
        amount: String(initial.amount ?? ''),
        category: initial.category || 'Food',
        date: initial.date || todayISO(),
        description: initial.description || '',
      });
      setErrors({});
    } else {
      setForm(emptyForm());
      setErrors({});
    }
  }, [initial]);

  const set = (key, value) => {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  };

  const validate = () => {
    const e = {};
    const amount = Number(form.amount);
    if (!form.name.trim()) e.name = 'Give the expense a name';
    else if (form.name.trim().length > 80) e.name = 'Keep it under 80 characters';
    if (!form.amount) e.amount = 'Enter an amount';
    else if (Number.isNaN(amount)) e.amount = 'Amount must be a number';
    else if (amount <= 0) e.amount = 'Amount must be greater than zero';
    else if (amount > 100000000) e.amount = 'That amount is too large';
    if (!form.date) e.date = 'Pick a date';
    else if (form.date > todayISO()) e.date = 'Future dates are not allowed';
    if (!CATEGORIES.includes(form.category)) e.category = 'Choose a category';
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleSubmit = (ev) => {
    ev.preventDefault();
    if (!validate()) return;
    onSubmit({
      name: form.name.trim(),
      amount: Number(Number(form.amount).toFixed(2)),
      category: form.category,
      date: form.date,
      description: form.description.trim(),
    });
  };

  const amountPreview = useMemo(() => {
    const n = Number(form.amount);
    if (!form.amount || Number.isNaN(n) || n <= 0) return null;
    return n.toLocaleString('en-IN', { style: 'currency', currency: currency === 'INR' ? 'INR' : 'USD', maximumFractionDigits: 2 });
  }, [form.amount, currency]);

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label className="label" htmlFor="exp-name">Expense name *</label>
          <input
            id="exp-name"
            className={clsx('input', errors.name && 'border-danger/60 focus:border-danger/60 focus:ring-danger/15')}
            placeholder="e.g. Canteen lunch"
            value={form.name}
            maxLength={80}
            onChange={(e) => set('name', e.target.value)}
            autoFocus
          />
          {errors.name && <p className="mt-1 text-[11px] font-medium text-danger">{errors.name}</p>}
        </div>

        <div>
          <label className="label" htmlFor="exp-amount">Amount *</label>
          <div className="relative">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted">
              {currency === 'INR' ? <IndianRupee size={14} /> : <CircleDollarSign size={14} />}
            </span>
            <input
              id="exp-amount"
              type="number"
              step="0.01"
              min="0.01"
              inputMode="decimal"
              className={clsx('input !pl-8', errors.amount && 'border-danger/60 focus:border-danger/60 focus:ring-danger/15')}
              placeholder="150"
              value={form.amount}
              onChange={(e) => set('amount', e.target.value)}
            />
          </div>
          {errors.amount ? (
            <p className="mt-1 text-[11px] font-medium text-danger">{errors.amount}</p>
          ) : (
            amountPreview && <p className="mt-1 text-[11px] text-muted">Saved as {amountPreview}</p>
          )}
        </div>

        <div>
          <label className="label" htmlFor="exp-date">Date *</label>
          <div className="relative">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted">
              <CalendarDays size={14} />
            </span>
            <input
              id="exp-date"
              type="date"
              max={todayISO()}
              className={clsx('input !pl-8 [color-scheme:dark]', errors.date && 'border-danger/60')}
              value={form.date}
              onChange={(e) => set('date', e.target.value)}
            />
          </div>
          {errors.date && <p className="mt-1 text-[11px] font-medium text-danger">{errors.date}</p>}
        </div>
      </div>

      <div>
        <label className="label">Category *</label>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {CATEGORIES.map((cat) => {
            const meta = CATEGORY_META[cat];
            const active = form.category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => set('category', cat)}
                className={clsx(
                  'group relative flex items-center gap-2 rounded-xl border px-2.5 py-2.5 text-left text-[11.5px] font-medium transition-all duration-200',
                  active
                    ? 'border-accent/50 bg-accent/12 text-ink shadow-[0_0_0_1px_rgba(255,140,50,0.2)]'
                    : 'border-line/[0.09] bg-line/[0.04] text-muted hover:border-line/20 hover:text-ink'
                )}
              >
                <span
                  className="grid h-7 w-7 shrink-0 place-items-center rounded-lg transition-transform duration-200 group-hover:scale-105"
                  style={{ background: meta.tint, color: meta.color }}
                >
                  <CategoryIcon category={cat} size={14} />
                </span>
                <span className="truncate leading-tight">{cat}</span>
                {active && <Check size={13} className="ml-auto shrink-0 text-accent" />}
              </button>
            );
          })}
        </div>
        {errors.category && <p className="mt-1 text-[11px] font-medium text-danger">{errors.category}</p>}
      </div>

      <div>
        <label className="label" htmlFor="exp-desc">Description <span className="normal-case tracking-normal text-muted/70">(optional)</span></label>
        <textarea
          id="exp-desc"
          rows={2}
          maxLength={300}
          className="input resize-none"
          placeholder="Any note about this expense…"
          value={form.description}
          onChange={(e) => set('description', e.target.value)}
        />
      </div>

      <div className="flex flex-col-reverse gap-2.5 pt-1 sm:flex-row sm:justify-end">
        {onCancel && (
          <button type="button" onClick={onCancel} className="btn-ghost justify-center" disabled={submitting}>
            <X size={15} /> Cancel
          </button>
        )}
        <button type="submit" className="btn-primary justify-center" disabled={submitting}>
          {submitting ? <Spinner size={15} /> : <Save size={15} />}
          {submitLabel || (initial ? 'Save changes' : 'Add expense')}
        </button>
      </div>
    </form>
  );
}
