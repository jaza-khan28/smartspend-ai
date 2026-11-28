import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import clsx from 'clsx';
import {
  Bot, CalendarClock, ChevronDown, CircleDollarSign, FileText, Gauge, Lightbulb, RefreshCw,
  Send, Sparkles, Target, User, Wand2,
} from 'lucide-react';
import { api } from '../lib/api';
import { useApp } from '../store/AppContext';
import { fmtMoney, splitBold } from '../lib/format';
import { Spinner } from '../lib/icons';
import InsightCard from '../components/ai/InsightCard';
import { Badge, Card, EmptyState, ProgressBar, SectionHeading } from '../components/ui/Primitives';

const QUICK_PROMPTS = [
  'Where am I spending the most?',
  'How much money did I spend this month?',
  'How can I save ₹1,000 next month?',
  'What is my average daily spending?',
  'Which category should I reduce?',
  'How much can I spend today?',
  'Am I following my monthly budget?',
];

function RichText({ text, className = '' }) {
  return (
    <div className={clsx('space-y-1 text-[12px] leading-relaxed', className)}>
      {String(text || '')
        .split('\n')
        .filter((line) => line.trim() !== '')
        .map((line, i) => (
          <p key={i} className="whitespace-pre-wrap">
            {splitBold(line).map((part, j) =>
              part.bold ? (
                <strong key={j} className="font-semibold text-ink">
                  {part.text}
                </strong>
              ) : (
                <span key={j}>{part.text}</span>
              )
            )}
          </p>
        ))}
    </div>
  );
}

function Bubble({ message }) {
  const isUser = message.role === 'user';
  if (isUser) {
    return (
      <div className="flex animate-slide-in-right justify-end gap-2.5">
        <div className="min-w-0 max-w-[85%] break-words rounded-2xl rounded-br-md bg-gradient-to-br from-[#FFA14F] to-[#F2740F] px-3.5 py-2.5 text-[12px] font-medium leading-relaxed text-[#1A0F04] shadow-[0_10px_30px_-18px_rgba(255,140,50,0.9)]">
          {message.text}
        </div>
        <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg border border-line/10 bg-line/[0.06] text-muted">
          <User size={13} />
        </span>
      </div>
    );
  }
  return (
    <div className="flex animate-slide-in gap-2.5">
      <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-accent/12 text-accent">
        <Bot size={14} />
      </span>
      <div className="min-w-0 max-w-[88%] space-y-2">
        <div
          className={clsx(
            'rounded-2xl rounded-bl-md border px-3.5 py-2.5',
            message.error ? 'border-danger/30 bg-danger/[0.07]' : 'border-line/[0.08] bg-surface/80'
          )}
        >
          <RichText text={message.text} className={message.error ? 'text-danger' : 'text-muted'} />
        </div>
        <div className="flex flex-wrap items-center gap-1.5 pl-0.5">
          <span
            className={clsx(
              'inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider',
              message.source === 'llm'
                ? 'border-blue/30 bg-blue/10 text-blue'
                : 'border-line/10 bg-line/[0.06] text-muted'
            )}
            title={
              message.source === 'llm'
                ? 'Answered by a connected language model using your stored data'
                : 'Answered by the built-in rule-based financial engine using your stored data'
            }
          >
            {message.source === 'llm' ? 'LLM' : 'rule-based'}
          </span>
          {message.intent && (
            <span className="rounded-md bg-line/[0.06] px-1.5 py-0.5 text-[9px] font-medium uppercase tracking-wider text-muted/80">
              {message.intent.replace(/_/g, ' ')}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

export default function Assistant() {
  const { summary, profile, currency, notify, refresh } = useApp();
  const cur = currency || 'INR';
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [suggestions, setSuggestions] = useState(QUICK_PROMPTS.slice(0, 4));
  const [plan, setPlan] = useState(null);
  const [planBudget, setPlanBudget] = useState('');
  const [planBusy, setPlanBusy] = useState(false);
  const [summaryText, setSummaryText] = useState(null);
  const [summaryBusy, setSummaryBusy] = useState(false);
  const [insights, setInsights] = useState([]);
  const [engine, setEngine] = useState(null);
  const [showAllPrompts, setShowAllPrompts] = useState(false);
  const scrollRef = useRef(null);
  const initialised = useRef(false);

  // welcome message built from the real stored numbers
  useEffect(() => {
    if (initialised.current || !summary) return;
    initialised.current = true;
    const s = summary;
    setMessages([
      {
        id: 'welcome',
        role: 'ai',
        source: 'rule-based',
        intent: 'greeting',
        text:
          `Hi ${profile?.name || 'there'}! I am SmartSpend AI. I have read your ${s.expense_count_total} stored expense record(s) — ` +
          `${s.transactions} of them this month, totalling ${fmtMoney(s.total_spent, cur)} against a budget of ${fmtMoney(s.monthly_budget, cur)}. ` +
          `${s.top_category ? `Your biggest category right now is ${s.top_category.category} (${fmtMoney(s.top_category.total, cur)}).` : ''} ` +
          `Ask me where your money goes, how much you can spend today, or how to save a specific amount.`,
      },
    ]);
  }, [summary, profile, cur]);

  useEffect(() => {
    api.insights().then((r) => { setInsights(r.insights || []); setEngine(r.engine); }).catch(() => {});
    api.dailyPlan().then(setPlan).catch(() => {});
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
    }
  }, [messages, busy]);

  const send = async (text) => {
    const question = (text ?? input).trim();
    if (!question || busy) return;
    setMessages((m) => [...m, { id: `u-${Date.now()}`, role: 'user', text: question }]);
    setInput('');
    setBusy(true);
    try {
      const res = await api.chat(question);
      setMessages((m) => [
        ...m,
        { id: `a-${Date.now()}`, role: 'ai', text: res.answer, source: res.source, intent: res.intent },
      ]);
      if (res.suggestions?.length) setSuggestions(res.suggestions.slice(0, 4));
    } catch (e) {
      setMessages((m) => [
        ...m,
        {
          id: `e-${Date.now()}`,
          role: 'ai',
          error: true,
          text: `I could not reach the analysis engine (${e.message}). Make sure the backend is running, then try again.`,
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  const recalcPlan = async () => {
    setPlanBusy(true);
    try {
      const res = await api.dailyPlan(planBudget ? Number(planBudget) : undefined);
      setPlan(res);
      notify('Daily budget recalculated from your records', 'success');
    } catch (e) {
      notify(e.message, 'error');
    } finally {
      setPlanBusy(false);
    }
  };

  const generateSummary = async () => {
    setSummaryBusy(true);
    try {
      const res = await api.aiSummary();
      setSummaryText(res);
    } catch (e) {
      notify(e.message, 'error');
    } finally {
      setSummaryBusy(false);
    }
  };

  const clearChat = () => {
    initialised.current = false;
    setMessages([]);
    setSuggestions(QUICK_PROMPTS.slice(0, 4));
    if (summary) {
      initialised.current = true;
      setMessages([
        {
          id: 'welcome-2',
          role: 'ai',
          source: 'rule-based',
          text: `Fresh start. I still have your ${summary.expense_count_total} record(s) in memory — ask me anything about them.`,
        },
      ]);
    }
  };

  const sourceBadge = useMemo(() => {
    const llm = engine?.llm?.available;
    return llm ? `LLM + rules (${engine?.llm?.model})` : 'Rule-based engine · no API key required';
  }, [engine]);

  return (
    <div className="grid gap-4 lg:grid-cols-5 lg:gap-5">
      {/* ------------------------------------------------------------- chat */}
      <Card className="flex min-w-0 flex-col overflow-hidden lg:col-span-3 !p-0">
        <div className="flex min-w-0 items-center justify-between gap-3 border-b border-line/[0.07] px-4 py-3.5">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="relative grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] text-[#1A0F04]">
              <Sparkles size={16} strokeWidth={2.4} />
              <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-card bg-cyan" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[13px] font-semibold text-ink">SmartSpend AI Assistant</p>
              <p className="truncate text-[10.5px] text-muted">
                {summary ? `${summary.expense_count_total} records in memory · ${summary.month_label}` : 'connecting…'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={clearChat}
              className="grid h-8 w-8 place-items-center rounded-lg border border-line/10 text-muted transition hover:border-accent/40 hover:text-accent"
              title="Clear conversation"
              aria-label="Clear conversation"
            >
              <RefreshCw size={13} />
            </button>
            <Link
              to="/analytics"
              className="hidden rounded-lg border border-line/10 px-2.5 py-1.5 text-[10.5px] font-semibold text-muted transition hover:border-accent/40 hover:text-accent sm:block"
            >
              Analytics
            </Link>
          </div>
        </div>

        <div ref={scrollRef} className="min-w-0 flex-1 space-y-3.5 overflow-y-auto px-4 py-4" style={{ maxHeight: '58vh', minHeight: 320 }}>
          {messages.map((m) => <Bubble key={m.id} message={m} />)}
          {busy && (
            <div className="flex animate-fade-in gap-2.5">
              <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-accent/12 text-accent">
                <Bot size={14} />
              </span>
              <div className="flex items-center gap-1.5 rounded-2xl rounded-bl-md border border-line/[0.08] bg-surface/80 px-3.5 py-3">
                {[0, 1, 2].map((i) => (
                  <span
                    key={i}
                    className="h-1.5 w-1.5 animate-bounce-dot rounded-full bg-accent"
                    style={{ animationDelay: `${i * 0.14}s` }}
                  />
                ))}
                <span className="ml-1.5 text-[10.5px] text-muted">analysing your records…</span>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-line/[0.07] px-4 py-3">
          <div className="mb-2 flex flex-wrap gap-1.5">
            {(showAllPrompts ? QUICK_PROMPTS : suggestions).map((p) => (
              <button
                key={p}
                onClick={() => send(p)}
                disabled={busy}
                className="rounded-full border border-line/[0.1] bg-line/[0.05] px-2.5 py-1 text-[10.5px] font-medium text-muted transition hover:border-accent/40 hover:bg-accent/10 hover:text-accent disabled:opacity-50"
              >
                {p}
              </button>
            ))}
            <button
              onClick={() => setShowAllPrompts((v) => !v)}
              className="rounded-full px-1.5 py-1 text-[10.5px] font-semibold text-accent/80 hover:text-accent"
            >
              {showAllPrompts ? 'less' : 'more'}
            </button>
          </div>

          <form
            onSubmit={(e) => { e.preventDefault(); send(); }}
            className="flex items-end gap-2"
          >
            <div className="relative flex-1">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about your spending… e.g. how much can I spend today?"
                className="input !py-2.5 pr-10 text-[12.5px]"
                maxLength={500}
                aria-label="Message SmartSpend AI"
              />
              <Sparkles size={13} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-accent/50" />
            </div>
            <button type="submit" disabled={busy || !input.trim()} className="btn-primary !px-3.5 !py-2.5">
              {busy ? <Spinner size={15} /> : <Send size={15} />}
            </button>
          </form>
          <p className="mt-1.5 text-[9.5px] leading-relaxed text-muted/70">
            {sourceBadge}. Answers are computed from the expenses stored in your database — no numbers are invented.
          </p>
        </div>
      </Card>

      {/* --------------------------------------------------- right column */}
      <div className="min-w-0 space-y-4 lg:col-span-2">
        {/* daily budget planner */}
        <Card hover>
          <SectionHeading
            icon={CalendarClock}
            title="Daily budget planner"
            subtitle={plan ? `${plan.days_remaining} day(s) left in ${plan.month_label}` : 'Calculating from your records…'}
            action={<Badge tone={plan?.status === 'over' ? 'danger' : plan?.status === 'tight' ? 'warning' : 'success'}>
              {plan?.status === 'over' ? 'over budget' : plan?.status === 'tight' ? 'tight' : 'healthy'}
            </Badge>}
          />
          <div className="mt-4 rounded-xl border border-accent/20 bg-gradient-to-br from-accent/[0.12] to-transparent p-4">
            <p className="text-[10px] uppercase tracking-[0.14em] text-muted">Suggested daily limit</p>
            <p className="stat-value mt-1 text-[26px] text-accent">{fmtMoney(plan?.daily_limit || 0, cur)}</p>
            <div className="mt-2 grid grid-cols-2 gap-2 text-[10.5px]">
              <div>
                <p className="text-muted">Remaining</p>
                <p className="font-semibold text-ink">{fmtMoney(plan?.remaining || 0, cur)}</p>
              </div>
              <div>
                <p className="text-muted">Budget</p>
                <p className="font-semibold text-ink">{fmtMoney(plan?.monthly_budget || 0, cur)}</p>
              </div>
              <div>
                <p className="text-muted">Spent today</p>
                <p className="font-semibold text-ink">{fmtMoney(plan?.already_spent_today || 0, cur)}</p>
              </div>
              <div>
                <p className="text-muted">Left for today</p>
                <p className="font-semibold text-accent">{fmtMoney(plan?.today_available || 0, cur)}</p>
              </div>
            </div>
          </div>

          <div className="mt-3 space-y-1.5">
            {(plan?.category_caps || []).slice(0, 4).map((c) => (
              <div key={c.category} className="flex items-center justify-between text-[11px]">
                <span className="truncate text-muted">{c.category}</span>
                <span className="font-semibold text-ink">{fmtMoney(c.daily_cap, cur)}/day</span>
              </div>
            ))}
          </div>

          <div className="mt-3 flex items-center gap-2 border-t border-line/[0.07] pt-3">
            <div className="relative flex-1">
              <CircleDollarSign size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
              <input
                type="number"
                min="1"
                placeholder={`Try another budget (${fmtMoney(plan?.monthly_budget || 0, cur)})`}
                value={planBudget}
                onChange={(e) => setPlanBudget(e.target.value)}
                className="input !py-2 !pl-8 text-[11.5px]"
                aria-label="Alternative monthly budget"
              />
            </div>
            <button onClick={recalcPlan} disabled={planBusy} className="btn-ghost !px-3 !py-2 !text-[11px]">
              {planBusy ? <Spinner size={13} /> : <Wand2 size={13} />} Plan
            </button>
          </div>
        </Card>

        {/* monthly summary */}
        <Card hover>
          <SectionHeading
            icon={FileText}
            title="Monthly spending summary"
            subtitle="Total, top category, daily average, budget use and projection"
            action={
              <button onClick={generateSummary} disabled={summaryBusy} className="btn-ghost !px-3 !py-1.5 !text-[11px]">
                {summaryBusy ? <Spinner size={12} /> : <FileText size={12} />} Generate
              </button>
            }
          />
          {summaryText ? (
            <div className="mt-3 animate-fade-in rounded-xl border border-line/[0.08] bg-surface/60 p-3.5">
              <RichText text={summaryText.summary} />
              <p className="mt-2 flex items-center gap-1 text-[9.5px] uppercase tracking-wider text-muted/70">
                source: {summaryText.source}
              </p>
            </div>
          ) : (
            <p className="mt-3 rounded-xl border border-dashed border-line/10 px-3.5 py-4 text-center text-[11px] text-muted">
              Tap Generate for a readable summary of {summary?.month_label || 'this month'}.
            </p>
          )}
        </Card>

        {/* insights */}
        <Card hover>
          <SectionHeading
            icon={Lightbulb}
            title="Live insights"
            subtitle="Automatically refreshed from your records"
            action={
              <Link to="/dashboard" className="text-[11px] font-semibold text-accent hover:underline">
                Dashboard
              </Link>
            }
          />
          <div className="mt-3 space-y-2">
            {insights.slice(0, 4).map((insight, i) => (
              <InsightCard key={insight.id} insight={insight} index={i} compact />
            ))}
            {insights.length === 0 && (
              <EmptyState icon={Lightbulb} compact title="No insights yet" message="Add expenses to unlock analysis." />
            )}
          </div>
          <div className="mt-3 flex items-center gap-2 rounded-lg border border-line/[0.08] px-3 py-2 text-[10px] leading-relaxed text-muted">
            <Gauge size={13} className="shrink-0 text-accent" />
            Rule-based engine: intent detection + financial rules over SQLite records. Plug in an LLM API key on the server to upgrade answers without changing the data layer.
          </div>
        </Card>
      </div>
    </div>
  );
}
