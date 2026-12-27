// The Layouts and Replay pills of the chart's bottom row (Daylight): 1, 2 or 4 charts, what they share (symbol, timeframe,
// crosshair), named layouts saved per user, and replay of the active chart on its stored candles.
import { useEffect, useRef, useState } from "react";
import { deleteLayout, listLayouts, saveLayout, type LayoutState, type SavedLayout } from "../chartApi";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export interface ReplayControls {
  on: boolean; playing: boolean; speed: number; picking: boolean; at: string | null; atEnd: boolean; atStart: boolean;
  start: () => void; stop: () => void; step: (n: number) => void; toggle: () => void; setSpeed: (n: number) => void; pick: () => void;
  stepTf: string; setStepTf: (s: string) => void; realtime: () => void; stepNote: string | null;
}

/** Daylight's popover over a bottom-row pill: closes on an outside click or Escape. */
function usePop() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [open]);
  return { open, setOpen, ref };
}

/** A small picture of the layout: one, two side by side, or four. */
const GridPic = ({ n }: { n: 1 | 2 | 4 }) => (
  <svg width="22" height="16" viewBox="0 0 22 16" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden><rect x="1" y="1" width="20" height="14" rx="2.5" />{n > 1 && <path d="M11 1v14" />}{n === 4 && <path d="M1 8h20" />}</svg>
);

/** Daylight: the Layouts pill. Its popover holds 1, 2 or 4 charts, what they share, and the saved layouts. */
export function LayoutsPill({ layout, setGrid, setSync, onLoad }: {
  layout: LayoutState; setGrid: (g: 1 | 2 | 4) => void; setSync: (k: keyof LayoutState["sync"], v: boolean) => void; onLoad: (l: LayoutState) => void;
}) {
  const { open, setOpen, ref } = usePop();
  const [saved, setSaved] = useState<SavedLayout[]>([]);
  const [name, setName] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const refresh = () => listLayouts().then((r) => setSaved(r.layouts)).catch((e: Error) => setNote(e.message));
  useEffect(() => { if (open) refresh(); }, [open]);
  return (
    <div className="relative ml" ref={ref}>
      <button className="dl-pill" style={{ height: 42 }} aria-pressed={open} aria-haspopup="dialog" onClick={() => setOpen(!open)}><GridPic n={layout.grid} />Layouts{layout.grid > 1 ? ` · ${layout.grid} charts` : ""}</button>
      {open && (
        <div role="dialog" aria-label="Layouts" className="dl-pop" style={{ bottom: 52, left: 0, width: 340 }}>
          <p className="mut mb-2" style={{ fontSize: 12 }}>Charts on screen</p>
          <div className="flex gap-1 mb-3 grids" role="group" aria-label="Charts in the layout">
            {([1, 2, 4] as const).map((g) => <button key={g} className="stage-pill" aria-pressed={layout.grid === g} onClick={() => setGrid(g)} title={`${g} chart${g > 1 ? "s" : ""}`}><GridPic n={g} />{g === 1 ? "One" : g === 2 ? "Two" : "Four"}</button>)}
          </div>
          {layout.grid > 1 && (
            <div className="flex flex-wrap gap-1 items-center mb-3" role="group" aria-label="Sync">
              <span className="mut" style={{ fontSize: 12, marginRight: 4 }}>Sync</span>
              {(["symbol", "tf", "crosshair"] as const).map((k) => (
                <button key={k} className="stage-pill" aria-pressed={layout.sync[k]} onClick={() => setSync(k, !layout.sync[k])}>{k === "tf" ? "Timeframe" : k === "symbol" ? "Symbol" : "Crosshair"}</button>
              ))}
            </div>
          )}
          <p className="mut mb-1" style={{ fontSize: 12 }}>Saved layouts</p>
          <div className="flex gap-2 mb-2">
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name this layout" aria-label="Layout name" className="px-3 py-1 rounded-full flex-1" style={box} />
            <button className="stage-pill" disabled={!name.trim()}
                    onClick={() => saveLayout(name.trim(), layout).then(() => { setNote(`Saved “${name.trim()}”`); setName(""); refresh(); }).catch((e: Error) => setNote(e.message))}>Save</button>
          </div>
          {!saved.length && <p className="mut" style={{ fontSize: 12 }}>None saved yet.</p>}
          {saved.map((l) => (
            <div key={l.name} className="flex items-center gap-2 py-1" style={{ borderTop: "1px solid var(--dl-line)" }}>
              <button className="flex-1 text-left" style={{ whiteSpace: "normal" }} onClick={() => { onLoad(l.layout); setOpen(false); }}>
                {l.name} <span className="mut" style={{ fontSize: 12 }}>· {l.layout.grid} chart{l.layout.grid > 1 ? "s" : ""} · {l.layout.charts.map((c) => `${c.symbol.replace(/^IDX:/, "")} ${c.tf}`).join(", ")}</span>
              </button>
              <button style={{ color: "var(--accent-red)", fontSize: 12 }} onClick={() => deleteLayout(l.name).then(refresh).catch(() => {})}>Delete</button>
            </div>
          ))}
          {note && <p className="mut mt-1" style={{ fontSize: 12 }}>{note}</p>}
        </div>
      )}
    </div>
  );
}

/** The Replay pill of the bottom row: starts a replay, and ends it. */
export function ReplayPill({ replay }: { replay: ReplayControls }) {
  return <button className="dl-pill ml" style={{ height: 42 }} aria-pressed={replay.on} onClick={replay.on ? replay.stop : replay.start} title="Replay the active chart candle by candle from an earlier date">{replay.on ? "Exit replay" : "Replay"}</button>;
}

/** While a replay runs: a band over the chart that says it is the past, with the date, the step, the speed and the way out. */
export function ReplayBar({ replay }: { replay: ReplayControls }) {
  if (!replay.on) return null;
  return (
    <div className="dl-replay" role="group" aria-label="Replay">
      <span className="now" title={replay.stepNote ?? undefined}><b>Replay</b><span>{replay.picking ? "Click a candle…" : replay.at ?? ""}</span></span>
      <span className="r" style={{ gap: 4 }}>
        <button className="dl-ic" onClick={() => replay.step(-1)} disabled={replay.atStart} aria-label="Back one candle">◀</button>
        <button className="dl-ic" onClick={replay.toggle} disabled={replay.atEnd} aria-label={replay.playing ? "Pause" : "Play"}>{replay.playing ? "❚❚" : "▶"}</button>
        <button className="dl-ic" onClick={() => replay.step(1)} disabled={replay.atEnd} aria-label="Forward one candle">▶▏</button>
      </span>
      <select value={replay.speed} onChange={(e) => replay.setSpeed(Number(e.target.value))} aria-label="Replay speed" title="Candles a second">
        {[0.1, 0.25, 0.5, 1, 2, 3, 5, 10].map((n) => <option key={n} value={n}>{n}×</option>)}
      </select>
      <select value={replay.stepTf} onChange={(e) => replay.setStepTf(e.target.value)} aria-label="Replay step" title="Step by the chart's candles, or by a finer interval (the forming candle is built from data up to each step)">
        {[["chart", "Step: chart candles"], ["5m", "Step: 5m"], ["15m", "Step: 15m"], ["1H", "Step: 1H"], ["1D", "Step: 1D"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
      <button className="dl-btn" aria-pressed={replay.picking} onClick={replay.pick} title="Click a candle on the active chart to start there">Pick start</button>
      <button className="dl-btn" onClick={replay.realtime} title="Back to the latest candles">Real time</button>
      <button className="dl-btn dark" onClick={replay.stop}>Exit replay</button>
    </div>
  );
}
