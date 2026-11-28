import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import clsx from 'clsx';
import {
  ArrowDownWideNarrow, ArrowUpNarrowWide, ChevronLeft, ChevronRight, Download, ListOrdered,
  Pencil, Plus, Search, Trash2, TriangleAlert, X,
} from 'lucide-react';
import { useApp } from '../store/AppContext';
import { CATEGORIES, categoryColor, fmtDate, fmtMoney, relativeDay } from '../lib/format';
import { CategoryIcon, Spinner } from '../lib/icons';
import ExpenseForm from '../components/expenses/ExpenseForm';
import { Card, EmptyState, Modal, SectionHeading } from '../components/ui/Primitives';

const PERIODS = [
  { value: 'all', label: 'All time' },
  { value: 'month', label: 'This month' },
  { value: 'week', label: 'This week' },
  { value: 'last30', label: 'Last 30 days' },
];

const PAGE_SIZE = 12;

const SORTS = [
  { value: 'date-desc', label: 'Newest first' },
  { value: 'date-asc', label: 'Oldest first' },
  { value: 'amount-desc', label: 'Amount: high → low' },
  { value: 'amount-asc', label: 'Amount: low → high' },
  { value: 'name-asc', label: 'Name: A → Z' },
];

function inPeriod(iso, period) {
  if (period === 'all') return true;
  const d = new Date(`${iso}T00:00:00`);
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (period === 'month') return d.getMonth() === today.getMonth() && d.getFullYear() === today.getFullYear();
  if (period === 'week') {
    const day = (today.getDay() + 6) % 7; // Monday = 0
    const start = new Date(today);
    start.setDate(today.getDate() - day);
    return d >= start && d <= today;
  }
  if (period === 'last30') {
    const from = new Date(today);
    from.setDate(today.getDate() - 29);
    return d >= from && d <= today;
  }
  return true;
}

function downloadCSV(rows, currency) {
  const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const lines = [['Date', 'Expense', 'Category', 'Amount', 'Description'].map(esc).join(',')];
  rows.forEach((r) => lines.push([r.date, r.name, r.category, r.amount.toFixed(2), r.description].map(esc).join(',')));
  const total = rows.reduce((a, b) => a + Number(b.amount), 0);
  lines.push('');
  lines.push(['Total', `${rows.length} transactions`, '', total.toFixed(2), currency].map(esc).join(','));
  const blob = new Blob([`\ufeff${lines.join('\r\n')}`], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `smartspend-expenses-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export default function AllExpenses() {
  const { expenses, currency, saving, editExpense, removeExpense, notify } = useApp();
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [period, setPeriod] = useState('all');
  const [sort, setSort] = useState('date-desc');
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    let rows = expenses.filter((e) => {
      const matchQ =
        !q ||
        e.name.toLowerCase().includes(q) ||
        e.category.toLowerCase().includes(q) ||
        (e.description || '').toLowerCase().includes(q) ||
        e.date.includes(q);
      const matchCat = category === 'All' || e.category === category;
      return matchQ && matchCat && inPeriod(e.date, period);
    });
    const [field, dir] = sort.split('-');
    rows = [...rows].sort((a, b) => {
      let cmp;
      if (field === 'amount') cmp = a.amount - b.amount;
      else if (field === 'name') cmp = a.name.localeCompare(b.name);
      else cmp = a.date.localeCompare(b.date) || a.id - b.id;
      return dir === 'asc' ? cmp : -cmp;
    });
    return rows;
  }, [expenses, search, category, period, sort]);

  // reset to page 1 whenever the filter set changes
  useEffect(() => { setPage(1); }, [search, category, period, sort]);

  const filteredTotal = filtered.reduce((a, b) => a + Number(b.amount), 0);
  const hasFilters = search || category !== 'All' || period !== 'all';
  const pageCount = Math.max(Math.ceil(filtered.length / PAGE_SIZE), 1);
  const safePage = Math.min(page, pageCount);
  const pageRows = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);
  const rangeStart = filtered.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1;
  const rangeEnd = Math.min(safePage * PAGE_SIZE, filtered.length);

  const clearFilters = () => {
    setSearch('');
    setCategory('All');
    setPeriod('all');
    setSort('date-desc');
  };

  const handleEdit = async (values) => {
    await editExpense(editing.id, values);
    setEditing(null);
  };

  const handleDelete = async () => {
    await removeExpense(deleting.id);
    setDeleting(null);
  };

  const exportCsv = () => {
    if (!filtered.length) {
      notify('Nothing to export with the current filters', 'info');
      return;
    }
    downloadCSV(filtered, currency);
    notify(`${filtered.length} record(s) exported as CSV`, 'success');
  };

  return (
    <div className="space-y-4 sm:space-y-5">
      {/* ------------------------------------------------------------ toolbar */}
      <Card className="!p-4 sm:!p-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name, category, description or date…"
              className="input !pl-9"
              aria-label="Search expenses"
            />
            {search && (
              <button
                onClick={() => setSearch('')}
                className="absolute right-2.5 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-md text-muted transition hover:bg-line/10 hover:text-ink"
                aria-label="Clear search"
              >
                <X size={13} />
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select value={period} onChange={(e) => setPeriod(e.target.value)} className="input !w-auto !py-2 !text-xs" aria-label="Period filter">
              {PERIODS.map((p) => (
                <option key={p.value} value={p.value} className="bg-surface text-ink">{p.label}</option>
              ))}
            </select>
            <select value={sort} onChange={(e) => setSort(e.target.value)} className="input !w-auto !py-2 !text-xs" aria-label="Sort expenses">
              {SORTS.map((s) => (
                <option key={s.value} value={s.value} className="bg-surface text-ink">{s.label}</option>
              ))}
            </select>
            <button onClick={exportCsv} className="btn-ghost !py-2 !text-xs">
              <Download size={14} /> CSV
            </button>
            <Link to="/add" className="btn-primary !py-2 !text-xs">
              <Plus size={14} /> Add
            </Link>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setCategory('All')}
            className={clsx('chip', category === 'All' && 'chip-active')}
          >
            All categories
          </button>
          {CATEGORIES.map((c) => {
            const active = category === c;
            return (
              <button
                key={c}
                onClick={() => setCategory(active ? 'All' : c)}
                className={clsx('chip', active && 'chip-active')}
              >
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: categoryColor(c) }} />
                {c}
              </button>
            );
          })}
          {hasFilters && (
            <button onClick={clearFilters} className="ml-1 text-[11px] font-semibold text-accent hover:underline">
              Reset
            </button>
          )}
        </div>
      </Card>

      {/* -------------------------------------------------------------- table */}
      <Card className="!p-0">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/[0.07] px-4 py-3.5 sm:px-5">
          <SectionHeading
            icon={ListOrdered}
            title="Expense records"
            subtitle={`${filtered.length} of ${expenses.length} record(s) match`}
          />
          <div className="text-right">
            <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Filtered total</p>
            <p className="stat-value text-sm">{fmtMoney(filteredTotal, currency)}</p>
          </div>
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            icon={ListOrdered}
            title={expenses.length === 0 ? 'No expenses recorded yet' : 'No records match your filters'}
            message={
              expenses.length === 0
                ? 'Add your first expense, or load demo data from the sidebar to explore the app instantly.'
                : 'Try a different search term, category or time period.'
            }
            action={
              expenses.length === 0 ? (
                <Link to="/add" className="btn-primary !py-2 !text-xs"><Plus size={14} /> Add expense</Link>
              ) : (
                <button onClick={clearFilters} className="btn-ghost !py-2 !text-xs">Clear filters</button>
              )
            }
          />
        ) : (
          <>
            {/* desktop table */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full min-w-[720px] text-left">
                <thead>
                  <tr className="border-b border-line/[0.07] text-[10px] uppercase tracking-[0.14em] text-muted">
                    <th className="px-5 py-3 font-semibold">Expense</th>
                    <th className="px-4 py-3 font-semibold">Category</th>
                    <th className="px-4 py-3 font-semibold">
                      <button
                        onClick={() => setSort(sort === 'date-asc' ? 'date-desc' : 'date-asc')}
                        className="inline-flex items-center gap-1 hover:text-accent"
                      >
                        Date {sort === 'date-asc' ? <ArrowUpNarrowWide size={12} /> : <ArrowDownWideNarrow size={12} />}
                      </button>
                    </th>
                    <th className="px-4 py-3 text-right font-semibold">
                      <button
                        onClick={() => setSort(sort === 'amount-desc' ? 'amount-asc' : 'amount-desc')}
                        className="inline-flex items-center gap-1 hover:text-accent"
                      >
                        Amount {sort === 'amount-asc' ? <ArrowUpNarrowWide size={12} /> : <ArrowDownWideNarrow size={12} />}
                      </button>
                    </th>
                    <th className="px-5 py-3 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((e) => (
                    <tr
                      key={e.id}
                      className="group border-b border-line/[0.05] transition-colors last:border-0 hover:bg-line/[0.05]"
                    >
                      <td className="px-5 py-3">
                        <div className="flex items-center gap-3">
                          <span
                            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg"
                            style={{ background: `${categoryColor(e.category)}1f`, color: categoryColor(e.category) }}
                          >
                            <CategoryIcon category={e.category} size={14} />
                          </span>
                          <div className="min-w-0">
                            <p className="truncate text-[12.5px] font-medium text-ink">{e.name}</p>
                            {e.description && <p className="max-w-[260px] truncate text-[10.5px] text-muted">{e.description}</p>}
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className="inline-flex items-center rounded-full border px-2 py-0.5 text-[10.5px] font-semibold"
                          style={{ borderColor: `${categoryColor(e.category)}44`, color: categoryColor(e.category), background: `${categoryColor(e.category)}12` }}
                        >
                          {e.category}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-[11.5px] text-muted">
                        <p className="text-ink">{fmtDate(e.date)}</p>
                        <p className="text-[10px] text-muted">{relativeDay(e.date)}</p>
                      </td>
                      <td className="px-4 py-3 text-right text-[12.5px] font-semibold text-ink">
                        −{fmtMoney(e.amount, currency, { decimals: 2 })}
                      </td>
                      <td className="px-5 py-3">
                        <div className="flex items-center justify-end gap-1.5 opacity-70 transition-opacity group-hover:opacity-100">
                          <button
                            onClick={() => setEditing(e)}
                            className="grid h-7 w-7 place-items-center rounded-lg border border-line/10 text-muted transition hover:border-accent/40 hover:text-accent"
                            aria-label={`Edit ${e.name}`}
                            title="Edit"
                          >
                            <Pencil size={13} />
                          </button>
                          <button
                            onClick={() => setDeleting(e)}
                            className="grid h-7 w-7 place-items-center rounded-lg border border-line/10 text-muted transition hover:border-danger/40 hover:text-danger"
                            aria-label={`Delete ${e.name}`}
                            title="Delete"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* mobile cards */}
            <div className="divide-y divide-line/[0.06] md:hidden">
              {pageRows.map((e) => (
                <div key={e.id} className="flex items-center gap-3 px-4 py-3">
                  <span
                    className="grid h-9 w-9 shrink-0 place-items-center rounded-xl"
                    style={{ background: `${categoryColor(e.category)}1f`, color: categoryColor(e.category) }}
                  >
                    <CategoryIcon category={e.category} size={15} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[12.5px] font-medium text-ink">{e.name}</p>
                    <p className="truncate text-[10.5px] text-muted">{e.category} · {fmtDate(e.date, { withYear: false })}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-[12.5px] font-semibold text-ink">−{fmtMoney(e.amount, currency)}</p>
                    <div className="mt-1 flex justify-end gap-1">
                      <button onClick={() => setEditing(e)} className="rounded-md border border-line/10 p-1 text-muted" aria-label="Edit">
                        <Pencil size={11} />
                      </button>
                      <button onClick={() => setDeleting(e)} className="rounded-md border border-line/10 p-1 text-muted" aria-label="Delete">
                        <Trash2 size={11} />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line/[0.07] px-4 py-3 text-[11px] text-muted sm:px-5">
              <span>
                Showing <span className="font-semibold text-ink">{rangeStart}–{rangeEnd}</span> of {filtered.length} · avg{' '}
                {fmtMoney(filtered.length ? filteredTotal / filtered.length : 0, currency)}
              </span>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(p - 1, 1))}
                  disabled={safePage === 1}
                  className="inline-flex items-center gap-1 rounded-lg border border-line/10 px-2.5 py-1.5 font-semibold transition hover:border-accent/40 hover:text-accent disabled:opacity-35 disabled:hover:border-line/10 disabled:hover:text-muted"
                >
                  <ChevronLeft size={12} /> Prev
                </button>
                <span className="px-1 font-semibold text-ink">{safePage} / {pageCount}</span>
                <button
                  onClick={() => setPage((p) => Math.min(p + 1, pageCount))}
                  disabled={safePage === pageCount}
                  className="inline-flex items-center gap-1 rounded-lg border border-line/10 px-2.5 py-1.5 font-semibold transition hover:border-accent/40 hover:text-accent disabled:opacity-35 disabled:hover:border-line/10 disabled:hover:text-muted"
                >
                  Next <ChevronRight size={12} />
                </button>
                <span className="ml-1">
                  Total <span className="font-semibold text-ink">{fmtMoney(filteredTotal, currency, { decimals: 2 })}</span>
                </span>
              </div>
            </div>
          </>
        )}
      </Card>

      {/* ------------------------------------------------------------ modals */}
      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Edit expense"
        subtitle={editing ? `Updating "${editing.name}" — all calculations refresh instantly` : ''}
      >
        {editing && (
          <ExpenseForm
            initial={editing}
            onSubmit={handleEdit}
            onCancel={() => setEditing(null)}
            submitting={saving}
            submitLabel="Save changes"
          />
        )}
      </Modal>

      <Modal
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title="Delete this expense?"
        subtitle="This action cannot be undone."
        width="max-w-md"
        footer={
          <div className="flex justify-end gap-2">
            <button onClick={() => setDeleting(null)} className="btn-ghost !py-2 !text-xs">Cancel</button>
            <button onClick={handleDelete} disabled={saving} className="btn-danger !py-2 !text-xs">
              {saving ? <Spinner size={13} /> : <Trash2 size={13} />} Delete expense
            </button>
          </div>
        }
      >
        {deleting && (
          <div className="flex items-start gap-3">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-danger/12 text-danger">
              <TriangleAlert size={17} />
            </span>
            <p className="text-[12.5px] leading-relaxed text-muted">
              <span className="font-semibold text-ink">{deleting.name}</span> — {fmtMoney(deleting.amount, currency)} in{' '}
              <span className="text-ink">{deleting.category}</span> on {fmtDate(deleting.date)} will be removed from your records.
              Totals, charts and AI insights will be recalculated from the remaining data.
            </p>
          </div>
        )}
      </Modal>
    </div>
  );
}
