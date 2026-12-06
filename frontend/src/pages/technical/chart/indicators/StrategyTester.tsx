// Strategy tester (W6): for each strategy on the chart, its performance summary, equity curve and list of trades.
// History on this chart's candles only: labelled as not a forecast.
import { useState } from "react";
import type { IndicatorSpec, StrategyResult } from "../chartApi";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const day = (t: number | null) => (t === null ? "open" : new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ").replace(" 00:00", ""));

function Equity({ pts }: { pts: { t: number; v: number }[] }) {
  if (pts.length < 2) return null;
  const W = 300, H = 80, vs = pts.map((p) => p.v), lo = Math.min(...vs, 0), hi = Math.max(...vs, 0), span = hi - lo || 1;
  const x = (i: number) => (i / (pts.length - 1)) * W, y = (v: number) => H - ((v - lo) / span) * H;
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.v).toFixed(1)}`).join("");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-20" role="img" aria-label="Equity curve">
      <line x1={0} x2={W} y1={y(0)} y2={y(0)} stroke="var(--text-dim)" strokeDasharray="3 3" strokeWidth={0.6} />
      <path d={d} fill="none" stroke={vs[vs.length - 1] >= 0 ? "#22c55e" : "#ef4444"} strokeWidth={1.4} />
    </svg>
  );
}

export function StrategyTester({ specs, results, labelOf, onClose }: {
  specs: IndicatorSpec[]; results: Record<string, StrategyResult>; labelOf: (id: string) => string; onClose: () => void;
}) {
  const keys = specs.filter((s) => results[s.key]).map((s) => s.key);
  const [pick, setPick] = useState<string | null>(null);
  const key = pick && results[pick] ? pick : keys[0];
  const r = key ? results[key] : null;
  const spec = specs.find((s) => s.key === key);
  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Strategy tester">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">Strategy tester</p><button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
      {!r && <p style={{ color: "var(--text-dim)" }}>Add a strategy from Indicators → Technicals → Strategies to see its results on this chart.</p>}
      {keys.length > 1 && (
        <select aria-label="Strategy" value={key} onChange={(e) => setPick(e.target.value)} className="mb-2 px-1 rounded w-full" style={{ background: "var(--bg-card)", color: "var(--text-primary)", border: "1px solid var(--border-subtle)" }}>
          {keys.map((k) => <option key={k} value={k}>{labelOf(specs.find((s) => s.key === k)!.id)}</option>)}
        </select>
      )}
      {r && spec && (
        <>
          <p className="mb-1" style={{ color: spec.color }}>{labelOf(spec.id)}</p>
          <p className="mb-2" style={{ color: "var(--accent-gold-bright)" }}>{r.note}</p>
          <table className="w-full mb-2" aria-label="Performance summary"><tbody>
            {r.summary.map(([k, v]) => <tr key={k} style={row}><td className="py-0.5" style={{ color: "var(--text-secondary)" }}>{k}</td><td className="text-right tabular-nums">{v}</td></tr>)}
          </tbody></table>
          <p className="eyebrow mt-2">Equity (1 share, ₹)</p>
          <Equity pts={r.equity} />
          <p className="eyebrow mt-2 mb-1">Trades ({r.trades.length})</p>
          <table className="w-full" aria-label="List of trades">
            <thead><tr style={{ color: "var(--text-dim)" }}><th className="text-left">Side</th><th className="text-left">Entry</th><th className="text-left">Exit</th><th className="text-right">P&amp;L %</th></tr></thead>
            <tbody>
              {[...r.trades].reverse().slice(0, 200).map((t, i) => (
                <tr key={i} style={row}>
                  <td className="py-0.5" style={{ color: t.side === "long" ? "#22c55e" : "#ef4444" }}>{t.side}</td>
                  <td className="tabular-nums">{day(t.entry_t)} · {t.entry}</td>
                  <td className="tabular-nums">{day(t.exit_t)} · {t.exit}</td>
                  <td className="text-right tabular-nums" style={{ color: t.pnl >= 0 ? "#22c55e" : "#ef4444" }}>{t.pnl_pct > 0 ? "+" : ""}{t.pnl_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </aside>
  );
}
