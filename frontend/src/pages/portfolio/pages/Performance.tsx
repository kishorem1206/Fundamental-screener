// Performance: P&L, XIRR, CAGR and the risk measures for the period, the equity curve of realised
// P&L, monthly P&L, and the detailed breakdown.
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChartTooltip, GREEN, LoadingDot, RED, ThemedPage, axisTick, clr, fmtCurrency, fmtPct, rangeQuery, tooltipCursorLine, useDateRange, usePf, usePrivacy, useSymbolFilter } from "../shared";
import type { CurvePoint, MonthRow, OverviewData, PerformanceData } from "../types";

const TEXT = "var(--pf-text)";
const day = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
function Tile({ label, value, color, hint, sub }: { label: string; value: string; color?: string; hint?: string; sub?: string }) {
  return (
    <div className="pf-card p-4 flex flex-col gap-1" title={hint}>
      <div className="text-xs uppercase tracking-widest text-slate-500">{label}</div>
      <div className="text-xl font-mono font-semibold tabular-nums" style={{ color: color ?? TEXT }}>{value}</div>
      {sub && <div className="text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

export default function Performance() {
  const { range } = useDateRange();
  const { symbol } = useSymbolFilter();
  const { mask } = usePrivacy();
  const q = rangeQuery(range, symbol);
  const { data: p, loading } = usePf<PerformanceData>(`/analytics/performance${q}`);
  const { data: ov } = usePf<OverviewData>(`/analytics/overview${q}`);
  const { data: curve } = usePf<{ points: CurvePoint[] }>(`/analytics/equity-curve${q}`);
  const { data: monthly } = usePf<{ months: MonthRow[] }>(`/analytics/monthly-pnl${q}`);
  if (loading && !p) return <LoadingDot label="Loading performance…" />;
  if (!p || p.empty) return <ThemedPage><h1 className="text-2xl font-semibold" style={{ color: TEXT }}>Performance</h1><p className="text-sm text-slate-500">No trades in {range.label}.</p></ThemedPage>;

  const ratioColor = (v: number | null | undefined) => (v == null ? TEXT : v >= 1 ? GREEN : v >= 0 ? TEXT : RED);
  const asOf = day(p.unrealised_as_of);
  const noRate = "No annual rate: the losses are larger than the money that was held overnight (intraday losses on little delivery capital)";
  const xirrTile = (v: number | null, hint: string) => ({ value: v == null ? "—" : fmtPct(v), color: v == null ? TEXT : clr(v), hint: v == null ? noRate : hint });
  const tiles = [
    { label: "Realised P&L", value: mask(fmtCurrency(p.realised_pnl)), color: clr(p.realised_pnl), sub: `${fmtPct(p.realised_return_pct)} on ${mask(fmtCurrency(p.realised_cost))} cost`,
      hint: "The shares sold in the range (by sale date), matched first in, first out, as Zerodha's P&L" },
    { label: "Realised XIRR", ...xirrTile(p.realised_xirr, "Annual return on the shares sold: each lot's cost out on its purchase date, the sale's money in on the sale date"),
      sub: `Without intraday ${p.realised_xirr_delivery == null ? "—" : fmtPct(p.realised_xirr_delivery)} · ${mask(fmtCurrency(p.realised_pnl_delivery))}` },
    { label: "Unrealised P&L", value: mask(fmtCurrency(p.unrealised_pnl)), color: clr(p.unrealised_pnl), sub: `${fmtPct(p.unrealised_return_pct)} · held on ${asOf}`,
      hint: "What is held at the end of the range: worth against its cost (today: the Holdings page, at the broker's cost; a past end: that day's close)" },
    { label: "Unrealised XIRR", ...xirrTile(p.unrealised_xirr, "Annual return on what is held: each open purchase's cost out on its date, today's value in"),
      sub: `${mask(fmtCurrency(p.unrealised_value))} worth, ${mask(fmtCurrency(p.unrealised_cost))} cost` },
    { label: "Win Rate", value: `${p.win_rate.toFixed(1)}%`, color: p.win_rate >= 50 ? GREEN : RED, sub: `${p.closed_trades} closed trades` },
    { label: "Profit Factor", value: p.profit_factor.toFixed(2), color: p.profit_factor >= 1 ? GREEN : RED },
    { label: "Max Drawdown", value: `-${Math.abs(p.max_drawdown).toFixed(2)}%`, color: p.max_drawdown > 20 ? RED : TEXT, hint: `Largest fall of the portfolio's value from a peak, over ${p.max_drawdown_days} trading days` },
    { label: "Expectancy", value: mask(fmtCurrency(p.expectancy)), color: clr(p.expectancy), hint: "Average profit per closed trade" },
  ];
  const rows: { label: string; value: string; color?: string; hint?: string }[] = [
    { label: "Closed trades", value: String(p.closed_trades) },
    { label: "Win Rate", value: `${p.win_rate.toFixed(1)}%`, color: p.win_rate >= 50 ? GREEN : RED },
    { label: "Avg Winner", value: mask(fmtCurrency(p.avg_winner)), color: GREEN },
    { label: "Avg Loser", value: mask(fmtCurrency(p.avg_loser)), color: RED },
    { label: "Profit Factor", value: p.profit_factor.toFixed(2), color: p.profit_factor >= 1 ? GREEN : RED },
    { label: "Realised P&L", value: mask(fmtCurrency(p.realised_pnl)), color: clr(p.realised_pnl) },
    { label: "Realised P&L without intraday", value: mask(fmtCurrency(p.realised_pnl_delivery)), color: clr(p.realised_pnl_delivery) },
    { label: `Unrealised P&L (held on ${asOf})`, value: mask(fmtCurrency(p.unrealised_pnl)), color: clr(p.unrealised_pnl) },
    { label: "Realised + unrealised", value: mask(fmtCurrency(p.total_pnl)), color: clr(p.total_pnl),
      hint: "The two added together: realised in the range, unrealised on what is held at its end" },
    ...(p.xirr != null || p.cagr != null ? [
      { label: "Portfolio XIRR (all cash flows)", value: fmtPct(p.xirr), color: clr(p.xirr), hint: "Every purchase and sale since the first trade, with what is held now valued today" },
      { label: "Portfolio CAGR", value: fmtPct(p.cagr), color: clr(p.cagr), hint: "Net cash put in grown to what it is worth, from your first trade" }] : []),
    { label: "Sharpe Ratio", value: p.sharpe.toFixed(3), color: ratioColor(p.sharpe), hint: "From your portfolio's daily returns, 6.5% risk-free" },
    { label: "Time-weighted return", value: `${fmtPct(p.time_weighted_return)} (${fmtPct(p.time_weighted_annual)} a year)`, color: clr(p.time_weighted_return), hint: "Your portfolio's daily returns chained, leaving aside when money went in or out" },
    { label: "Sortino Ratio", value: p.sortino.toFixed(3), color: ratioColor(p.sortino) },
    { label: "Calmar Ratio", value: p.calmar == null ? "—" : p.calmar.toFixed(3), color: ratioColor(p.calmar) },
    { label: "Largest Gain", value: mask(fmtCurrency(ov?.largest_win ?? 0)), color: GREEN },
    { label: "Largest Loss", value: mask(fmtCurrency(ov?.largest_loss ?? 0)), color: RED },
    { label: "Kelly Criterion", value: `${p.kelly.toFixed(1)}%`, color: p.kelly > 0 ? GREEN : RED },
    { label: "Risk of Ruin", value: p.risk_of_ruin == null ? "—" : `${p.risk_of_ruin.toFixed(2)}%`, color: (p.risk_of_ruin ?? 0) > 5 ? RED : GREEN,
      hint: `Chance of losing half the capital within 100 trades drawn at random from your own, each risking ${p.average_stake_pct.toFixed(1)}% of capital (your average)` },
  ];
  const points = curve?.points ?? [];
  const months = monthly?.months ?? [];
  return (
    <ThemedPage>
      <div><h1 className="text-2xl font-semibold" style={{ color: TEXT }}>Performance</h1><p className="text-sm text-slate-500 mt-0.5">{range.label}{symbol ? ` · ${symbol}` : ""}</p></div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{tiles.map((t) => <Tile key={t.label} {...t} />)}</div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="pf-card p-4">
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Equity Curve · realised P&amp;L</div>
          {!points.length ? <div className="h-52 flex items-center justify-center text-slate-500 text-sm">No data</div> : (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={points} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
                <defs><linearGradient id="pfEquity" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={GREEN} stopOpacity={0.35} /><stop offset="95%" stopColor={GREEN} stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" />
                <XAxis dataKey="date" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={40} />
                <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={64} />
                <ReferenceLine y={0} stroke="var(--pf-border-strong)" strokeDasharray="4 4" />
                <Tooltip cursor={tooltipCursorLine} content={<ChartTooltip name="Realised P&L" />} />
                <Area type="monotone" dataKey="pnl" stroke={GREEN} strokeWidth={2} fill="url(#pfEquity)" dot={false} activeDot={{ r: 4, fill: GREEN, stroke: "var(--pf-bg)", strokeWidth: 2 }} />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
        <div className="pf-card p-4">
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Monthly P&amp;L</div>
          {!months.length ? <div className="h-52 flex items-center justify-center text-slate-500 text-sm">No data</div> : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={months} margin={{ top: 4, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" />
                <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={16} />
                <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={64} />
                <ReferenceLine y={0} stroke="var(--pf-border-strong)" strokeDasharray="4 4" />
                <Tooltip cursor={{ fill: "rgb(255 255 255 / 0.03)" }} content={<ChartTooltip name="Realised P&L" />} />
                <Bar dataKey="realised_pnl" radius={[3, 3, 0, 0]} maxBarSize={40}>{months.map((m, i) => <Cell key={i} fill={m.realised_pnl >= 0 ? GREEN : RED} fillOpacity={0.85} />)}</Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
      <div className="pf-card overflow-hidden">
        <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--pf-border)" }}><div className="text-xs uppercase tracking-widest text-slate-500">Detailed Breakdown</div></div>
        <table className="w-full"><tbody>
          {rows.map((r) => (
            <tr key={r.label} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }} title={r.hint}>
              <td className="py-2.5 px-4 text-sm text-slate-400">{r.label}{r.hint && <span className="text-slate-600"> ⓘ</span>}</td>
              <td className="py-2.5 px-4 text-sm font-mono tabular-nums text-right" style={{ color: r.color ?? TEXT }}>{r.value}</td>
            </tr>
          ))}
        </tbody></table>
      </div>
    </ThemedPage>
  );
}
