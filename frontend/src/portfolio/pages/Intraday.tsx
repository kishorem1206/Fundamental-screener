// Intraday: a symbol bought and sold on the same day is one session; P&L, win rate and turnover
// by month and session by session.
import { useState } from "react";
import { BORDER, GREEN, LoadingDot, RED, SymbolBadge, clr, fmtCurrency, tint, usePf, usePrivacy } from "../shared";
import type { IntradayData } from "../types";

const money = (n: number) => `₹${Math.abs(n).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
const signed = (n: number) => `${n >= 0 ? "+" : "−"}${money(n)}`;

function Kpi({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return (
    <div className="pf-card px-5 py-4">
      <div className="text-[11px] uppercase tracking-wider text-slate-500 mb-1.5">{label}</div>
      <div className="text-[22px] font-bold tabular-nums" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

export default function Intraday() {
  const { mask } = usePrivacy();
  const { data, loading, error } = usePf<IntradayData>("/analytics/intraday");
  const [tab, setTab] = useState<"monthly" | "sessions">("monthly");
  const [search, setSearch] = useState("");
  if (loading && !data) return <LoadingDot label="Loading intraday data…" />;
  if (error || !data) return <p className="p-8 text-center text-sm" style={{ color: RED }}>Could not load intraday analytics.</p>;
  const sessions = data.sessions.filter((s) => !search || s.symbol.toLowerCase().includes(search.toLowerCase()));
  const month = (m: string) => { const [y, mo] = m.split("-"); return new Date(Number(y), Number(mo) - 1).toLocaleString("en-IN", { month: "short", year: "2-digit" }); };
  const th = "px-4 py-2.5 text-left text-[11px] uppercase tracking-wider text-slate-500 font-medium";
  const td = "px-4 py-2.5";
  return (
    <div className="pf-enter" style={{ color: "var(--pf-text)" }}>
      <div className="mb-6"><h1 className="text-[22px] font-bold">Intraday Trading</h1><p className="text-[13px] text-slate-500 mt-1">Every day you bought and sold the same stock: one session each</p></div>
      {!data.total_sessions ? <div className="pf-card p-10 text-center text-sm text-slate-500">No intraday sessions in your trades.</div> : (
        <>
          <div className="grid gap-3 mb-6" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))" }}>
            <Kpi label="Total P&L" value={mask(signed(data.total_pnl ?? 0))} color={clr(data.total_pnl ?? 0)} />
            <Kpi label="Sessions" value={String(data.total_sessions)} />
            <Kpi label="Win Rate" value={`${(data.win_rate ?? 0).toFixed(1)}%`} color={(data.win_rate ?? 0) >= 50 ? GREEN : RED} />
            <Kpi label="Turnover" value={mask(fmtCurrency(data.total_turnover ?? 0))} />
            <Kpi label="Best Day" value={mask(money(data.largest_win ?? 0))} color={GREEN} />
            <Kpi label="Worst Day" value={mask(`−${money(data.largest_loss ?? 0)}`)} color={RED} />
          </div>
          <div className="flex gap-1 mb-4">
            {(["monthly", "sessions"] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className="px-4 py-1.5 rounded-lg text-[13px] font-medium border transition-colors"
                      style={{ borderColor: tab === t ? GREEN : BORDER, background: tab === t ? tint("green", 0.1) : "transparent", color: tab === t ? GREEN : "var(--pf-muted)" }}>
                {t === "monthly" ? "Monthly Breakdown" : "All Sessions"}
              </button>
            ))}
          </div>
          {tab === "monthly" ? (
            <div className="pf-card overflow-hidden">
              <table className="w-full text-[13px]">
                <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["Month", "Sessions", "Win Rate", "P&L", "Turnover"].map((h, i) => <th key={h} className={th} style={i ? { textAlign: "right" } : undefined}>{h}</th>)}</tr></thead>
                <tbody>
                  {data.monthly.map((r) => (
                    <tr key={r.month} style={{ borderBottom: `1px solid ${BORDER}` }}>
                      <td className={`${td} font-medium`}>{month(r.month)}</td><td className={`${td} text-right text-slate-400`}>{r.sessions}</td>
                      <td className={`${td} text-right`} style={{ color: r.win_rate >= 50 ? GREEN : RED }}>{r.win_rate.toFixed(1)}%</td>
                      <td className={`${td} text-right tabular-nums`} style={{ color: clr(r.pnl) }}>{mask(signed(r.pnl))}</td>
                      <td className={`${td} text-right text-slate-400`}>{mask(fmtCurrency(r.turnover))}</td>
                    </tr>
                  ))}
                  <tr className="font-semibold" style={{ background: "rgb(255 255 255 / 0.02)" }}>
                    <td className={td}>Total</td><td className={`${td} text-right text-slate-400`}>{data.total_sessions}</td>
                    <td className={`${td} text-right`} style={{ color: (data.win_rate ?? 0) >= 50 ? GREEN : RED }}>{(data.win_rate ?? 0).toFixed(1)}%</td>
                    <td className={`${td} text-right tabular-nums`} style={{ color: clr(data.total_pnl ?? 0) }}>{mask(signed(data.total_pnl ?? 0))}</td>
                    <td className={`${td} text-right text-slate-400`}>{mask(fmtCurrency(data.total_turnover ?? 0))}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          ) : (
            <>
              <input placeholder="Filter by symbol…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Filter by symbol" className="mb-3 w-56 rounded-lg px-3 py-1.5 text-[13px] outline-none" style={{ background: "var(--pf-card)", border: `1px solid ${BORDER}`, color: "var(--pf-text)" }} />
              <div className="pf-card overflow-hidden">
                <table className="w-full text-[13px]">
                  <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["Date", "Symbol", "Buy Qty", "Avg Buy", "Avg Sell", "P&L", "Result"].map((h, i) => <th key={h} className={th} style={i >= 2 && i <= 5 ? { textAlign: "right" } : undefined}>{h}</th>)}</tr></thead>
                  <tbody>
                    {sessions.map((s, i) => (
                      <tr key={i} style={{ borderBottom: `1px solid ${BORDER}` }}>
                        <td className={`${td} text-slate-500 tabular-nums`}>{s.date}</td><td className={td}><SymbolBadge symbol={s.symbol} /></td>
                        <td className={`${td} text-right text-slate-400`}>{s.buy_qty}</td>
                        <td className={`${td} text-right text-slate-400 tabular-nums`}>{mask(`₹${(s.buy_qty ? s.buy_value / s.buy_qty : 0).toFixed(2)}`)}</td>
                        <td className={`${td} text-right text-slate-400 tabular-nums`}>{mask(`₹${(s.sell_qty ? s.sell_value / s.sell_qty : 0).toFixed(2)}`)}</td>
                        <td className={`${td} text-right tabular-nums`} style={{ color: clr(s.pnl) }}>{mask(signed(s.pnl))}</td>
                        <td className={td}><span className="text-[11px] font-semibold px-2 py-0.5 rounded" style={{ background: tint(s.won ? "green" : "red", 0.15), color: s.won ? GREEN : RED }}>{s.won ? "WIN" : "LOSS"}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!sessions.length && <div className="p-8 text-center text-slate-500">No sessions found{search ? ` for "${search}"` : ""}</div>}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
