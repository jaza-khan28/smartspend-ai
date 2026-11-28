import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../lib/api';
import { useAuth } from './AuthContext';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const { isAuthed, booting, setProfile: setAuthProfile } = useAuth();

  const [profile, setProfile] = useState(null);
  const [meta, setMeta] = useState(null);
  const [summary, setSummary] = useState(null);
  const [expenses, setExpenses] = useState([]);
  const [months, setMonths] = useState([]);
  const [month, setMonth] = useState(''); // '' => current month (server decides)
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [toasts, setToasts] = useState([]);
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem('smartspend-theme') || 'dark'; } catch { return 'dark'; }
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try { localStorage.setItem('smartspend-theme', theme); } catch { /* ignore */ }
  }, [theme]);

  const notify = useCallback((message, type = 'success') => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, message, type }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3800);
  }, []);

  const dismissToast = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), []);

  const load = useCallback(
    async (opts = {}) => {
      const targetMonth = opts.month !== undefined ? opts.month : month;
      try {
        setError(null);
        const [p, m, dash, exps, ms] = await Promise.all([
          api.profile(),
          api.meta(),
          api.dashboard(targetMonth || undefined),
          api.expenses({ period: 'all' }),
          api.months(),
        ]);
        setProfile(p);
        setAuthProfile(p);
        setMeta(m);
        setSummary(dash);
        setExpenses(exps);
        setMonths(ms);
      } catch (e) {
        if (e.status === 401) return;      // AuthProvider already handled the sign-out
        setError(e.message || 'Could not reach the SmartSpend backend.');
      } finally {
        setLoading(false);
      }
    },
    [month, setAuthProfile]
  );

  // Load only once a session exists; wipe everything the moment it ends.
  useEffect(() => {
    if (booting) return undefined;
    if (!isAuthed) {
      setProfile(null);
      setSummary(null);
      setExpenses([]);
      setMonths([]);
      setMonth('');
      setLoading(false);
      return undefined;
    }
    setLoading(true);
    load({ month: '' });
    return undefined;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthed, booting]);

  const refresh = useCallback(async () => {
    if (!isAuthed) return;
    await load({ month });
  }, [load, month, isAuthed]);

  const changeMonth = useCallback(
    async (value) => {
      setMonth(value);
      await load({ month: value });
    },
    [load]
  );

  const guarded = useCallback(
    async (fn, successMessage) => {
      setSaving(true);
      try {
        const result = await fn();
        await load({ month });
        if (successMessage) notify(successMessage, 'success');
        return result;
      } catch (e) {
        notify(e.message || 'Something went wrong', 'error');
        throw e;
      } finally {
        setSaving(false);
      }
    },
    [load, month, notify]
  );

  const actions = useMemo(
    () => ({
      addExpense: (data) => guarded(() => api.createExpense(data), 'Expense added — dashboard updated'),
      editExpense: (id, data) => guarded(() => api.updateExpense(id, data), 'Expense updated'),
      removeExpense: (id) => guarded(() => api.deleteExpense(id), 'Expense deleted'),
      saveProfile: (data) => guarded(() => api.updateProfile(data), 'Financial details saved'),
      loadDemo: () => guarded(() => api.loadDemo(3), 'Demo data loaded — explore every page'),
      resetData: () => guarded(() => api.reset(), 'All expenses cleared'),
      exportCsv: async (params) => {
        try {
          await api.downloadCsv(params);
          notify('CSV export downloaded', 'success');
        } catch (e) {
          notify(e.message || 'Export failed', 'error');
        }
      },
    }),
    [guarded, notify]
  );

  const value = {
    profile,
    meta,
    summary,
    expenses,
    months,
    month,
    loading,
    saving,
    error,
    toasts,
    theme,
    currency: profile?.currency || 'INR',
    setTheme: (t) => setTheme(t === 'dark' ? 'light' : 'dark'),
    toggleTheme: () => setTheme((t) => (t === 'dark' ? 'light' : 'dark')),
    notify,
    dismissToast,
    refresh,
    changeMonth,
    ...actions,
  };

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside <AppProvider>');
  return ctx;
}
