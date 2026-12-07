// The layout bar: 1, 2 or 4 charts, what they share (symbol, timeframe, crosshair), named layouts saved per user, and
// replay of the active chart on its stored candles.
import { useEffect, useState } from "react";
import { deleteLayout, listLayouts, saveLayout, type LayoutState, type SavedLayout } from "../chartApi";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

function LayoutsMenu({ layout, onLoad }: { layout: LayoutState; onLoad: (l: LayoutState) => void }) {
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState<SavedLayout[]>([]);
  const [name, setName] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const refresh = () => listLayouts().then((r) => setSaved(r.layouts)).catch((e: Error) => setNote(e.message));
  useEffect(() => { if (open) refresh(); }, [open]);
  return (
    <div className="relative">
      <button className="stage-pill" aria-pressed={open} onClick={() => setOpen(!open)}>Layouts</button>
      {open && (
        <div role="dialog" aria-label="Layouts" className="absolute z-40 mt-2 w-80 rounded-lg p-3 shadow-xl text-sm" style={box}>
          <div className="flex items-center justify-between mb-2">
            <p className="eyebrow">Saved layouts</p>
            <button onClick={() => setOpen(false)} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button>
          </div>
          <div className="flex gap-2 mb-2">
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name this layout" className="px-2 py-1 rounded flex-1" style={box} />
            <button className="stage-pill" disabled={!name.trim()}
                    onClick={() => saveLayout(name.trim(), layout).then(() => { setNote(`Saved “${name.trim()}”`); setName(""); refresh(); }).catch((e: Error) => setNote(e.message))}>Save</button>
          </div>
          {!saved.length && <p className="text-xs" style={{ color: "var(--text-dim)" }}>None saved yet.</p>}
          {saved.map((l) => (
            <div key={l.name} className="flex items-center gap-2 py-1" style={{ borderTop: "1px solid var(--border-subtle)" }}>
              <button className="flex-1 text-left hover:opacity-80" onClick={() => { onLoad(l.layout); setOpen(false); }}>
                {l.name} <span className="text-xs" style={{ color: "var(--text-dim)" }}>· {l.layout.grid} chart{l.layout.grid > 1 ? "s" : ""} · {l.layout.charts.map((c) => `${c.symbol.replace(/^IDX:/, "")} ${c.tf}`).join(", ")}</span>
              </button>
              <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={() => deleteLayout(l.name).then(refresh).catch(() => {})}>Delete</button>
            </div>
          ))}
          {note && <p className="text-xs mt-1" style={{ color: "var(--text-dim)" }}>{note}</p>}
        </div>
      )}
    </div>
  );
}

export interface ReplayControls {
  on: boolean; playing: boolean; speed: number; picking: boolean; at: string | null; atEnd: boolean; atStart: boolean;
  start: () => void; stop: () => void; step: (n: number) => void; toggle: () => void; setSpeed: (n: number) => void; pick: () => void;
  stepTf: string; setStepTf: (s: string) => void; realtime: () => void; stepNote: string | null;
}

export function LayoutBar({ layout, setGrid, setSync, onLoad, replay }: {
  layout: LayoutState; setGrid: (g: 1 | 2 | 4) => void; setSync: (k: keyof LayoutState["sync"], v: boolean) => void;
  onLoad: (l: LayoutState) => void; replay: ReplayControls;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex gap-1" role="group" aria-label="Charts in the layout">
        {([1, 2, 4] as const).map((g) => <button key={g} className="stage-pill" aria-pressed={layout.grid === g} onClick={() => setGrid(g)} title={`${g} chart${g > 1 ? "s" : ""}`}>{g === 1 ? "▢" : g === 2 ? "▢▢" : "▦"}</button>)}
      </div>
      {layout.grid > 1 && (
        <div className="flex gap-1 items-center text-xs" role="group" aria-label="Sync">
          <span style={{ color: "var(--text-dim)" }}>Sync</span>
          {(["symbol", "tf", "crosshair"] as const).map((k) => (
            <button key={k} className="stage-pill" aria-pressed={layout.sync[k]} onClick={() => setSync(k, !layout.sync[k])}>{k === "tf" ? "Timeframe" : k === "symbol" ? "Symbol" : "Crosshair"}</button>
          ))}
        </div>
      )}
      <LayoutsMenu layout={layout} onLoad={onLoad} />
      {!replay.on ? <button className="stage-pill" onClick={replay.start} title="Replay the active chart candle by candle from an earlier date">Replay</button> : (
        <div className="flex items-center gap-1 text-xs" role="group" aria-label="Replay">
          <button className="stage-pill" aria-pressed={replay.picking} onClick={replay.pick} title="Click a candle on the active chart to start there">Pick start</button>
          <button className="stage-pill" onClick={() => replay.step(-1)} disabled={replay.atStart} aria-label="Back one candle">◀</button>
          <button className="stage-pill" onClick={replay.toggle} disabled={replay.atEnd} aria-label={replay.playing ? "Pause" : "Play"}>{replay.playing ? "❚❚" : "▶"}</button>
          <button className="stage-pill" onClick={() => replay.step(1)} disabled={replay.atEnd} aria-label="Forward one candle">▶▏</button>
          <select value={replay.speed} onChange={(e) => replay.setSpeed(Number(e.target.value))} aria-label="Replay speed" className="px-1 py-1 rounded" style={box}>
            {[0.1, 0.25, 0.5, 1, 2, 3, 5, 10].map((n) => <option key={n} value={n}>{n}×</option>)}
          </select>
          <select value={replay.stepTf} onChange={(e) => replay.setStepTf(e.target.value)} aria-label="Replay step" title="Step by the chart's candles, or by a finer interval (the forming candle is built from data up to each step)" className="px-1 py-1 rounded" style={box}>
            {[["chart", "Step: chart candles"], ["5m", "Step: 5m"], ["15m", "Step: 15m"], ["1H", "Step: 1H"], ["1D", "Step: 1D"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <span style={{ color: "var(--accent-gold-bright)" }} title={replay.stepNote ?? undefined}>{replay.picking ? "Click a candle…" : replay.at ?? ""}</span>
          <button className="stage-pill" onClick={replay.realtime} title="Back to the latest candles">Real time</button>
          <button className="stage-pill" onClick={replay.stop}>Exit replay</button>
        </div>
      )}
    </div>
  );
}
