// Strategy lab: the risk and reward of your closed trades, which holding style has worked, sectors,
// your best stocks by return, and the biggest single winners and losers.
import { useMemo } from "react";
import { BarChart2, Clock, Target, Trophy } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { BORDER, GREEN, LoadingDot, RED, SymbolBadge, axisTick, clr, fmtCurrency, fmtDate, fmtPct, tint, usePf, usePrivacy } from "../shared";
import type { AlphaData, StockRow, StrategyData, TradeLine } from "../types";

const STYLES: Record<string, string> = { "<7 Days": "Scalping / intraday", "7-30 Days": "Swing trading", "30-90 Days": "Short term", "90-180 Days": "Medium term",
  "180-365 Days": "Long term", ">365 Days": "Buy and hold (1Y+)" };

function Head({ icon, title, sub }: { icon: React.ReactNode; title: string; sub?: string }) {
  return <div className="flex items-center gap-2 mb-3"><span className="h-7 w-7 rounded-lg flex items-center justify-center" style={{ background: tint("green", 0.1), color: GREEN }}>{icon}</span><div><h2 className="text-sm font-semibold text-slate-200">{title}</h2>{sub && <p className="text-[10px] text-slate-500">{sub}</p>}</div></div>;
}
function Metric({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return <div className="pf-card p-4"><div className="text-[10px] uppercase tracking-widest text-slate-500">{label}</div><div className="text-lg font-mono font-semibold mt-1" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>{sub && <div className="text-[10px] text-slate-500 mt-0.5">{sub}</div>}</div>;
}

function TradeTable({ rows }: { rows: TradeLine[] }) {
  const { mask } = usePrivacy();
  return (
    <table className="w-full text-xs">
      <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["Symbol", "Bought", "Sold", "Days", "P&L", "Return"].map((h) => <th key={h} className="text-left px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal">{h}</th>)}</tr></thead>
      <tbody>{rows.map((t, i) => (
        <tr key={i} style={{ borderBottom: "1px solid var(--pf-line)" }}>
          <td className="px-3 py-2"><SymbolBadge symbol={t.symbol} /></td><td className="px-3 py-2 font-mono text-slate-500">{fmtDate(t.buy_date)}</td><td className="px-3 py-2 font-mono text-slate-500">{fmtDate(t.sell_date)}</td>
          <td className="px-3 py-2 font-mono text-slate-400">{t.holding_days}</td><td className="px-3 py-2 font-mono font-semibold" style={{ color: clr(t.profit) }}>{mask(fmtCurrency(t.profit))}</td>
          <td className="px-3 py-2 font-mono" style={{ color: clr(t.return_pct) }}>{fmtPct(t.return_pct)}</td>
        </tr>))}</tbody>
    </table>
  );
}

export default function Strategy() {
  const { mask } = usePrivacy();
  const { data: sl, loading } = usePf<StrategyData>("/analytics/strategy");
  const { data: alpha } = usePf<AlphaData>("/analytics/alpha");
  const { data: st } = usePf<{ stocks: StockRow[] }>("/analytics/stocks?sort=return");
  const styles = useMemo(() => (alpha?.by_holding_period ?? []).filter((r) => r.trade_count).map((r) => ({ ...r, alias: STYLES[r.label] ?? r.label })), [alpha]);
  const best = [...styles].sort((a, b) => b.return_pct - a.return_pct)[0], worst = [...styles].sort((a, b) => a.return_pct - b.return_pct)[0];
  const sectors = (alpha?.by_sector ?? []).filter((s) => s.trade_count).map((s) => ({ ...s, name: s.label.length > 18 ? `${s.label.slice(0, 18)}…` : s.label }));
  const topStocks = (st?.stocks ?? []).filter((s) => s.closed >= 2 && s.realised_pnl > 0).slice(0, 10);
  const scatter = (st?.stocks ?? []).filter((s) => s.closed >= 3).map((s) => ({ symbol: s.symbol, x: s.avg_holding_days, y: s.return_pct, z: s.turnover }));
  if (loading && !sl) return <LoadingDot label="Loading…" />;
  if (!sl || sl.empty) return <div className="flex flex-col items-center justify-center gap-3 h-64 text-slate-500"><BarChart2 className="h-8 w-8" /><p className="text-sm">Load your trades in Broker settings to see this.</p></div>;
  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-xl font-semibold">Strategy Lab</h1><p className="text-xs text-slate-500 mt-1">All your closed trades · which ways of trading have worked for you</p></div>
      <section>
        <Head icon={<Target className="h-3.5 w-3.5" />} title="Risk and return" />
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Metric label="Profit factor" value={sl.profit_factor.toFixed(2)} sub="gross profit / gross loss" color={sl.profit_factor >= 1 ? GREEN : RED} />
          <Metric label="Risk / reward" value={`1 : ${sl.risk_reward.toFixed(2)}`} sub="average loss to average win" color={sl.risk_reward >= 1 ? GREEN : RED} />
          <Metric label="Expectancy" value={mask(fmtCurrency(sl.expectancy))} sub="average profit a closed trade" color={clr(sl.expectancy)} />
          <Metric label="Kelly criterion" value={`${sl.kelly.toFixed(1)}%`} sub="the formula's bet size; full Kelly is aggressive" color={sl.kelly > 0 ? GREEN : RED} />
          <Metric label="Avg winner" value={mask(fmtCurrency(sl.avg_winner))} color={GREEN} />
          <Metric label="Avg loser" value={mask(fmtCurrency(sl.avg_loser))} color={RED} />
          <Metric label="Risk of ruin" value={sl.risk_of_ruin == null ? "—" : `${sl.risk_of_ruin.toFixed(2)}%`} sub={sl.average_stake_pct != null ? `losing half the capital in 100 trades at ${sl.average_stake_pct.toFixed(1)}% a trade` : undefined} color={(sl.risk_of_ruin ?? 0) > 5 ? RED : GREEN} />
          {best && <Metric label="Best style" value={best.alias} sub={`${fmtPct(best.return_pct)} average return · ${best.trade_count} trades`} color={GREEN} />}
        </div>
      </section>
      <section>
        <Head icon={<Clock className="h-3.5 w-3.5" />} title="By holding style" sub="Average return a trade and win rate for each length of hold" />
        <div className="grid gap-2 md:grid-cols-2">
          {styles.map((h) => (
            <div key={h.label} className="rounded-xl px-4 py-3 flex items-center justify-between" style={{ background: "var(--pf-card)", border: `1px solid ${h === best ? tint("green", 0.35) : h === worst ? tint("red", 0.35) : BORDER}` }}>
              <div><p className="text-sm font-semibold text-slate-200">{h.alias}{h === best && <span className="ml-2 text-[10px]" style={{ color: GREEN }}>best</span>}{h === worst && h !== best && <span className="ml-2 text-[10px]" style={{ color: RED }}>worst</span>}</p>
                <p className="text-[10px] text-slate-500">{h.label} · {h.trade_count} trades · {h.win_rate.toFixed(0)}% win rate</p></div>
              <div className="text-right"><p className="text-[10px] text-slate-500">Total P&amp;L</p><p className="text-sm font-mono font-semibold" style={{ color: clr(h.profit) }}>{mask(fmtCurrency(h.profit))}</p><p className="text-[10px] font-mono" style={{ color: clr(h.return_pct) }}>{fmtPct(h.return_pct)} a trade</p></div>
            </div>
          ))}
        </div>
      </section>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="pf-card p-5">
          <Head icon={<BarChart2 className="h-3.5 w-3.5" />} title="By sector" sub="Realised P&L" />
          <ResponsiveContainer width="100%" height={Math.max(220, sectors.length * 30)}>
            <BarChart data={sectors} layout="vertical" margin={{ left: 8, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" horizontal={false} />
              <XAxis type="number" tick={{ ...axisTick, fontSize: 10 }} tickFormatter={(v) => mask(fmtCurrency(v))} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="name" width={140} tick={{ fill: "var(--pf-text-2)", fontSize: 10 }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: "rgb(255 255 255 / 0.03)" }} content={({ active, payload }) => !active || !payload?.length ? null : <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}` }}>{payload[0].payload.label}: <span className="font-mono" style={{ color: clr(payload[0].value as number) }}>{mask(fmtCurrency(payload[0].value as number))}</span></div>} />
              <Bar dataKey="profit" radius={[0, 4, 4, 0]} maxBarSize={18}>{sectors.map((s, i) => <Cell key={i} fill={clr(s.profit)} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="pf-card p-5">
          <Head icon={<Target className="h-3.5 w-3.5" />} title="Return against holding time" sub="Each dot a stock with at least three closed trades; size is turnover" />
          <ResponsiveContainer width="100%" height={260}>
            <ScatterChart margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" />
              <XAxis type="number" dataKey="x" name="Avg days held" tick={{ ...axisTick, fontSize: 10 }} axisLine={false} tickLine={false} label={{ value: "avg days held", position: "insideBottomRight", offset: -4, fill: "var(--pf-muted)", fontSize: 10 }} />
              <YAxis type="number" dataKey="y" name="Return" tick={{ ...axisTick, fontSize: 10 }} tickFormatter={(v) => `${v.toFixed(0)}%`} axisLine={false} tickLine={false} width={44} />
              <ZAxis type="number" dataKey="z" range={[30, 300]} />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} content={({ active, payload }) => !active || !payload?.length ? null : <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}` }}><b className="text-slate-200">{payload[0].payload.symbol}</b><div className="text-slate-400">{fmtPct(payload[0].payload.y)} · {Math.round(payload[0].payload.x)} days</div></div>} />
              <Scatter data={scatter}>{scatter.map((p, i) => <Cell key={i} fill={clr(p.y)} fillOpacity={0.7} />)}</Scatter>
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>
      {topStocks.length > 0 && (
        <div className="pf-card p-5">
          <Head icon={<Trophy className="h-3.5 w-3.5" />} title="Your best stocks by return" sub="At least two closed trades and a realised profit" />
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {topStocks.map((s, i) => (
              <div key={s.symbol} className="rounded-lg px-3 py-2.5" style={{ border: `1px solid ${BORDER}` }}>
                <div className="flex items-center justify-between"><SymbolBadge symbol={s.symbol} /><span className="text-[10px] text-slate-600">#{i + 1}</span></div>
                <div className="text-sm font-mono font-semibold mt-1" style={{ color: clr(s.return_pct) }}>{fmtPct(s.return_pct)}</div>
                <div className="text-[10px] text-slate-500">{mask(fmtCurrency(s.realised_pnl))} · {s.closed} trades · {s.win_rate.toFixed(0)}% won</div>
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="pf-card overflow-hidden"><div className="px-4 py-3 text-xs uppercase tracking-widest" style={{ borderBottom: `1px solid ${BORDER}`, color: GREEN }}>Top 10 winners</div><TradeTable rows={sl.top_winners} /></div>
        <div className="pf-card overflow-hidden"><div className="px-4 py-3 text-xs uppercase tracking-widest" style={{ borderBottom: `1px solid ${BORDER}`, color: RED }}>Top 10 losers</div><TradeTable rows={sl.top_losers} /></div>
      </div>
    </div>
  );
}
