// Positions: today's and carried positions as Kite last reported them, with P&L by position.
import { useMemo, useState } from "react";
import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { RefreshCw } from "lucide-react";
import { AMBER, BLUE, BORDER, CARD_BG, ChartTooltip, GREEN, LoadingDot, MUTED, RED, axisTick, invalidatePortfolio, pfPost, tint, useKiteLive, usePf, usePrivacy } from "../shared";

type Position = { symbol: string; exchange: string | null; product: string | null; quantity: number; average_price: number | null; last_price: number | null;
  close_price: number | null; day_change_pct: number | null; pnl: number | null; realised: number | null; unrealised: number | null;
  day_buy_quantity: number | null; day_sell_quantity: number | null; as_of: string };

const price = (n: number | null) => (n == null ? "—" : `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);
const pnlText = (n: number) => `${n >= 0 ? "+" : "-"}${price(Math.abs(n))}`;
const clr = (n: number | null) => (n == null ? MUTED : n >= 0 ? GREEN : RED);

function Status({ qty }: { qty: number }) {
  const [label, bg, c] = qty === 0 ? ["CLOSED", "rgb(100 116 139 / 0.15)", "var(--pf-text-2)"] : qty < 0 ? ["SOLD HOLDING", tint("red", 0.12), RED] : ["HOLDING", tint("amber", 0.12), AMBER];
  return <span className="px-1.5 py-0.5 rounded text-[9px] font-bold" style={{ background: bg, color: c }}>{label}</span>;
}

export default function Positions() {
  const { mask } = usePrivacy();
  const { data, loading, reload } = usePf<{ positions: Position[] }>("/positions");
  const [tab, setTab] = useState<"net" | "day">("net");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const kite = useKiteLive();
  // Kite's own last price and P&L for each open position (about every 30 seconds) over the last import's
  const positions = useMemo(() => (data?.positions ?? []).map((p) => {
    const k = kite?.positions?.[`${p.symbol}:${p.product ?? ""}`];
    if (!k?.last_price) return p;
    return { ...p, last_price: k.last_price, close_price: k.close_price ?? p.close_price, pnl: k.pnl ?? p.pnl, unrealised: k.unrealised ?? p.unrealised,
             realised: k.realised ?? p.realised, day_change_pct: k.close_price ? (k.last_price / k.close_price - 1) * 100 : p.day_change_pct };
  }), [data, kite]);
  const shown = useMemo(() => (tab === "day" ? positions.filter((p) => (p.day_buy_quantity ?? 0) > 0 || (p.day_sell_quantity ?? 0) > 0) : positions), [positions, tab]);
  const total = shown.reduce((s, p) => s + (p.pnl ?? 0), 0);
  const chart = shown.filter((p) => p.pnl).sort((a, b) => (b.pnl ?? 0) - (a.pnl ?? 0)).map((p) => ({ name: `${p.symbol} (${p.product})`, pnl: p.pnl }));
  const refresh = async () => {
    setBusy(true); setMsg(null);
    try { await pfPost("/broker/kite/import"); invalidatePortfolio(); reload(); } catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  if (loading && !data) return <LoadingDot label="Loading positions…" />;
  return (
    <div className="space-y-5 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Positions ({shown.length})</h1>
          <p className="text-xs text-slate-500 mt-0.5">{kite?.at ? <>Live from Kite: prices and P&amp;L as Kite refreshes them, about every 30 seconds (last read {kite.at.slice(11, 19)})</>
            : <>From your last Kite import{positions[0] ? ` · ${new Date(positions[0].as_of).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}` : ""}</>}</p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex gap-0.5 rounded-lg p-0.5" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
            {(["net", "day"] as const).map((t) => <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t === "net" ? "Net" : "Day"}</button>)}
          </div>
          <button onClick={refresh} disabled={busy} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 border border-white/[0.07] hover:text-slate-200 transition-colors disabled:opacity-50" style={{ background: CARD_BG }}>
            <RefreshCw className={`h-3 w-3 ${busy ? "animate-spin" : ""}`} /> Refresh from Kite
          </button>
        </div>
      </div>
      {msg && <div role="alert" className="rounded-lg px-4 py-2.5 text-xs" style={{ background: tint("amber", 0.08), border: `1px solid ${tint("amber", 0.25)}`, color: AMBER }}>{msg} — log in to Kite in Broker settings.</div>}
      <div className="grid grid-cols-2 gap-3">
        <div className="pf-card p-4 flex flex-col gap-1"><div className="text-[10px] uppercase tracking-widest text-slate-500">Total P&amp;L</div><div className="text-xl font-mono font-semibold" style={{ color: clr(total) }}>{mask(pnlText(total))}</div></div>
        <div className="pf-card p-4 flex flex-col gap-1"><div className="text-[10px] uppercase tracking-widest text-slate-500">Positions</div>
          <div className="text-xl font-mono font-semibold">{shown.filter((p) => (p.pnl ?? 0) > 0).length}<span className="text-base ml-1" style={{ color: GREEN }}>▲</span><span className="ml-3">{shown.filter((p) => (p.pnl ?? 0) < 0).length}</span><span className="text-base ml-1" style={{ color: RED }}>▼</span></div></div>
      </div>
      {shown.length === 0 ? <div className="pf-card p-12 text-center text-slate-500 text-sm">No positions. They come in with each Kite import (log in to Kite in Broker settings).</div> : (
        <div className="pf-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full" style={{ fontSize: 12 }}>
              <thead><tr style={{ borderBottom: `1px solid ${BORDER}`, background: "rgb(255 255 255 / 0.02)" }}>
                {["Product", "Instrument", "", "Qty.", "Avg.", "LTP", "P&L", "Order Value", "Day Chg. %"].map((h, i) => <th key={i} className={`px-3 py-2.5 text-[10px] uppercase tracking-widest text-slate-500 font-normal whitespace-nowrap ${i >= 3 ? "text-right" : "text-left"}`}>{h}</th>)}
              </tr></thead>
              <tbody>
                {shown.map((p, i) => (
                  <tr key={`${p.symbol}-${p.product}-${i}`} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                    <td className="px-3 py-3"><span className="text-[10px] px-1.5 py-0.5 rounded border font-semibold text-slate-400" style={{ borderColor: "var(--pf-border-strong)" }}>{p.product}</span></td>
                    <td className="px-3 py-3"><div className="font-semibold text-slate-200">{p.symbol}</div><div className="text-[10px] text-slate-500">{p.exchange} EQ</div></td>
                    <td className="px-3 py-3"><Status qty={p.quantity} /></td>
                    <td className="px-3 py-3 font-mono text-right" style={{ color: p.quantity < 0 ? RED : p.quantity > 0 ? BLUE : MUTED }}>{p.quantity > 0 ? "+" : ""}{p.quantity}</td>
                    <td className="px-3 py-3 font-mono text-right text-slate-400">{mask(price(p.average_price))}</td>
                    <td className="px-3 py-3 font-mono text-right text-slate-200 font-semibold">{mask(price(p.last_price))}</td>
                    <td className="px-3 py-3 font-mono text-right font-semibold" style={{ color: clr(p.pnl) }}>{p.pnl == null ? "—" : mask(pnlText(p.pnl))}</td>
                    <td className="px-3 py-3 font-mono text-right text-slate-300">{mask(price(Math.abs(p.quantity) * (p.average_price ?? 0)))}</td>
                    <td className="px-3 py-3 font-mono text-right font-semibold" style={{ color: clr(p.day_change_pct) }}>{p.day_change_pct == null ? "—" : `${p.day_change_pct >= 0 ? "+" : ""}${p.day_change_pct.toFixed(2)}%`}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot><tr style={{ borderTop: `1px solid ${BORDER}`, background: "rgb(255 255 255 / 0.02)" }}>
                <td colSpan={6} className="px-3 py-3 text-xs font-semibold text-slate-400 text-right">Total P&amp;L</td>
                <td className="px-3 py-3 font-mono text-right font-bold text-base" style={{ color: clr(total) }}>{mask(pnlText(total))}</td><td colSpan={2} />
              </tr></tfoot>
            </table>
          </div>
        </div>
      )}
      {chart.length > 0 && (
        <div className="pf-card p-5">
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">P&amp;L by position</div>
          <ResponsiveContainer width="100%" height={Math.max(160, chart.length * 30)}>
            <BarChart data={chart} layout="vertical" margin={{ left: 8, right: 24 }}>
              <XAxis type="number" tick={axisTick} axisLine={false} tickLine={false} tickFormatter={(v) => (mask(`₹${Math.round(v)}`))} />
              <YAxis dataKey="name" type="category" width={160} tick={axisTick} axisLine={false} tickLine={false} />
              <ReferenceLine x={0} stroke="var(--pf-border-strong)" />
              <Tooltip content={<ChartTooltip />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
              <Bar dataKey="pnl" name="P&L" radius={[0, 4, 4, 0]} maxBarSize={16}>{chart.map((c, i) => <Cell key={i} fill={(c.pnl ?? 0) >= 0 ? GREEN : RED} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
