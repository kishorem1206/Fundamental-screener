// P&L report: realised P&L after Zerodha's charges, as a calendar of daily net P&L and as a list of
// closed trades, with the charges and taxes component by component.
import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { AMBER, BORDER, CARD_BG, GREEN, LoadingDot, RED, SymbolBadge, clr, fmtPct, rangeQuery, tint, useDateRange, usePf, usePrivacy, useSymbolFilter } from "../shared";
import type { Journal, JournalEntry } from "../types";

type Day = { gross: number; net: number; charges: number; trades: number; winners: number; losers: number };
const inr = (n: number) => `₹${Math.abs(n).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const signed = (n: number) => `${n >= 0 ? "+" : "-"}${inr(n)}`;

function Calendar({ days, from, to }: { days: Record<string, Day>; from: string; to: string }) {
  const { hidden } = usePrivacy();
  const [tip, setTip] = useState<{ date: string; x: number; y: number } | null>(null);
  const months = useMemo(() => {
    const out: { label: string; key: string; cells: (string | null)[] }[] = [];
    const cur = new Date(`${from}T00:00:00`);
    cur.setDate(1);
    const end = new Date(`${to}T00:00:00`);
    while (cur <= end) {
      const y = cur.getFullYear(), m = cur.getMonth(), n = new Date(y, m + 1, 0).getDate();
      const cells: (string | null)[] = Array((new Date(y, m, 1).getDay() + 6) % 7).fill(null);
      for (let d = 1; d <= n; d++) { const iso = `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`; cells.push(iso >= from && iso <= to ? iso : null); }
      out.push({ label: cur.toLocaleString("en-IN", { month: "short", year: "2-digit" }), key: `${y}-${m}`, cells });
      cur.setMonth(m + 1);
    }
    return out;
  }, [from, to]);
  const maxAbs = Math.max(1, ...Object.values(days).map((d) => Math.abs(d.net)));
  const color = (iso: string) => {
    const d = days[iso];
    if (!d) return "rgb(255 255 255 / 0.05)";
    return tint(d.net >= 0 ? "green" : "red", +(0.2 + Math.min(Math.abs(d.net) / maxAbs, 1) * 0.8).toFixed(2));
  };
  const m = (v: string) => (hidden ? "•••" : v);
  return (
    <div className="overflow-x-auto relative pf-scroll">
      {tip && (() => {
        const d = days[tip.date], when = new Date(`${tip.date}T00:00:00`);
        return (
          <div className="fixed z-[9999] pointer-events-none rounded-xl px-4 py-3 min-w-[200px]" style={{ left: Math.min(tip.x + 18, window.innerWidth - 220), top: Math.max(8, Math.min(tip.y, window.innerHeight - 220)), background: "var(--pf-raised)", border: `1px solid ${d ? tint(d.net >= 0 ? "green" : "red", 0.3) : "var(--pf-border-strong)"}`, boxShadow: "var(--pf-shadow)" }}>
            <div className="text-[10px] text-slate-500">{when.toLocaleDateString("en-IN", { weekday: "long" })}</div>
            <div className="text-sm font-semibold text-slate-200 mb-2">{when.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</div>
            {d ? (
              <div className="space-y-1.5 text-[11px]">
                <div className="flex justify-between gap-6"><span className="text-slate-500">Gross P&amp;L</span><span className="font-mono font-semibold" style={{ color: clr(d.gross) }}>{m(signed(d.gross))}</span></div>
                <div className="flex justify-between gap-6"><span className="text-slate-500">Charges</span><span className="font-mono" style={{ color: AMBER }}>{m(`-₹${d.charges.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`)}</span></div>
                <div className="h-px my-1" style={{ background: BORDER }} />
                <div className="flex justify-between gap-6"><span className="font-semibold text-slate-300">Net P&amp;L</span><span className="font-mono text-[12px] font-bold" style={{ color: clr(d.net) }}>{m(signed(d.net))}</span></div>
                <div className="flex justify-between gap-6 text-[10px]"><span className="text-slate-600">Trades</span><span className="text-slate-400">{d.trades} <span style={{ color: GREEN }}>▲{d.winners}</span> <span style={{ color: RED }}>▼{d.losers}</span></span></div>
              </div>
            ) : <div className="text-[11px] text-slate-600">No trades closed this day</div>}
          </div>
        );
      })()}
      <div className="flex gap-3 min-w-max pb-2">
        <div className="flex flex-col gap-0.5 pt-5">{["M", "T", "W", "T", "F", "S", "S"].map((d, i) => <div key={i} className="h-[14px] w-3 text-[9px] text-slate-600 flex items-center justify-center">{d}</div>)}</div>
        {months.map((mo) => {
          const weeks: (string | null)[][] = [];
          for (let i = 0; i < mo.cells.length; i += 7) weeks.push([...mo.cells.slice(i, i + 7), ...Array(Math.max(0, 7 - mo.cells.slice(i, i + 7).length)).fill(null)]);
          return (
            <div key={mo.key}>
              <div className="text-[9px] text-slate-500 mb-1 text-center">{mo.label}</div>
              <div className="flex gap-0.5">
                {weeks.map((wk, wi) => (
                  <div key={wi} className="flex flex-col gap-0.5">
                    {wk.map((iso, di) => iso ? (
                      <div key={di} className="h-[14px] w-[14px] rounded-[2px] cursor-pointer transition-transform hover:scale-150 hover:z-10 relative" style={{ background: color(iso) }}
                           onMouseEnter={(e) => { const r = (e.target as HTMLElement).getBoundingClientRect(); setTip({ date: iso, x: r.right, y: r.top + r.height / 2 }); }} onMouseLeave={() => setTip(null)} />
                    ) : <div key={di} className="h-[14px] w-[14px]" />)}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex items-center gap-2 mt-3 text-[10px] text-slate-500">
        <span>Less</span>{[0.2, 0.4, 0.6, 0.8, 1].map((a) => <div key={a} className="h-3 w-3 rounded-[2px]" style={{ background: tint("green", a) }} />)}<span className="ml-1" style={{ color: GREEN }}>Profit</span>
        <span className="mx-2">|</span>{[0.2, 0.4, 0.6, 0.8, 1].map((a) => <div key={a} className="h-3 w-3 rounded-[2px]" style={{ background: tint("red", a) }} />)}<span className="ml-1" style={{ color: RED }}>Loss</span><span className="ml-2">More</span>
      </div>
    </div>
  );
}

const CHARGE_ROWS: { key: keyof Journal["charges"]; name: string; rule: string }[] = [
  { key: "stt", name: "STT / CTT", rule: "Delivery: 0.1% buy+sell · Intraday: 0.025% sell only" },
  { key: "brokerage", name: "Brokerage", rule: "Delivery: ₹0 · Intraday: 0.03% or ₹20 an order (lower)" },
  { key: "transaction", name: "Transaction charges", rule: "NSE: 0.00307% on buy + sell turnover" },
  { key: "gst", name: "GST", rule: "18% on (brokerage + transaction + SEBI charges)" },
  { key: "stamp", name: "Stamp duty", rule: "Delivery: 0.015% buy · Intraday: 0.003% buy" },
  { key: "sebi", name: "SEBI charges", rule: "₹10 a crore of turnover" },
  { key: "dp", name: "DP charges", rule: "₹15.34 (₹13 + GST) per stock per day sold from delivery" },
];

export default function PnlReport() {
  const { range } = useDateRange();
  const { symbol } = useSymbolFilter();
  const { mask } = usePrivacy();
  const [tab, setTab] = useState<"calendar" | "trades">("calendar");
  const [open, setOpen] = useState(false);
  const [sort, setSort] = useState<{ key: keyof JournalEntry; desc: boolean }>({ key: "sell_date", desc: true });
  const q = rangeQuery(range, symbol);
  const { data, loading } = usePf<Journal>(`/analytics/journal${q}${q ? "&" : "?"}limit=5000`);
  const trades = useMemo(() => data?.entries ?? [], [data]);
  const days = useMemo(() => {
    const out: Record<string, Day> = {};
    for (const t of trades) {
      const d = (out[t.sell_date] ??= { gross: 0, net: 0, charges: 0, trades: 0, winners: 0, losers: 0 });
      d.gross += t.profit; d.charges += t.charges; d.net += t.net_profit; d.trades += 1;
      if (t.profit > 0) d.winners++; else d.losers++;
    }
    return out;
  }, [trades]);
  const sorted = useMemo(() => [...trades].sort((a, b) => { const x = a[sort.key], y = b[sort.key]; const c = x < y ? -1 : x > y ? 1 : 0; return sort.desc ? -c : c; }), [trades, sort]);
  const realised = data?.gross_profit ?? 0, charges = data?.charges.total ?? 0, net = data?.net_profit ?? 0;
  const wins = trades.filter((t) => t.profit > 0).length;
  const turnover = trades.reduce((s, t) => s + t.invested_value + t.exit_value, 0);
  const sellDates = trades.map((t) => t.sell_date).sort();
  const from = range.label === "All Time" ? (sellDates[0] ?? range.from) : range.from;
  const to = range.label === "All Time" || range.to > new Date().toISOString().slice(0, 10) ? new Date().toISOString().slice(0, 10) : range.to;
  const Th = ({ label, k }: { label: string; k: keyof JournalEntry }) => (
    <th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal whitespace-nowrap cursor-pointer hover:text-slate-300 select-none text-right"
        onClick={() => setSort((s) => ({ key: k, desc: s.key === k ? !s.desc : true }))}>{label} {sort.key === k ? (sort.desc ? "↓" : "↑") : "↕"}</th>
  );

  return (
    <div className="space-y-5 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-xl font-semibold">P&amp;L Report</h1><p className="text-xs text-slate-500 mt-0.5">Realised P&amp;L with Zerodha charges · equity delivery and intraday · {range.label}{symbol ? ` · ${symbol}` : ""}</p></div>
      <div className="flex gap-1 rounded-lg p-0.5 w-fit" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
        {(["calendar", "trades"] as const).map((t) => <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t === "calendar" ? "📅 Calendar" : "📋 Trades"}</button>)}
      </div>
      {loading && !data ? <LoadingDot label="Loading…" /> : (
        <>
          {tab === "calendar" && <div className="pf-card p-5"><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-4">Daily net P&amp;L · {from} → {to}</div><Calendar days={days} from={from} to={to} /></div>}
          {tab === "trades" && (
            <div className="pf-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full" style={{ fontSize: 11 }}>
                  <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>
                    <th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-left">Symbol</th><th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-left">Type</th>
                    <th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-left">Buy date</th><Th label="Sell date" k="sell_date" />
                    <th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-right">Qty</th><th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-right">Buy price</th>
                    <th className="px-3 py-2 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-right">Sell price</th><Th label="P&L" k="profit" /><Th label="Return" k="return_pct" /><Th label="Charges" k="charges" /><Th label="Net P&L" k="net_profit" />
                  </tr></thead>
                  <tbody>
                    {sorted.slice(0, 300).map((t) => (
                      <tr key={t.id} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                        <td className="px-3 py-2"><SymbolBadge symbol={t.symbol} /></td>
                        <td className="px-3 py-2"><span className={`px-1.5 py-0.5 rounded text-[9px] font-semibold ${t.intraday ? "bg-amber-500/15 text-amber-400" : "bg-blue-500/15 text-blue-400"}`}>{t.intraday ? "INTRA" : "DELIV"}</span></td>
                        <td className="px-3 py-2 font-mono text-slate-400">{t.buy_date}</td><td className="px-3 py-2 font-mono text-slate-400 text-right">{t.sell_date}</td>
                        <td className="px-3 py-2 font-mono text-right text-slate-300">{t.quantity.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                        <td className="px-3 py-2 font-mono text-right text-slate-400">{mask(`₹${t.buy_price.toFixed(2)}`)}</td><td className="px-3 py-2 font-mono text-right text-slate-400">{mask(`₹${t.sell_price.toFixed(2)}`)}</td>
                        <td className="px-3 py-2 font-mono text-right font-semibold" style={{ color: clr(t.profit) }}>{mask(signed(t.profit))}</td>
                        <td className="px-3 py-2 font-mono text-right" style={{ color: clr(t.return_pct) }}>{fmtPct(t.return_pct)}</td>
                        <td className="px-3 py-2 font-mono text-right text-slate-500">{mask(inr(t.charges))}</td>
                        <td className="px-3 py-2 font-mono text-right font-semibold" style={{ color: clr(t.net_profit) }}>{mask(signed(t.net_profit))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {sorted.length > 300 && <div className="px-4 py-2 text-[10px] text-slate-600" style={{ borderTop: `1px solid ${BORDER}` }}>Showing 300 of {sorted.length} trades. Narrow the date range or pick a symbol.</div>}
              </div>
            </div>
          )}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {[{ label: "Realised P&L", value: realised, note: `${trades.length} trades` }, { label: "Charges & taxes", value: -charges, note: "STT + transaction + GST + stamp + DP" },
              { label: "Net realised P&L", value: net, note: "After all charges" }, { label: "Win rate", raw: `${trades.length ? ((wins / trades.length) * 100).toFixed(1) : "0.0"}%`, rawColor: wins * 2 >= trades.length ? GREEN : RED, note: `${wins}W · ${trades.length - wins}L` },
              { label: "Avg per trade", value: trades.length ? net / trades.length : 0, note: "Net P&L a trade" }].map((c) => (
              <div key={c.label} className="pf-card p-4 flex flex-col gap-1">
                <div className="text-[9px] uppercase tracking-widest text-slate-500">{c.label}</div>
                <div className="text-xl font-mono font-semibold" style={{ color: c.raw ? c.rawColor : clr(c.value ?? 0) }}>{c.raw ?? mask(signed(c.value ?? 0))}</div>
                <div className="text-[10px] text-slate-600">{c.note}</div>
              </div>
            ))}
          </div>
          <div className="pf-card overflow-hidden">
            <button onClick={() => setOpen(!open)} aria-expanded={open} className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/[0.02] transition-colors">
              <div className="flex items-center gap-3">{open ? <ChevronDown className="h-3.5 w-3.5 text-slate-500" /> : <ChevronRight className="h-3.5 w-3.5 text-slate-500" />}
                <span className="text-sm font-semibold text-slate-200">Charges &amp; Tax Breakdown</span><span className="text-[10px] text-slate-500">{data?.delivery_count ?? 0} delivery · {data?.intraday_count ?? 0} intraday</span></div>
              <span className="text-sm font-mono font-semibold" style={{ color: RED }}>{mask(`-${inr(charges)}`)}</span>
            </button>
            {open && data && (
              <div style={{ borderTop: `1px solid ${BORDER}` }}>
                <table className="w-full" style={{ fontSize: 12 }}>
                  <thead><tr style={{ borderBottom: `1px solid ${BORDER}`, background: "rgb(255 255 255 / 0.02)" }}>
                    {["Charge component", "Rate / rule", "Amount", "% of turnover"].map((h, i) => <th key={h} className={`px-4 py-2.5 text-[10px] uppercase tracking-widest text-slate-500 font-normal ${i >= 2 ? "text-right" : "text-left"}`}>{h}</th>)}
                  </tr></thead>
                  <tbody>{CHARGE_ROWS.map((r) => (
                    <tr key={r.key} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                      <td className="px-4 py-3 font-semibold text-slate-200">{r.name}</td><td className="px-4 py-3 text-[10px] text-slate-500 max-w-[240px]">{r.rule}</td>
                      <td className="px-4 py-3 font-mono text-right font-semibold" style={{ color: AMBER }}>{mask(`-${inr(data.charges[r.key])}`)}</td>
                      <td className="px-4 py-3 font-mono text-right text-slate-500 text-[10px]">{turnover ? ((data.charges[r.key] / turnover) * 100).toFixed(4) : "0.0000"}%</td>
                    </tr>))}</tbody>
                  <tfoot><tr style={{ borderTop: `1px solid ${BORDER}`, background: tint("red", 0.05) }}>
                    <td className="px-4 py-3 font-bold text-slate-200" colSpan={2}>Total charges &amp; taxes</td>
                    <td className="px-4 py-3 font-mono text-right font-bold text-lg" style={{ color: RED }}>{mask(`-${inr(charges)}`)}</td>
                    <td className="px-4 py-3 font-mono text-right text-slate-500 text-[10px]">{turnover ? `${((charges / turnover) * 100).toFixed(3)}%` : "—"}</td>
                  </tr></tfoot>
                </table>
                <div className="px-4 py-3 grid grid-cols-3 gap-4" style={{ borderTop: `1px solid ${BORDER}` }}>
                  {[["Gross P&L", realised], ["Total charges", -charges], ["Net P&L", net]].map(([l, v], i) => (
                    <div key={l as string} className="text-center" style={i === 1 ? { borderLeft: `1px solid ${BORDER}`, borderRight: `1px solid ${BORDER}` } : undefined}>
                      <div className="text-[10px] text-slate-500 mb-1">{l}</div><div className="font-mono font-semibold text-sm" style={{ color: clr(v as number) }}>{mask(signed(v as number))}</div>
                    </div>
                  ))}
                </div>
                <p className="px-4 pb-3 text-[10px] text-slate-600">Estimated from Zerodha's published rates on each closed trade; the contract notes are the exact figures.</p>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
