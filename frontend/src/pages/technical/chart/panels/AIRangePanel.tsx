// AI range (W10): choose a date range; the app lists the facts it computed for it (move, largest candles, volume,
// indicator readings, filings, news, results, corporate actions), each with its source. A free model (never Claude)
// then writes them up on request, citing fact numbers; numbers it adds that are not in the facts are flagged.
import { useEffect, useState } from "react";
import { explainRange, getRangeFacts, type RangeAnswer, type RangeFact } from "../chartApi";
import type { Drawing } from "../drawings/tools";
import type { ChartHandle } from "../engine/ChartView";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const toDay = (t: number) => new Date(t * 1000).toISOString().slice(0, 10);
const fromDay = (s: string) => Date.UTC(Number(s.slice(0, 4)), Number(s.slice(5, 7)) - 1, Number(s.slice(8, 10))) / 1000;
const ACTIONS: [string, string][] = [["explain", "Explain this price move"], ["events", "Find events behind this move"], ["technicals", "Analyse technicals in this area"]];

export function AIRangePanel({ symbol, tf, handle, selected, onClose }: { symbol: string; tf: string; handle: ChartHandle | null; selected: Drawing | null; onClose: () => void }) {
  const [range, setRange] = useState<[number, number] | null>(null);
  const [facts, setFacts] = useState<RangeFact[]>([]);
  const [ans, setAns] = useState<RangeAnswer | null>(null);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const visible = () => {
    const r = handle?.chart.timeScale().getVisibleRange();
    if (r) setRange([Number(r.from), Number(r.to)]);
  };
  useEffect(() => { if (!range) visible(); }, [handle]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    setFacts([]); setAns(null); setErr(null);
    if (!range) return;
    getRangeFacts(symbol, tf, range[0], range[1]).then((r) => setFacts(r.facts)).catch((e: Error) => setErr(e.message));
  }, [range, symbol, tf]);
  const run = (mode: string) => {
    if (!range) return;
    setBusy(mode); setErr(null);
    explainRange({ symbol, tf, t0: range[0], t1: range[1], mode, question: q }).then(setAns).catch((e: Error) => setErr(e.message)).finally(() => setBusy(null));
  };
  const two = selected && selected.points.length >= 2 ? selected : null;
  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="AI range">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">AI range</p><button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
      <div className="flex flex-wrap items-center gap-1 mb-2">
        <input type="date" aria-label="From" value={range ? toDay(range[0]) : ""} onChange={(e) => e.target.value && setRange([fromDay(e.target.value), range?.[1] ?? fromDay(e.target.value)])} className="px-1 rounded" style={box} />
        <span>to</span>
        <input type="date" aria-label="To" value={range ? toDay(range[1]) : ""} onChange={(e) => e.target.value && setRange([range?.[0] ?? fromDay(e.target.value), fromDay(e.target.value) + 86399])} className="px-1 rounded" style={box} />
        <button className="stage-pill px-2" onClick={visible}>Visible range</button>
        {two && <button className="stage-pill px-2" onClick={() => setRange([Math.min(two.points[0].t, two.points[1].t), Math.max(two.points[0].t, two.points[1].t)])}>Selected drawing</button>}
      </div>
      <div className="flex flex-col gap-1 mb-2">
        {ACTIONS.map(([m, l]) => <button key={m} className="stage-pill text-left" disabled={!facts.length || !!busy} onClick={() => run(m)}>{busy === m ? "Writing…" : l}</button>)}
        <div className="flex gap-1">
          <input aria-label="Ask about this range" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && q.trim()) run("ask"); }}
                 placeholder="Ask about this range…" className="px-2 py-1 rounded flex-1" style={box} />
          <button className="stage-pill" disabled={!q.trim() || !facts.length || !!busy} onClick={() => run("ask")}>{busy === "ask" ? "…" : "Ask"}</button>
        </div>
      </div>
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {ans && (
        <div className="mb-3 p-2 rounded" style={box} aria-label="AI answer">
          <p className="whitespace-pre-wrap">{ans.answer || "No answer."}</p>
          <p className="mt-1" style={{ color: "var(--text-dim)" }}>{ans.note}{ans.provider ? ` Model: ${ans.provider} (free).` : ""}</p>
          {ans.problems.length > 0 && <p className="mt-1" style={{ color: "var(--accent-gold-bright)" }}>Check: {ans.problems.join("; ")}</p>}
        </div>
      )}
      <p className="eyebrow mb-1">Facts the app computed ({facts.length})</p>
      {facts.map((f) => (
        <div key={f.id} className="py-1" style={row}>
          <p><span style={{ color: "var(--accent-gold-bright)" }}>{f.id}</span> {f.text}</p>
          <p style={{ color: "var(--text-dim)" }}>{f.source}</p>
        </div>
      ))}
    </aside>
  );
}
