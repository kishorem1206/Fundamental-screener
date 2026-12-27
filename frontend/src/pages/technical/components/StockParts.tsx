// The parts RSI, MACD, Bollinger and Elliott share when one stock is open: the timeframes as one selector with their readings, the score
// with its parts, and the frame around the table of every timeframe (Trading redesign, 27 Dec 2026).
import type { ReactNode } from "react";
import { TableScroll } from "../../../daylight/TableScroll";

/** Every timeframe with its reading; the pressed one is what the chart and the reasons show. */
export function TfPick<T extends string>({ tfs, value, onPick, read, label = "Timeframe" }: { tfs: readonly T[]; value: T; onPick: (t: T) => void; read: (t: T) => ReactNode; label?: string }) {
  return (
    <div className="tr-tfs" role="group" aria-label={label}>
      {tfs.map((t) => { const x = read(t); return <button key={t} aria-pressed={t === value} disabled={x === null} onClick={() => onPick(t)}><b>{t}</b><span>{x ?? "not scanned"}</span></button>; })}
    </div>
  );
}

export function Candles({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return <select value={value} onChange={(e) => onChange(Number(e.target.value))} aria-label="Candles shown">{[60, 100, 150, 250, 400].map((n) => <option key={n} value={n}>{n} candles</option>)}</select>;
}

export interface Scored { score: number; status_label: string; stage: string; status_reasons: string[]; penalties: { kind: string; points: number; why: string }[]; reasons: string[] }
export type Part = { label: string; points: number; max: number } | { label: string; points: null };

/** The confluence score: the number once, its status, then the parts it is made of on their own scales. */
export function ScoreBlock({ c, tone, parts, notes, foot }: { c: Scored; tone?: string; parts: Part[]; notes?: ReactNode; foot: string }) {
  return (
    <section className="dl-card tr-score" aria-label="Confluence score">
      <h2>Confluence score</h2>
      <div className="top"><span className="n">{c.score.toFixed(0)}<small>/100</small></span><span><b className="r" style={{ gap: 7 }}><i style={{ background: tone }} aria-hidden />{c.status_label}</b><span className="mut">Stage: {c.stage}</span></span></div>
      {parts.map((p) => (
        <div key={p.label} className="part"><span>{p.label}</span><span>{p.points === null ? "no data (left out)" : `${p.points.toFixed(1)} / ${p.max}`}</span>
          <span className="dl-bar"><b style={{ width: p.points === null ? 0 : `${(p.points / p.max) * 100}%` }} /></span></div>))}
      {c.penalties.map((p) => <p key={p.kind} className="dl-dn">−{p.points} {p.why}</p>)}
      <ul>{c.status_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
      {notes}
      <p className="mut">{foot}</p>
    </section>
  );
}

export function EveryTf({ children, title = "Every timeframe", note = "Press a row to see it in the chart." }: { children: ReactNode; title?: string; note?: string }) {
  return <section className="dl-tbl tr-every" aria-label={title}><div className="head"><div><h2 className="ttl">{title}</h2><div className="dl-note">{note}</div></div></div><TableScroll label={title}>{children}</TableScroll></section>;
}
/** A row that picks a timeframe, by mouse or keyboard. */
export const pickRow = (on: boolean, pick: () => void) => ({ tabIndex: 0, "aria-selected": on, onClick: pick, onKeyDown: (e: React.KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } } });
