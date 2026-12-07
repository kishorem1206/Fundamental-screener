// Options and futures history (from NSE's daily F&O files, read when asked and cached on this computer): put-call
// ratio, open interest, max pain against the price, futures premium and ATM IV per day; one contract's history; and
// FII / DII / Pro / Client positions. Read only.
import { useEffect, useState } from "react";
import { getFoContract, getFoParticipants, getFoSummary, type FoContract, type FoParticipants, type FoSummary } from "../chartApi";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const big = (v: number | null | undefined) => (v === null || v === undefined ? "—" : Math.abs(v) >= 1e7 ? `${(v / 1e7).toFixed(2)} Cr` : Math.abs(v) >= 1e5 ? `${(v / 1e5).toFixed(2)} L` : v.toLocaleString("en-IN", { maximumFractionDigits: 2 }));

/** A small line chart: one or two series over the days, with its own scale. */
export function Spark({ title, series, colors, zero }: { title: string; series: (number | null)[][]; colors: string[]; zero?: boolean }) {
  const vals = series.flat().filter((v): v is number => v !== null && Number.isFinite(v));
  if (vals.length < 2) return null;
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  const span = hi - lo || 1, n = Math.max(...series.map((s) => s.length));
  const x = (i: number) => (i / Math.max(1, n - 1)) * 280 + 10, y = (v: number) => 70 - ((v - lo) / span) * 60;
  return (
    <figure className="w-[300px]">
      <figcaption className="text-xs mb-0.5">{title}</figcaption>
      <svg viewBox="0 0 300 80" className="w-full h-20" role="img" aria-label={title}>
        {zero && <line x1="10" x2="290" y1={y(0)} y2={y(0)} stroke="var(--text-dim)" strokeDasharray="3 3" />}
        {series.map((s, k) => <path key={k} fill="none" stroke={colors[k]} strokeWidth="1.5" d={s.map((v, i) => (v === null ? "" : `${i && s[i - 1] !== null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("")} />)}
        <text x="292" y="12" fontSize="9" textAnchor="end" fill="var(--text-dim)">{big(hi)}</text><text x="292" y="78" fontSize="9" textAnchor="end" fill="var(--text-dim)">{big(lo)}</text>
      </svg>
    </figure>
  );
}

export function FoHistory({ symbol }: { symbol: string }) {
  const [days, setDays] = useState(60);
  const [d, setD] = useState<FoSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setD(null); setErr(null); getFoSummary(symbol, days).then(setD).catch((e: Error) => setErr(e.message)); }, [symbol, days]);
  const rows = d?.days ?? [];
  const col = <K extends keyof FoSummary["days"][0]>(k: K) => rows.map((r) => r[k] as number | null);
  return (
    <div aria-label="Options history">
      <div className="flex items-center gap-2 mb-3 text-sm">
        <span>Last</span>
        <select aria-label="History days" value={days} onChange={(e) => setDays(Number(e.target.value))} className="px-1 rounded" style={box}>{[20, 60, 120, 250].map((n) => <option key={n} value={n}>{n} trading days</option>)}</select>
        {!d && !err && <span className="text-xs" style={{ color: "var(--text-dim)" }}>Reading NSE's daily files (the first look at a period downloads them)…</span>}
      </div>
      {(err || d?.error) && <p style={{ color: "var(--text-dim)" }}>{err ?? d?.error}</p>}
      {rows.length > 1 && (
        <>
          <div className="flex flex-wrap gap-4 mb-3">
            <Spark title="Put-call ratio: all expiries (blue), nearest (gold)" series={[col("pcr"), col("near_pcr")]} colors={["#38bdf8", "#f5b942"]} />
            <Spark title="Open interest: calls (red), puts (green)" series={[col("call_oi"), col("put_oi")]} colors={["#ef4444", "#22c55e"]} />
            <Spark title="Price (white) and max pain (gold)" series={[col("underlying"), col("max_pain")]} colors={["var(--text-primary)", "#f5b942"]} />
            <Spark title="Futures open interest" series={[col("fut_oi")]} colors={["#a78bfa"]} />
            <Spark title="Futures premium over the price, %" series={[col("basis_pct")]} colors={["#fb923c"]} zero />
            <Spark title="ATM implied volatility, %" series={[col("atm_iv")]} colors={["#f472b6"]} />
          </div>
          <table className="text-xs tabular-nums" aria-label="Daily options history">
            <thead><tr style={{ color: "var(--text-dim)" }}>{["Date", "Price", "Call OI", "Put OI", "PCR", "Near PCR", "Max pain", "Futures OI", "Premium %", "ATM IV %", "Option volume"].map((h) => <th key={h} className="px-2 text-right">{h}</th>)}</tr></thead>
            <tbody>{[...rows].reverse().map((r) => (
              <tr key={r.date} style={row}>{[r.date, big(r.underlying), big(r.call_oi), big(r.put_oi), r.pcr ?? "—", r.near_pcr ?? "—", big(r.max_pain), big(r.fut_oi), r.basis_pct ?? "—", r.atm_iv ?? "—", big(r.option_volume)]
                .map((v, i) => <td key={i} className="px-2 py-0.5 text-right">{String(v)}</td>)}</tr>
            ))}</tbody>
          </table>
          <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{d?.source}. {d?.note} IV: {d?.model}</p>
        </>
      )}
    </div>
  );
}

export function ContractHistory({ symbol, expiry, strike, type, onClose }: { symbol: string; expiry: string; strike: number; type: "CE" | "PE"; onClose: () => void }) {
  const [c, setC] = useState<FoContract | null>(null);
  useEffect(() => { setC(null); getFoContract(symbol, expiry, strike, type, 60).then(setC).catch(() => {}); }, [symbol, expiry, strike, type]);
  return (
    <div className="mb-3 p-2 rounded" style={box} aria-label="Contract history">
      <div className="flex justify-between text-sm"><span>{c?.symbol ?? symbol} {expiry} {strike} {type}: last 60 days</span><button onClick={onClose} aria-label="Close contract history">✕</button></div>
      {!c && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Reading NSE's daily files…</p>}
      {c?.error && <p className="text-xs">{c.error}</p>}
      {c && !c.error && (c.days.length > 1 ? (
        <div className="flex flex-wrap gap-4">
          <Spark title="Open interest" series={[c.days.map((x) => x.oi)]} colors={["#38bdf8"]} />
          <Spark title="Settlement price" series={[c.days.map((x) => x.settle)]} colors={["#f5b942"]} />
          <Spark title="Volume (contracts)" series={[c.days.map((x) => x.volume)]} colors={["#a78bfa"]} />
        </div>
      ) : <p className="text-xs" style={{ color: "var(--text-dim)" }}>No history for this contract yet.</p>)}
    </div>
  );
}

const WHO = ["FII", "DII", "Pro", "Client"];
const WHAT: [string, string][] = [["index_futures", "Index futures"], ["index_calls", "Index calls"], ["index_puts", "Index puts"], ["stock_futures", "Stock futures"]];
const COL: Record<string, string> = { FII: "#38bdf8", DII: "#22c55e", Pro: "#f5b942", Client: "#a78bfa" };

export function Participants() {
  const [days, setDays] = useState(30);
  const [p, setP] = useState<FoParticipants | null>(null);
  useEffect(() => { setP(null); getFoParticipants(days).then(setP).catch(() => {}); }, [days]);
  const rows = p?.days ?? [];
  const last = rows[rows.length - 1];
  return (
    <div aria-label="Participants">
      <div className="flex items-center gap-2 mb-3 text-sm">
        <span>Last</span>
        <select aria-label="Participant days" value={days} onChange={(e) => setDays(Number(e.target.value))} className="px-1 rounded" style={box}>{[10, 30, 60, 120].map((n) => <option key={n} value={n}>{n} trading days</option>)}</select>
        {!p && <span className="text-xs" style={{ color: "var(--text-dim)" }}>Reading NSE's participant files…</span>}
      </div>
      {p?.error && <p style={{ color: "var(--text-dim)" }}>{p.error}</p>}
      {rows.length > 1 && (
        <div className="flex flex-wrap gap-4 mb-3">
          {WHAT.map(([k, label]) => <Spark key={k} title={`${label}, net contracts: ${WHO.map((w) => w).join(", ")}`} zero
                                           series={WHO.map((w) => rows.map((r) => ((r[w] as Record<string, number> | undefined)?.[k] ?? null)))} colors={WHO.map((w) => COL[w])} />)}
        </div>
      )}
      {last && (
        <table className="text-xs tabular-nums" aria-label="Participant positions">
          <thead><tr style={{ color: "var(--text-dim)" }}><th className="px-2 text-left">{last.date}</th>{WHAT.map(([, l]) => <th key={l} className="px-2 text-right">{l}</th>)}</tr></thead>
          <tbody>{WHO.map((w) => <tr key={w} style={row}><td className="px-2" style={{ color: COL[w] }}>{w}</td>
            {WHAT.map(([k]) => { const v = (last[w] as Record<string, number> | undefined)?.[k]; return <td key={k} className="px-2 text-right" style={{ color: v === undefined ? undefined : v >= 0 ? "#22c55e" : "#ef4444" }}>{v === undefined ? "—" : v.toLocaleString("en-IN")}</td>; })}</tr>)}</tbody>
        </table>
      )}
      {p && !p.error && <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{p.source}. {p.note} Lines: FII blue, DII green, Pro gold, Client purple.</p>}
    </div>
  );
}
