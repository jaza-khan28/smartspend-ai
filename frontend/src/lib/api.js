// Tiny fetch wrapper — every data call goes through the FastAPI backend and
// carries the session token. The token lives in localStorage so a refresh or a
// browser restart keeps you signed in until the server-side session expires.

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const BASE = `${API_BASE}/api`;

const TOKEN_KEY = 'smartspend-token';

let token = (() => {
  try { return localStorage.getItem(TOKEN_KEY) || ''; } catch { return ''; }
})();

let onUnauthorized = () => {};

export const authToken = {
  get: () => token,
  set(value) {
    token = value || '';
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* storage blocked (private mode) — session stays in memory */
    }
  },
  clear: () => authToken.set(''),
};

export function setUnauthorizedHandler(fn) {
  onUnauthorized = typeof fn === 'function' ? fn : () => {};
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function request(path, { method = 'GET', body, raw = false, signal } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    throw new ApiError(
      API_BASE
        ? `Could not reach the SmartSpend API at ${API_BASE}. Check that the backend is running.`
        : 'Could not reach the SmartSpend backend. Start it with ./run.sh (port 8000).',
      0
    );
  }

  if (res.status === 401) {
    authToken.clear();
    onUnauthorized();
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      if (typeof payload.detail === 'string') message = payload.detail;
      else if (Array.isArray(payload.detail)) {
        message = payload.detail
          .map((d) => (d.msg || d.message || '').replace(/^Value error, /, ''))
          .filter(Boolean)
          .join(', ') || message;
      }
    } catch {
      /* keep the default message */
    }
    throw new ApiError(message, res.status);
  }

  if (raw) return res;
  if (res.status === 204) return null;
  return res.json();
}

const qs = (params) => {
  const p = new URLSearchParams();
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '' && v !== 'All') p.set(k, v);
  });
  const s = p.toString();
  return s ? `?${s}` : '';
};

export const api = {
  meta: () => request('/meta'),
  health: () => request('/health'),

  // ------------------------------------------------------------------ auth
  register: (data) => request('/auth/register', { method: 'POST', body: data }),
  login: (data) => request('/auth/login', { method: 'POST', body: data }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  session: () => request('/auth/session'),
  changePassword: (data) => request('/auth/password', { method: 'POST', body: data }),
  deleteAccount: (password) => request('/auth/account', { method: 'DELETE', body: { password } }),

  // --------------------------------------------------------------- profile
  profile: () => request('/profile'),
  updateProfile: (data) => request('/profile', { method: 'PUT', body: data }),

  // -------------------------------------------------------------- expenses
  expenses: (params) => request(`/expenses${qs(params)}`),
  expense: (id) => request(`/expenses/${id}`),
  createExpense: (data) => request('/expenses', { method: 'POST', body: data }),
  updateExpense: (id, data) => request(`/expenses/${id}`, { method: 'PUT', body: data }),
  deleteExpense: (id) => request(`/expenses/${id}`, { method: 'DELETE' }),
  deleteAll: () => request('/expenses', { method: 'DELETE' }),

  // CSV needs the Authorization header, so fetch a blob and save it locally
  // instead of window.open (which cannot send headers).
  downloadCsv: async (params) => {
    const res = await request(`/expenses/export/csv${qs(params)}`, { raw: true });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `smartspend-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },

  // ------------------------------------------------------------- analytics
  dashboard: (month) => request(`/dashboard${qs({ month })}`),
  analytics: (month) => request(`/analytics${qs({ month })}`),
  months: () => request('/months'),

  // -------------------------------------------------------------------- AI
  insights: (month) => request(`/ai/insights${qs({ month })}`),
  aiSummary: (month) => request(`/ai/summary${qs({ month })}`),
  dailyPlan: (monthlyBudget) => request(`/ai/daily-plan${qs({ monthly_budget: monthlyBudget })}`),
  chat: (message) => request('/ai/chat', { method: 'POST', body: { message } }),

  // ----------------------------------------------------------- demo/reset
  loadDemo: (months = 2) => request(`/demo/load${qs({ months, replace: true })}`, { method: 'POST' }),
  reset: () => request('/data/reset', { method: 'POST' }),
};
