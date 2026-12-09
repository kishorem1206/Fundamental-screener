// The structured side of an assistant answer (Daylight phase 12, 8 Dec 2026). Every block is built by the backend from the
// tool results (app/agents/assistant/blocks.py), never from the model's prose; this file only draws them.
import { useEffect, useState } from "react";
import type { AnswerBlock, ReadingRow } from "../technical/types";
import { getCandles } from "../technical/chart/chartApi";

const inr = (v: number, d = 2) => v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
export const shortDay = (iso: string | null | undefined) =>
  iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—";

type Card = Extract<AnswerBlock, { type: "stock_card" }>;
type Readings = Extract<AnswerBlock, { type: "readings" }>;
type Table = Extract<AnswerBlock, { type: "table" }>;
type Sources = Extract<AnswerBlock, { type: "sources" }>;

/** Six months of daily closes: a grey line, the last point blue. */
function Sparkline({ symbol }: { symbol: string }) {
  const [pts, setPts] = useState<number[] | null>(null);
  useEffect(() => {
    let live = true;
    getCandles(symbol, "1D", { limit: 130 }).then((r) => live && setPts(r.candles.slice(-126).map((c) => c.c))).catch(() => live && setPts([]));
    return () => { live = false; };
  }, [symbol]);
  const W = 300, H = 72;
  if (!pts) return <div className="ai-skel" style={{ width: W, height: H }} />;
  if (pts.length < 2) return <div className="mut" style={{ width: W, height: H, fontSize: 11.5 }}>No price history</div>;
  const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1;
  const xy = pts.map((p, i) => [(i / (pts.length - 1)) * W, 4 + (1 - (p - lo) / span) * (H - 8)]);
  const last = xy[xy.length - 1];
  return (
    <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Six months of daily closes" style={{ maxWidth: "100%" }}>
      <polyline points={xy.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ")} fill="none" stroke="var(--soft)" strokeWidth={1.6} strokeLinejoin="round" />
      <circle cx={last[0]} cy={last[1]} r={3.5} fill="var(--blue)" />
    </svg>
  );
}

function Ring({ value }: { value: number | null }) {
  const R = 26, C = 2 * Math.PI * R;
  return (
    <div style={{ position: "relative", width: 64, height: 64 }}>
      <svg width={64} height={64} style={{ transform: "rotate(-90deg)" }} aria-hidden>
        <circle cx={32} cy={32} r={R} fill="none" stroke="var(--track)" strokeWidth={7} />
        {value != null && <circle cx={32} cy={32} r={R} fill="none" stroke="var(--blue)" strokeWidth={7} strokeLinecap="round" strokeDasharray={`${(Math.max(0, Math.min(100, value)) / 100) * C} ${C}`} />}
      </svg>
      <div style={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", fontWeight: 600, fontSize: 15 }}>{value != null ? value.toFixed(1) : "—"}</div>
    </div>
  );
}

export function StockCard({ b }: { b: Card }) {
  const up = (b.chg ?? 0) >= 0;
  const most = Math.max(1, ...b.vs_nifty.map((r) => Math.abs(r.pts ?? 0)));
  return (
    <div className="dl-card ai-block" style={{ flex: 1, minWidth: 0, padding: "16px 18px" }} aria-label={`${b.symbol} card`}>
      <div className="r" style={{ justifyContent: "space-between", gap: 10 }}>
        <div className="r" style={{ gap: 10, minWidth: 0 }}>
          <span className="dl-av" aria-hidden>{b.symbol.slice(0, 1)}</span>
          <div style={{ minWidth: 0 }}><div style={{ fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{b.company}</div>
            <div className="mut" style={{ fontSize: 11 }}>{b.symbol} · NSE{b.price_date ? ` · close ${shortDay(b.price_date)}` : ""}</div></div>
        </div>
        {b.price != null && <div style={{ textAlign: "right" }}><div style={{ fontSize: 20, fontWeight: 600 }}>₹{inr(b.price)}</div>
          {b.chg != null && <div style={{ fontSize: 11, fontWeight: 600, color: up ? "var(--up-t)" : "var(--dn-t)" }}>{up ? "+" : ""}{inr(b.chg)} ({up ? "+" : ""}{(b.chg_pct ?? 0).toFixed(2)}%)</div>}</div>}
      </div>
      <div className="r" style={{ justifyContent: "space-between", marginTop: 10, gap: 8 }}>
        <Sparkline symbol={b.symbol} />
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }} title={b.combined_as_of ? `Combined score, ${shortDay(b.combined_as_of)}` : undefined}>
          <Ring value={b.combined} /><span className="mut" style={{ fontSize: 11 }}>Combined</span></div>
      </div>
      <div className="mut" style={{ fontSize: 11, margin: "2px 0 10px" }}>6 months, daily close</div>
      {b.vs_nifty.length > 0 && <>
        <div style={{ fontWeight: 600, fontSize: 12 }}>Against the Nifty 50 <span className="mut" style={{ fontSize: 11 }}>· stock minus index, points</span></div>
        <div style={{ marginTop: 4 }}>
          {b.vs_nifty.map((r) => { const v = r.pts ?? 0; return (
            <div key={r.period} className="r" style={{ height: 24, gap: 8 }}>
              <span style={{ width: 24, fontSize: 11 }}>{r.period}</span>
              <span style={{ flex: 1, display: "flex", justifyContent: "flex-end" }}><span style={{ width: `${(Math.abs(v) / most) * 100}%`, height: 8, borderRadius: 4, background: v < 0 ? "var(--dn-bar)" : "var(--up)" }} /></span>
              <span style={{ width: 40, textAlign: "right", fontSize: 11, fontWeight: 600, color: v < 0 ? "var(--dn-t)" : "var(--up-t)" }}>{v > 0 ? "+" : ""}{v.toFixed(1)}</span>
            </div>); })}
        </div></>}
    </div>
  );
}

export function ReadingsTable({ b }: { b: Readings }) {
  return (
    <div className="dl-card ai-block" style={{ flex: 1, minWidth: 0, padding: "14px 16px" }} aria-label={`Every reading used for ${b.symbol}`}>
      <div className="r" style={{ justifyContent: "space-between", marginBottom: 4 }}><b style={{ fontWeight: 600 }}>Every reading used</b><span className="mut" style={{ fontSize: 11 }}>each with its own date</span></div>
      <table className="ai-mtab"><tbody>
        {b.rows.map((r: ReadingRow) => (
          <tr key={r.label}><td className="mut" style={{ width: 140 }}>{r.label}</td>
            <td style={{ fontWeight: 600 }}>{r.value}{r.note && <span className="mut" style={{ fontSize: 11, fontWeight: 400 }}> · {r.note}</span>}</td>
            <td className="mut" style={{ textAlign: "right", fontSize: 11 }}>{shortDay(r.as_of)}</td></tr>))}
      </tbody></table>
    </div>
  );
}

/** Two or more stocks in one answer: the same readings side by side. */
export function CompareTable({ items }: { items: Readings[] }) {
  const labels = [...new Set(items.flatMap((i) => i.rows.map((r) => r.label)))];
  return (
    <div className="dl-card ai-block" style={{ padding: "14px 16px" }} aria-label="Side by side">
      <div className="r" style={{ justifyContent: "space-between", marginBottom: 4 }}><b style={{ fontWeight: 600 }}>Side by side</b><span className="mut" style={{ fontSize: 11 }}>the same readings, each dated</span></div>
      <table className="ai-mtab"><thead><tr><th />{items.map((i) => <th key={i.symbol} style={{ textAlign: "left" }}>{i.symbol}</th>)}</tr></thead><tbody>
        {labels.map((l) => (
          <tr key={l}><td className="mut" style={{ width: 140 }}>{l}</td>
            {items.map((i) => { const r = i.rows.find((x) => x.label === l); return (
              <td key={i.symbol} style={{ fontWeight: 600 }}>{r ? <>{r.value}{r.note && <span className="mut" style={{ fontSize: 11, fontWeight: 400 }}> · {r.note}</span>}<span className="mut" style={{ fontSize: 10.5, fontWeight: 400 }}> {shortDay(r.as_of)}</span></> : <span className="mut">—</span>}</td>); })}
          </tr>))}
      </tbody></table>
    </div>
  );
}

export function ScanTable({ b, onOpen, onStock }: { b: Table; onOpen: () => void; onStock: (symbol: string) => void }) {
  return (
    <section className="dl-tbl ai-block" style={{ padding: "14px 12px 10px" }} aria-label={b.title}>
      <div className="head" style={{ paddingBottom: 8 }}>
        <div style={{ minWidth: 0 }}><div className="ttl" style={{ fontSize: 13.5 }}>{b.title}</div>
          <div className="dl-note">{b.total > b.rows.length ? `Top ${b.rows.length} of ${b.total.toLocaleString("en-IN")}` : `${b.total.toLocaleString("en-IN")} ${b.total === 1 ? "stock" : "stocks"}`}</div></div>
        <button className="dl-btn panel" style={{ height: 34 }} onClick={onOpen}>Open in screener ›</button>
      </div>
      <table>
        <thead><tr><th>Stock</th>{b.columns.map((c) => <th key={c} className="dl-r">{c}</th>)}</tr></thead>
        <tbody>{b.rows.map((r) => (
          <tr key={r.symbol} style={{ cursor: "pointer" }} onClick={() => onStock(r.symbol)} title={`Ask about ${r.symbol}`}>
            <td><span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
              <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{r.symbol}</span><span className="dl-nm" style={{ display: "block" }}>{r.company}</span></span></span></td>
            {r.cells.map((c, i) => <td key={i} className="dl-r">{c}</td>)}
          </tr>))}</tbody>
      </table>
    </section>
  );
}

export function SourceChips({ b, onOpen }: { b: Sources; onOpen: (s: Sources["items"][number]) => void }) {
  const many = new Set(b.items.map((s) => s.symbol).filter(Boolean)).size > 1;   // two stocks: say whose reading each chip is
  return (
    <div className="r" style={{ gap: 6, flexWrap: "wrap" }} aria-label="Sources">
      {b.items.map((s) => (
        <button key={`${s.section}-${s.symbol ?? ""}`} className="ai-src" onClick={() => onOpen(s)} title={`Open ${s.page}${s.symbol ? ` at ${s.symbol}` : ""}`}>
          <svg width={12} height={12} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" /><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" /></svg>
          {many && s.symbol ? `${s.symbol} · ` : ""}{s.page}{s.as_of ? ` · ${shortDay(s.as_of)}` : ""}
        </button>))}
    </div>
  );
}
