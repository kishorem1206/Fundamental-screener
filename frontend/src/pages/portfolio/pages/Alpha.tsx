// Alpha analysis: where the realised profit came from, by sector, market cap and holding period;
// the biggest winners; and multibaggers (sales and holdings more than doubled).
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltip, GREEN, LoadingDot, RED, SymbolBadge, axisTick, clr, fmtCurrency, fmtDate, fmtPct, tint, usePf, usePrivacy } from "../shared";
import type { AlphaData, Bucket, HoldingsResponse, Journal, OverviewData, StrategyData } from "../types";

function Kpi({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return <div className="pf-card p-4"><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">{label}</div><div className="text-xl font-mono font-semibold truncate" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>{sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}</div>;
}

function Section({ title, sub, children }: { title: string; sub?: string; children: React.ReactNode }) {
  return <div className="pf-card p-5 space-y-4"><div><div className="text-xs uppercase tracking-widest text-slate-500 mb-1">{title}</div>{sub && <p className="text-slate-400 text-xs">{sub}</p>}</div>{children}</div>;
}

function Table({ items }: { items: Bucket[] }) {
  const { mask } = usePrivacy();
  return (
    <div className="overflow-x-auto pt-2" style={{ borderTop: "1px solid var(--pf-border)" }}>
      <table className="w-full text-sm">
        <thead><tr style={{ borderBottom: "1px solid var(--pf-border)" }}>{["Bucket", "P&L", "Return %", "Win Rate", "Trades", "Turnover"].map((h) => <th key={h} className="text-left px-4 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium">{h}</th>)}</tr></thead>
        <tbody>{items.map((r) => (
          <tr key={r.label} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
            <td className="px-4 py-3 text-slate-200 font-medium">{r.label}</td>
            <td className="px-4 py-3 font-mono text-xs font-semibold" style={{ color: clr(r.profit) }}>{mask(fmtCurrency(r.profit))}</td>
            <td className="px-4 py-3 font-mono text-xs" style={{ color: clr(r.return_pct) }}>{fmtPct(r.return_pct)}</td>
            <td className="px-4 py-3 font-mono text-xs" style={{ color: r.trade_count ? (r.win_rate >= 50 ? GREEN : RED) : "var(--pf-muted)" }}>{r.trade_count ? `${r.win_rate.toFixed(1)}%` : "—"}</td>
            <td className="px-4 py-3 font-mono text-xs text-slate-400">{r.trade_count}</td>
            <td className="px-4 py-3 font-mono text-xs text-slate-400">{mask(fmtCurrency(r.turnover))}</td>
          </tr>))}</tbody>
      </table>
    </div>
  );
}

function Bars({ data, vertical }: { data: Bucket[]; vertical?: boolean }) {
  const { mask } = usePrivacy();
  const rows = vertical ? data : [...data].sort((a, b) => b.profit - a.profit);
  return vertical ? (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={rows} margin={{ top: 4, right: 8, bottom: 24, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
        <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} angle={-20} textAnchor="end" interval={0} axisLine={false} tickLine={false} />
        <YAxis tick={{ ...axisTick, fontSize: 10 }} tickFormatter={(v) => mask(fmtCurrency(v))} axisLine={false} tickLine={false} />
        <Tooltip content={<ChartTooltip name="Realised P&L" />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
        <Bar dataKey="profit" radius={[4, 4, 0, 0]} maxBarSize={40}>{rows.map((r, i) => <Cell key={i} fill={clr(r.profit)} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  ) : (
    <ResponsiveContainer width="100%" height={Math.max(220, rows.length * 36)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 40, bottom: 4, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" horizontal={false} />
        <XAxis type="number" tick={{ ...axisTick, fontSize: 10 }} tickFormatter={(v) => mask(fmtCurrency(v))} axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="label" tick={{ fill: "var(--pf-text-2)", fontSize: 11 }} axisLine={false} tickLine={false} width={170} />
        <Tooltip content={<ChartTooltip name="Realised P&L" />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
        <Bar dataKey="profit" radius={[0, 4, 4, 0]} maxBarSize={22}>{rows.map((r, i) => <Cell key={i} fill={clr(r.profit)} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

type Line = { symbol: string; buy_date: string | null; sell_date: string | null; holding_days: number; profit: number; return_pct: number; open?: boolean };
function Trades({ rows, highlight }: { rows: Line[]; highlight?: boolean }) {
  const { mask } = usePrivacy();
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr style={{ borderBottom: "1px solid var(--pf-border)" }}>{["Symbol", "Buy Date", "Sell Date", "Holding Days", "P&L", "Return %"].map((h) => <th key={h} className="text-left px-4 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium">{h}</th>)}</tr></thead>
        <tbody>{rows.map((t, i) => (
          <tr key={i} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)", background: highlight && i % 2 === 0 ? tint("green", 0.03) : undefined }}>
            <td className="px-4 py-3"><SymbolBadge symbol={t.symbol} /></td>
            <td className="px-4 py-3 font-mono text-xs text-slate-400">{fmtDate(t.buy_date)}</td>
            <td className="px-4 py-3 font-mono text-xs text-slate-400">{t.open ? "still held" : fmtDate(t.sell_date)}</td>
            <td className="px-4 py-3 font-mono text-xs text-slate-400">{t.holding_days}</td>
            <td className="px-4 py-3 font-mono text-xs font-semibold" style={{ color: clr(t.profit) }}>{mask(fmtCurrency(t.profit))}</td>
            <td className="px-4 py-3 font-mono text-xs" style={{ color: clr(t.return_pct) }}>{fmtPct(t.return_pct)}</td>
          </tr>))}</tbody>
      </table>
    </div>
  );
}

export default function Alpha() {
  const { data, loading } = usePf<AlphaData>("/analytics/alpha");
  const { data: ov } = usePf<OverviewData>("/analytics/overview");
  const { data: st } = usePf<StrategyData>("/analytics/strategy");
  const { data: jr } = usePf<Journal>("/analytics/journal?limit=5000&result=winners");
  const { data: held } = usePf<HoldingsResponse>("/analytics/holdings");
  if (loading && !data) return <LoadingDot label="Loading…" />;
  const sectors = (data?.by_sector ?? []).filter((s) => s.trade_count);
  const best = [...sectors].sort((a, b) => b.profit - a.profit)[0];
  const worst = [...sectors].sort((a, b) => a.profit - b.profit)[0];
  const now = Date.now();
  const multibaggers: Line[] = [
    ...(jr?.entries ?? []).filter((e) => e.return_pct > 100).map((e) => ({ ...e })),
    ...(held?.holdings ?? []).filter((h) => h.priced && h.pnl_pct > 100).map((h) => ({ symbol: h.symbol, buy_date: h.buy_date, sell_date: null, open: true, profit: h.total_pnl, return_pct: h.pnl_pct,
      holding_days: h.buy_date ? Math.round((now - new Date(`${h.buy_date}T00:00:00`).getTime()) / 86400000) : 0 })),
  ].sort((a, b) => b.return_pct - a.return_pct);
  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-2xl font-semibold">Alpha Analysis</h1><p className="text-slate-500 text-sm mt-1">Where your realised profit came from: sector, size and holding period</p></div>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Kpi label="Best Sector" value={best?.label ?? "—"} sub={best ? `${fmtPct(best.return_pct)} average return a trade` : undefined} color={GREEN} />
        <Kpi label="Worst Sector" value={worst?.label ?? "—"} sub={worst ? `${fmtPct(worst.return_pct)} average return a trade` : undefined} color={RED} />
        <Kpi label="Avg Holding Days" value={ov && !ov.empty ? `${Math.round(ov.avg_holding_days)}d` : "—"} sub="across all closed trades" />
      </div>
      {sectors.length > 0 && <Section title="By Sector" sub="Realised profit and loss by sector"><Bars data={sectors} /><Table items={sectors} /></Section>}
      {(data?.by_market_cap ?? []).length > 0 && <Section title="By Market Cap" sub="Realised profit and loss by company size"><Bars data={data!.by_market_cap} vertical /><Table items={data!.by_market_cap} /></Section>}
      {(data?.by_holding_period ?? []).length > 0 && <Section title="By Holding Period" sub="How returns vary across holding durations"><Bars data={data!.by_holding_period} vertical /><Table items={data!.by_holding_period} /></Section>}
      {(st?.top_winners ?? []).length > 0 && <Section title="Top Winners" sub="The ten biggest closed trades by realised P&L"><Trades rows={st!.top_winners} /></Section>}
      {multibaggers.length > 0 && <Section title="Multibaggers" sub="Sales and holdings that returned more than 100%"><Trades rows={multibaggers} highlight /></Section>}
    </div>
  );
}
