// Behaviour: when your closed trades made money, by day of the week the sale happened, by month and
// by how long the position was held; the best and worst of each.
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BORDER, GREEN, LoadingDot, RED, axisTick, clr, fmtCurrency, fmtPct, usePf, usePrivacy } from "../shared";
import type { BehaviourData, Bucket } from "../types";

function Tip({ active, payload, label }: { active?: boolean; payload?: { payload: Bucket }[]; label?: string }) {
  const { mask } = usePrivacy();
  if (!active || !payload?.length) return null;
  const r = payload[0].payload;
  return (
    <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}` }}>
      <p className="text-slate-400 mb-1 font-medium">{label}</p>
      <p className="font-mono font-semibold" style={{ color: clr(r.profit) }}>{mask(fmtCurrency(r.profit))}</p>
      <p className="text-slate-500 mt-0.5">{r.trade_count} trades</p>
      {r.trade_count > 0 && <p className="text-slate-500">Win rate: {r.win_rate.toFixed(1)}% · avg return {fmtPct(r.return_pct)}</p>}
    </div>
  );
}

function Chart({ data, horizontal }: { data: Bucket[]; horizontal?: boolean }) {
  const { mask } = usePrivacy();
  const fmt = (v: number) => mask(fmtCurrency(v));
  return horizontal ? (
    <ResponsiveContainer width="100%" height={Math.max(200, data.length * 40)}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" horizontal={false} />
        <XAxis type="number" tick={{ ...axisTick, fontSize: 10 }} tickFormatter={fmt} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="label" tick={{ fill: "var(--pf-text-2)", fontSize: 11 }} axisLine={false} tickLine={false} width={100} />
        <ReferenceLine x={0} stroke="var(--pf-border-strong)" />
        <Tooltip content={<Tip />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
        <Bar dataKey="profit" radius={[0, 4, 4, 0]} maxBarSize={22}>{data.map((r, i) => <Cell key={i} fill={clr(r.profit)} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  ) : (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 28, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
        <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} angle={-20} textAnchor="end" interval={0} axisLine={false} tickLine={false} />
        <YAxis tick={{ ...axisTick, fontSize: 10 }} tickFormatter={fmt} axisLine={false} tickLine={false} width={60} />
        <ReferenceLine y={0} stroke="var(--pf-border-strong)" />
        <Tooltip content={<Tip />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
        <Bar dataKey="profit" radius={[4, 4, 0, 0]} maxBarSize={44}>{data.map((r, i) => <Cell key={i} fill={clr(r.profit)} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function Pill({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return <div className="pf-card p-4"><span className="text-xs uppercase tracking-widest text-slate-500">{label}</span><div className="text-lg font-semibold mt-1.5 truncate" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>{sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}</div>;
}

export default function Behaviour() {
  const { mask } = usePrivacy();
  const { data: d, loading } = usePf<BehaviourData>("/analytics/behaviour");
  if (loading && !d) return <LoadingDot label="Reading your trading habits…" />;
  if (!d || d.empty) return <div className="pf-card p-10 text-center text-sm text-slate-500">No closed trades yet.</div>;
  const find = (rows: Bucket[], label: string) => rows.find((r) => r.label === label);
  const bestDay = find(d.by_day, d.best_day), bestMonth = find(d.by_month, d.best_month), bestPeriod = find(d.by_holding_period, d.best_holding_period);
  const days = d.by_day.filter((r) => r.trade_count || !["Saturday", "Sunday"].includes(r.label));
  const rows: [string, string, string][] = [["Day of the week", d.best_day, d.worst_day], ["Month", d.best_month, d.worst_month], ["Holding period", d.best_holding_period, d.worst_holding_period],
    ["Stock", d.most_profitable_stock, d.most_expensive_mistake]];
  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-2xl font-semibold">Trading Behaviour</h1><p className="text-sm text-slate-500 mt-1">When your closed trades made and lost money: by the day and month of the sale and how long you held</p></div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Pill label="Best day of the week" value={d.best_day} sub={bestDay ? `${mask(fmtCurrency(bestDay.profit))} · ${bestDay.trade_count} trades` : undefined} color={GREEN} />
        <Pill label="Best month" value={d.best_month} sub={bestMonth ? `${mask(fmtCurrency(bestMonth.profit))} · ${bestMonth.trade_count} trades` : undefined} color={GREEN} />
        <Pill label="Best holding period" value={d.best_holding_period} sub={bestPeriod ? `${bestPeriod.win_rate.toFixed(0)}% win rate` : undefined} color={GREEN} />
        <Pill label="Most profitable stock" value={d.most_profitable_stock} sub={`Largest single gain ${mask(fmtCurrency(d.largest_gain))}`} color={GREEN} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="pf-card p-5"><div className="text-xs uppercase tracking-widest text-slate-500 mb-3">By day of the week (sale)</div><Chart data={days} /></div>
        <div className="pf-card p-5"><div className="text-xs uppercase tracking-widest text-slate-500 mb-3">By month (sale)</div><Chart data={d.by_month} /></div>
      </div>
      <div className="pf-card p-5"><div className="text-xs uppercase tracking-widest text-slate-500 mb-3">By holding period</div><Chart data={d.by_holding_period} horizontal /></div>
      <div className="pf-card overflow-hidden">
        <div className="px-5 py-3" style={{ borderBottom: `1px solid ${BORDER}` }}><span className="text-xs uppercase tracking-widest text-slate-500">Best and worst</span></div>
        <table className="w-full text-sm">
          <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["", "Best", "Worst"].map((h) => <th key={h} className="text-left px-5 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium">{h}</th>)}</tr></thead>
          <tbody>
            {rows.map(([l, b, w]) => <tr key={l} style={{ borderBottom: "1px solid var(--pf-line)" }}><td className="px-5 py-3 text-slate-400">{l}</td><td className="px-5 py-3 font-medium" style={{ color: GREEN }}>{b}</td><td className="px-5 py-3 font-medium" style={{ color: RED }}>{w}</td></tr>)}
            <tr><td className="px-5 py-3 text-slate-400">Single trade</td><td className="px-5 py-3 font-mono" style={{ color: GREEN }}>{mask(fmtCurrency(d.largest_gain))}</td><td className="px-5 py-3 font-mono" style={{ color: RED }}>{mask(fmtCurrency(d.largest_loss))}</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
