// Research cards shared by the Editorial Report and the analysis tabs (Mindful gaps, 15 Nov 2026).
// Data: GET /api/bie/{symbol}/research-context (backend app/reporting/research_context.py, research_more.py,
// governance.py). Each card is written once; `variant` only changes the frame, so the screen and the PDF agree.
import { createContext, useContext, useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { scrollStop } from "../../../daylight/scrollStop";
import { api } from "../../../api";
import type { ResearchContext, SalesMarginPoint } from "../../../types";
import type { StatedValue } from "../../../types/research";
import { inr } from "../../../shared/components/metrics/FigureNotes";
import { ordinal } from "../words";
import { Sep, keep, ranges } from "../report/parts";
import { fixed } from "../../../shared/lib/display";

export type Variant = "editorial" | "app" | "panel";   // panel (R2): the chart's narrow Research panel
const VariantCtx = createContext<Variant>("app");

export type Provenance = "reported" | "calculated" | "benchmark" | "ai" | "third_party" | "unavailable";
const PROV_LABEL: Record<Provenance, string> = {
  reported: "Reported", calculated: "Calculated", benchmark: "Benchmark", ai: "Platform AI", third_party: "Third-party", unavailable: "Unavailable",
};
const PROV_COLOR: Record<Provenance, string> = {
  reported: "#286d5d", calculated: "#426982", benchmark: "var(--er-gold-ink, #795b1d)", ai: "#6b382d", third_party: "#5b4a8a", unavailable: "#8d9994",
};
const PROV_BG: Record<Provenance, string> = {
  reported: "#dceee7", calculated: "#e4edf3", benchmark: "#f6ecd4", ai: "#f8e4dd", third_party: "#ebe6f5", unavailable: "#eceae2",
};

export function Tag({ kind }: { kind: Provenance }) {
  if (useContext(VariantCtx) === "editorial") return <span className={`er-prov er-prov-${kind}`}>{PROV_LABEL[kind]}</span>;
  return (
    <span style={{
      display: "inline-flex", alignItems: "center", borderRadius: 999, padding: "2px 8px",
      fontSize: "var(--tag-size, 9px)", fontWeight: 800, letterSpacing: ".04em", textTransform: "uppercase",
      color: PROV_COLOR[kind], background: PROV_BG[kind], marginLeft: 6, whiteSpace: "nowrap",
    }}>{PROV_LABEL[kind]}</span>
  );
}

const MUTED = "var(--er-muted, var(--text-secondary))";
const STRONG = "var(--er-deep, var(--text-primary))";
export const rupee = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`);
export const pct = (v: number | null | undefined, digits = 1) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fixed(v, digits)}%`);
const plain = (v: number | null | undefined, digits = 1, unit = "%") => (v == null ? "—" : `${fixed(v, digits)}${unit}`);

export function VariantProvider({ variant, children }: { variant: Variant; children: ReactNode }) {
  return <VariantCtx.Provider value={variant}>{children}</VariantCtx.Provider>;
}

function Box({ title, sub, tag, children, wide }: { title: string; sub?: ReactNode; tag?: Provenance; children: ReactNode; wide?: boolean | "report" }) {
  const v = useContext(VariantCtx);
  if (v === "editorial") {
    return (
      <div className={wide ? "er-card er-span" : "er-card"} style={wide ? { gridColumn: "1 / -1" } : undefined}>
        <div className="er-chart-title"><div><h3>{title}</h3><p>{sub} {tag && <Tag kind={tag} />}</p></div></div>
        {children}
      </div>
    );
  }
  if (v === "panel") {
    return (
      <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }}>
        <h3 className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>{title}</h3>
        <p className="text-[11px] mb-2" style={{ color: "var(--text-muted)" }}>{sub} {tag && <Tag kind={tag} />}</p>
        <div className="text-xs overflow-x-auto" ref={scrollStop} style={{ color: "var(--text-secondary)" }}>{children}</div>
      </div>
    );
  }
  return (
    <div className={`card p-5 ${wide === true ? "lg:col-span-2" : ""}`}>
      <h3 className="text-sm font-bold" style={{ color: "var(--text-primary)" }}>{title}</h3>
      <p className="text-xs mb-3" style={{ color: "var(--text-muted)" }}>{sub} {tag && <Tag kind={tag} />}</p>
      <div className="text-sm" style={{ color: "var(--text-secondary)" }}>{children}</div>
    </div>
  );
}

export function Grid({ children }: { children: ReactNode }) {
  const v = useContext(VariantCtx);
  return <div className={v === "editorial" ? "er-cols" : v === "panel" ? "grid grid-cols-1 gap-3" : "grid grid-cols-1 lg:grid-cols-2 gap-4"} style={v === "editorial" ? { marginTop: 16 } : undefined}>{children}</div>;
}

function Stat({ label, value }: { label: string; value: ReactNode }) {
  const v = useContext(VariantCtx);
  if (v === "editorial") return <div className="er-mini-stat"><span>{label}</span><strong>{value}</strong></div>;
  return (
    <div className="flex justify-between gap-3 py-1.5 text-xs" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
      <span style={{ color: "var(--text-muted)" }}>{label}</span><strong className="text-right" style={{ color: "var(--text-primary)" }}>{value}</strong>
    </div>
  );
}

function Table({ head, rows, right = [], name }: { head: string[]; rows: ReactNode[][]; right?: number[]; name?: string }) {
  const v = useContext(VariantCtx);
  const th = (i: number) => (v === "editorial" ? (right.includes(i) ? "er-right" : undefined) : `py-1.5 pr-2 font-semibold ${right.includes(i) ? "text-right" : "text-left"}`);
  const td = (i: number) => (v === "editorial" ? (right.includes(i) ? "er-right" : undefined) : `py-1.5 pr-2 ${right.includes(i) ? "text-right" : ""}`);
  return (
    <table className={v === "app" ? "w-full text-xs" : v === "editorial" ? name : undefined}>
      <thead><tr style={v === "app" ? { color: "var(--text-muted)", borderBottom: "1px solid var(--border-subtle)" } : undefined}>{head.map((h, i) => <th key={h} className={th(i)}>{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, j) => (
        <tr key={j} style={v === "app" ? { borderBottom: "1px solid var(--border-subtle)", color: "var(--text-primary)" } : undefined}>
          {r.map((c, i) => <td key={i} className={td(i)}>{v === "editorial" ? keep(c) : c}</td>)}
        </tr>))}</tbody>
    </table>
  );
}

function Note({ children }: { children: ReactNode }) {
  return <p style={{ fontSize: 11.5, marginTop: 8, color: MUTED }}>{useContext(VariantCtx) === "editorial" ? keep(children) : children}</p>;
}

function Bullets({ items }: { items: ReactNode[] }) {
  const report = useContext(VariantCtx) === "editorial";
  return <ul className={report ? "er-points" : undefined} style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: MUTED }}>{items.map((x, i) => <li key={i} style={{ marginBottom: 4 }}>{report ? keep(x) : x}</li>)}</ul>;
}

/** What happened on a day. In the report the dates stand in a column of their own, however long the text beside them; elsewhere it is one line. */
function Dated({ items }: { items: { date: string; what?: string; text: ReactNode }[] }) {
  const report = useContext(VariantCtx) === "editorial";
  if (!report) return <Bullets items={items.map((x) => x.what ? <><strong style={{ color: STRONG }}>{x.date} · {x.what}</strong>: {x.text}</> : <><strong style={{ color: STRONG }}>{x.date}</strong> · {x.text}</>)} />;
  return (
    <ul className="er-dated" style={{ margin: 0, fontSize: 12, color: MUTED }}>
      {items.map((x, i) => <li key={i}><strong className="er-date">{x.date}<Sep> · </Sep></strong><span>{x.what && <strong style={{ color: STRONG }}>{x.what}</strong>}{x.what ? ": " : ""}{keep(x.text)}</span></li>)}
    </ul>
  );
}

// "subsidiary" → "subsidiaries", "joint venture" → "joint ventures", "holding" stays as it is for one
function plural(word: string, n: number): string {
  if (n === 1) return word;
  if (word.endsWith("y")) return `${word.slice(0, -1)}ies`;
  return word.endsWith("s") ? word : `${word}s`;
}

const Empty = ({ children }: { children: ReactNode }) => <p style={{ fontSize: 12, color: MUTED }}>{children}</p>;

// ── data hook for the tabs ──────────────────────────────────────────────────────────────────────────────────────
const _ctxCache = new Map<string, Promise<ResearchContext>>();
const _smCache = new Map<string, Promise<SalesMarginPoint[]>>();

export function useResearch(stockId: string, readOnly = false): { ctx: ResearchContext | null; salesMargins: SalesMarginPoint[]; loading: boolean } {
  const [ctx, setCtx] = useState<ResearchContext | null>(null);
  const [sm, setSm] = useState<SalesMarginPoint[]>([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let off = false;
    const symbol = stockId.split(":").pop() || stockId;
    const key = readOnly ? `${symbol}:read` : symbol;
    if (!_ctxCache.has(key)) _ctxCache.set(key, api.researchContext(symbol, readOnly));
    if (!_smCache.has(stockId)) _smCache.set(stockId, api.getHistoryCharts(stockId).then((d) => d.sales_and_margins || []).catch(() => []));
    setCtx(null); setLoading(true);
    _ctxCache.get(key)!.then((d) => { if (!off) setCtx(d); }).catch(() => { _ctxCache.delete(key); }).finally(() => { if (!off) setLoading(false); });
    _smCache.get(stockId)!.then((d) => { if (!off) setSm(d); });
    return () => { off = true; };
  }, [stockId, readOnly]);
  return { ctx, salesMargins: sm, loading };
}

// ── A. Industry drivers and market context ──────────────────────────────────────────────────────────────────────
/** A company's own figure with its unit as people write it: filings say "INR Cr", "crs", "₹ in billion", "units". */
export function measured(value: number, unit?: string | null): string {
  const v = value.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const u = (unit ?? "").trim();
  const rupees = /^(?:(?:₹|rs\.?|inr)(?:\s+in)?\s*)?(cr|crs|crores?|bn|billions?|mn|millions?|lakhs?)(?:\s+inr)?$/i.exec(u);
  if (rupees && (/₹|rs|inr/i.test(u) || /^cr/i.test(u))) return `₹${v} ${/^cr/i.test(rupees[1]) ? "Cr" : rupees[1].toLowerCase().replace("billion", "bn").replace("million", "mn")}`;
  if (/^(inr|₹|rs\.?)$/i.test(u)) return `₹${v}`;
  if (u === "%" || u === "x") return `${v}${u}`;
  return !u || /^(units?|count|nos?\.?|number)$/i.test(u) ? v : `${v} ${u}`;
}

export function IndustryCard({ ctx }: { ctx: ResearchContext | null }) {
  const ind = ctx?.industry;
  if (!ind) return null;
  const vol = ind.volumes;
  const out = ind.output;
  return (
    <Box title="Industry drivers" sub={`How revenue is built for ${ind.framework.for === "General" ? "this business" : ind.framework.for}, and the latest official and company figures for each driver`} tag="reported" wide>
      <p style={{ fontSize: 12, marginTop: 0 }}><strong style={{ color: STRONG }}>{ind.framework.formula}</strong></p>
      <Table head={["Driver", "Moves"]} rows={ind.framework.drivers.map((d) => [d.name, d.affects])} />
      <Note>Which line each driver moves is a fixed rule on its wording (prices and plant use: revenue and margin; costs: margin; volumes: revenue; what is tied up or owed: cash and debt). <Tag kind="calculated" /></Note>
      {vol && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>{vol.sector}: official volumes, {vol.period.slice(0, 7)}</h4>
        <Table head={["Series", ...vol.months.slice(-4)]} right={[1, 2, 3, 4]}
          rows={vol.trend.map((t) => [t.heading, ...t.values.slice(-4).map((x) => (x == null ? "—" : t.unit === "ratio" ? `${fixed(x * 100, 1)}%` : x.toLocaleString("en-IN", { maximumFractionDigits: 1 })))])} />
      </>)}
      {out && (out.years.length > 0 || out.core.length > 0) && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>Industrial production{out.group ? `: ${out.group}` : ""} (MoSPI)</h4>
        {out.years.length > 0 && <Table head={["Year", "Index", "Growth"]} right={[1, 2]}
          rows={out.years.slice(-4).map((y) => [y.label, fixed(y.index, 1) ?? "—", y.growth != null ? pct(y.growth * 100) : "—"])} />}
        {out.core.map((c) => <Note key={c.name}>{c.name}: {c.annual ? `${c.annual.label} ${pct(c.annual.growth * 100)}` : ""}{c.ytd ? ` · ${c.ytd.label} ${pct(c.ytd.growth * 100)}` : ""}</Note>)}
      </>)}
      {!vol && !out && <Note>No official volume or production series is published for this industry in the sources the app reads.</Note>}
      {ind.company_measures.length > 0 && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>The company's own operating figures</h4>
        <Table head={["Measure", "Period", "Value", "A year earlier"]} right={[2, 3]}
          rows={ind.company_measures.map((m) => [m.label, m.period, m.value != null ? measured(m.value, m.unit) : "—", m.year_ago != null ? measured(m.year_ago, m.unit) : "—"])} />
      </>)}
      {ind.management_says.length > 0 && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>What management has said</h4>
        <Bullets items={ind.management_says.map((m) => <><strong style={{ color: STRONG }}>{m.topic}</strong>: {m.text.length > 260 ? `${m.text.slice(0, 260)}…` : m.text} <em>({m.source})</em></>)} />
        <Note>Management's words, quoted from its own filings; not a forecast by this app. <Tag kind="reported" /></Note>
      </>)}
    </Box>
  );
}

export function MacroCard({ ctx }: { ctx: ResearchContext | null }) {
  const m = ctx?.macro;
  if (!m || (m.series.length === 0 && !m.fpi_flow)) return null;
  const f = (r: { unit: string }, v: number) => `${r.unit === "₹" || r.unit === "$" ? r.unit : ""}${v.toLocaleString("en-IN", { maximumFractionDigits: 2 })}${r.unit.startsWith("%") ? "%" : ""}`;
  return (
    <Box title={`Market context for ${m.sector || "this sector"}`} sub="From the Market & Macro page · only the series that bear on this sector" tag="third_party" wide>
      <p style={{ fontSize: 12, marginTop: 0 }}>Why these series: {m.why}</p>
      {m.series.length > 0 && <Table head={["Series", "Latest", "A year earlier", "Source"]} right={[1, 2]}
        rows={m.series.map((r) => [`${r.label}${r.unit.includes("yoy") ? " (yoy)" : ""}`, <>{f(r, r.value)} <span style={{ whiteSpace: "nowrap" }}>· {r.date}</span></>,
          r.year_ago != null ? <>{f(r, r.year_ago)} <span style={{ whiteSpace: "nowrap" }}>· {r.year_ago_date}</span></> : "—", <span style={{ fontSize: 11, color: MUTED }}>{r.source}</span>])} />}
      {m.fpi_flow && <Note>Foreign portfolio investors in {m.fpi_flow.sector}: net {inr(m.fpi_flow.net_cr)} over the last {m.fpi_flow.fortnights} fortnights to {m.fpi_flow.period_end}{m.fpi_flow.net_pct_of_holding != null ? ` (${String(m.fpi_flow.net_pct_of_holding).replace("-", "−")}% of the ${inr(m.fpi_flow.held_cr)} they hold there now; rank ${m.fpi_flow.rank} of ${m.fpi_flow.of} sectors)` : ""}. Source: NSDL.</Note>}
    </Box>
  );
}

// ── B. Value chain ──────────────────────────────────────────────────────────────────────────────────────────────
export function ValueChainCard({ ctx }: { ctx: ResearchContext | null }) {
  const vc = ctx?.value_chain;
  if (vc === undefined) return null;
  if (!vc) {
    return <Box title="Value chain" sub="BRSR filing on NSE" tag="unavailable">
      <Empty>No business responsibility (BRSR) filing on record. SEBI requires one from the 1,000 largest listed companies.</Empty></Box>;
  }
  const col = (title: string, body: ReactNode) => (
    <div className="vc-col" style={{ flex: "1 1 200px", border: "1px solid var(--er-line, var(--border-subtle))", borderRadius: 10, padding: 10 }}>
      <div style={{ fontSize: 10.5, fontWeight: 800, letterSpacing: ".05em", textTransform: "uppercase", color: "var(--er-gold-ink, #795b1d)", marginBottom: 6 }}>{title}</div>
      <div style={{ fontSize: 12, color: MUTED }}>{body}</div>
    </div>
  );
  if (vc.described === false) {
    // only the annual report's list of group companies is on file: no empty "Buys / Makes / Sells" boxes
    return (
      <Box title="Group companies" sub={`From ${vc.source}. The company files no business responsibility report, so what it buys, makes and sells is not on file in that form`} tag="reported">
        {Object.entries(vc.group).map(([k, g]) => <Note key={k}><strong style={{ color: STRONG }}>{g.count} {plural(k.toLowerCase(), g.count)}</strong>: {g.names.join(", ")}{g.count > g.names.length ? ` and ${g.count - g.names.length} more` : ""}.</Note>)}
      </Box>
    );
  }
  const arrow = <div style={{ alignSelf: "center", fontSize: 18, color: MUTED }}>→</div>;
  const fp = Object.entries(vc.footprint).filter(([, n]) => n);
  // the report gives each box the width its text needs, so that the three end at about the same height
  const made = [...vc.sells.activities, ...vc.sells.products].slice(0, 4).reduce((n, a) => n + Math.min(110, a.name.length) + 32, 20 * fp.length);
  const makes = Math.min(2.1, Math.max(1.1, (3.3 * made) / (made + (vc.customers.text?.length ?? 0) + 110)));
  return (
    <Box title="Value chain" sub={`What the company buys, makes and sells, and to whom · ${vc.source}${vc.period ? `, FY${vc.period.slice(2, 4)}` : ""}`} tag="reported" wide>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "stretch", "--vc-makes": fixed(makes, 2), "--vc-sells": fixed(3.3 - makes, 2) } as CSSProperties}>
        {col("Buys", <>
          {vc.buying.trading_house_pct != null && <div>{vc.buying.trading_house_pct}% of purchases through trading houses{vc.buying.trading_houses ? ` (${vc.buying.trading_houses})` : ""}{vc.buying.top10_trading_pct ? `; top ten ${vc.buying.top10_trading_pct}% of that` : ""}</div>}
          {vc.buying.related_purchases_pct != null && <div>{vc.buying.related_purchases_pct}% of purchases from related parties</div>}
          {vc.buying.trading_house_pct == null && vc.buying.related_purchases_pct == null && <div>Not disclosed</div>}
        </>)}
        {arrow}
        {col("Makes and operates", <>
          {[...vc.sells.activities, ...vc.sells.products].slice(0, 4).map((a) => <div key={a.name}>{a.name.length > 110 ? `${a.name.slice(0, 110)}…` : a.name} · {a.share}% of turnover</div>)}
          {fp.length > 0 && <div style={{ marginTop: 4 }}>{fp.map(([k, n]) => `${k}: ${n}`).join(" · ")}</div>}
        </>)}
        {arrow}
        {col("Sells to", <>
          {vc.customers.text && <div>{vc.customers.text}</div>}
          <div style={{ marginTop: 4 }}>{[vc.customers.states != null ? `${vc.customers.states} states` : null, vc.customers.countries != null ? `${vc.customers.countries} countries` : null,
            vc.customers.exports_pct != null ? `exports ${vc.customers.exports_pct}% of turnover` : null].filter(Boolean).join(" · ")}</div>
          {vc.selling.dealer_sales_pct ? <div>{vc.selling.dealer_sales_pct}% of sales through dealers{vc.selling.dealers ? ` (${vc.selling.dealers.toLocaleString("en-IN")})` : ""}{vc.selling.top10_dealers_pct ? `; top ten ${vc.selling.top10_dealers_pct}% of that` : ""}</div> : null}
          {vc.selling.related_sales_pct != null && <div>{vc.selling.related_sales_pct}% of sales to related parties</div>}
        </>)}
      </div>
      {Object.keys(vc.group).length > 0 && (
        <Note>Group: {Object.entries(vc.group).map(([k, g]) => `${g.count} ${plural(k.toLowerCase(), g.count)}`).join(" · ")}
          {(vc.group["Joint Venture"]?.names.length ?? 0) > 0 ? `. Joint ventures include ${vc.group["Joint Venture"].names.slice(0, 3).join(", ")}.` : "."}</Note>
      )}
    </Box>
  );
}

// ── B2. What the company itself states about its sales, and what it may still have to pay ─────────────────────────
const statedValue = (v: StatedValue, unit: string | null) => `${v.about ? "about " : ""}${unit === "INR crore" ? `₹${v.value.toLocaleString("en-IN")} Cr` : `${v.value}%`}`;

export function StatedFiguresCard({ ctx }: { ctx: ResearchContext | null }) {
  const s = ctx?.stated;
  if (!s || (!s.rows.length && !s.contingent && !s.no_large_customer)) return null;
  const cell = (v: StatedValue | null, unit: string | null) => v == null ? "—" : (
    <span><strong style={{ color: STRONG }}>{statedValue(v, unit)}</strong>{v.period ? ` · ${v.period}` : ""}{v.year_before != null ? ` (a year before ${unit === "INR crore" ? `₹${v.year_before.toLocaleString("en-IN")} Cr` : `${v.year_before}%`})` : ""}
      <span style={{ display: "block", fontSize: 10.5, color: MUTED }}>{v.source}{v.company_alone ? " · the parent company alone" : ""}</span></span>
  );
  return (
    <Box title="What the company states about its sales" sub="Read from its annual report, presentations, press releases and calls, with the place of each" tag="reported" wide>
      {s.rows.length > 0 && <Table head={["Measure", "Last full year", "Newer"]} rows={s.rows.map((r) => [r.label, cell(r.year, r.unit), cell(r.latest, r.unit)])} />}
      {s.no_large_customer && <Note>"{s.no_large_customer.words}" ({s.no_large_customer.source})</Note>}
      {s.contingent && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>What it may have to pay, not in its debts (contingent liabilities{s.contingent.as_of ? `, ${s.contingent.as_of}` : ""})</h4>
        <Table head={["Item", "₹ Cr", "A year before"]} right={[1, 2]} rows={s.contingent.rows.map((r) => [r.label, r.now.toLocaleString("en-IN"), r.before == null ? "—" : r.before.toLocaleString("en-IN")])} />
        <Note>{s.contingent.group_accounts ? "Group accounts" : "The parent company's accounts"}{s.contingent.page ? `, page ${s.contingent.page} of the annual report` : ""}. These are claims and guarantees, not amounts owed today.</Note>
      </>)}
    </Box>
  );
}

// ── C. Segments ─────────────────────────────────────────────────────────────────────────────────────────────────
export function SegmentsCard({ ctx }: { ctx: ResearchContext | null }) {
  const deep = ctx?.deep;
  const segs = deep?.segments ?? [];
  if (!deep) return null;
  if (!deep.deep_report) {
    return <Box title="Segments" sub="NSE results XBRL (Ind-AS 108)" tag="unavailable">
      <Empty>The deep report that reads segment results from the filings {deep.deep_report_status === "started" || deep.deep_report_status === "already running" ? "is being built now; segments appear when it finishes." : deep.deep_report_status === "failed" ? "could not be read when this report was made. Open or download the report again." : "has not been built for this company yet."}</Empty></Box>;
  }
  if (segs.length <= 1) {
    return <Box title="Segments" sub="NSE results XBRL (Ind-AS 108)" tag="reported"><Empty>{segs.length === 1 ? `A single reportable segment: ${segs[0].name}.` : "No segment table in the filings read."}</Empty></Box>;
  }
  const byGrowthAdd = [...segs].filter((s) => s.growth != null && s.revenue != null)
    .map((s) => ({ name: s.name, add: (s.revenue as number) - (s.revenue as number) / (1 + (s.growth as number)) }))
    .sort((a, b) => b.add - a.add);
  const totalAdd = byGrowthAdd.reduce((a, b) => a + b.add, 0);
  const topProfit = [...segs].filter((s) => s.result_share != null).sort((a, b) => (b.result_share as number) - (a.result_share as number))[0];
  return (
    <Box title="Segments" sub={`Latest year${deep.segments_period ? ` (${deep.segments_period})` : ""} · ₹ Cr · NSE results XBRL (Ind-AS 108)`} tag="reported" wide>
      <Table head={["Segment", "Revenue", "Share", "Growth", "PBIT margin", "Profit share", "PBIT / assets"]} right={[1, 2, 3, 4, 5, 6]}
        rows={segs.map((s) => [s.name, rupee(s.revenue), s.revenue_share != null ? `${fixed(s.revenue_share * 100, 0)}%` : "—",
          s.growth != null ? pct(s.growth * 100) : "—", s.margin != null ? `${fixed(s.margin * 100, 1)}%` : "—",
          s.result_share != null ? `${fixed(s.result_share * 100, 0)}%` : "—", s.result != null && s.assets ? `${fixed(s.result / s.assets * 100, 1)}%` : "—"])} />
      <SegmentShareBars segs={segs} />
      {totalAdd > 0 && byGrowthAdd[0] && <Note>Drives growth: <strong style={{ color: STRONG }}>{byGrowthAdd[0].name}</strong> added {fixed(byGrowthAdd[0].add / totalAdd * 100, 0)}% of the year's revenue increase. <Tag kind="calculated" /></Note>}
      {topProfit && <Note>Drives profit: <strong style={{ color: STRONG }}>{topProfit.name}</strong> earns {fixed((topProfit.result_share as number) * 100, 0)}% of segment profit.</Note>}
    </Box>
  );
}

/** R2: each segment's share of revenue, of segment profit (PBIT) and of segment assets, side by side, so a segment
 *  that earns more or less than its size, or uses more capital, stands out. Screens only (the PDF keeps the table). */
function SegmentShareBars({ segs }: { segs: NonNullable<NonNullable<ResearchContext["deep"]>["segments"]> }) {
  const v = useContext(VariantCtx);
  if (v === "editorial") return null;
  const assetTotal = segs.reduce((a, s) => a + (s.assets ?? 0), 0);
  const bars: [string, (s: (typeof segs)[number]) => number | null, string][] = [
    ["Revenue", (s) => s.revenue_share, "var(--accent-sky)"],
    ["Profit", (s) => s.result_share, "var(--accent-green)"],
    ["Assets", (s) => (assetTotal > 0 && s.assets ? s.assets / assetTotal : null), "var(--accent-gold)"],
  ];
  return (
    <div className="mt-3 space-y-1.5" aria-label="Share of revenue, profit and assets by segment">
      {segs.map((s) => (
        <div key={s.name} className="grid items-center gap-2" style={{ gridTemplateColumns: "minmax(0, 9rem) 1fr" }}>
          <span className="truncate text-[11px]" title={s.name}>{s.name}</span>
          <div className="space-y-0.5">{bars.map(([label, get, color]) => {
            const x = get(s);
            return <div key={label} className="flex items-center gap-1.5" title={`${label}: ${x == null ? "not filed" : `${fixed(x * 100, 1)}%`}`}>
              <div style={{ height: 5, width: `${x == null ? 0 : Math.max(1, x * 100)}%`, maxWidth: "85%", background: color, borderRadius: 2 }} />
              <span className="num text-[10px]" style={{ color: "var(--text-dim)" }}>{x == null ? "—" : `${fixed(x * 100, 0)}%`}</span>
            </div>;
          })}</div>
        </div>
      ))}
      <p className="text-[10.5px]" style={{ color: "var(--text-dim)" }}>Bars per segment: <span style={{ color: "var(--accent-sky)" }}>revenue</span> · <span style={{ color: "var(--accent-green)" }}>profit (PBIT)</span> · <span style={{ color: "var(--accent-gold)" }}>assets</span> share. A dash means the filing has no figure.</p>
    </div>
  );
}

// ── D. Acquisitions, goodwill, organic growth, cyclicality ──────────────────────────────────────────────────────
/** `part`: the printed report puts the figures beside another card and the list of deals under both, across the page. */
export function AcquisitionsCard({ ctx, part }: { ctx: ResearchContext | null; part?: "figures" | "across" | "deals" }) {
  if (!ctx) return null;
  const gw = ctx.goodwill ?? [];
  const deals = ctx.deals ?? [];
  const list = deals.length > 0 && (<>
    <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>Deals filed with NSE, last five years</h4>
    <Dated items={deals.slice(0, 6).map((d) => ({ date: d.date, what: d.kind, text: d.text }))} />
  </>);
  if (part === "deals") return list ? <div className="er-card er-deals">{list}</div> : null;
  const gm = ctx.growth_mix;
  const mix = gm && (<>
        <Stat label={`Revenue growth, FY${gm.year.slice(2, 4)}`} value={pct(gm.growth_pct)} />
        <Stat label="From acquisitions (deals on NSE's acquisition feed)" value={`${pct(gm.acquired_pct)}${gm.acquired_cr ? ` · ${rupee(gm.acquired_cr)} Cr` : ""}`} />
        <Stat label="Organic" value={pct(gm.organic_pct)} />
        {gm.goodwill_change_cr != null && <Stat label="Change in goodwill in the year" value={`${rupee(gm.goodwill_change_cr)} Cr`} />}
        {gm.signal && <p style={{ fontSize: 12, marginTop: 6, color: "var(--er-gold-ink, #795b1d)" }}>{gm.signal}</p>}
        {gm.deals.length > 0 && <Bullets items={gm.deals.map((d) => `${d.date}: ${d.what}${d.turnover_cr != null ? ` · target turnover ${rupee(d.turnover_cr)} Cr${d.turnover_fy ? ` (FY${String(d.turnover_fy).slice(2)})` : ""}` : " · turnover not stated"}`)} />}
        <Note>{gm.method} <Tag kind="calculated" /></Note>
      </>);
  const goodwill = gw.length ? (() => { const g = gw[gw.length - 1]; return (<>
        <Stat label={`Goodwill (${g.period})`} value={`${rupee(g.goodwill_cr)} Cr`} />
        <Stat label="Other intangible assets" value={`${rupee(g.intangibles_cr)} Cr`} />
        <Stat label="Goodwill + intangibles, % of equity" value={g.pct_of_equity != null ? `${g.pct_of_equity}%` : "—"} />
        <Stat label="Goodwill, % of total assets" value={g.goodwill_pct_of_assets != null ? `${g.goodwill_pct_of_assets}%` : "—"} />
        <Note>Goodwill by period: {gw.map((x) => `${x.period.slice(0, 7)} ${rupee(x.goodwill_cr)}`).join(" · ")} Cr. Goodwill is tested for impairment each year; a large share of equity is the exposure, not a forecast of a write-down.</Note>
      </>); })() : <Empty>No goodwill figures on file from NSE filings.</Empty>;
  const across = part === "across";
  return (
    <Box title="Acquisitions, goodwill and organic growth" sub="Consolidated · NSE results XBRL and NSE filings" tag="reported" wide={across}>
      {across ? (mix ? <div className="er-pairing"><div>{mix}</div><div>{goodwill}</div></div> : <div className="er-facts">{goodwill}</div>) : <>{mix}{goodwill}</>}
      {!part && list}
    </Box>
  );
}

// `lender`: a lender's operating profit is after interest and provisions, so the margin read is net margin
export function cyclicality(points: SalesMarginPoint[], lender = false) {
  const s = points.filter((p) => p.sales != null);
  if (s.length < 6) return null;
  const growth = s.slice(1).map((p, i) => ((p.sales as number) / (s[i].sales as number) - 1) * 100).filter((g) => Number.isFinite(g));
  const fell = growth.filter((g) => g < 0).length;
  const mean = growth.reduce((a, b) => a + b, 0) / growth.length;
  const swing = Math.sqrt(growth.reduce((a, g) => a + (g - mean) ** 2, 0) / growth.length);
  const opm = s.map((p) => (lender ? p.npm : p.opm)).filter((x): x is number => x != null);
  const np = s.map((p) => p.net_profit).filter((x): x is number => x != null);
  const profitDrops = np.slice(1).filter((p, i) => np[i] > 0 && p / np[i] - 1 < -0.1).length;
  const latest = opm.at(-1) ?? null;
  const position = latest != null && opm.length ? Math.round(opm.filter((x) => x < latest).length / opm.length * 100) : null;
  const label = fell >= 3 || swing > 20 ? "Cyclical" : fell >= 1 || swing > 10 ? "Moderately cyclical" : "Steady";
  return { years: s.length, fell, swing, opmMin: opm.length ? Math.min(...opm) : null, opmMax: opm.length ? Math.max(...opm) : null, latest, position, profitDrops, label };
}

export function CyclicalityCard({ ctx, salesMargins, lender }: { ctx: ResearchContext | null; salesMargins: SalesMarginPoint[]; lender: boolean }) {
  const cyc = cyclicality(salesMargins, lender);
  const cs = ctx?.cycle;
  return (
    <Box title="How cyclical the business is" sub={cyc ? `${cyc.years} years of reported sales and margins` : "Reported sales and margins"} tag="calculated">
      {cyc ? (<>
        <h3 style={{ fontSize: 15, margin: "0 0 6px", color: STRONG }}>{cyc.label}</h3>
        <Stat label="Years revenue fell" value={`${cyc.fell} of ${cyc.years - 1}`} />
        <Stat label="Year-to-year growth swing (std. dev.)" value={`±${fixed(cyc.swing, 1)} pts`} />
        <Stat label={lender ? "Net margin range" : "Operating margin range"} value={`${fixed(cyc.opmMin, 0)}% – ${fixed(cyc.opmMax, 0)}%`} />
        <Stat label="Latest margin within that range" value={`${fixed(cyc.latest, 1)}% · ${cyc.position != null ? ordinal(cyc.position) : "—"} percentile`} />
        <Stat label="Years profit fell more than 10%" value={cyc.profitDrops} />
      </>) : <Empty>Fewer than six years of history on record.</Empty>}
      {cs && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>Sensitivity to the economy: {cs.label.toLowerCase()}</h4>
        <Stat label={`Revenue growth per point of GDP growth (FY${String(cs.from).slice(2)}–FY${String(cs.to).slice(2)})`} value={cs.slope != null ? `${fixed(cs.slope, 2)} pts` : "—"} />
        <Stat label="Correlation with GDP growth" value={fixed(cs.correlation, 2) ?? "—"} />
        <Note>{cs.method}</Note>
      </>)}
    </Box>
  );
}

// ── E. Management, governance and ownership ─────────────────────────────────────────────────────────────────────
export function ManagementCard({ ctx }: { ctx: ResearchContext | null }) {
  const g = ctx?.governance;
  if (g === undefined) return null;
  const b = g?.board;
  const lead = (b?.directors ?? []).filter((d) => d.positions.some((p) => /chair|ceo|md|managing|executive director/i.test(p) && !/non-executive/i.test(p)) || d.positions.some((p) => /chair/i.test(p)));
  const rest = (b?.directors ?? []).filter((d) => !lead.includes(d));
  const independent = rest.filter((d) => d.positions.some((p) => /independent/i.test(p) && !/non independent/i.test(p))).length;
  return (
    <Box title="Management and governance" sub={b ? `Board as filed with NSE for the quarter to ${b.period} (${b.feed})` : "NSE governance filings"} tag={b ? "reported" : "unavailable"} wide>
      {b ? (<>
        <Table head={["Name", "Role on the board"]} rows={lead.map((d) => [d.name, d.positions.join(" · ") + (d.left ? ` (left on ${d.left})` : "")])} />
        <Note>Plus {rest.length} other director{rest.length === 1 ? "" : "s"}, {independent} of them independent: {rest.map((d) => d.name.replace(/^(Mr|Mrs|Ms|Dr)\.? /, "") + (d.left ? ` (left on ${d.left})` : "")).join(", ")}.
          {(b.unnamed_departures ?? []).length > 0 && ` NSE also has a departure announced on ${b.unnamed_departures!.join(" and ")} that does not name the person.`}</Note>
      </>) : <Empty>No governance filing could be read from NSE for this company.</Empty>}
      {g?.changes && g.changes.length > 0 && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>Board and management changes, last three years (NSE announcements)</h4>
        <Dated items={g.changes.slice(0, 8).map((c) => ({ date: c.date, text: c.text.startsWith(c.kind) ? c.text.split(`${c.kind}: ${c.kind}`).join(c.kind) : `${c.kind}: ${c.text}` }))} />
      </>)}
      {g?.events && g.events.length > 0 && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>Governance events on record</h4>
        <Dated items={g.events.slice(0, 8).map((e) => ({ date: e.date, what: `${e.kind}${e.severity ? ` (${e.severity.toLowerCase()})` : ""}`, text: <>{e.text} <em>({e.source})</em></> }))} />
      </>)}
    </Box>
  );
}

export function OwnershipCard({ ctx, wide }: { ctx: ResearchContext | null; wide?: boolean }) {
  const own = ctx?.ownership;
  if (!ctx) return null;
  const pts = (v: unknown) => pct(v as number, 2).replace("%", " pts");
  return (
    <Box title="Ownership by quarter" sub="% of equity · exchange shareholding filings" tag="reported" wide={wide}>
      {own?.quarters?.length ? (<>
        <Table head={["Quarter", "Promoters", "FIIs", "DIIs", "Public & others"]} right={[1, 2, 3, 4]}
          rows={own.quarters.slice(0, 6).map((q) => [q.at_listing ? `${q.period} (at listing)` : q.between_quarters ? `${q.period} (between quarters)` : q.period, fixed(q.promoter, 2) ?? "—", fixed(q.fii, 2) ?? "—", fixed(q.dii, 2) ?? "—", fixed(q.public, 2) ?? "—"])} />
        {own.one_year_change && <Note>Change since {String(own.one_year_change.from)}: promoters {pts(own.one_year_change.promoter)}, FIIs {pts(own.one_year_change.fii)}, DIIs {pts(own.one_year_change.dii)}. <Tag kind="calculated" /></Note>}
        <Note>Promoter pledge: {own.pledge ? `${own.pledge.pct ?? 0}% (${own.pledge.period})` : "none on record"}.</Note>
      </>) : <Empty>No shareholding filings on record.</Empty>}
    </Box>
  );
}

// ── F. Valuation methods ────────────────────────────────────────────────────────────────────────────────────────
export function LensesCards({ ctx, symbol }: { ctx: ResearchContext | null; symbol: string }) {
  const deep = ctx?.deep;
  const v = deep?.valuation;
  if (!deep?.deep_report) {
    const building = deep?.deep_report_status === "started" || deep?.deep_report_status === "already running";
    return <Box title="Deep report's valuation lenses" tag="unavailable"><Empty>{building
      ? "The deep report is being built now; its DCF and sum-of-the-parts values appear when it finishes."
      : !deep || deep.deep_report_status === "failed" ? "The deep report could not be read when this report was made, so its values are missing here. Open or download the report again."
      : "No deep report has been built for this company yet, so no DCF or sum-of-the-parts value is shown."}</Empty></Box>;
  }
  if (!v) return <Box title="Deep report's valuation lenses" tag="unavailable"><Empty>The deep report did not value this company{deep.valuation_skipped ? `: ${deep.valuation_skipped.replace(/[.\s]+$/, "")}.` : "."}</Empty></Box>;
  const lenses = [
    { label: "Discounted cash flow (FCFF)", value: v.base.dcf, w: v.weights?.dcf },
    { label: "Sum of the parts", value: v.base.sotp, w: v.weights?.sotp },
    { label: "Peer P/E", value: v.base.relative, w: v.weights?.relative },
    { label: "Weighted blend", value: v.base.average, w: null },
  ];
  const vals = [v.base.dcf, v.base.sotp, v.base.relative].filter((x): x is number => x != null && x > 0);
  const leftOut = Object.keys(v.left_out ?? {});
  const METHOD: Record<string, string> = { dcf: "discounted cash flow", sotp: "sum of the parts", relative: "peer P/E" };
  const spread = vals.length >= 2 ? Math.max(...vals) / Math.min(...vals) : null;
  const max = Math.max(v.price, ...lenses.map((l) => l.value ?? 0)) * 1.08;
  return (<>
    <Box title="Price against each method" sub={`₹ a share · Base case · price ${rupee(v.price)} on ${v.price_date} (NSE)`} tag="calculated" wide="report">
      {lenses.map((l) => (
        <div key={l.label} style={{ margin: "10px 0" }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
            <span>{l.label}{l.value != null && l.value <= 0 ? " · not used" : l.w != null ? ` · weight ${fixed(l.w * 100, 0)}%` : ""}</span>
            <strong>{l.value != null && l.value <= 0 ? "nothing or less" : <>{rupee(l.value)}{l.value ? ` (${pct((l.value / v.price - 1) * 100, 0)} vs price)` : ""}</>}</strong>
          </div>
          <div style={{ position: "relative", height: 8, background: "var(--er-line, #eceae2)", borderRadius: 4, marginTop: 4 }}>
            <div style={{ width: `${Math.max(0, (l.value ?? 0) / max * 100)}%`, height: 8, borderRadius: 4, background: l.label === "Weighted blend" ? "var(--er-gold, #c9a227)" : "var(--er-deep-2, #4fb3a0)" }} />
            <div title="Price" style={{ position: "absolute", left: `${v.price / max * 100}%`, top: -4, width: 3, marginLeft: -0.5, height: 16, background: "var(--er-risk, #b5462f)", boxShadow: "0 0 0 1.2px var(--er-paper, transparent)" }} />
          </div>
        </div>
      ))}
      {leftOut.length > 0 && <Note>Left out of the blend: {leftOut.map((k) => METHOD[k] ?? k).join(", ")}. {leftOut.length > 1 ? "They value" : "It values"} the shares at nothing or less, which says the method does not fit the company's present cash flows, not that the shares are worthless.</Note>}
      {vals.length === 1 && <p style={{ fontSize: 12, marginTop: 6, color: "var(--er-gold-ink, #795b1d)" }}>Only one method gave a value, so the blend is that method alone. Read it as one estimate, not as agreement between several.</p>}
      <Note>Red mark: the price. Bear / Base / Bull blend: {["Bear", "Base", "Bull"].map((k) => `${k} ${rupee(v.range[k])}`).join(" · ")}.</Note>
      {v.peer_multiple && v.peer_multiple.multiple == null && (
        <Note>Peer P/E: not enough comparable peers. {v.peer_multiple.used.length === 1 ? `Only ${v.peer_multiple.used[0].name} (${fixed(v.peer_multiple.used[0].pe, 1)}×) could be used` : "None could be used"}, and the method needs two
          {v.peer_multiple.left_out.length ? `. Left out: ${v.peer_multiple.left_out.map((p) => `${p.name} (${p.why})`).join("; ")}` : ""}.</Note>
      )}
      {v.peer_multiple?.multiple != null && (
        <Note>Peer P/E {fixed(v.peer_multiple.multiple, 1)}×, {v.peer_multiple.used.some((p) => p.segment) ? "by business segment" : `the middle value of ${v.peer_multiple.used.length} peers`}: {v.peer_multiple.used.map((p) => `${p.name} ${fixed(p.pe, 1)}×${p.source ? ` (${p.source})` : ""}`).join(", ")}{v.peer_multiple.period ? `; all on the ${v.peer_multiple.period}` : ""}
          {v.peer_multiple.left_out.length ? `. Left out: ${v.peer_multiple.left_out.map((p) => `${p.name} (${p.why})`).join("; ")}` : ""}.
          {" "}{v.peer_multiple.chosen ? `${v.peer_multiple.chosen}` : `${v.peer_multiple.used.length} peer${v.peer_multiple.used.length === 1 ? "" : "s"}`}{v.peer_multiple.used.length <= 4 ? "; with this few, one company can set the multiple" : ""}.</Note>
      )}
      {spread != null && spread > 2 && <p style={{ fontSize: 12, marginTop: 6, color: "var(--er-gold-ink, #795b1d)" }}>The methods disagree widely (the highest is {fixed(spread, 1)}× the lowest), so no single fair value should be read from this card. The deep report sets out why.</p>}
    </Box>
    <Box title="Key assumptions" sub="The model's own, set by rule from the company's history" tag="calculated" wide="report">
      <div className="er-two"><Bullets items={v.assumptions.slice(0, 8).map((a) => <><strong style={{ color: STRONG }}>{a.key}{a.for ? ` (${a.for})` : ""}</strong>{a.why ? `: ${a.why}` : ""}</>)} /></div>
      <Note>Forecasts, sensitivity grids and the full equity bridge are in the deep report <a href={`/api/bie/${encodeURIComponent(symbol)}/report.pdf`} target="_blank" rel="noreferrer">(PDF)</a>.</Note>
    </Box>
  </>);
}

export function FairValuesCard({ ctx }: { ctx: ResearchContext | null }) {
  const fv = ctx?.fair_values;
  if (!fv) return null;
  return (
    <Box title="More fair-value methods" sub={`₹ a share${fv.price ? ` · price ${rupee(fv.price)} (NSE)` : ""} · margin of safety = how far the price is below the value`} tag="calculated" wide>
      <Table name="er-methods" head={["Method", "Value", "Vs price", "Margin of safety", "How"]} right={[1, 2, 3]}
        rows={fv.methods.map((m) => [m.method, m.value != null ? rupee(m.value) : "Unavailable", m.upside_pct != null ? pct(m.upside_pct) : "—",
          m.margin_of_safety_pct != null ? `${fixed(m.margin_of_safety_pct, 1)}%` : m.price_above_value_pct != null ? `None (price ${fixed(m.price_above_value_pct, 0)}% above)` : "—",
          <span style={{ fontSize: 11, color: MUTED }}>{ranges(`${m.basis}${m.note ? `. ${m.note}` : ""}`)}</span>])} />
      <Note>Historical multiples use NSE month-end prices and the EPS and book value on record at the time, both on today's share basis. Earnings Power Value values today's operating profit with no growth, at the deep report's cost of capital.</Note>
    </Box>
  );
}

// ── G. Technical summary ────────────────────────────────────────────────────────────────────────────────────────
export function TrendTableCard({ ctx, wide }: { ctx: ResearchContext | null; wide?: boolean }) {
  const tt = ctx?.trend_table;
  if (!tt) return null;
  const tone = (s: string | null) => (s === "Up" ? "var(--er-good, #286d5d)" : s === "Down" ? "var(--er-risk, #b5462f)" : s == null ? "var(--er-faint, #795b1d)" : "var(--er-gold-ink, #795b1d)");
  return (
    <Box title="Trend by timeframe, and what the app's screens say" sub="NSE prices · price against its two moving averages and the faster one's slope" tag="calculated" wide={wide}>
      <Table head={["Timeframe", "Averages", "Trend", "Price · fast · slow"]} right={[3]}
        rows={tt.rows.map((r) => [r.timeframe, r.averages, <strong style={{ color: tone(r.state) }}>{r.state ?? "Not measured"}</strong>,
          r.close != null ? `${rupee(r.close)} · ${rupee(r.fast)} · ${rupee(r.slow)}` : <span style={{ fontSize: 11, color: MUTED }}>{r.why ?? "—"}</span>])} />
      {tt.screens.length > 0 && (<>
        <h4 style={{ fontSize: 12.5, margin: "12px 0 4px", color: STRONG }}>The app's own screens</h4>
        <Table head={["Screen", "Reading", "Detail"]} rows={tt.screens.map((s) => [s.screen, String(s.reading), screenDetail(s.detail)])} />
      </>)}
      <Note>Up: price above a rising fast average above the slow one; Down: the reverse; otherwise Sideways. Display only; no screen feeds another.</Note>
    </Box>
  );
}

export function ReturnsCard({ ctx }: { ctx: ResearchContext | null }) {
  const rel = ctx?.relative;
  const mk = ctx?.market;
  if (!ctx) return null;
  return (
    <Box title="Return against the market" sub={`Price only · to ${rel?.as_of ?? "—"} · NSE`} tag="calculated">
      {rel?.rows?.length ? (
        <Table head={["Period", "Stock", ...rel.benchmarks]} right={[1, ...rel.benchmarks.map((_, i) => i + 2)]}
          rows={rel.rows.map((r) => [r.months === 12 ? "1 year" : `${r.months} month${r.months > 1 ? "s" : ""}`, <strong>{pct(r.stock)}</strong>, ...rel.benchmarks.map((b) => pct(r[b] as number | null))])} />
      ) : <Empty>No NSE price history on record.</Empty>}
      {rel?.withheld && <Note>{rel.withheld}.</Note>}
      {rel?.beta && <Note>Beta against {rel.beta.index}: <strong style={{ color: STRONG }}>{fixed(rel.beta.beta, 2)}</strong> (correlation {fixed(rel.beta.correlation, 2)}) from {rel.beta.sessions} daily price-only returns, {rel.beta.from} to {rel.beta.to}, NSE prices.</Note>}
      {mk && <Note>Sector index <strong style={{ color: STRONG }}>{mk.index_name}</strong> is in the <strong>{(mk.quadrant ?? "—").toLowerCase()}</strong> quadrant of the sector rotation map{mk.rank ? ` (rank ${mk.rank})` : ""}{mk.price_state ? `; price state: ${mk.price_state.toLowerCase()}` : ""}.</Note>}
      {ctx.index_pe && <Note>Market valuation: {ctx.index_pe.index} P/E {ctx.index_pe.pe} on {ctx.index_pe.as_of} (NSE), at the {ordinal(ctx.index_pe.percentile)} percentile of its range since {ctx.index_pe.window_from}; median {ctx.index_pe.median}.</Note>}
    </Box>
  );
}

/** The MACD engine's codes as people say them. */
const MACD_WORDS: Record<string, string> = { BULLISH: "above its signal line", BEARISH: "below its signal line", BULLISH_CROSSOVER: "crossed above its signal line", BEARISH_CROSSOVER: "crossed below its signal line", NEUTRAL: "level with its signal line" };
/** The report says what a stock met on the Combined Score screen; the screen's own names ("Strong Candidate") read like advice there. Same class, same score. */
const SCREEN_WORDS: Record<string, string> = {
  "High Priority": "rising price stage, every check of the screen met", "Strong Candidate": "rising price stage, with the screen's score and reward-to-risk checks met", "Early Opportunity": "price stage just turning up",
  "Watchlist": "some of the screen's checks not met", "Caution": "price stage topping or falling", "Low Priority": "below the screen's quality check, or a red flag", "Not Rated": "not enough data for the screen",
};

/** A screen's detail as the report says it: a class of the Combined Score screen in the words above. */
function screenDetail(said: string | null | undefined): string {
  const name = Object.keys(SCREEN_WORDS).find((k) => said?.startsWith(k));
  return name ? SCREEN_WORDS[name] + said!.slice(name.length).replace(/, (\w+) confidence\b/, " · $1 confidence in the data") : said ?? "";
}

export function TechnicalPositionCard({ ctx }: { ctx: ResearchContext | null }) {
  const variant = useContext(VariantCtx);
  if (!ctx) return null;
  const rel = ctx.relative;
  const t = ctx.technical;
  const st = t?.stages;
  const tl = (t?.trendlines ?? []).find((x) => x.timeframe === "1D");
  const ind = t?.technical;
  if (t?.withheld) return <Box title="Technical position" tag="unavailable"><Empty>{t.withheld}.</Empty></Box>;
  const above = (lvl: number | null | undefined) => (rel && lvl != null ? (rel.close >= lvl ? "above" : "below") : null);
  return (
    <Box title="Technical position" sub={ind?.as_of ? `As of ${ind.as_of}` : ""} tag="calculated">
      {st && st.stage == null ? <Stat label="Stage (Weinstein)" value={st.reason ? `not measured: ${st.reason}` : "No clear stage"} /> : null}
      {st?.stage != null ? <Stat label="Stage (Weinstein)" value={`Stage ${st.stage}${st.sub_stage ? ` · ${st.sub_stage}` : ""}${st.weeks_in_stage ? ` · ${st.weeks_in_stage} weeks` : ""}${st.confidence != null ? ` · confidence ${fixed(st.confidence, 0)}%` : ""}`} /> : null}
      {rel && <Stat label="Price vs 50 / 200-day average" value={`${rupee(rel.close)} · ${rel.sma50 != null ? `${above(rel.sma50)} ${rupee(rel.sma50)}` : "no 50-day average yet"} / ${rel.sma200 != null ? `${above(rel.sma200)} ${rupee(rel.sma200)}` : "no 200-day average: fewer than 200 days of trading"}`} />}
      {tl && <Stat label="Daily trendline" value={`${tl.status.toLowerCase()}${tl.resistance ? ` · line at ${rupee(tl.resistance)}` : ""}${tl.distance_pct != null ? ` (${pct(tl.distance_pct)} from price)` : ""}${tl.touches ? ` · ${tl.touches} touches` : ""}`} />}
      {ind?.rsi && <Stat label="RSI (14) · MACD, daily" value={`${fixed(ind.rsi.value, 1)} ${ind.rsi.signal.replace(/_/g, " ").toLowerCase()} · MACD ${MACD_WORDS[ind.macd?.signal ?? ""] ?? ind.macd?.signal.replace(/_/g, " ").toLowerCase() ?? "—"}`} />}
      {ind?.volume_strength && <Stat label={`Volume vs its 30-day average${ind.volume_as_of ? ` (${ind.volume_as_of}, the last full day)` : ""}`} value={`${fixed(ind.volume_strength.volume_ratio, 0)}% · ${ind.volume_strength.signal.replace(/_/g, " ").toLowerCase()}`} />}
      {t?.combined && <Stat label="Combined Score page" value={`${t.combined.combined ?? "—"} of 100${t.combined.research_class ? ` · ${variant === "editorial" ? SCREEN_WORDS[t.combined.research_class] ?? t.combined.research_class : t.combined.research_class}` : ""}${t.combined.risk_reward != null ? ` · reward:risk ${t.combined.risk_reward}` : ""}`} />}
      {rel?.sma200 != null && st?.stage === 2 && <Note>What would change this reading: a close below the 200-day average ({rupee(rel.sma200)}) would take the price out of its Stage 2 structure; the Stage Screener confirms a stage change on weekly closes.</Note>}
      {!st && !ind && <Empty>No technical readings stored for this stock yet.</Empty>}
    </Box>
  );
}

// ── Tabs: one panel per tab, each with its cards ────────────────────────────────────────────────────────────────
export type PanelKind = "sector" | "overview" | "risks" | "scores" | "business" | "quality";

export function ResearchPanel({ stockId, kind, variant = "app", readOnly = false }: { stockId: string; kind: PanelKind; variant?: Variant; readOnly?: boolean }) {
  const { ctx, salesMargins, loading } = useResearch(stockId, readOnly);
  const symbol = stockId.split(":").pop() || stockId;
  if (loading && !ctx) return <div className="card p-4 text-xs mb-4" style={{ color: "var(--text-muted)" }}>Loading research cards…</div>;
  if (!ctx) return null;
  const lender = !!ctx.lender;
  return (
    <VariantProvider variant={variant}>
      <div className="mb-6">
        <div className="text-xs font-semibold uppercase tracking-wide mb-2" style={{ color: "var(--text-muted)" }}>Research · from NSE filings and the app's engines</div>
        <Grid>
          {kind === "sector" && (<><IndustryCard ctx={ctx} /><MacroCard ctx={ctx} /></>)}
          {kind === "overview" && (<>
            <StatedFiguresCard ctx={ctx} />
            <ValueChainCard ctx={ctx} />
            <SegmentsCard ctx={ctx} />
            <AcquisitionsCard ctx={ctx} />
            <CyclicalityCard ctx={ctx} salesMargins={salesMargins} lender={lender} />
            <TrendTableCard ctx={ctx} />
            <TechnicalPositionCard ctx={ctx} />
            <ReturnsCard ctx={ctx} />
          </>)}
          {kind === "risks" && (<><ManagementCard ctx={ctx} /><OwnershipCard ctx={ctx} /></>)}
          {kind === "scores" && (<><LensesCards ctx={ctx} symbol={symbol} /><FairValuesCard ctx={ctx} /></>)}
          {kind === "business" && (<>
            <IndustryCard ctx={ctx} />
            <SegmentsCard ctx={ctx} />
            <AcquisitionsCard ctx={ctx} />
            <CyclicalityCard ctx={ctx} salesMargins={salesMargins} lender={lender} />
            <StatedFiguresCard ctx={ctx} />
            <ValueChainCard ctx={ctx} />
            <ManagementCard ctx={ctx} />
            <OwnershipCard ctx={ctx} />
          </>)}
          {kind === "quality" && (<><FairValuesCard ctx={ctx} /><LensesCards ctx={ctx} symbol={symbol} /></>)}
        </Grid>
      </div>
    </VariantProvider>
  );
}
