// Formatting + shared category metadata (single source of truth for colours/icons)
export const CURRENCY_SYMBOLS = { INR: '₹', USD: '$', EUR: '€', GBP: '£' };

export function fmtMoney(value, currency = 'INR', { compact = false, decimals = 0 } = {}) {
  const n = Number(value) || 0;
  const symbol = CURRENCY_SYMBOLS[currency] || '₹';
  if (compact && Math.abs(n) >= 100000) {
    return `${symbol}${(n / 100000).toFixed(n % 100000 === 0 ? 0 : 1)}L`;
  }
  if (compact && Math.abs(n) >= 1000) {
    return `${symbol}${(n / 1000).toFixed(n % 1000 === 0 ? 0 : 1)}k`;
  }
  return `${symbol}${n.toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}`;
}

export function fmtNumber(value, decimals = 0) {
  return Number(value || 0).toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function parseISODate(iso) {
  if (!iso) return null;
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

export function fmtDate(iso, { withYear = true } = {}) {
  const d = parseISODate(iso);
  if (!d) return '—';
  return `${d.getDate()} ${MONTHS[d.getMonth()]}${withYear ? ` ${d.getFullYear()}` : ''}`;
}

export function relativeDay(iso) {
  const d = parseISODate(iso);
  if (!d) return '';
  const today = new Date();
  const t0 = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const diff = Math.round((t0 - d) / 86400000);
  if (diff === 0) return 'Today';
  if (diff === 1) return 'Yesterday';
  if (diff > 1 && diff < 7) return `${diff} days ago`;
  return fmtDate(iso, { withYear: d.getFullYear() !== today.getFullYear() });
}

export function todayISO() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function monthKeyFromISO(iso) {
  return (iso || todayISO()).slice(0, 7);
}

export function pct(part, whole) {
  if (!whole) return 0;
  return Math.round((part / whole) * 1000) / 10;
}

export const CATEGORIES = [
  'Food', 'Travel', 'Shopping', 'Education',
  'Entertainment', 'Healthcare', 'Bills & Utilities', 'Others',
];

// colour + lucide icon name per category (icons resolved in components)
export const CATEGORY_META = {
  Food: { color: '#FF8C32', icon: 'Utensils', tint: 'rgba(255,140,50,0.14)' },
  Travel: { color: '#4C8DFF', icon: 'Bus', tint: 'rgba(76,141,255,0.14)' },
  Shopping: { color: '#FFB547', icon: 'ShoppingBag', tint: 'rgba(255,181,71,0.14)' },
  Education: { color: '#22D3EE', icon: 'GraduationCap', tint: 'rgba(34,211,238,0.14)' },
  Entertainment: { color: '#F97362', icon: 'Clapperboard', tint: 'rgba(249,115,98,0.14)' },
  Healthcare: { color: '#FFD166', icon: 'HeartPulse', tint: 'rgba(255,209,102,0.14)' },
  'Bills & Utilities': { color: '#7DD3FC', icon: 'ReceiptText', tint: 'rgba(125,211,252,0.14)' },
  Others: { color: '#A1A1AA', icon: 'Shapes', tint: 'rgba(161,161,170,0.14)' },
};

export const CHART_COLORS = CATEGORIES.map((c) => CATEGORY_META[c].color);

export function categoryColor(cat) {
  return (CATEGORY_META[cat] || CATEGORY_META.Others).color;
}

// Very small markdown-ish renderer for **bold** inside AI answers
export function splitBold(text = '') {
  return String(text).split(/(\*\*[^*]+\*\*)/g).filter(Boolean).map((part) =>
    part.startsWith('**') && part.endsWith('**')
      ? { bold: true, text: part.slice(2, -2) }
      : { bold: false, text: part }
  );
}
