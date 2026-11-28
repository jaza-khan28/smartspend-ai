import React from 'react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { fmtMoney } from '../../lib/format';

const AXIS = { stroke: 'rgb(var(--muted))', fontSize: 11, tickLine: false, axisLine: false };

export function ChartTooltip({ active, payload, label, currency = 'INR', suffix = '' }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-accent/25 bg-[#141417]/95 px-3 py-2 shadow-lift backdrop-blur">
      <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">{label}</p>
      {payload.map((p, i) => (
        <p key={i} className="mt-1 flex items-center gap-2 text-xs font-semibold text-ink">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.fill || '#FF8C32' }} />
          {fmtMoney(p.value, currency)}
          {suffix}
        </p>
      ))}
    </div>
  );
}

/* ------------------------------------------------------- category doughnut */
export function SpendingDonut({ data, currency, total, size = 210 }) {
  const chartData = data.filter((d) => d.total > 0);
  if (!chartData.length) {
    return (
      <div className="grid h-[210px] place-items-center text-xs text-muted">No category data yet</div>
    );
  }
  return (
    <div className="relative" style={{ height: size }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Tooltip content={<ChartTooltip currency={currency} />} />
          <Pie
            data={chartData}
            dataKey="total"
            nameKey="category"
            innerRadius="62%"
            outerRadius="92%"
            paddingAngle={2.5}
            stroke="rgba(0,0,0,0.25)"
            strokeWidth={2}
            animationDuration={900}
            animationBegin={120}
          >
            {chartData.map((entry) => (
              <Cell key={entry.category} fill={entry.color} />
            ))}
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
        <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Total spent</p>
        <p className="stat-value mt-1 text-xl">{fmtMoney(total, currency)}</p>
        <p className="mt-0.5 text-[10px] text-muted">{chartData.length} categories</p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ weekly bars */
export function WeeklyBars({ data, currency, height = 220 }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap="28%">
          <defs>
            <linearGradient id="barGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FFB347" stopOpacity={0.98} />
              <stop offset="100%" stopColor="#F2740F" stopOpacity={0.55} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 6" vertical={false} stroke="rgba(150,150,162,0.22)" />
          <XAxis dataKey="label" {...AXIS} dy={6} />
          <YAxis {...AXIS} width={54} tickFormatter={(v) => fmtMoney(v, currency, { compact: true })} />
          <Tooltip cursor={{ fill: 'rgba(255,140,50,0.08)' }} content={<ChartTooltip currency={currency} />} />
          <Bar dataKey="total" radius={[7, 7, 3, 3]} fill="url(#barGrad)" animationDuration={850} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ------------------------------------------------------- monthly day trend */
export function DailyTrend({ data, currency, height = 230 }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 10, right: 6, bottom: 0, left: -18 }}>
          <defs>
            <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FF8C32" stopOpacity={0.42} />
              <stop offset="100%" stopColor="#FF8C32" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 6" vertical={false} stroke="rgba(150,150,162,0.22)" />
          <XAxis dataKey="label" {...AXIS} dy={6} interval={2} />
          <YAxis {...AXIS} width={54} tickFormatter={(v) => fmtMoney(v, currency, { compact: true })} />
          <Tooltip
            cursor={{ stroke: 'rgba(255,140,50,0.4)', strokeDasharray: '4 4' }}
            content={<ChartTooltip currency={currency} />}
          />
          <Area
            type="monotone"
            dataKey="total"
            stroke="#FF8C32"
            strokeWidth={2.2}
            fill="url(#areaGrad)"
            dot={false}
            activeDot={{ r: 4, fill: '#FF8C32', stroke: '#0B0B0D', strokeWidth: 2 }}
            animationDuration={1000}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ---------------------------------------------------- month-over-month bars */
export function MonthlyBars({ data, currency, height = 210 }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap="26%">
          <defs>
            <linearGradient id="monthGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FFD166" stopOpacity={0.95} />
              <stop offset="100%" stopColor="#FF8C32" stopOpacity={0.35} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 6" vertical={false} stroke="rgba(150,150,162,0.22)" />
          <XAxis dataKey="label" {...AXIS} dy={6} />
          <YAxis {...AXIS} width={54} tickFormatter={(v) => fmtMoney(v, currency, { compact: true })} />
          <Tooltip cursor={{ fill: 'rgba(255,140,50,0.08)' }} content={<ChartTooltip currency={currency} />} />
          <Bar dataKey="total" radius={[7, 7, 3, 3]} fill="url(#monthGrad)" animationDuration={850} maxBarSize={40} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* -------------------------------------------------------- weekly comparison */
export function WeeklyCompareBars({ data, currency, height = 210 }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: -18 }} barCategoryGap="24%">
          <CartesianGrid strokeDasharray="3 6" vertical={false} stroke="rgba(150,150,162,0.22)" />
          <XAxis dataKey="label" {...AXIS} dy={6} />
          <YAxis {...AXIS} width={54} tickFormatter={(v) => fmtMoney(v, currency, { compact: true })} />
          <Tooltip cursor={{ fill: 'rgba(255,140,50,0.08)' }} content={<ChartTooltip currency={currency} />} />
          <Bar dataKey="total" radius={[7, 7, 3, 3]} animationDuration={850} maxBarSize={34}>
            {data.map((d, i) => (
              <Cell key={i} fill={d.is_current ? '#FF8C32' : 'rgba(255,181,71,0.42)'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/* ----------------------------------------------------------- category lines */
export function CategoryTrendLines({ data, height = 240 }) {
  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 12, bottom: 0, left: -22 }}>
          <CartesianGrid strokeDasharray="3 6" vertical={false} stroke="rgba(150,150,162,0.22)" />
          <XAxis dataKey="label" {...AXIS} dy={6} />
          <YAxis {...AXIS} width={54} tickFormatter={(v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v)} />
          <Tooltip content={<ChartTooltip />} />
          <Line type="monotone" dataKey="current" name="This month" stroke="#FF8C32" strokeWidth={2.4} dot={{ r: 2.5 }} activeDot={{ r: 4 }} />
          <Line type="monotone" dataKey="previous" name="Last month" stroke="#4C8DFF" strokeWidth={1.8} strokeDasharray="5 5" dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
