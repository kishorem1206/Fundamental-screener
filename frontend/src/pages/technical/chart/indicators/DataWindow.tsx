// Data window (W5): every value under the crosshair: the candle, then each indicator's lines and the legend tables.
// Follows the pointer; shows the last candle when the pointer is off the chart.
import { useEffect, useState } from "react";
import type { MouseEventParams, Time } from "lightweight-charts";
import type { IndicatorSpec } from "../chartApi";
import type { ChartHandle } from "../engine/ChartView";
import type { IndicatorTables, IndicatorValues } from "./useIndicatorLayer";
import { SidePanel } from "../panels/SidePanel";

const fmt = (v: number | undefined | null) => (v === undefined || v === null || Number.isNaN(v) ? "—" : Math.abs(v) >= 1e5 ? v.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : v.toLocaleString("en-IN", { maximumFractionDigits: 4 }));
const row = { borderTop: "1px solid var(--border-subtle)" } as const;

export function DataWindow({ handle, specs, values, tables, labelOf, onClose }: {
  handle: ChartHandle | null; specs: IndicatorSpec[]; values: IndicatorValues; tables: IndicatorTables; labelOf: (id: string) => string; onClose: () => void;
}) {
  const [t, setT] = useState<number | null>(null);
  useEffect(() => {
    if (!handle) return;
    const fn = (p: MouseEventParams<Time>) => setT(p.time === undefined ? null : (p.time as number));
    handle.chart.subscribeCrosshairMove(fn);
    return () => handle.chart.unsubscribeCrosshairMove(fn);
  }, [handle]);
  const cs = handle?.candles ?? [];
  const c = (t !== null ? cs.find((k) => k.t === t) : undefined) ?? cs[cs.length - 1];
  const at = c?.t ?? null;
  return (
    <SidePanel label="Data window" title="Data window" sub={t === null ? "The latest candle" : "The candle under the crosshair"} onClose={onClose}>
      {c && (
        <table className="w-full mb-2"><tbody>
          <tr style={row}><td className="py-0.5">Date</td><td className="text-right tabular-nums">{new Date(c.t * 1000).toISOString().slice(0, 16).replace("T", " ")}</td></tr>
          {([["Open", c.o], ["High", c.h], ["Low", c.l], ["Close", c.c], ["Volume", c.v]] as const).map(([k, v]) => (
            <tr key={k} style={row}><td className="py-0.5">{k}</td><td className="text-right tabular-nums">{fmt(v as number | null)}</td></tr>
          ))}
        </tbody></table>
      )}
      {specs.filter((s) => s.visible).map((s) => (
        <div key={s.key} className="mb-2">
          <p style={{ color: s.color }}>{labelOf(s.id)} {Object.values(s.params).filter((v) => typeof v !== "object").join(", ")}</p>
          <table className="w-full"><tbody>
            {Object.entries(values[s.key] ?? {}).map(([name, m]) => (
              <tr key={name} style={row}><td className="py-0.5" style={{ color: "var(--text-secondary)" }}>{name}</td><td className="text-right tabular-nums">{fmt(at !== null ? m.get(at) : undefined)}</td></tr>
            ))}
            {(tables[s.key] ?? []).map(([k, v]) => <tr key={k} style={row}><td className="py-0.5" style={{ color: "var(--text-secondary)" }}>{k}</td><td className="text-right">{v}</td></tr>)}
          </tbody></table>
        </div>
      ))}
    </SidePanel>
  );
}
