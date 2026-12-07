// Stock screens II (W12): Options (NSE's live chain, read when opened, never stored), Volatility, Bonds and ETFs
// (official NSE lists, read live), and Community (the user's private notes; nothing is published).
import { useEffect, useState } from "react";
import { deleteNote, getScreenX, listNotes, saveNote, type Note, type OptionChain, type Vol } from "../chartApi";
import { ContractHistory, FoHistory, Participants } from "./FoHistory";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const num = (v: number | null | undefined, d = 2) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d }));

function useX<T>(screen: string, symbol: string, expiry?: string) {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setData(null); setErr(null); getScreenX<T>(screen, symbol, expiry).then(setData).catch((e: Error) => setErr(e.message)); }, [screen, symbol, expiry]);
  return { data, err };
}

export function OptionsScreen({ symbol }: { symbol: string }) {
  const [tab, setTab] = useState<"chain" | "history" | "participants">("chain");
  return (
    <div className="p-4 overflow-auto" aria-label="Options screen">
      <div className="flex gap-1 mb-3" role="tablist" aria-label="Options views">
        {([["chain", "Chain"], ["history", "History"], ["participants", "FII / DII positions"]] as const).map(([k, l]) =>
          <button key={k} role="tab" aria-selected={tab === k} className="stage-pill px-2" style={{ color: tab === k ? "var(--accent-gold-bright)" : undefined }} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      {tab === "chain" && <ChainView symbol={symbol} />}
      {tab === "history" && <FoHistory symbol={symbol} />}
      {tab === "participants" && <Participants />}
    </div>
  );
}

function ChainView({ symbol }: { symbol: string }) {
  const [expiry, setExpiry] = useState<string | undefined>(undefined);
  const [span, setSpan] = useState(12);
  const [showGreeks, setShowGreeks] = useState(false);
  const [pick, setPick] = useState<{ strike: number; type: "CE" | "PE" } | null>(null);
  const { data, err } = useX<OptionChain>("options", symbol, expiry);
  if (err) return <p style={{ color: "var(--accent-red)" }}>{err}</p>;
  if (!data) return <p style={{ color: "var(--text-dim)" }}>Reading NSE's option chain…</p>;
  if (data.error) return <p style={{ color: "var(--text-dim)" }}>{data.error}</p>;
  const k = data.rows.findIndex((r) => r.strike === data.atm);
  const rows = data.rows.slice(Math.max(0, k - span), k + span + 1);
  const maxOi = Math.max(1, ...rows.flatMap((r) => [r.ce?.oi ?? 0, r.pe?.oi ?? 0]));
  const leg = (l: typeof rows[0]["ce"], side: "ce" | "pe", itm: boolean, strike: number) => {
    const g = l?.greeks;
    const cells: (string | JSX.Element)[] = [
      <button key="oi" className="hover:underline" title="This contract's last 60 days" onClick={() => setPick({ strike, type: side === "ce" ? "CE" : "PE" })}>{num(l?.oi, 0)}</button>,
      num(l?.chg_oi, 0), num(l?.volume, 0), num(l?.iv), ...(showGreeks ? [g ? g.delta.toFixed(2) : "—", g ? g.theta.toFixed(2) : "—", g ? g.vega.toFixed(2) : "—"] : []), num(l?.ltp)];
    const ordered = side === "ce" ? cells : [...cells].reverse();
    return ordered.map((c, i) => <td key={i} className="px-1.5 text-right tabular-nums" style={{ background: itm ? "rgba(var(--accent-gold-rgb),0.07)" : undefined }}>{c}</td>);
  };
  const heads = ["OI", "Chg OI", "Volume", "IV", ...(showGreeks ? ["Delta", "Theta", "Vega"] : []), "LTP"];
  return (
    <div aria-label="Option chain view">
      <div className="flex flex-wrap items-center gap-3 mb-3 text-sm">
        <select aria-label="Expiry" value={data.expiry} onChange={(e) => setExpiry(e.target.value)} className="px-1 py-0.5 rounded" style={box}>{data.expiries.map((x) => <option key={x}>{x}</option>)}</select>
        <span>Spot <b>{num(data.spot)}</b></span><span>PCR (OI) <b>{data.pcr ?? "—"}</b></span><span>Max pain <b>{num(data.max_pain)}</b></span>
        <span>Call OI {num(data.call_oi, 0)} · Put OI {num(data.put_oi, 0)}</span>
        <label className="flex items-center gap-1">Strikes ±<select aria-label="Strikes around ATM" value={span} onChange={(e) => setSpan(Number(e.target.value))} className="px-1 rounded" style={box}>{[6, 12, 20, 40].map((x) => <option key={x}>{x}</option>)}</select></label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={showGreeks} onChange={(e) => setShowGreeks(e.target.checked)} />Greeks</label>
        <span className="text-xs" style={{ color: "var(--text-dim)" }}>As of {data.timestamp} · {data.source}</span>
      </div>
      {pick && <ContractHistory symbol={symbol} expiry={data.expiry} strike={pick.strike} type={pick.type} onClose={() => setPick(null)} />}
      <table className="text-xs" aria-label="Option chain">
        <thead>
          <tr style={{ color: "var(--text-dim)" }}><th colSpan={heads.length} className="text-center">Calls</th><th /><th /><th colSpan={heads.length} className="text-center">Puts</th></tr>
          <tr style={{ color: "var(--text-dim)" }}>{heads.map((h) => <th key={h} className="px-1.5 text-right">{h}</th>)}<th className="px-2">Strike</th><th className="px-1">Distance</th>
            {[...heads].reverse().map((h) => <th key={h} className="px-1.5 text-right">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.strike} style={{ ...row, outline: r.strike === data.atm ? "1px solid var(--accent-gold-bright)" : undefined }}>
              {leg(r.ce, "ce", r.strike < data.spot, r.strike)}
              <td className="px-2 text-center font-medium tabular-nums">{num(r.strike)}
                <div className="flex h-1 gap-px mt-0.5"><span style={{ width: `${((r.ce?.oi ?? 0) / maxOi) * 50}%`, background: "#ef4444", marginLeft: "auto" }} /><span style={{ width: `${((r.pe?.oi ?? 0) / maxOi) * 50}%`, background: "#22c55e" }} /></div></td>
              <td className="px-1 text-right tabular-nums" style={{ color: "var(--text-dim)" }}>{((r.strike / data.spot - 1) * 100).toFixed(1)}%</td>
              {leg(r.pe, "pe", r.strike > data.spot, r.strike)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{data.lot_note} Shaded rows are in the money. Click an OI figure for that contract's history. Greeks: {data.model}. Read only: the app never places orders.</p>
    </div>
  );
}

export function VolatilityScreen({ symbol }: { symbol: string }) {
  const [expiry, setExpiry] = useState<string | undefined>(undefined);
  const { data, err } = useX<Vol>("volatility", symbol, expiry);
  if (err) return <p className="p-4" aria-label="Volatility screen" style={{ color: "var(--accent-red)" }}>{err}</p>;
  if (!data) return <p className="p-4" aria-label="Volatility screen" style={{ color: "var(--text-dim)" }}>Reading NSE's option chain…</p>;
  if (data.error) return <p className="p-4" aria-label="Volatility screen" style={{ color: "var(--text-dim)" }}>{data.error}</p>;
  const pts = data.smile.filter((r) => (r.ce_iv ?? 0) > 0 || (r.pe_iv ?? 0) > 0);
  const ks = pts.map((r) => r.strike), ivs = pts.flatMap((r) => [r.ce_iv, r.pe_iv]).filter((v): v is number => !!v && v > 0);
  const kx = (k: number) => ((k - Math.min(...ks)) / (Math.max(...ks) - Math.min(...ks) || 1)) * 700 + 20;
  const vy = (v: number) => 200 - ((v - Math.min(...ivs)) / (Math.max(...ivs) - Math.min(...ivs) || 1)) * 180;
  const line = (f: (r: typeof pts[0]) => number | null) => pts.filter((r) => (f(r) ?? 0) > 0).map((r, i) => `${i ? "L" : "M"}${kx(r.strike).toFixed(1)},${vy(f(r)!).toFixed(1)}`).join("");
  return (
    <div className="p-4 overflow-auto" aria-label="Volatility screen">
      <div className="flex flex-wrap items-center gap-4 mb-3 text-sm">
        <select aria-label="Expiry" value={data.expiry} onChange={(e) => setExpiry(e.target.value)} className="px-1 py-0.5 rounded" style={box}>{data.expiries.map((x) => <option key={x}>{x}</option>)}</select>
        <span>ATM IV: call <b>{num(data.atm_iv.ce)}%</b>, put <b>{num(data.atm_iv.pe)}%</b></span>
        {Object.entries(data.hv).map(([n, v]) => <span key={n}>Historical volatility {n}d <b>{v}%</b></span>)}
      </div>
      {pts.length > 1 && ivs.length > 1 && (
        <svg viewBox="0 0 740 215" className="w-full max-w-4xl h-56" role="img" aria-label="Volatility smile">
          <line x1={kx(data.spot)} x2={kx(data.spot)} y1="0" y2="205" stroke="var(--text-dim)" strokeDasharray="3 3" />
          <path d={line((r) => r.ce_iv)} fill="none" stroke="#ef4444" strokeWidth="1.6" />
          <path d={line((r) => r.pe_iv)} fill="none" stroke="#22c55e" strokeWidth="1.6" />
          <text x="24" y="14" fontSize="11" fill="#ef4444">Call IV</text><text x="80" y="14" fontSize="11" fill="#22c55e">Put IV</text>
          <text x={kx(data.spot) + 4} y="212" fontSize="10" fill="var(--text-dim)">spot {num(data.spot)}</text>
        </svg>
      )}
      <p className="text-xs" style={{ color: "var(--text-dim)" }}>Implied volatility by strike for one expiry, from NSE's option chain (read now, not stored). Historical volatility from NSE daily closes, annualised over 365 days.</p>
    </div>
  );
}

type Bond = { symbol: string; series: string; isin: string; coupon: string; maturity: string; face_value: string; last: string; chg_pct: string; volume: string; value: string };
export function BondsScreen({ symbol }: { symbol: string }) {
  const { data, err } = useX<{ items: Bond[]; note: string; source?: string; error?: string; issuer_code?: string }>("bonds", symbol);
  return (
    <div className="p-4 overflow-auto" aria-label="Bonds screen">
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {data?.error && <p style={{ color: "var(--text-dim)" }}>{data.error}</p>}
      {data && !data.error && !data.items?.length && <p style={{ color: "var(--text-dim)" }}>No bonds of this company trade on NSE's cash market.</p>}
      {!!data?.items?.length && (
        <table className="text-xs" aria-label="Bonds">
          <thead><tr style={{ color: "var(--text-dim)" }}>{["Symbol", "Series", "ISIN", "Coupon %", "Maturity", "Face value", "Last", "Chg %", "Volume", "Value"].map((h) => <th key={h} className="px-2 text-left">{h}</th>)}</tr></thead>
          <tbody>{data.items.map((b) => <tr key={b.isin + b.series} style={row}>{[b.symbol, b.series, b.isin, b.coupon, b.maturity, b.face_value, b.last, b.chg_pct, b.volume, b.value].map((v, i) => <td key={i} className="px-2 py-0.5 tabular-nums">{v}</td>)}</tr>)}</tbody>
        </table>
      )}
      {data && !data.error && <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{data.source} · {data.note}</p>}
    </div>
  );
}

type Etf = { symbol: string; tracks: string; assets: string; last: string; nav: string | null; chg_pct: string; one_year_pct: number | null; value: string };
export function EtfsScreen({ symbol }: { symbol: string }) {
  const { data, err } = useX<{ items: Etf[]; indices: string[]; note: string; source?: string; error?: string }>("etfs", symbol);
  return (
    <div className="p-4 overflow-auto" aria-label="ETFs screen">
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {data?.error && <p style={{ color: "var(--text-dim)" }}>{data.error}</p>}
      {data?.indices && <p className="mb-2 text-sm">Member of: {data.indices.join(", ") || "no NSE index in the app's files"}</p>}
      {!!data?.items?.length && (
        <table className="text-xs" aria-label="ETFs">
          <thead><tr style={{ color: "var(--text-dim)" }}>{["ETF", "Tracks", "Last", "NAV", "Chg %", "1 year %"].map((h) => <th key={h} className="px-2 text-left">{h}</th>)}</tr></thead>
          <tbody>{data.items.map((e) => <tr key={e.symbol} style={row}>{[e.symbol, e.tracks, e.last, e.nav ?? "—", e.chg_pct, e.one_year_pct ?? "—"].map((v, i) => <td key={i} className="px-2 py-0.5 tabular-nums">{String(v)}</td>)}</tr>)}</tbody>
        </table>
      )}
      {data && !data.error && !data.items?.length && <p style={{ color: "var(--text-dim)" }}>No NSE-listed ETF tracks an index this stock belongs to.</p>}
      {data && !data.error && <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{data.source} · {data.note}</p>}
    </div>
  );
}

export function CommunityScreen({ symbol }: { symbol: string }) {
  const [d, setD] = useState<Awaited<ReturnType<typeof listNotes>> | null>(null);
  const [edit, setEdit] = useState<{ id?: number; title: string; body: string; kind: string } | null>(null);
  const load = () => listNotes(symbol).then(setD).catch(() => {});
  useEffect(() => { load(); }, [symbol]);   // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="p-4 overflow-auto max-w-4xl" aria-label="Community screen">
      <p className="text-sm mb-3" style={{ color: "var(--text-dim)" }}>{d?.note}</p>
      <button className="stage-pill mb-3" onClick={() => setEdit({ title: "", body: "", kind: "note" })}>New note</button>
      {edit && (
        <div className="flex flex-col gap-2 mb-4 p-3 rounded" style={box}>
          <input aria-label="Note title" value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} placeholder="Title" className="px-2 py-1 rounded" style={box} />
          <textarea aria-label="Note text" value={edit.body} onChange={(e) => setEdit({ ...edit, body: e.target.value })} rows={5} className="px-2 py-1 rounded" style={box} />
          <div className="flex gap-2 items-center">
            <select aria-label="Kind" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })} className="px-1 rounded" style={box}><option value="note">Note</option><option value="idea">Idea</option></select>
            <button className="stage-pill" onClick={() => saveNote({ ...edit, symbol }).then(() => { setEdit(null); load(); })}>Save</button>
            <button className="stage-pill" onClick={() => setEdit(null)}>Cancel</button>
          </div>
        </div>
      )}
      {d?.notes.map((n) => (
        <article key={n.id} className="py-2" style={row}>
          <div className="flex items-center gap-2"><span className="text-xs" style={{ color: "var(--accent-gold-bright)" }}>{n.kind}</span><p className="font-medium">{n.title}</p>
            <span className="text-xs ml-auto" style={{ color: "var(--text-dim)" }}>{n.updated_at.slice(0, 10)}</span>
            <button className="text-xs" onClick={() => setEdit({ id: n.id, title: n.title, body: n.body, kind: n.kind })}>Edit</button>
            <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={() => deleteNote(n.id).then(load)}>Delete</button></div>
          <p className="text-sm whitespace-pre-wrap" style={{ color: "var(--text-secondary)" }}>{n.body}</p>
        </article>
      ))}
      {!!d?.chart_ideas.length && <><p className="eyebrow mt-4 mb-1">Ideas pinned on the chart</p>{d.chart_ideas.map((x) => <p key={x.id} className="py-1 text-sm" style={row}>💡 {x.text}</p>)}</>}
      {d && !d.notes.length && !d.chart_ideas.length && !edit && <p style={{ color: "var(--text-dim)" }}>No notes on this stock yet.</p>}
    </div>
  );
}
