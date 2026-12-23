// A company's ratios beside companies with the same business model (docs/audits/industry-ratios, roadmap I4).
// Context only: backend app/fundamental/ratios/context.py, and nothing here feeds a score. So a figure is never
// coloured good or bad against peers; a reference band says so in words and is labelled as not regulatory.
import { Fragment, useEffect, useState } from "react";
import { req } from "../../../api/client";

export interface RatioRow {
  id: string; label: string; unit: string; direction: "higher" | "lower" | "context"; formula: string; source_class: string; provider?: "SCREENER" | "NSE";
  value: number | null; reason: string | null; period: string | null; note?: string | null; position: "lower" | "middle" | "upper" | null;
  peers: { n: number; median: number | null; p25: number | null; p75: number | null; p10: number | null; p90: number | null } | null;
  band?: "good" | "fair" | "outside" | null; good?: Bound | null; fair?: Bound | null;
}
interface Bound { op: "min" | "max"; value: number }
export interface RatioContext {
  classification: { status: "CURATED" | "PROVISIONAL" | "BAND" | "REVIEW"; basic_industry: string | null; reason: string; approved_at: string | null };
  framework: { id: string; type: string; name: string; economics: string; misleading: { measure: string; why: string }[] } | null;
  secondary: string | null; candidates: { id: string; name: string }[]; turnover: { activity: string; share: number; period: string }[];
  basis: string | null; basis_switched: boolean; fiscal_year: string | null; ranked: boolean;
  first_level: RatioRow[]; supporting: RatioRow[]; valuation: RatioRow[];
  peers: { count: number; same_model: number; approved: number; names: { id: string; name: string }[] };
  rules: { median: number; quartiles: number; tails: number }; source: string;
}

const UNIT: Record<string, (s: string) => string> = { "%": (s) => `${s}%`, x: (s) => `${s}x`, pts: (s) => `${s} pts`, days: (s) => `${s} ${s === "1" || s === "-1" ? "day" : "days"}`, "₹": (s) => `₹${s}`, "₹ Cr": (s) => `₹${s} Cr` };
export function fmt(v: number | null | undefined, unit: string): string {
  if (v == null) return "—";
  const digits = unit === "days" ? 0 : unit === "x" ? 2 : 1;
  return (UNIT[unit] ?? ((s: string) => `${s} ${unit}`))(v.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits }));
}
const day = (iso: string | null) => (iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");
export const boundText = (b: Bound | null | undefined, unit: string) => (b ? `${b.op === "min" ? "≥" : "≤"} ${fmt(b.value, unit)}` : "—");
const STATUS = {
  CURATED: { label: "Business model approved", tone: "var(--accent-green)" }, PROVISIONAL: { label: "Provisional", tone: "var(--accent-sky)" },
  BAND: { label: "Reference bands", tone: "var(--accent-sky)" }, REVIEW: { label: "Awaiting review", tone: "var(--accent-gold)" },
} as const;
const POSITION = { lower: "Lower third", middle: "Middle third", upper: "Upper third" } as const;
const BAND = { good: "Within the good band", fair: "Within the fair band", outside: "Outside both bands" } as const;

const cell: React.CSSProperties = { padding: "9px 10px", textAlign: "right", borderBottom: "1px solid var(--border-subtle)", verticalAlign: "top", fontVariantNumeric: "tabular-nums" };
const first: React.CSSProperties = { ...cell, textAlign: "left", paddingLeft: 0 };
const head: React.CSSProperties = { ...cell, fontSize: 11, color: "var(--text-dim)", fontWeight: 500, whiteSpace: "nowrap" };
const small: React.CSSProperties = { fontSize: 11.5, color: "var(--text-dim)" };

function PeerCells({ r, d }: { r: RatioRow; d: RatioContext }) {
  const p = r.peers;
  const span = d.ranked ? 3 : 2;
  if (!p) return <td style={cell} colSpan={span}>—</td>;
  if (p.median == null) return <td style={{ ...cell, ...small }} colSpan={span}>Too few comparable peers ({p.n}); a median needs {d.rules.median}</td>;
  return (
    <>
      <td style={cell}>{fmt(p.median, r.unit)}<div style={small}>{p.n} peers</div></td>
      <td style={cell}>{p.p25 == null ? <span style={small}>needs {d.rules.quartiles} peers</span> : `${fmt(p.p25, r.unit)} – ${fmt(p.p75, r.unit)}`}</td>
      {d.ranked && <td style={cell}>{r.position ? POSITION[r.position] : <span style={small}>{r.direction === "context" ? "Context" : "—"}</span>}</td>}
    </>
  );
}

function Rows({ title, rows, d }: { title: string; rows: RatioRow[]; d: RatioContext }) {
  const model = d.framework?.type === "business_model", band = d.framework?.type === "industry_band";
  if (!rows.length) return null;
  return (
    <>
      <tr><td colSpan={6} style={{ padding: "14px 0 4px", fontSize: 12, fontWeight: 600, color: "var(--text-secondary)" }}>{title}</td></tr>
      {rows.map((r) => (
        <tr key={r.id}>
          <td style={first}>
            <span title={r.formula} style={{ color: "var(--text-primary)" }}>{r.label}</span>
            {r.provider === "NSE" && r.value != null && <span style={small}> · NSE filing</span>}
            {r.note && <div style={small}>{r.note}</div>}
          </td>
          <td style={cell}>
            {r.value == null ? <span style={small}>{r.reason}</span> : <b style={{ color: "var(--text-primary)" }}>{fmt(r.value, r.unit)}</b>}
            {r.value != null && r.period && r.period !== d.fiscal_year && <div style={small}>{day(r.period)}</div>}
          </td>
          {model && (r.value == null ? <td colSpan={d.ranked ? 3 : 2} style={cell} /> : <PeerCells r={r} d={d} />)}
          {band && <><td style={cell}>{boundText(r.good, r.unit)}</td><td style={cell}>{boundText(r.fair, r.unit)}</td><td style={cell}>{r.band ? BAND[r.band] : <span style={small}>{r.value == null ? "" : "No band"}</span>}</td></>}
        </tr>
      ))}
    </>
  );
}

export function BusinessModelView({ d }: { d: RatioContext }) {
  const [names, setNames] = useState(false);
  const c = d.classification, s = STATUS[c.status], model = d.framework?.type === "business_model", band = d.framework?.type === "industry_band";
  const missing = [...d.first_level, ...d.supporting].filter((r) => r.value == null).length;
  return (
    <div className="card p-5" data-testid="business-model">
      <div className="flex items-center gap-3 flex-wrap mb-1">
        <h2 className="text-base font-bold" style={{ color: "var(--text-primary)" }}>{d.framework?.name ?? "Business model not settled"}</h2>
        <span className="text-xs font-medium" style={{ color: s.tone }}>{s.label}</span>
        {d.secondary && <span style={small}>Also: {d.secondary}</span>}
      </div>
      <p className="text-sm" style={{ color: "var(--text-secondary)" }}>
        {d.framework?.economics ?? "The exchange's industry alone does not show which companies are comparable, so these are the company's own figures without peers."}
      </p>
      <p className="mt-1" style={small}>
        {c.reason}. {d.fiscal_year && <>{d.basis === "CONSOLIDATED" ? "Consolidated" : "Standalone"} figures for the year to {day(d.fiscal_year)}, from Screener unless marked.</>}
        {d.basis_switched && <> Too few peers report on the company's usual basis, so the company and its peers are all shown on this one.</>}
      </p>
      {c.status === "PROVISIONAL" && <p className="mt-2 text-xs" style={{ color: "var(--text-secondary)" }}>The business model comes from the exchange's industry and nobody has confirmed it, so peers are described and no position is given.</p>}
      {c.status === "REVIEW" && d.candidates.length > 0 && <p className="mt-2 text-xs" style={{ color: "var(--text-secondary)" }}>Could be: {d.candidates.map((x) => x.name).join(", ")}.</p>}
      {d.turnover.length > 0 && <p className="mt-1" style={small}>Turnover by activity ({day(d.turnover[0].period)}, company's BRSR filing): {d.turnover.map((t) => `${t.activity} ${t.share}%`).join(" · ")}</p>}
      <div style={{ overflowX: "auto" }}>
        <table className="w-full text-[13px] mt-2" style={{ borderCollapse: "collapse", color: "var(--text-secondary)" }}>
          <thead><tr>
            <th style={{ ...head, textAlign: "left", paddingLeft: 0 }}>Ratio</th><th style={head}>Company</th>
            {model && <><th style={head}>Peer median</th><th style={head}>Middle half of peers</th>{d.ranked && <th style={head}>Position</th>}</>}
            {band && <><th style={head}>Good</th><th style={head}>Fair</th><th style={head}>Reading</th></>}
          </tr></thead>
          <tbody>
            <Rows title={d.framework ? "First to look at" : "Reported figures"} rows={d.first_level} d={d} />
            <Rows title="Supporting" rows={d.supporting} d={d} />
            <Rows title="Valuation, separate from business quality" rows={d.valuation} d={d} />
          </tbody>
        </table>
      </div>
      {!!d.framework?.misleading.length && (
        <div className="mt-4 text-xs" style={{ color: "var(--text-secondary)" }}>
          <b>What can mislead</b>
          {d.framework.misleading.map((m) => <div key={m.measure} className="mt-1">{m.measure}: {m.why}</div>)}
        </div>
      )}
      <p className="mt-4" style={small}>
        {model && <>Compared with {d.peers.count} of {d.peers.same_model} companies with this business model: the ones with {d.basis === "CONSOLIDATED" ? "consolidated" : "standalone"} figures for the same year. {d.peers.approved} of them have an approved business model. </>}
        {band && "The bands come from a reference framework. They are not regulatory limits. "}
        {missing > 0 && `${missing} ${missing === 1 ? "ratio has" : "ratios have"} no figure; nothing stands in for a missing one. `}
        None of this changes a score.
        {model && d.peers.count > 0 && <button className="ml-1 underline" onClick={() => setNames(!names)}>{names ? "Hide the companies" : "Which companies?"}</button>}
      </p>
      {names && <p className="mt-2" style={small}>{d.peers.names.map((p, i) => <Fragment key={p.id}>{i > 0 && " · "}{p.name}</Fragment>)}</p>}
    </div>
  );
}

/** The card, or nothing: an exported report or an unavailable service must not leave an error on the Sector tab. */
export default function BusinessModelCard({ stockId }: { stockId: string | null | undefined }) {
  const [d, setD] = useState<RatioContext | null>(null);
  useEffect(() => {
    if (!stockId) return;
    let live = true;
    setD(null);
    req<RatioContext>(`/ratios/context/${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch(() => {});
    return () => { live = false; };
  }, [stockId]);
  return d ? <BusinessModelView d={d} /> : null;
}
