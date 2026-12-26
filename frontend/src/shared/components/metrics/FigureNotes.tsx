// The records that explain a figure, drawn once for the report and the analysis tabs, which differ only in colours.
// Every number is the backend's; nothing is worked out here.
import type { ReactNode } from "react";
import type { CashFlowIntelligence, CoverageCounts, PlIntelligence, RoceBridge } from "../../../types/intelligence";
import type { ConsistencyAudit, DataQualityDetail, SectorMetric } from "../../../types/analysis";
import { fixed } from "../../lib/display";

export interface NoteLook { text: string; muted: string; line: string; good: string; watch: string; bad: string; keep?: (text: string) => ReactNode }
export const APP_LOOK: NoteLook = { text: "var(--text-primary)", muted: "var(--text-secondary)", line: "var(--border-subtle)", good: "var(--accent-green)", watch: "var(--accent-yellow)", bad: "var(--accent-red)" };

export const inr = (v: number | null | undefined, digits = 0): string =>
  v == null ? "—" : `${v < 0 ? "−" : ""}₹${Math.abs(v).toLocaleString("en-IN", { maximumFractionDigits: digits })} Cr`;
/** For a chart whose heading says "₹ Cr": −₹1,396, never ₹-1396Cr. */
export const inrAxis = (v: number): string => inr(v).replace(" Cr", "");
const pct = (v: number | null | undefined, digits = 1): string => (v == null ? "—" : `${fixed(v, digits)}%`);
const fy = (p: string | null | undefined): string => p === "now" ? "when this report was made" : (p && /^\d{4}-03-31/.test(p) ? `FY${p.slice(2, 4)}` : p ?? "—");
const month = (p: string | null | undefined): string => (p ? new Date(p).toLocaleDateString("en-IN", { month: "long", year: "numeric" }) : "—");

function Row({ l, name, value, strong }: { l: NoteLook; name: string; value: string; strong?: boolean }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "5px 0", borderBottom: `1px solid ${l.line}`, fontSize: 12 }}>
      <span style={{ color: l.muted }}>{name}</span><strong style={{ color: l.text, fontWeight: strong ? 700 : 600, whiteSpace: "nowrap" }}>{value}</strong>
    </div>
  );
}
const Small = ({ l, children }: { l: NoteLook; children: React.ReactNode }) => <p style={{ fontSize: 11.5, color: l.muted, margin: "6px 0 0" }}>{children}</p>;

// ── Core profit share (was "earnings quality index": sales ÷ total income) ──────────────────────────────────────
const SHARE_WORDS: Record<string, string> = { HIGH_QUALITY: "Almost all profit comes from the business", MODERATE_QUALITY: "Mostly from the business", LOW_QUALITY_NON_CORE_DEPENDENT: "A large part does not come from the business" };

export function CoreProfitShare({ eq, l }: { eq: PlIntelligence["earnings_quality"]; l: NoteLook }) {
  const known = eq.eqi != null;
  return (
    <div>
      <Row l={l} strong name="Profit before tax that comes from the business itself" value={known ? `${fixed(eq.eqi! * 100, 0)}%` : "not measured"} />
      {known && <Row l={l} name="Reading" value={SHARE_WORDS[eq.classification ?? ""] ?? (eq.classification ?? "—").replace(/_/g, " ").toLowerCase()} />}
      <Row l={l} name="Operating profit less depreciation and interest" value={inr(eq.core_profit)} />
      <Row l={l} name="Other income (interest, investments, one-off items)" value={inr(eq.other_income)} />
      <Row l={l} name="Profit before tax" value={inr(eq.pbt)} />
      {eq.exceptional_after_tax ? <Row l={l} name="One-off items after tax, inside net profit" value={inr(eq.exceptional_after_tax)} /> : null}
      <Small l={l}>
        {known ? `Share = ${eq.formula ?? "(operating profit − depreciation − interest) ÷ profit before tax"}.${eq.reason ? ` ${eq.reason}.` : ""}` : `Not measured: ${eq.reason ?? "one of its figures is not on file"}.`}
        {" "}It says where the profit comes from. It does not say whether the profit turned into cash: that is in the cash flow section.
      </Small>
    </div>
  );
}

// ── Free cash flow: two definitions, both named ─────────────────────────────────────────────────────────────────
const FCF_STATUS: Record<string, string> = {
  RECONCILED: "Rebuilt from the cash flow statement, and it agrees within rounding.",
  DIFFERENT: "Rebuilt from the cash flow statement it does not agree; Screener's printed figure is the one used.",
  NOT_CHECKED: "Could not be rebuilt: fixed assets bought or sold are not on file.",
  NOT_REPORTED: "Screener gives no figure for this year.",
};
const STEADY: Record<string, string> = {
  INSUFFICIENT_DATA: "needs 3 years of cash flow", CONSISTENT_POSITIVE_FCF: "positive every year", VOLATILE_FCF: "goes up and down", INTERMITTENT_FCF: "positive in some years, negative in others", PERSISTENT_NEGATIVE_FCF: "negative every year",
};

export function FreeCashFlowNote({ fcf, l }: { fcf: CashFlowIntelligence["free_cash_flow"]; l: NoteLook }) {
  const r = fcf.reconciliation;
  if (!r) return <Small l={l}>No free cash flow figure for this year.</Small>;
  const years = fcf.quality?.periods_available;
  const steady = fcf.quality?.classification;
  return (
    <div>
      <Row l={l} strong name={`Free cash flow, as ${r.source ?? "Screener"} reports it${r.period ? ` (${fy(r.period)})` : ""}`} value={inr(r.reported_fcf)} />
      <Row l={l} name="Cash from operations" value={inr(r.cfo)} />
      <Row l={l} name="Less fixed assets bought" value={r.assets_bought == null ? "not on file" : inr(r.assets_bought)} />
      <Row l={l} name="Add fixed assets sold" value={r.assets_sold == null ? "not on file" : inr(r.assets_sold)} />
      <Row l={l} name="Without the assets sold: operations − assets bought" value={inr(r.computed_fcf)} />
      {(["fcf_to_pat", "cfo_to_pat"] as const).map((k) => {
        const x = fcf.ratios?.[k];
        return x ? <Row key={k} l={l} name={x.name} value={x.value_pct != null ? `${pct(x.value_pct)} (${inr(x.numerator)} ÷ ${inr(x.denominator)})` : `not measured: ${x.reason ?? "a figure is missing"}`} /> : null;
      })}
      <Row l={l} name="How steady it is" value={steady ? `${STEADY[steady] ?? steady.replace(/_/g, " ").toLowerCase()}${steady === "INSUFFICIENT_DATA" && years != null ? `, ${years} on file` : ""}` : "—"} />
      <Small l={l}>{r.definition ? `${r.definition}. ` : ""}{FCF_STATUS[r.status ?? ""] ?? ""} Ratios and scores use Screener's figure.</Small>
    </div>
  );
}

/** Said when a good part of the year's cash is other dues going up, which are owed back. */
export function OtherDuesNote({ d, l }: { d: { amount: number; share_of_cfo_pct: number } | null | undefined; l: NoteLook }) {
  return d ? <Small l={l}><b style={{ color: l.text }}>{inr(d.amount)} of the year's operating cash ({fixed(d.share_of_cfo_pct, 0)}%)</b> came from other dues going up, such as customers' advances and costs not yet paid. That money is owed back in goods or cash, so it may not come again.</Small> : null;
}

// ── What management said: one way of writing a target ───────────────────────────────────────────────────────────
/** The figure in the unit its own words give (backend said_amounts.py). A row of an older report has no `target` and is written from its stored unit. */
export function targetText(g: { target?: string | null; guidance_type: string; target_low: number | null; target_high: number | null; target_value: number | null; unit: string | null }): string {
  if (g.target !== undefined) return g.target ?? "";
  if (g.guidance_type !== "quantitative") return "";
  const [a, b] = g.target_low !== null && g.target_high !== null ? [g.target_low, g.target_high] : [g.target_value, g.target_value];
  if (a === null || b === null) return "";
  const n = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const range = a === b ? n(a) : `${n(a)}–${n(b)}`;
  const u = (g.unit ?? "").toLowerCase();
  if (/^(percent|per cent|%)$/.test(u)) return `${range}%`;
  if (/crore|\bcr\b/.test(u)) return `₹${range} Cr`;
  return `${range} ${g.unit ?? ""}`.trim();
}

// ── ROCE beside "EBIT margin × capital turnover" ────────────────────────────────────────────────────────────────
export function RoceNote({ b, l }: { b: RoceBridge | null | undefined; l: NoteLook }) {
  if (!b || Math.abs(b.gap) < 1) return null;
  return (
    <div style={{ marginTop: 10 }}>
      <p style={{ fontSize: 11.5, color: l.text, fontWeight: 600, margin: 0 }}>Why {pct(b.published)} and {pct(b.split)} differ</p>
      <Small l={l}>
        <b style={{ color: l.text }}>ROCE is Screener's {pct(b.published)}</b>{b.profit != null && b.average_capital != null ? `: ${inr(b.profit)} of profit before tax and interest on an average of ${inr(b.average_capital)} of equity and borrowings (${fy(b.period)})` : ""}.
        {b.status === "NOT_REPRODUCED" ? ` This app's own working gives ${pct(b.rebuilt)}, so Screener adjusts something more here.` : ""}
      </Small>
      <Small l={l}>
        <b style={{ color: l.text }}>Margin × turnover gives {pct(b.split)}</b> and is only there to show what drives the return: {inr(b.split_profit)} of operating profit after depreciation, without other income, on {inr(b.split_capital)} at {month(b.split_sheet)}, which also counts other long-term dues. It is not a second ROCE and no score uses it.
      </Small>
    </div>
  );
}

// ── Coverage ────────────────────────────────────────────────────────────────────────────────────────────────────
export function coverageText(c: CoverageCounts): string {
  const have = c.available_metrics ?? Math.round((c.coverage_pct / 100) * c.total_metrics);
  return `${have} of the ${c.total_metrics} figures this section can use are on file`;
}
export function CoverageNote({ c, l }: { c: CoverageCounts; l: NoteLook }) {
  const never = c.not_read_for_anyone ?? [];
  return (
    <div>
      <div style={{ fontSize: 12, color: l.text, marginBottom: 6 }}>{coverageText(c)}</div>
      <div style={{ height: 8, borderRadius: 999, background: l.line }}><div style={{ height: 8, borderRadius: 999, width: `${Math.min(100, Math.max(0, c.coverage_pct))}%`, background: l.good }} /></div>
      {never.length > 0 && <Small l={l}>Not counted, because this app reads them for no company: {never.map((x) => (NEVER[x] ?? x.replace(/_/g, " "))).join(", ")}.</Small>}
    </div>
  );
}
const NEVER: Record<string, string> = {
  ar_aging: "age of receivables", inventory_aging: "age of stock", ap_aging: "age of supplier dues", debt_maturity: "when loans fall due", related_party_loans: "loans to related parties",
  inventory_turnover: "stock turnover", buybacks: "share buybacks", fx_adjustment: "currency effect on cash", credit_sales_dso: "days on credit sales alone",
};

// ── Peers: a place among them, and a word that does not judge a multiple ────────────────────────────────────────
export function rankText(m: Pick<SectorMetric, "sector_rank" | "sector_percentile">): string {
  const r = m.sector_rank;
  if (r) return r.text ?? "—";
  return m.sector_percentile != null ? `${m.sector_percentile} of 100` : "—";
}
export const statusWord = (m: Pick<SectorMetric, "status" | "status_label">): string | undefined => m.status_label ?? m.status;
/** true for a word that places a figure without calling it good or bad */
export const isNeutralWord = (m: Pick<SectorMetric, "status" | "status_label">): boolean => !!m.status_label && m.status_label !== m.status;
export const RANK_NOTE = "Place among the company and its peers that have the figure; 1st is the best. A price multiple has no best side, so it is only called high or low: a low one may stand for slower growth or higher risk. Fewer than three peers give no place.";

// ── Data quality, one question at a time ────────────────────────────────────────────────────────────────────────
export function DataQualityParts({ d, l }: { d: DataQualityDetail; l: NoteLook }) {
  const tone = { GOOD: l.good, PARTLY: l.watch, LOW: l.bad } as const;
  const word = { GOOD: "good", PARTLY: "partly", LOW: "low" } as const;
  return (
    <div>
      {d.parts.map((p) => (
        <div key={p.key} style={{ display: "grid", gridTemplateColumns: "minmax(120px, 28%) 1fr auto", gap: 12, padding: "5px 0", borderBottom: `1px solid ${l.line}`, fontSize: 12 }}>
          <span style={{ color: l.muted }}>{p.label}</span><span style={{ color: l.text }}>{p.said}</span><strong style={{ color: tone[p.level] }}>{word[p.level]}</strong>
        </div>
      ))}
      <Small l={l}>Data quality {d.data_quality ?? "—"} = {d.data_quality_formula}. Confidence {d.confidence ?? "—"} = {d.confidence_formula}. Both only say how far the figures can be relied on; neither changes the score.</Small>
    </div>
  );
}

// ── The report's own cross-check ────────────────────────────────────────────────────────────────────────────────
const notSame = (why: string | null | undefined) => {
  const what = (why ?? "").replace("not the same thing: ", "").replace(/ differ$/, "");
  return what ? `Not the same thing: the ${what.replace(/, (?=[^,]*$)/, " and the ")} ${what.includes(",") ? "differ" : "differs"}` : "";
};

export function ConsistencyNote({ c, l }: { c: ConsistencyAudit; l: NoteLook }) {
  const other = c.rows.filter((r) => (r.groups ?? []).length > 1);
  return (
    <div>
      <p style={{ fontSize: 12, color: l.text, margin: 0 }}>{c.repeated} figures are printed in two places or more. {c.discrepancies === 0 ? "Each has one value everywhere." : `${c.matches} have one value everywhere; ${c.discrepancies === 1 ? "one has" : `${c.discrepancies} have`} two: ${c.different.join(", ")}.`}
        {c.single.length > 0 && ` ${c.single.length} more ${c.single.length === 1 ? "is" : "are"} printed once.`}{other.length > 0 && ` ${other.length} ${other.length === 1 ? "name stands" : "names stand"} for more than one measure, which are not compared with each other:`}</p>
      {other.map((r) => (
        <Small key={r.figure} l={l}><b style={{ color: l.text }}>{r.figure}</b>: {(l.keep ?? String)([...new Set(r.places.map((p) => `${p.shown ? p.shown : `${r.unit.startsWith("₹") ? "₹" : ""}${p.value.toLocaleString("en-IN", { minimumFractionDigits: r.unit === "x" ? 2 : 0, maximumFractionDigits: r.unit === "₹ Cr" ? 0 : 2 })}${r.unit === "%" ? "%" : r.unit === "x" ? "x" : r.unit === "₹ Cr" ? " Cr" : r.unit === "₹" ? "" : ` ${r.unit}`}`}${p.period ? ` (${fy(p.period)}${p.formula ? `, ${p.formula}` : ""})` : ""}`))].join(" · "))}. {notSame(r.why)}.</Small>
      ))}
    </div>
  );
}
