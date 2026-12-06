// Multi-timeframe matrix beside the chart: where timeframes agree or conflict. Click a row to show that timeframe.
// Signals are on completed candles; the rules are shown under the table (provisional, decision D9).
import { useEffect, useRef, useState } from "react";
import { LIVE_POLL_MS, getMtf, normalizeTf, type ChartTf, type MtfMatrix, type MtfRow } from "./chartApi";

const UP = "rgb(var(--tw-green-500))", DOWN = "rgb(var(--tw-red-500))", DIM = "var(--text-dim)";
const chip = (txt: string, color: string, title?: string) => <span title={title} className="px-1.5 py-0.5 rounded text-[11px] whitespace-nowrap" style={{ color, border: `1px solid ${color}` }}>{txt}</span>;
const dirColor = (d?: string | null) => (d === "up" ? UP : d === "down" ? DOWN : DIM);

function Row({ r, active, onPick }: { r: MtfRow; active: boolean; onPick: () => void }) {
  if (r.status !== "ok") return <tr><td className="py-1 font-semibold">{normalizeTf(r.tf)}</td><td colSpan={2} style={{ color: DIM }}>{r.status}</td></tr>;
  const ma = [r.above_ema20 ? "20" : null, r.above_ema50 ? "50" : null, r.above_sma200 ? "200" : null].filter(Boolean).join("/");
  return (
    <tr onClick={onPick} className="cursor-pointer" style={{ background: active ? "rgba(var(--accent-gold-rgb),0.08)" : undefined, borderTop: "1px solid var(--border-subtle)" }}>
      <td className="py-1.5 pr-2 font-semibold align-top">{normalizeTf(r.tf)}</td>
      <td className="py-1.5 align-top">
        <div className="flex flex-wrap gap-1">
          {chip(`Trend ${r.trend}`, dirColor(r.trend), "close vs EMA 20 and EMA 50")}
          {chip(`Mom ${r.momentum}`, dirColor(r.momentum === "neutral" ? null : r.momentum), "RSI vs 50 and the MACD histogram")}
          {r.supertrend && chip(`ST ${r.supertrend}`, dirColor(r.supertrend), "Supertrend 10, 3")}
          {r.breakout && chip("Breakout", UP, "close above the prior 20-candle high")}
          {r.breakdown && chip("Breakdown", DOWN, "close below the prior 20-candle low")}
          {r.volume_confirms && chip(`Vol ×${r.rel_volume}`, dirColor(r.candle_dir), "volume ≥ 1.2× its 20-candle average")}
        </div>
        <div className="text-[11px] mt-1" style={{ color: "var(--text-secondary)" }}>
          RSI {r.rsi?.toFixed(1) ?? "—"} · MACD {r.macd_bull ? "above" : "below"} signal · %B {r.bb_pct_b?.toFixed(2) ?? "—"} · ADX {r.adx?.toFixed(0) ?? "—"} {r.di ?? ""}
          <br />Above MA {ma || "none"} · S {r.support?.toFixed(2) ?? "—"} · R {r.resistance?.toFixed(2) ?? "—"}
        </div>
      </td>
    </tr>
  );
}

export function MtfPanel({ symbol, tf, onTf, onClose }: { symbol: string; tf: ChartTf; onTf: (t: ChartTf) => void; onClose: () => void }) {
  const [m, setM] = useState<MtfMatrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const live = useRef(false);
  live.current = !!(m?.live.running && m?.live.market_open);
  useEffect(() => {
    let off = false;
    const load = () => getMtf(symbol).then((r) => { if (!off) { setM(r); setError(null); } }).catch((e: Error) => { if (!off) setError(e.message); });
    load();
    const t = window.setInterval(() => { if (live.current) load(); }, LIVE_POLL_MS);
    return () => { off = true; window.clearInterval(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol]);
  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Multi-timeframe">
      <div className="flex items-center justify-between mb-1">
        <p className="eyebrow">Timeframes</p>
        <button onClick={onClose} aria-label="Close" style={{ color: DIM }}>✕</button>
      </div>
      {error && <p style={{ color: "var(--accent-red)" }}>{error}</p>}
      {m && <p className="mb-2" style={{ color: "var(--text-secondary)" }}>Trend up on {m.agreement.trend_up}, down on {m.agreement.trend_down}, mixed on {m.agreement.mixed} of {m.agreement.timeframes} timeframes.</p>}
      <table className="w-full"><tbody>{m?.rows.map((r) => <Row key={r.tf} r={r} active={normalizeTf(r.tf) === tf} onPick={() => onTf(normalizeTf(r.tf))} />)}</tbody></table>
      {m && <pre className="whitespace-pre-wrap mt-3 text-[10px]" style={{ color: DIM }}>Completed candles only. {m.rules}</pre>}
    </aside>
  );
}
