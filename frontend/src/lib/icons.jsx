import {
  AlertTriangle, Bus, Check, CheckCircle2, Clapperboard, Gauge, GraduationCap, HeartPulse,
  Info, Lightbulb, Loader2, PiggyBank, ReceiptText, Shapes, ShieldCheck, ShoppingBag,
  TrendingUp, Utensils, X, XCircle, Calculator, Target, PieChart, CalendarDays, Sparkles,
} from 'lucide-react';

export const CATEGORY_ICONS = {
  Food: Utensils,
  Travel: Bus,
  Shopping: ShoppingBag,
  Education: GraduationCap,
  Entertainment: Clapperboard,
  Healthcare: HeartPulse,
  'Bills & Utilities': ReceiptText,
  Others: Shapes,
};

export const INSIGHT_ICONS = {
  Sparkles, ShieldCheck, Gauge, PiggyBank, TrendingUp, Receipt: ReceiptText,
  Calculator, Target, PieChart, CalendarDays, AlertTriangle, Lightbulb,
};

export const STATUS_ICONS = { success: CheckCircle2, error: XCircle, info: Info, warning: AlertTriangle };

export function CategoryIcon({ category, size = 16, className = '' }) {
  const Icon = CATEGORY_ICONS[category] || Shapes;
  return <Icon size={size} className={className} strokeWidth={2} />;
}

export function InsightIcon({ name, size = 18, className = '' }) {
  const Icon = INSIGHT_ICONS[name] || Sparkles;
  return <Icon size={size} className={className} strokeWidth={2} />;
}

export const Spinner = ({ size = 16, className = '' }) => (
  <Loader2 size={size} className={`animate-spin ${className}`} />
);

export const CheckMark = Check;
export { X as CloseIcon };
