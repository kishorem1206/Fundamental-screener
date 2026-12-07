// Fundamentals (W13): the Financials and Forecast pages and the details panel. Statements from the app's Screener
// ledger (consolidated first), estimates and analyst consensus with their sources. Third-party views are labelled as
// such; the app itself never forecasts or recommends.
import { useEffect, useState } from "react";
import { getScreenX } from "../chartApi";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const fmt = (v: number | null | undefined, d = 2) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d }));
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const tone = (v: number | null | undefined) => (v === null || v === undefined ? undefined : v >= 0 ? "#22c55e" : "#ef4444");
const fy = (p: string) => (p.endsWith("-03-31") ? `FY${String(Number(p.slice(0, 4)) % 100).padStart(2, "0")}` : p.slice(0, 7));

function useX<T>(screen: string, symbol: string) {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setData(null); setErr(null); getScreenX<T>(screen, symbol).then(setData).catch((e: Error) => setErr(e.message)); }, [screen, symbol]);
  return { data, err };
}

type Stmt = { periods: string[]; rows: { key: string; label: string; unit: string; values: (number | null)[] }[]; statement: string[] };
export function FinancialsScreen({ symbol }: { symbol: string }) {
  const { data, err } = useX<{ statements?: Record<string, Stmt>; not_available?: string[]; source?: string; error?: string }>("financials", symbol);
  const groups = Object.keys(data?.statements ?? {});
  const [g, setG] = useState("Income statement");
  const cur = data?.statements?.[g] ?? data?.statements?.[groups[0]];
  return (
    <div className="p-4 overflow-auto" aria-label="Financials screen">
      {(err || data?.error) && <p style={{ color: "var(--text-dim)" }}>{err ?? data?.error}</p>}
      <div className="flex flex-wrap gap-1 mb-3" role="tablist">{groups.map((x) => <button key={x} role="tab" aria-selected={x === g} className="stage-pill px-2" style={{ color: x === g ? "var(--accent-gold-bright)" : undefined }} onClick={() => setG(x)}>{x}</button>)}</div>
      {cur && (
        <table className="text-xs tabular-nums" aria-label={g}>
          <thead><tr style={{ color: "var(--text-dim)" }}><th className="text-left pr-3">{cur.statement.join(" / ").toLowerCase() || "—"}</th>{cur.periods.map((p) => <th key={p} className="px-2 text-right">{g.includes("quarterly") || !p.endsWith("-03-31") ? p.slice(0, 7) : fy(p)}</th>)}</tr></thead>
          <tbody>{cur.rows.map((r) => (
            <tr key={r.key} style={row}><td className="pr-3 py-0.5">{r.label} <span style={{ color: "var(--text-dim)" }}>{r.unit}</span></td>
              {r.values.map((v, i) => <td key={i} className="px-2 text-right">{fmt(v, r.unit === "%" ? 1 : 0)}</td>)}</tr>
          ))}</tbody>
        </table>
      )}
      {data?.not_available && <p className="mt-3 text-xs" style={{ color: "var(--text-dim)" }}>Not available: {data.not_available.join("; ")}.</p>}
      {data?.source && <p className="text-xs" style={{ color: "var(--text-dim)" }}>{data.source} Add any line to the chart from Indicators → Fundamentals.</p>}
    </div>
  );
}

type Fc = { consensus: null | { analysts: number | null; buy_pct: number | null; hold_pct: number | null; sell_pct: number | null; target_mean: number | null; target_low: number | null; target_high: number | null; price_at_capture: number | null; source: string; as_of: string | null };
  estimates: { metric: string; period: string; avg: number | null; low: number | null; high: number | null; analysts: number | null; growth_pct: number | null; source: string; as_of: string | null }[];
  revisions: { date: string; period: string; eps_now: number | null; eps_30d_ago: number | null; eps_90d_ago: number | null; revision_30d_pct: number | null; revision_90d_pct: number | null; up_30d: number | null; down_30d: number | null; analysts: number | null }[];
  surprises: { date: string; quarter: string; estimate: number | null; actual: number | null; surprise_pct: number | null }[]; note: string };

function Surprises({ s }: { s: Fc["surprises"] }) {
  if (!s.length) return null;
  const vals = s.flatMap((x) => [x.estimate, x.actual]).filter((v): v is number => v !== null);
  const hi = Math.max(...vals, 0), lo = Math.min(...vals, 0), span = hi - lo || 1;
  const y = (v: number) => 110 - ((v - lo) / span) * 100;
  return (
    <svg viewBox={`0 0 ${s.length * 70 + 20} 135`} className="w-full max-w-xl h-36" role="img" aria-label="EPS actual against estimate">
      {s.map((x, i) => (
        <g key={x.date}>
          {x.estimate !== null && <circle cx={i * 70 + 40} cy={y(x.estimate)} r="7" fill="none" stroke="var(--text-dim)" strokeWidth="1.5" />}
          {x.actual !== null && <circle cx={i * 70 + 40} cy={y(x.actual)} r="5.5" fill={x.estimate !== null && x.actual >= x.estimate ? "#22c55e" : "#ef4444"} />}
          <text x={i * 70 + 40} y="130" fontSize="9" textAnchor="middle" fill="var(--text-dim)">{x.quarter?.slice(0, 7) ?? x.date.slice(0, 7)}</text>
        </g>
      ))}
    </svg>
  );
}

export function ForecastScreen({ symbol }: { symbol: string }) {
  const { data, err } = useX<Fc>("forecast", symbol);
  const c = data?.consensus;
  return (
    <div className="p-4 overflow-auto max-w-5xl" aria-label="Forecast screen">
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {data && <p className="mb-3 text-sm" style={{ color: "var(--accent-gold-bright)" }}>{data.note}</p>}
      <p className="eyebrow mb-1">Analyst price targets (third-party)</p>
      {c ? (
        <div className="mb-4 text-sm">
          <p>Mean {fmt(c.target_mean)} · low {fmt(c.target_low)} · high {fmt(c.target_high)} · {c.analysts ?? "?"} analysts · source {c.source}, {c.as_of}</p>
          {c.target_low !== null && c.target_high !== null && c.price_at_capture !== null && (
            <svg viewBox="0 0 400 30" className="w-96 h-8 mt-1" role="img" aria-label="Target range">
              {(() => { const lo = Math.min(c.target_low!, c.price_at_capture!), hi = Math.max(c.target_high!, c.price_at_capture!), x = (v: number) => 10 + ((v - lo) / (hi - lo || 1)) * 380;
                return <><line x1={x(c.target_low!)} x2={x(c.target_high!)} y1="15" y2="15" stroke="var(--text-dim)" strokeWidth="4" />
                  <circle cx={x(c.target_mean!)} cy="15" r="5" fill="#38bdf8" /><line x1={x(c.price_at_capture!)} x2={x(c.price_at_capture!)} y1="4" y2="26" stroke="var(--accent-gold-bright)" strokeWidth="2" /></>; })()}
            </svg>
          )}
          {c.buy_pct !== null && <p className="text-xs mt-1" style={{ color: "var(--text-dim)" }}>Distribution reported by {c.source}: {c.buy_pct}% / {c.hold_pct}% / {c.sell_pct}% (their buy / hold / sell categories, not the app's view).</p>}
        </div>
      ) : <p className="mb-4 text-sm" style={{ color: "var(--text-dim)" }}>No analyst consensus stored for this stock.</p>}
      <p className="eyebrow mb-1">EPS: reported against the estimate</p>
      {data?.surprises.length ? <><Surprises s={data.surprises} /><p className="text-xs mb-3" style={{ color: "var(--text-dim)" }}>Ring = estimate; dot = reported (green at or above, red below). Results calendar and Yahoo estimates.</p></> : <p className="mb-3 text-sm" style={{ color: "var(--text-dim)" }}>No estimates stored around past results.</p>}
      <p className="eyebrow mb-1">Estimates</p>
      {data?.estimates.length ? (
        <table className="text-xs tabular-nums mb-4"><thead><tr style={{ color: "var(--text-dim)" }}>{["Metric", "Period", "Average", "Low", "High", "Analysts", "Growth", "Source"].map((h) => <th key={h} className="px-2 text-left">{h}</th>)}</tr></thead>
          <tbody>{data.estimates.map((e, i) => <tr key={i} style={row}>{[e.metric, e.period, fmt(e.avg), fmt(e.low), fmt(e.high), e.analysts ?? "—", pct(e.growth_pct), `${e.source} ${e.as_of ?? ""}`].map((v, j) => <td key={j} className="px-2 py-0.5">{String(v)}</td>)}</tr>)}</tbody></table>
      ) : <p className="mb-4 text-sm" style={{ color: "var(--text-dim)" }}>No forward estimates stored.</p>}
      <p className="eyebrow mb-1">EPS estimate revisions</p>
      {data?.revisions.length ? (
        <table className="text-xs tabular-nums"><thead><tr style={{ color: "var(--text-dim)" }}>{["Read on", "Period", "EPS now", "30 days ago", "90 days ago", "30-day change", "Raised / cut (30d)", "Analysts"].map((h) => <th key={h} className="px-2 text-left">{h}</th>)}</tr></thead>
          <tbody>{data.revisions.map((r, i) => <tr key={i} style={row}>{[r.date, r.period, fmt(r.eps_now), fmt(r.eps_30d_ago), fmt(r.eps_90d_ago)].map((v, j) => <td key={j} className="px-2 py-0.5">{v}</td>)}
            <td className="px-2" style={{ color: tone(r.revision_30d_pct) }}>{pct(r.revision_30d_pct)}</td><td className="px-2">{r.up_30d ?? "—"} / {r.down_30d ?? "—"}</td><td className="px-2">{r.analysts ?? "—"}</td></tr>)}</tbody></table>
      ) : <p className="text-sm" style={{ color: "var(--text-dim)" }}>No revision history stored.</p>}
    </div>
  );
}

type Det = { name: string | null; last: number | null; chg: number | null; chg_pct: number | null; market: string; live_feed: boolean; volume: number | null; volume_vs_30d: number | null;
  news: { headline: string; url: string | null; published_at: string | null; source: string | null } | null;
  stats: { next_earnings?: string | null; market_cap_cr?: number | null; pe?: number | null; dividend_yield_pct?: number | null; book_value?: number | null; roe_pct?: number | null; roce_pct?: number | null; source?: string };
  surprises: Fc["surprises"]; performance: Record<string, number>; seasonal: { month: number; average: number | null }[]; income: Record<string, [string, number][]> };

function Bars({ pts, color }: { pts: [string, number][]; color: string }) {
  if (!pts.length) return null;
  const max = Math.max(...pts.map((p) => Math.abs(p[1])), 1);
  return (
    <svg viewBox={`0 0 ${pts.length * 22} 50`} className="w-full h-12" role="img">
      {pts.map(([p, v], i) => <rect key={p} x={i * 22 + 3} y={v >= 0 ? 45 - (v / max) * 40 : 45} width="16" height={Math.max(1, (Math.abs(v) / max) * 40)} fill={v >= 0 ? color : "#ef4444"} opacity="0.8"><title>{`${p}: ${fmt(v, 0)}`}</title></rect>)}
    </svg>
  );
}

export function DetailsPanel({ symbol, onOpen, onClose }: { symbol: string; onOpen: (screen: string) => void; onClose: () => void }) {
  const { data } = useX<Det>("details", symbol);
  const [q, setQ] = useState(false);
  const s = data?.stats ?? {};
  return (
    <aside className="w-[22rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Details">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">Details</p><button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
      {data && (
        <>
          <p className="text-sm font-medium">{data.name ?? symbol}</p>
          <p className="text-lg tabular-nums">{fmt(data.last)} <span className="text-sm" style={{ color: tone(data.chg) }}>{fmt(data.chg)} ({pct(data.chg_pct)})</span></p>
          <p style={{ color: "var(--text-dim)" }}>Market {data.market}{data.live_feed ? " · live feed on" : ""} · volume {fmt(data.volume, 0)}{data.volume_vs_30d ? ` (${data.volume_vs_30d}× the 30-day average)` : ""}</p>
          {data.news && <p className="mt-2" style={row}>{data.news.url ? <a href={data.news.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{data.news.headline}</a> : data.news.headline}
            <span style={{ color: "var(--text-dim)" }}> · {data.news.published_at?.slice(0, 10)}</span></p>}
          <p className="eyebrow mt-3 mb-1">Key stats</p>
          <table className="w-full"><tbody>{([["Next earnings", s.next_earnings ?? "not announced"], ["Market cap", s.market_cap_cr ? `₹${fmt(s.market_cap_cr, 0)} Cr` : "—"], ["P/E", fmt(s.pe)],
            ["Dividend yield", s.dividend_yield_pct !== undefined ? `${fmt(s.dividend_yield_pct)}%` : "—"], ["Book value", fmt(s.book_value)], ["ROE", s.roe_pct !== undefined ? `${fmt(s.roe_pct)}%` : "—"],
            ["ROCE (Screener)", s.roce_pct !== undefined ? `${fmt(s.roce_pct)}%` : "—"]] as [string, string][]).map(([k, v]) => <tr key={k} style={row}><td className="py-0.5">{k}</td><td className="text-right">{v}</td></tr>)}</tbody></table>
          {s.source && <p style={{ color: "var(--text-dim)" }}>{s.source}</p>}
          {!!data.surprises.length && <><p className="eyebrow mt-3 mb-1">EPS: reported vs estimate</p><Surprises s={data.surprises} /></>}
          <p className="eyebrow mt-3 mb-1">Performance</p>
          <div className="grid grid-cols-3 gap-1">{Object.entries(data.performance).map(([k, v]) => <div key={k} className="rounded px-1 py-0.5 text-center" style={{ background: "var(--bg-card)" }}><p style={{ color: "var(--text-dim)" }}>{k}</p><p style={{ color: tone(v) }}>{pct(v)}</p></div>)}</div>
          <p className="eyebrow mt-3 mb-1">Seasonals (average month, 5 years)</p>
          <Bars pts={data.seasonal.filter((x) => x.average !== null).map((x) => [String(x.month), x.average!])} color="#22c55e" />
          <div className="flex items-center justify-between mt-3 mb-1"><p className="eyebrow">Income statement</p>
            <button className="text-xs" onClick={() => setQ(!q)}>{q ? "Quarterly" : "Annual"} ⇄</button></div>
          <p style={{ color: "var(--text-dim)" }}>Revenue</p><Bars pts={data.income[q ? "qtr_sales" : "pnl_sales"] ?? []} color="#38bdf8" />
          <p style={{ color: "var(--text-dim)" }}>Net profit</p><Bars pts={data.income[q ? "qtr_net_profit" : "pnl_net_profit"] ?? []} color="#a78bfa" />
          <button className="stage-pill mt-3" onClick={() => onOpen("financials")}>More financials</button>
        </>
      )}
    </aside>
  );
}
