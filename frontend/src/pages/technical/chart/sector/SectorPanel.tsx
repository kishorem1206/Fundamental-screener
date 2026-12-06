// The Sector side panel: the stock's NSE sector and its index, relative strength against the sector and the market
// (Market Structure's RS-Ratio and RS-Momentum), the sector's breadth, and like-for-like peers ranked by relative return.
// Index names and peers open in the chart.
import { useEffect, useState } from "react";
import { getSector, type RsLatest, type SectorResponse } from "../chartApi";

const DIM = "var(--text-dim)";
const UP = "rgb(var(--tw-green-500))", DOWN = "rgb(var(--tw-red-500))";
const pct = (x: number | null | undefined) => (x === null || x === undefined ? "—" : `${x >= 0 ? "+" : ""}${x.toFixed(1)}%`);
const col = (x: number | null | undefined) => (x === null || x === undefined ? DIM : x >= 0 ? UP : DOWN);
const QUAD: Record<string, string> = { LEADING: UP, IMPROVING: "#38bdf8", WEAKENING: "#f5b942", LAGGING: DOWN };

function Rs({ label, r, onOpen }: { label: string; r: RsLatest | null; onOpen?: () => void }) {
  if (!r) return null;
  return (
    <tr style={{ borderTop: "1px solid var(--border-subtle)" }}>
      <td className="py-1 pr-2">{onOpen ? <button className="underline" onClick={onOpen}>{label}</button> : label}</td>
      <td className="py-1 pr-2" style={{ color: QUAD[r.quadrant ?? ""] ?? DIM }}>{r.quadrant ? r.quadrant.toLowerCase() : "—"}</td>
      <td className="py-1 pr-2 tabular-nums">{r.rs_ratio?.toFixed(1) ?? "—"} / {r.rs_momentum?.toFixed(1) ?? "—"}</td>
      <td className="py-1 pr-2 tabular-nums" style={{ color: col(r.rel_1m) }}>{pct(r.rel_1m)}</td>
      <td className="py-1 tabular-nums" style={{ color: col(r.rel_3m) }}>{pct(r.rel_3m)}</td>
    </tr>
  );
}

export function SectorPanel({ symbol, onSymbol, onClose }: { symbol: string; onSymbol: (s: string) => void; onClose: () => void }) {
  const [s, setS] = useState<SectorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let off = false;
    setS(null); setError(null);
    getSector(symbol).then((r) => { if (!off) setS(r); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol]);
  const b = s?.breadth?.latest;
  const me = s?.stock_id;
  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Sector">
      <div className="flex items-center justify-between mb-1">
        <p className="eyebrow">Sector and market</p>
        <button onClick={onClose} aria-label="Close" style={{ color: DIM }}>✕</button>
      </div>
      {error && <p style={{ color: "var(--accent-red)" }}>{error}</p>}
      {!s && !error && <p style={{ color: DIM }}>Loading…</p>}
      {s && <>
        {s.is_index ? <p className="mb-2" style={{ color: "var(--text-secondary)" }}>An NSE index (daily file). Relative strength against the market below.</p> : (
          <p className="mb-2" style={{ color: "var(--text-secondary)" }}>
            {s.sector ?? "No sector"}{s.industry ? ` · ${s.industry}` : ""}{s.basic_industry ? ` · ${s.basic_industry}` : ""}<br />
            NSE index: {s.sector_index ? <button className="underline" onClick={() => onSymbol(`IDX:${s.sector_index}`)}>{s.sector_index}</button> : "none published for this sector"}
            {s.sector_index_kind === "closest" ? " (closest NSE index)" : ""}
          </p>
        )}
        <table className="w-full mb-1">
          <thead><tr style={{ color: DIM }}><th className="text-left font-normal">Against</th><th className="text-left font-normal">Quadrant</th><th className="text-left font-normal">RS ratio / mom.</th><th className="text-left font-normal">1M</th><th className="text-left font-normal">3M</th></tr></thead>
          <tbody>
            {s.sector_index && <Rs label={s.sector_index} r={s.vs_sector} onOpen={() => onSymbol(`IDX:${s.sector_index}`)} />}
            <Rs label="Nifty 50" r={s.vs_market} onOpen={() => onSymbol("IDX:Nifty 50")} />
            <Rs label="Nifty 500" r={s.vs_broad} onOpen={() => onSymbol("IDX:Nifty 500")} />
          </tbody>
        </table>
        <p className="mb-3" style={{ color: DIM }}>Daily closes; RS-Ratio and RS-Momentum as on the Market Structure page (100 = in line). Relative returns are the stock's return over the index's.</p>

        {s.breadth && <>
          <p className="eyebrow mb-1">Breadth · {s.breadth.sector} ({s.breadth.members} stocks)</p>
          {b ? (
            <div className="grid grid-cols-3 gap-1 mb-1">
              {([["Above 20-day", b.above_20], ["Above 50-day", b.above_50], ["Above 200-day", b.above_200]] as const).map(([k, v]) => (
                <div key={k} className="rounded p-1.5" style={{ border: "1px solid var(--border-subtle)" }}>
                  <div style={{ color: DIM }}>{k}</div><div className="text-sm tabular-nums" style={{ color: v === null ? DIM : v >= 50 ? UP : DOWN }}>{v === null ? "—" : `${v.toFixed(0)}%`}</div>
                </div>
              ))}
            </div>
          ) : <p style={{ color: DIM }}>No reading.</p>}
          {b && <p className="mb-3" style={{ color: "var(--text-secondary)" }}>{b.date}: {b.advances} up, {b.declines} down, {b.unchanged} unchanged · {b.new_highs} new 52-week highs, {b.new_lows} new lows</p>}
        </>}

        {s.peers && s.peers.rows.length > 0 && <>
          <p className="eyebrow mb-1">Peers · {s.peers.group} ({s.peers.level}), vs {s.peers.against}</p>
          <table className="w-full">
            <thead><tr style={{ color: DIM }}><th className="text-left font-normal">#</th><th className="text-left font-normal">Stock</th><th className="text-right font-normal">Rel 1M</th><th className="text-right font-normal">Rel 3M</th><th className="text-right font-normal">Return 3M</th></tr></thead>
            <tbody>
              {s.peers.rows.map((p) => (
                <tr key={p.stock_id} style={{ borderTop: "1px solid var(--border-subtle)", background: p.stock_id === me ? "rgba(var(--accent-gold-rgb),0.1)" : undefined }}>
                  <td className="py-0.5 pr-1" style={{ color: DIM }}>{p.rank}</td>
                  <td className="py-0.5"><button className="hover:underline" onClick={() => onSymbol(p.symbol)}>{p.symbol}</button></td>
                  <td className="py-0.5 text-right tabular-nums" style={{ color: col(p.rel_1m) }}>{pct(p.rel_1m)}</td>
                  <td className="py-0.5 text-right tabular-nums" style={{ color: col(p.rel_3m) }}>{pct(p.rel_3m)}</td>
                  <td className="py-0.5 text-right tabular-nums" style={{ color: col(p.ret_3m) }}>{pct(p.ret_3m)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-1" style={{ color: DIM }}>Like-for-like peers: basic industry, else industry. Ranked by 3-month return relative to the index; a description, not a recommendation.</p>
        </>}
      </>}
    </aside>
  );
}
