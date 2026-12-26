// R11: factor context. Three momentum factors as percentiles across the whole market (100 = strongest), computed
// once a day from NSE month-end closes (backend app/technical/factors.py). Shown for context; never part of a score.
import { useEffect, useState } from "react";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { fixed } from "../../lib/display";

type F = { value: number | null; percentile: number | null; n: number };
interface Data { as_of: string | null; momentum_12_1: F; vol_adjusted: F; residual: F }
const ROWS: [keyof Omit<Data, "as_of">, string, string, (v: number) => string][] = [
  ["momentum_12_1", "12-1 month momentum", "Return from 12 months ago to last month-end (the latest month skipped)", (v) => `${v > 0 ? "+" : ""}${fixed(v * 100, 1)}%`],
  ["residual", "Residual momentum", "The part of that move neither the market nor its industry explains (36-month regression), in standard deviations", (v) => fixed(v, 2)],
  ["vol_adjusted", "Volatility-adjusted momentum", "12-1 momentum ÷ its annualised volatility: return per unit of risk", (v) => fixed(v, 2)],
];
const tone = (p: number | null) => (p == null ? "var(--text-dim)" : p >= 70 ? "var(--accent-green)" : p >= 40 ? "var(--text-primary)" : "var(--accent-red)");

export function FactorStrip({ stockId }: { stockId: string }) {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    req<Data>(`/technical/chart/screen/factors?symbol=${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>{err}</p>;
  if (!d) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>Ranking the market…</p>;
  return (
    <div data-testid="factor-strip">
      <div className="grid grid-cols-3 gap-2">
        {ROWS.map(([k, label, about, fmt]) => {
          const f = d[k];
          return (
            <div key={k} className="rounded-md px-2 py-1.5" style={{ border: "1px solid var(--border-subtle)" }} title={`${about}. Ranked among ${f.n} stocks.`}>
              <p className="text-[10.5px] uppercase tracking-wider leading-tight" style={{ color: "var(--text-dim)" }}>{label}</p>
              <p className="num text-[15px] font-semibold" style={{ color: tone(f.percentile) }}>{f.percentile ?? "—"}<span className="text-[11px]" style={{ color: "var(--text-dim)" }}>/100</span></p>
              <p className="num text-[11px]" style={{ color: "var(--text-dim)" }}>{f.value == null ? "too little history" : fmt(f.value)}</p>
            </div>
          );
        })}
      </div>
      <p className="metric-def mt-1 flex flex-wrap items-center gap-1"><HonestyChip kind="notRated" label="Context, not in any score" />
        Percentile across every NSE stock with enough history (100 = strongest), from month-end closes to {d.as_of ?? "—"}. Factors, not setups: they describe the past year's move.</p>
    </div>
  );
}
