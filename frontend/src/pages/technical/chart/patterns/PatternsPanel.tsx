// The Patterns side panel: what was detected in the shown window, newest first, with the rule behind each and its
// limits. Selecting one highlights it and scrolls the chart to it. Patterns describe past candles; they are not a forecast.
import { useEffect, useState } from "react";
import { getPatternCatalog, type CandlePattern, type ChartPattern, type ChartTf, type PatternRule } from "../chartApi";
import { PAT_COLOR, patternKey } from "./PatternsPrimitive";
import { candleKey, type PatternPrefs } from "./usePatterns";

const DIM = "var(--text-dim)";
const when = (t: number, intraday: boolean) => new Date(t * 1000).toISOString().slice(0, intraday ? 16 : 10).replace("T", " ");

interface Props {
  tf: ChartTf; intraday: boolean; prefs: PatternPrefs; setPrefs: (p: PatternPrefs) => void; onClose: () => void;
  all: CandlePattern[]; candles: CandlePattern[]; charts: ChartPattern[]; note: string; error: string | null; errors?: string[];
  selected: string | null; select: (k: string | null) => void; focus: (t0: number, t1: number) => void;
}

export function PatternsPanel({ tf, intraday, prefs, setPrefs, onClose, all, candles, charts, note, error, errors, selected, select, focus }: Props) {
  const [rules, setRules] = useState<Record<string, PatternRule>>({});
  useEffect(() => { getPatternCatalog().then((r) => setRules(Object.fromEntries(r.candlestick.map((x) => [x.id, x])))).catch(() => {}); }, []);
  const counts: Record<string, number> = {};
  for (const p of all) counts[p.id] = (counts[p.id] ?? 0) + 1;
  const newest = [...candles].reverse().slice(0, 150);
  const toggleKind = (id: string) => setPrefs({ ...prefs, hidden: prefs.hidden.includes(id) ? prefs.hidden.filter((x) => x !== id) : [...prefs.hidden, id] });
  const selC = newest.find((p) => candleKey(p) === selected) ?? candles.find((p) => candleKey(p) === selected);
  const selP = charts.find((p) => patternKey(p) === selected);

  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Patterns">
      <div className="flex items-center justify-between mb-1">
        <p className="eyebrow">Patterns · {tf}</p>
        <button onClick={onClose} aria-label="Close" style={{ color: DIM }}>✕</button>
      </div>
      <p className="mb-2" style={{ color: "var(--text-secondary)" }}>{note}</p>
      {error && <p style={{ color: "var(--accent-red)" }}>{error}</p>}
      {errors?.map((e) => <p key={e} style={{ color: "var(--accent-red)" }}>{e}</p>)}
      <div className="flex gap-3 mb-2">
        <label className="flex items-center gap-1"><input type="checkbox" checked={prefs.charts} onChange={(e) => setPrefs({ ...prefs, charts: e.target.checked })} />Chart patterns</label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={prefs.candles} onChange={(e) => setPrefs({ ...prefs, candles: e.target.checked })} />Candlestick patterns</label>
      </div>

      {(selC || selP) && (
        <div className="rounded p-2 mb-3" style={{ border: `1px solid ${PAT_COLOR[(selC ?? selP)!.direction]}` }} aria-label="Pattern explanation">
          {selC && (() => {
            const r = rules[selC.id];
            return (<>
              <p className="font-semibold" style={{ color: PAT_COLOR[selC.direction] }}>{selC.name} · {selC.direction} · {when(selC.t, intraday)}</p>
              {r && <p className="mt-1"><b>Rule.</b> {r.conditions}</p>}
              <p className="mt-1"><b>Before it.</b> {selC.prior_trend ? `prior trend ${selC.prior_trend}` : "no clear prior trend"}</p>
              {r && <p className="mt-1"><b>Confirmation.</b> {r.confirmation} {selC.confirmation && <span>Now: <b>{selC.confirmation}</b>.</span>}</p>}
              <p className="mt-1"><b>Volume.</b> {selC.volume_confirms === null ? "not known" : selC.volume_confirms ? "≥ 1.2× its 20-candle average" : "below 1.2× its 20-candle average"}</p>
              {selC.confidence === "lower" && <p className="mt-1" style={{ color: "var(--accent-red)" }}>Lower confidence: {selC.reasons.join("; ")}</p>}
              {r && <p className="mt-1" style={{ color: DIM }}><b>Limits.</b> {r.limits}</p>}
            </>);
          })()}
          {selP && (<>
            <p className="font-semibold" style={{ color: PAT_COLOR[selP.direction] }}>{selP.name} · {selP.status}{selP.status_at ? ` (${when(selP.status_at, intraday)})` : ""}</p>
            {selP.notes.map((n) => <p key={n} className="mt-1">{n}</p>)}
            <p className="mt-1" style={{ color: selP.confidence === "lower" ? "var(--accent-red)" : DIM }}>Confidence {selP.confidence}{selP.needs_manual_confirmation ? " · needs manual confirmation: check the shape by eye" : ""}</p>
          </>)}
        </div>
      )}

      {prefs.charts && <>
        <p className="eyebrow mb-1">Chart patterns ({charts.length})</p>
        {!charts.length && <p style={{ color: DIM }}>None found in this window.</p>}
        {charts.map((p) => {
          const k = patternKey(p);
          const ts = [...p.points.map((q) => q[0]), ...p.lines.flat().map((q) => q[0]), ...p.levels.map((l) => l.from)];
          return (
            <button key={k} onClick={() => { select(k); focus(Math.min(...ts), Math.max(...ts)); }} className="block w-full text-left py-1"
                    style={{ borderTop: "1px solid var(--border-subtle)", background: k === selected ? "rgba(var(--accent-gold-rgb),0.08)" : undefined }}>
              <span style={{ color: PAT_COLOR[p.direction] }}>● </span>{p.name} <span style={{ color: DIM }}>· {p.status}{p.confidence === "lower" ? " · lower confidence" : ""}</span>
            </button>
          );
        })}
      </>}

      {prefs.candles && <>
        <p className="eyebrow mt-3 mb-1">Candlestick patterns ({candles.length})</p>
        <div className="flex flex-wrap gap-1 mb-2">
          {Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([id, n]) => (
            <button key={id} onClick={() => toggleKind(id)} aria-pressed={!prefs.hidden.includes(id)} className="px-1.5 py-0.5 rounded"
                    style={{ border: "1px solid var(--border-subtle)", color: prefs.hidden.includes(id) ? DIM : "var(--text-primary)", textDecoration: prefs.hidden.includes(id) ? "line-through" : undefined }}>
              {rules[id]?.name ?? id} {n}
            </button>
          ))}
        </div>
        {newest.map((p) => {
          const k = candleKey(p);
          return (
            <button key={k} onClick={() => { select(k); focus(p.t0, p.t); }} className="block w-full text-left py-0.5"
                    style={{ background: k === selected ? "rgba(var(--accent-gold-rgb),0.08)" : undefined }}>
              <span style={{ color: PAT_COLOR[p.direction] }}>{p.direction === "bullish" ? "▲" : p.direction === "bearish" ? "▼" : "●"} </span>
              {when(p.t, intraday)} {p.name}
              <span style={{ color: DIM }}>{p.confirmation ? ` · ${p.confirmation}` : ""}{p.volume_confirms ? " · on volume" : ""}{p.confidence === "lower" ? " · approx." : ""}</span>
            </button>
          );
        })}
        {candles.length > newest.length && <p style={{ color: DIM }}>The newest 150 are listed; all are marked on the chart.</p>}
      </>}
    </aside>
  );
}
