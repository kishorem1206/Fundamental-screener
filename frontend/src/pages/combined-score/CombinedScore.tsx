import { ChartLink } from "../../shared/components/ChartLink";
import { Fragment, useEffect, useState } from "react";
import { useExplain } from "../../insights/useExplain";
import { StockGlance } from "../../shared/components/StockGlance";
import { FactorStrip } from "../../shared/components/metrics/FactorStrip";
import { ArrowDown, ArrowUp, Download, SlidersHorizontal } from "lucide-react";
import { Slot } from "../../daylight/AppFrame";
import { Bar, Button, Card, ColumnsPicker, Note, Pager, ScoreCell, Segmented, StatStrip, Tag } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";
import { api } from "../../api";
import CompanyKpis from "../../shared/components/CompanyKpis";
import { TRENDLINE_STATUS, trendlineText, type TrendlineBrief } from "../../shared/lib/trendlineStatus";
import { QUADRANT, marketTitle, type MarketBrief } from "../../shared/lib/marketStatus";
import ConvergencePanel, { Methodology, stageName, type Convergence } from "./ConvergencePanel";
import { useLiveTick } from "../../shared/hooks/useLive";

// Combined Score: the framework's scores side by side with the convergence read. The
// combined number only ranks; eligibility gates set the research class, so no decision
// rests on one score (stock_quality_portfolio_replacement_agent_framework.md, Purpose).

type ScoreKey = "quality" | "fundamental" | "quantitative" | "relative_strength" | "technical" | "valuation";
type SortKey = ScoreKey | "market_cap" | "quality_change_12m" | "combined" | "risk_reward" | "stage" | "cmp";

import type { FrameworkScoreRow, Part, Alt, SebiOrderItem, RatingItem, RiskRecord, CreditRatings, FrameworkStockDetail, FrameworkScoresResponse } from "./types";
export type { FrameworkScoreRow, SebiOrderItem, RatingItem, RiskRecord, CreditRatings, FrameworkStockDetail, FrameworkScoresResponse } from "./types";

const CLASS_COLOR: Record<string, string> = {
  "Core Quality": "var(--accent-green)", "Investable": "var(--accent-sky)", "Improving / Watch": "var(--accent-gold-bright)", "Recovery Candidate": "var(--accent-gold-bright)",
  "Tactical Only": "var(--accent-yellow)", "Replacement Candidate": "var(--accent-red)", "Avoid": "var(--accent-red)",
};


const SCORES: { key: ScoreKey; label: string; question: string; pending?: string }[] = [
  { key: "quality", label: "Quality", question: "Is this a good business? 70% Fundamental + 30% Business Quality. 50 is the gate, 65+ preferred." },
  { key: "fundamental", label: "Fundamental", question: "Are the financial numbers strong?" },
  { key: "quantitative", label: "Quantitative", question: "Are the measurable numbers getting better or worse? Changes in growth, margins, returns and debt, plus price volatility and drawdown." },
  { key: "relative_strength", label: "Rel. strength", question: "Is it beating the Nifty 50, its sector and same-sector stocks, and holding up when the market falls?" },
  { key: "technical", label: "Technical", question: "Is price behaviour confirming strength or reversal? Trend structure, moving averages, RSI, MACD, volume, breakout, base, divergence." },
  { key: "valuation", label: "Valuation", question: "Is the price reasonable? Higher is cheaper: P/E against its own history and its industry, PEG, EV/EBITDA, free-cash-flow yield, deep-report value." },
];

const TRENDS: Record<string, { label: string; color: string }> = {
  IMPROVING: { label: "Improving", color: "var(--accent-green)" },
  STABLE: { label: "Stable", color: "var(--text-secondary)" },
  CYCLICAL: { label: "Cyclical", color: "var(--accent-gold-bright)" },
  DECLINING: { label: "Declining", color: "var(--accent-red)" },
  INSUFFICIENT_DATA: { label: "Not enough data", color: "var(--text-dim)" },
};

// The framework's own bands (section 2): 65+ strong, 50 the practical gate, below 40 weak.
const scoreColor = (v: number | null) =>
  v === null ? "var(--text-dim)" : v >= 65 ? "var(--accent-green)" : v >= 50 ? "var(--accent-gold)" : v >= 40 ? "var(--accent-yellow)" : "var(--accent-red)";

const PAGE = 50;
const RESEARCH = ["High Priority", "Strong Candidate", "Early Opportunity", "Watchlist", "Caution", "Low Priority", "Not Rated"];

interface Props {
  onAnalyse?: (stockId: string) => void;
}

export default function CombinedScore({ onAnalyse }: Props) {
  const [data, setData] = useState<FrameworkScoresResponse | null>(null);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [sector, setSector] = useState("");
  const [trend, setTrend] = useState("");
  const [sort, setSort] = useState<SortKey>("combined");
  const [research, setResearch] = useState("");
  const [stage, setStage] = useState("");
  const [trendline, setTrendline] = useState("");
  const [rotation, setRotation] = useState("");
  const [method, setMethod] = useState(false);
  const [reload, setReload] = useState(0);
  const screens = useLiveTick("screens");
  const [direction, setDirection] = useState("");
  const [cls, setCls] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(0);

  useEffect(() => { setPage(0); }, [q, sector, trend, direction, cls, research, stage, trendline, rotation, sort, order]);

  const filters: Record<string, string> = { sort, order };
  if (q.trim()) filters.q = q.trim();
  if (sector) filters.sector = sector;
  if (trend) filters.trend = trend;
  if (direction) filters.direction = direction;
  if (cls) filters.classification = cls;
  if (research) filters.research_class = research;
  if (stage) filters.stage = stage;
  if (trendline) filters.trendline = trendline;
  if (rotation) filters.rotation = rotation;

  useEffect(() => {
    const params: Record<string, string> = { ...filters, limit: String(PAGE), offset: String(page * PAGE) };
    const t = setTimeout(() => {
      api.getFrameworkScores(params).then((r) => { setData(r); setError(""); })
        .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load scores"));
    }, 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, sector, trend, direction, cls, research, stage, trendline, rotation, sort, order, page, reload, screens]);

  const shown = open && data?.scores.some((r) => r.symbol === open) ? open : null;
  useExplain(shown ? "cs.stock" : "cs.list", !data ? null : shown ? { symbol: shown } : {
    q: q.trim() || undefined, sector: sector || undefined, trend: trend || undefined, direction: direction || undefined, classification: cls || undefined,
    research_class: research || undefined, stage: stage ? Number(stage) : undefined, trendline: trendline || undefined, rotation: rotation || undefined });

  const sortBy = (key: SortKey) => {
    if (sort === key) setOrder(order === "desc" ? "asc" : "desc");
    else { setSort(key); setOrder("desc"); }
  };
  const Arrow = order === "desc" ? ArrowDown : ArrowUp;
  // Daylight (phase 4, 8 Dec 2026): class pills and Method/CSV/Excel in the tabs row, the seven class counts as one strip,
  // the market, the gate explanation and every filter in the right column; the lesser columns under Columns.
  const EXTRA = [{ id: "quantitative", label: "Quantitative" }, { id: "valuation", label: "Valuation" }, { id: "qm", label: "Quality momentum" },
    { id: "peer", label: "Peer rank" }, { id: "btrend", label: "Business trend" }, { id: "mcap", label: "Mkt cap" }, { id: "basis", label: "Basis" }];
  const [cols, setCols] = useState<string[]>(() => (window.innerWidth > 1900 ? EXTRA.map((c) => c.id) : []));
  const on = (id: string) => cols.includes(id);
  const mainScores = SCORES.filter((s) => ["quality", "fundamental", "relative_strength", "technical"].includes(s.key));
  const extraScores = SCORES.filter((s) => (s.key === "quantitative" && on("quantitative")) || (s.key === "valuation" && on("valuation")));
  const SHORT: Record<string, string> = { quality: "Quality", fundamental: "Fund.", relative_strength: "RS", technical: "Tech.", quantitative: "Quant.", valuation: "Valuation" };
  const nifty = (data?.market?.text ?? "").match(/Nifty 50 ([\d,.]+), 50-day ([\d,.]+), 200-day ([\d,.]+)/);
  const day = (t?: string) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  const clear = () => { setSector(""); setTrend(""); setCls(""); setStage(""); setRotation(""); setTrendline(""); setDirection(""); setQ(""); setResearch(""); };
  const th = (key: SortKey | null, label: string, title?: string, right = false) => (
    <th className={right ? "dl-r" : ""} title={title} aria-sort={key && sort === key ? (order === "desc" ? "descending" : "ascending") : undefined}>
      {key ? <button onClick={() => sortBy(key)} className="r" style={{ gap: 3, color: sort === key ? "var(--sel-fg)" : "inherit", marginLeft: right ? "auto" : undefined }}>
        {label}{sort === key && <Arrow className="h-3 w-3" />}</button> : label}
    </th>
  );
  const nCols = 8 + mainScores.length + extraScores.length + ["qm", "peer", "btrend", "mcap", "basis"].filter(on).length;

  return (
    <>
      <Slot name="top">{data?.market?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Prices to {day(data.market.as_of)}</span>}</Slot>
      <Slot name="tabs">
        <Segmented label="Research class" value={["", ...RESEARCH.slice(0, 4)].includes(research) ? research : "__other"} onChange={(v) => setResearch(v === "__other" ? research : v)}
                   options={[{ id: "", label: "All classes" }, ...RESEARCH.slice(0, 4).map((n) => ({ id: n, label: n }))]} />
        <Button className="tall" pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={15} /> Method</Button>
        {(["csv", "xlsx"] as const).map((f) => (
          <a key={f} className="dl-btn tall" href={api.frameworkExportUrl(filters, f)}><Download size={15} /> {f === "csv" ? "CSV" : "Excel"}</a>))}
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Five dimensions make the Combined number, which only ranks stocks. The class comes from gates, so a high number
        cannot make a stock High Priority: a strong chart cannot repair weak fundamentals, and a cheap price cannot repair a weak business.
        Open a row for the reasons, the levels and every input.</p></Slot>
      <Slot name="right">
        {data?.market && (
          <Card hero>
            <div className="mut" style={{ fontSize: 12 }}>Market</div>
            <div style={{ fontSize: 22, fontWeight: 600, margin: "2px 0 10px", textTransform: "capitalize" }}>{data.market.view ?? "—"}</div>
            {nifty ? (
              <div className="r" style={{ gap: 18 }}>
                {[["Nifty 50", nifty[1]], ["50-day", nifty[2]], ["200-day", nifty[3]]].map(([k, v]) => (
                  <div key={k}><div className="mut" style={{ fontSize: 11.5 }}>{k}</div><div style={{ fontSize: 17, fontWeight: 600 }}>{v}</div></div>))}
              </div>
            ) : <div style={{ fontSize: 12.5 }}>{data.market.text}</div>}
            <div className="mut" style={{ fontSize: 12, marginTop: 10 }}>It changes no score here.{data.market.as_of ? ` As of ${day(data.market.as_of)}.` : ""}</div>
          </Card>
        )}
        <Card title="How the class is set">
          <Note>Five dimensions make the Combined number, which only ranks stocks. The class comes from gates, so a high number cannot make a stock
            High Priority: a strong chart cannot repair weak fundamentals, and a cheap price cannot repair a weak business.</Note>
          <button className="dl-toggle" style={{ marginTop: 12 }} onClick={() => data?.scores[0] && setOpen(data.scores[0].symbol)}>Open a row for every input ›</button>
        </Card>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={clear}>Clear</button>}>
          <div style={{ display: "grid", gap: 8 }}>
            <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{(data?.sectors ?? []).map((x) => <option key={x} value={x}>{x}</option>)}</select>
            <select className="dl-field" aria-label="Business trend" value={trend} onChange={(e) => setTrend(e.target.value)}>
              <option value="">Any trend</option>{Object.entries(TRENDS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select>
            <select className="dl-field" aria-label="Classification" value={cls} onChange={(e) => setCls(e.target.value)}>
              <option value="">Any classification</option>{Object.keys(CLASS_COLOR).map((c) => <option key={c} value={c}>{c}</option>)}</select>
            <select className="dl-field" aria-label="Weinstein stage" value={stage} onChange={(e) => setStage(e.target.value)}>
              <option value="">Any stage</option>{[1, 2, 3, 4].map((x) => <option key={x} value={x}>Stage {x}</option>)}<option value="0">Unclassified</option></select>
            <select className="dl-field" aria-label="Sector rotation" title="From the Market Structure page. It does not change any score." value={rotation} onChange={(e) => setRotation(e.target.value)}>
              <option value="">Any sector rotation</option>{["LEADING", "IMPROVING", "WEAKENING", "LAGGING"].map((v) => <option key={v} value={v}>Sector {QUADRANT[v].label.toLowerCase()}</option>)}</select>
            <select className="dl-field" aria-label="Trendline" title="From the Trendline Pressure page. It does not change any score." value={trendline} onChange={(e) => setTrendline(e.target.value)}>
              <option value="">Any trendline</option><option value="ACTIVE">Under or at a trendline</option><option value="PRE_BREAKOUT">Pre-Breakout</option><option value="CONFIRMED">Breakout Confirmed</option></select>
            <select className="dl-field" aria-label="Quality momentum" value={direction} onChange={(e) => setDirection(e.target.value)}>
              <option value="">Any quality momentum</option><option value="IMPROVING">Quality improving</option><option value="STABLE">Quality stable</option><option value="DECLINING">Quality declining</option></select>
          </div>
        </Card>
      </Slot>

      {method && <Methodology onClose={() => setMethod(false)} onSaved={() => { setMethod(false); setTimeout(() => setReload((v) => v + 1), 4000); }} />}

      <StatStrip label="Research classes" selected={research || null} onPick={(name) => setResearch(research === name ? "" : name)}
                 stats={RESEARCH.map((name) => ({ id: name, label: name, value: data?.class_counts?.[name]?.toLocaleString("en-IN") ?? "—", sub: "class" }))} />

      <section className="dl-tbl" aria-label="Combined scores">
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 300px" }}>
            <div className="ttl">{data ? `${data.total.toLocaleString("en-IN")} stocks` : "Loading…"}, {sort === "combined" && order === "desc" ? "highest Combined first" : `sorted by ${sort.replace(/_/g, " ")}`}</div>
            <div className="dl-note">The number only ranks. The class comes from gates, so a strong chart cannot repair weak fundamentals.</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 210 }}><NavIcon.search /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by name or symbol" aria-label="Filter by name or symbol" /></label>
            <ColumnsPicker columns={EXTRA} shown={cols} onChange={setCols} />
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Stock</th>
                {th("cmp", "CMP", undefined, true)}
                {th("combined", "Combined", "Weighted average of the five dimensions. It ranks stocks; it does not set the class.")}
                <th title="Research class, set by the gates. Open a row to see which gates pass.">Class</th>
                {th("stage", "Stage · trendline", "Weinstein stage; the trendline line is from the Trendline Pressure page and changes no score.")}
                <th title="From the Market Structure page. Shown only: it changes no score.">Sector</th>
                {th("risk_reward", "R/R", "Upside to the target ÷ downside to the invalidation level, from chart levels", true)}
                <th title="Classification and action from the framework's gates and decision matrix">Decision</th>
                {[...mainScores, ...extraScores].map((s) => <Fragment key={s.key}>{th(s.key, SHORT[s.key], s.question, true)}</Fragment>)}
                {on("qm") && th("quality_change_12m", "Quality momentum", "Quality now against 12 months ago (6 months in brackets)", true)}
                {on("peer") && <th title="Rank of Quality among the stock's peers: its basic industry, or its industry when that is too small">Peer rank</th>}
                {on("btrend") && <th>Business trend</th>}
                {on("mcap") && th("market_cap", "Mkt cap (₹ cr)", undefined, true)}
                {on("basis") && <th className="dl-r">Basis</th>}
              </tr>
            </thead>
            <tbody>
              {(data?.scores ?? []).map((r) => {
                const t = r.trend ? TRENDS[r.trend] : null;
                const isOpen = open === r.symbol;
                const blueClass = r.research_class === "High Priority" || r.research_class === "Strong Candidate";
                return (
                  <Fragment key={r.stock_id}>
                  <tr onClick={() => setOpen(isOpen ? null : r.symbol)} style={{ cursor: "pointer" }} aria-expanded={isOpen} title="Show the reasons, levels and every input">
                    <td><span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
                      <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{r.symbol}</span>
                        <span className="dl-nm" style={{ display: "block" }}>{r.company_name} · {r.sector ?? "—"}</span></span></span></td>
                    <td className="dl-r">{r.cmp == null ? "—" : r.cmp.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                    <td><span className="r" style={{ gap: 8 }}><b style={{ fontWeight: 600, minWidth: 32 }}>{r.combined == null ? "—" : r.combined.toFixed(1)}</b>
                      {r.combined != null && <Bar pct={r.combined} style={{ width: 40, height: 5 }} />}</span></td>
                    <td style={{ whiteSpace: "nowrap" }}>{r.research_class ? <Tag tone={blueClass ? "blue" : undefined}>{r.research_class}</Tag> : <span className="mut">—</span>}
                      {r.confidence_label && <div className="dl-nm" style={{ marginTop: 3 }}>{r.confidence_label.toLowerCase()} confidence</div>}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <div style={r.stage === 2 ? { color: "var(--sel-fg)", fontWeight: 500 } : undefined}>{stageName(r.stage, r.sub_stage)}{r.rs_improving === true ? " ↑" : r.rs_improving === false ? " ↓" : ""}</div>
                      <div className="dl-nm">{r.trendline ? trendlineText(r.trendline) : "no trendline"}</div></td>
                    <td style={{ whiteSpace: "nowrap" }} title={r.market ? marketTitle(r.market) : "No sector index for this stock"}>{r.market ? QUADRANT[r.market.quadrant].label : <span className="mut">—</span>}</td>
                    <td className="dl-r">{r.risk_reward == null ? <span className="mut">—</span> : r.risk_reward.toFixed(1)}</td>
                    <td style={{ whiteSpace: "nowrap" }}><div style={{ fontWeight: 600 }}>{r.classification ?? "—"}</div><div className="dl-nm">{r.action ?? ""}</div></td>
                    {[...mainScores, ...extraScores].map((s) => (
                      <td key={s.key} className="dl-r" title={s.key === "quality" && r.business_quality !== null ? `Business Quality ${r.business_quality.toFixed(0)} (30% of Quality)` : undefined}>
                        <ScoreCell value={r[s.key]} digits={1} />
                        {s.key === "valuation" && r.valuation_view && <div className="dl-nm">{r.valuation_view.toLowerCase()}</div>}
                      </td>))}
                    {on("qm") && <td className="dl-r" style={{ color: r.quality_direction === "IMPROVING" ? "var(--up-t)" : r.quality_direction === "DECLINING" ? "var(--dn-t)" : undefined }}>
                      {r.quality_change_12m === null ? "—" : `${r.quality_change_12m > 0 ? "+" : ""}${r.quality_change_12m.toFixed(1)}`}
                      {r.quality_change_6m !== null && <span className="mut"> ({r.quality_change_6m > 0 ? "+" : ""}{r.quality_change_6m.toFixed(1)})</span>}</td>}
                    {on("peer") && <td style={{ whiteSpace: "nowrap" }}>{r.sector_rank ? <span title={`Among ${r.sector_rank.of} stocks in ${r.sector_rank.group} (${r.sector_rank.level})`}>#{r.sector_rank.rank}/{r.sector_rank.of} <span className="mut">{r.sector_rank.label}</span></span> : "—"}</td>}
                    {on("btrend") && <td style={{ whiteSpace: "nowrap" }}>{t?.label ?? "—"}</td>}
                    {on("mcap") && <td className="dl-r">{r.market_cap === null ? "—" : Math.round(r.market_cap / 1e7).toLocaleString("en-IN")}</td>}
                    {on("basis") && <td className="dl-r mut" title={`${r.basis === "FULL" ? "From a full analysis" : "From the quick (Yahoo) analysis"} · ${r.latest_fy ?? ""} · scored ${r.as_of}`}>{r.basis === "FULL" ? "Full" : "Quick"}</td>}
                  </tr>
                  {isOpen && (
                    <tr><td colSpan={nCols} style={{ padding: 0, height: "auto" }}>
                      {/* The table scrolls sideways; this stays the width of the card and in view. */}
                      <div className="dl-detail-row">
                        <StockDetail symbol={r.symbol} showConvergence onAnalyse={onAnalyse ? () => onAnalyse(r.stock_id) : undefined} />
                        <div className="px-4 pb-4"><StockGlance stockId={r.stock_id} hide={["combined", "analysis"]} /></div>
                      </div>
                    </td></tr>
                  )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="foot">
          <span>Quantitative, valuation, quality momentum, peer rank, business trend, market cap and basis sit under Columns. A research screen, not buy or sell calls.</span>
          <span className="r" style={{ gap: 10, whiteSpace: "nowrap" }}>
            {data && `${(page * PAGE + 1).toLocaleString("en-IN")}–${Math.min((page + 1) * PAGE, data.total).toLocaleString("en-IN")} of ${data.total.toLocaleString("en-IN")}`}
            {data && data.total > PAGE && <Pager page={page} pages={Math.ceil(data.total / PAGE)} onPage={setPage} />}
          </span>
        </div>
      </section>
    </>
  );
}

export const LABELS: Record<string, string> = {
  growth: "Growth", profitability: "Profitability", cash_flow: "Cash flow", balance_sheet: "Balance sheet",
  efficiency: "Efficiency (add-on)", earnings_consistency: "Earnings consistency", working_capital_trend: "Working-capital trend",
  share_dilution: "Share dilution", dividend_sustainability: "Dividend sustainability",
  durability: "Durability of returns", margin_resilience: "Margin resilience", predictability: "Predictability",
  capital_allocation: "Capital allocation", promoter_behaviour: "Promoter behaviour", management_credibility: "Management credibility",
  growth_acceleration: "Growth acceleration", margin_change: "Margin change", return_change: "Return change",
  debt_change: "Debt change", volatility: "Volatility", drawdown: "Drawdown", risk_adjusted_return: "Risk-adjusted return",
  vs_market: "vs Nifty 50", vs_sector: "vs sector", sector_percentile: "Peer percentile", resilience: "Resilience in market falls",
  drawdown_vs_market: "Drawdown vs market", near_52_week_high: "Near 52-week high",
  trend_structure: "Trend structure", moving_averages: "Moving averages", rsi: "RSI (14)", macd: "MACD", volume: "Volume confirmation",
  breakout: "Breakout / breakdown", base: "Base / contraction", reversal: "Reversal structure",
  pe_vs_history: "P/E vs own history", pe_vs_sector: "P/E vs industry", pb_vs_history: "P/B vs own history",
  pb_vs_sector: "P/B vs industry", peg: "PEG", ev_ebitda: "EV/EBITDA", fcf_yield: "Free-cash-flow yield", deep_report: "Deep report value",
};

function flat(v: unknown): string {
  if (v && typeof v === "object" && !Array.isArray(v)) {
    return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k} ${typeof x === "number" ? Number(x.toFixed(2)) : x}`).join(", ");
  }
  return Array.isArray(v) ? v.join(", ") : String(v);
}
const HIDDEN = new Set(["score", "weight", "source", "governance_flags", "note"]);

function facts(part: Part): string {
  if (part.score === null && part.reason) return part.reason;
  return Object.entries(part)
    .filter(([k, v]) => !HIDDEN.has(k) && v !== null && v !== undefined)
    .map(([k, v]) => `${k.replace(/_/g, " ")}: ${typeof v === "number" ? Number(v.toFixed(2)) : flat(v)}`)
    .join(" · ");
}

export function PartsTable({ title, total, parts }: { title: string; total: number | null; parts: Record<string, Part> }) {
  return (
    <div>
      <div className="text-xs font-semibold mb-1.5" style={{ color: "var(--text-primary)" }}>
        {title} <span style={{ color: scoreColor(total) }}>{total === null ? "—" : total.toFixed(1)}</span>
      </div>
      <table className="w-full text-xs">
        <tbody>
          {Object.entries(parts).map(([name, part]) => (
            <tr key={name} style={{ borderTop: "1px solid var(--border-subtle)" }}>
              <td className="py-1 pr-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{LABELS[name] ?? name}</td>
              <td className="py-1 pr-2 text-right tabular-nums" style={{ color: "var(--text-dim)" }}>
                {part.weight !== undefined ? `${Math.round(part.weight * 100)}%` : ""}
              </td>
              <td className="py-1 pr-2 text-right tabular-nums font-semibold" style={{ color: scoreColor(part.score) }}>
                {part.score === null ? "—" : part.score.toFixed(1)}
              </td>
              <td className="py-1" style={{ color: "var(--text-dim)" }}>{part.note ? `${part.note}. ` : ""}{facts(part)}{part.source || part.basis ? ` (${part.source ?? part.basis})` : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// One click to check a stock elsewhere. Direct where the site has a stable address for a
// symbol; a site-limited search where its address needs an internal ID this app does not hold.
function openLinks(symbol: string, name: string) {
  const sym = encodeURIComponent(symbol);
  const search = (site: string) => `https://www.google.com/search?q=${encodeURIComponent(`site:${site} ${name}`)}`;
  return [
    ["Screener", `https://www.screener.in/company/${sym}/consolidated/`],
    ["NSE", `https://www.nseindia.com/get-quotes/equity?symbol=${sym}`],
    ["BSE", search("bseindia.com/stock-share-price")],
    ["TradingView", `https://www.tradingview.com/symbols/NSE-${sym}/`],
    ["Chartink", `https://chartink.com/stocks/${sym.toLowerCase()}.html`],
    ["Trendlyne", `https://trendlyne.com/research-reports/stock/${sym}/`],
    ["Tickertape", search("tickertape.in/stocks")],
    ["MarketsMojo", `https://www.marketsmojo.com/mojo/stock-research?q=${encodeURIComponent(name)}`],
    ["Moneycontrol", search("moneycontrol.com/india/stockpricequote")],
    ["Tijori", search("tijorifinance.com/company")],
  ] as const;
}

function OpenInBar({ symbol, name }: { symbol: string; name: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px]" style={{ color: "var(--text-dim)" }}>
      <span>Open in</span>
      <ChartLink symbol={symbol} label />
      {openLinks(symbol, name).map(([label, href]) => (
        <a key={label} href={href} target="_blank" rel="noreferrer" className="underline" style={{ color: "var(--text-secondary)" }}>{label}</a>
      ))}
    </div>
  );
}

const GRADE_COLOR: Record<string, string> = { SERIOUS: "var(--accent-red)", PENALTY: "var(--accent-red)", MATTER: "var(--t-d9a34f)", SETTLED: "var(--t-d9a34f)", NOTE: "var(--text-dim)" };

function RiskPanel({ risk }: { risk: RiskRecord }) {
  const { regulatory: rg } = risk;
  const shown = rg.orders.filter(o => o.grade !== "NOTE").concat(rg.orders.filter(o => o.grade === "NOTE")).slice(0, 8);
  return (
    <div className="grid gap-5 lg:grid-cols-2 text-xs" style={{ color: "var(--text-secondary)" }}>
      <div className="space-y-1.5">
        <div className="text-sm" style={{ color: "var(--text-primary)" }}>Regulatory record (SEBI orders)</div>
        {!rg.measured ? <div style={{ color: "var(--text-dim)" }}>{rg.reason}</div> : (
          <>
            <div>{rg.orders.length === 0 ? "No SEBI order names the company in the last three years." :
              `${rg.orders.length} order${rg.orders.length > 1 ? "s" : ""} in the last three years; ${rg.deduction} point${rg.deduction === 1 ? "" : "s"} off Business Quality.`}</div>
            {rg.red_flag && <div style={{ color: "var(--accent-red)" }}>Red flag: {rg.red_flag}</div>}
            {shown.map(o => (
              <div key={o.url}>
                <span style={{ color: GRADE_COLOR[o.grade] }}>{o.grade.toLowerCase()}</span>{" "}
                <span style={{ color: "var(--text-dim)" }}>{o.date}</span>{" "}
                <a href={o.pdf_url ?? o.url} target="_blank" rel="noreferrer" className="underline">{o.title}</a>
                <span style={{ color: "var(--text-dim)" }}>
                  {o.outcome ? ` — ${o.outcome.toLowerCase()}` : ""}{o.penalty_rs ? ` up to ₹${(o.penalty_rs / 1e5).toLocaleString("en-IN", { maximumFractionDigits: 1 })} lakh` : ""}
                  {o.company_named === false ? ", company not named in the directions" : ""}
                  {o.role === "SCRIP" ? " (trading in its shares)" : o.role === "GROUP" ? " (group order)" : ""}</span>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}

export function StockDetail({ symbol, onAnalyse, showConvergence }: { symbol: string; onAnalyse?: () => void; showConvergence?: boolean }) {
  const [d, setD] = useState<FrameworkStockDetail | null>(null);
  const [err, setErr] = useState("");
  const screens = useLiveTick("screens");
  useEffect(() => {
    api.getFrameworkStock(symbol).then(setD).catch((e: unknown) => setErr(e instanceof Error ? e.message : "Could not load"));
  }, [symbol, screens]);
  const [why, setWhy] = useState<{ summary: string; major_risks?: string[]; what_would_change_it?: string | null; author: string } | null>(null);
  const [asking, setAsking] = useState(false);
  const [live, setLive] = useState<{ last_price: number | null; change_pct: number | null; as_of: string | null } | null>(null);
  const prices = useLiveTick("prices");
  useEffect(() => { api.nseQuote(symbol).then(setLive).catch(() => setLive(null)); }, [symbol, prices]);
  if (err) return <div className="p-4 text-xs" style={{ color: "var(--accent-red)" }}>{err}</div>;
  if (!d) return <div className="p-4 text-xs" style={{ color: "var(--text-dim)" }}>Loading…</div>;
  const { quality, business_quality: bq, fundamental: f, trend, quantitative: qn, relative_strength: rs, technical: tc, valuation: vl, momentum: mo, decision: dc } = d.detail;
  const horizon = (h?: { quality: number | null; change: number | null; method: string; as_of?: string; reason?: string }, label = "") =>
    !h ? null : h.quality === null ? `${label}: ${h.reason ?? "not available"}` :
      `${label} ${h.quality.toFixed(1)} (${h.change! > 0 ? "+" : ""}${h.change!.toFixed(1)} since, ${h.method}${h.as_of ? ` at ${h.as_of}` : ""})`;
  return (
    <div className="p-4 space-y-4" style={{ background: "var(--glass)" }}>
      <OpenInBar symbol={d.symbol} name={d.company_name} />
      {showConvergence && d.convergence && <ConvergencePanel c={d.convergence} row={d} />}
      <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
        <b style={{ color: "var(--text-primary)" }}>Quality {quality?.score?.toFixed(1) ?? "—"}</b>
        {quality?.band ? ` (${quality.band.toLowerCase().replace("_", " ")})` : ""} = {quality?.formula ?? "—"}.
        {quality?.capped && <span style={{ color: "var(--accent-red)" }}> {quality.capped}.</span>}
        {trend && <> Business trend: <b>{trend.trend.toLowerCase().replace("_", " ")}</b>{trend.reason ? ` — ${trend.reason}` : ""}.</>}
        {live?.last_price != null && (
          <span className="ml-1" title={`NSE live quote${live.as_of ? `, ${live.as_of}` : ""}`}> Price <b style={{ color: "var(--text-primary)" }}>₹{live.last_price.toLocaleString("en-IN")}</b>
            {live.change_pct != null && <span style={{ color: live.change_pct >= 0 ? "var(--accent-green)" : "var(--accent-red)" }}> {live.change_pct >= 0 ? "+" : ""}{live.change_pct.toFixed(2)}%</span>}
            <span style={{ color: "var(--text-dim)" }}> (NSE{live.as_of ? `, ${live.as_of.slice(11, 16)}` : ""})</span>.</span>
        )}
        {onAnalyse && <button onClick={onAnalyse} className="ml-3 underline" style={{ color: "var(--accent-gold-bright)" }}>Run full analysis</button>}
        <a href={`/api/framework/${encodeURIComponent(symbol)}/integrated-report.pdf`} target="_blank" rel="noreferrer"
           className="ml-3 underline" style={{ color: "var(--accent-gold-bright)" }}
           title="One PDF: this framework section, the editorial report (if a full analysis exists) and the deep report (if built). Takes up to a minute.">
          Integrated report (PDF)</a>
      </div>
      {dc?.classification && (
        <div className="rounded-lg p-3 text-xs space-y-1.5" style={{ border: `1px solid ${CLASS_COLOR[dc.classification]}`, color: "var(--text-secondary)" }}>
          <div className="text-sm" style={{ color: "var(--text-primary)" }}>
            <b style={{ color: CLASS_COLOR[dc.classification] }}>{dc.classification}</b> · {dc.action}
            {dc.size && dc.size !== "None" && <> · position size: {dc.size.toLowerCase()}</>}
            {dc.matrix && <span style={{ color: "var(--text-dim)" }}> — {dc.matrix}</span>}
          </div>
          <div>{dc.why.join(". ")}.</div>
          {dc.gates.red_flags.length > 0 && <div style={{ color: "var(--accent-red)" }}>Red flags: {dc.gates.red_flags.join("; ")}</div>}
          <div>
            {dc.interpretation.strong.length > 0 && <>Strong: {dc.interpretation.strong.join(", ")}. </>}
            {dc.interpretation.weak.length > 0 && <>Weak: {dc.interpretation.weak.join(", ")}. </>}
            {dc.interpretation.improving.length > 0 && <>Improving: {dc.interpretation.improving.join(", ")}. </>}
            {dc.interpretation.deteriorating.length > 0 && <>Deteriorating: {dc.interpretation.deteriorating.join(", ")}. </>}
            {dc.interpretation.performance && <>The stock is {dc.interpretation.performance}. </>}
          </div>
          {d.best_alternative && (
            <div>Best alternative in the same basic industry now: <b style={{ color: "var(--text-primary)" }}>{d.best_alternative.symbol}</b> ({d.best_alternative.classification},{" "}
              {d.best_alternative.action.toLowerCase()}, Quality {d.best_alternative.quality?.toFixed(1) ?? "—"}).</div>
          )}
          {d.replacement && (
            <div>Replacement view: {d.replacement.candidate} is better on {d.replacement.why_better.join(", ")} (
              {Object.entries(d.replacement.differences).filter(([, v]) => v !== null).map(([k, v]) => `${k.replace(/_/g, " ")} ${v! > 0 ? "+" : ""}${v}`).join(", ")};
              valuation {d.replacement.valuation.existing?.toLowerCase() ?? "—"} → {d.replacement.valuation.candidate?.toLowerCase() ?? "—"}).</div>
          )}
          <div className="pt-1">
            {why ? (
              <div className="space-y-1">
                <div style={{ color: "var(--text-primary)" }}>{why.summary}</div>
                {why.major_risks && why.major_risks.length > 0 && <div>Major risks: {why.major_risks.join("; ")}.</div>}
                {why.what_would_change_it && <div>What would change it: {why.what_would_change_it}</div>}
                <div style={{ color: "var(--text-dim)" }}>Written by {why.author && why.author !== "rules" ? `${why.author} from the numbers above, checked against the decision` : "the rules (model unavailable or its answer disagreed with the decision)"}.</div>
              </div>
            ) : (
              <button disabled={asking} onClick={() => { setAsking(true); api.explainFramework(d.symbol).then(setWhy).finally(() => setAsking(false)); }}
                      className="underline" style={{ color: "var(--accent-gold-bright)" }}>{asking ? "Writing the explanation…" : "Explain this decision"}</button>
            )}
          </div>
        </div>
      )}
      {(mo || d.sector_rank) && (
        <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
          {mo && <><b style={{ color: "var(--text-primary)" }}>Quality momentum: {mo.direction.toLowerCase().replace("_", " ")}</b>.{" "}
            {[horizon(mo["6m"], "6 months ago"), horizon(mo["12m"], "12 months ago")].filter(Boolean).join("; ")}.{" "}</>}
          {d.sector_rank && <>Quality ranks #{d.sector_rank.rank} of {d.sector_rank.of} in {d.sector_rank.group} ({d.sector_rank.label}).</>}
        </div>
      )}
      <div className="grid gap-5 lg:grid-cols-2">
        {f && <PartsTable title="Fundamental" total={f.score} parts={f.components} />}
        {bq && <PartsTable title="Business quality" total={bq.score} parts={bq.components} />}
        {qn && <PartsTable title="Quantitative" total={qn.score} parts={qn.components} />}
        {rs && <PartsTable title={`Relative strength${rs.as_of ? ` (prices to ${rs.as_of})` : ""}`} total={rs.score} parts={rs.components} />}
        {tc && <PartsTable title="Technical" total={tc.score} parts={tc.components} />}
        {vl && <PartsTable title={`Valuation${vl.view ? ` — ${vl.view.toLowerCase()}` : ""}`} total={vl.score} parts={vl.components} />}
      </div>
      {/* R11: momentum factors across the market, for context only; the scores above do not use them */}
      <div><div className="text-xs font-semibold mb-1.5" style={{ color: "var(--text-primary)" }}>Factor context</div><FactorStrip stockId={symbol} /></div>
      {rs?.why_holding_up && (
        <div className="text-xs rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}>
          <b style={{ color: "var(--text-primary)" }}>Holding up while its sector is weak</b> (sector down over {rs.why_holding_up.sector_weak_over.join(" and ")},
          stock 10%+ ahead over {rs.why_holding_up.stock_ahead_of_sector_over.join(" and ")}). Why, from the business data: {rs.why_holding_up.reasons.join("; ")}.
        </div>
      )}
      {vl && (
        <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
          {vl.interpretation && <><b style={{ color: "var(--text-primary)" }}>Quality and price together:</b> {vl.interpretation}. </>}
          {vl.market_cap_cr !== undefined && <>Market cap ₹{Math.round(vl.market_cap_cr).toLocaleString("en-IN")} cr ({vl.market_cap_source}),
          trailing profit {vl.ttm_profit_cr === null ? "—" : `₹${Math.round(vl.ttm_profit_cr).toLocaleString("en-IN")} cr`}
          {vl.pe ? `, P/E ${vl.pe}` : ""}. </>}{vl.ttm_note ?? ""}{vl.reason ?? ""}
        </div>
      )}
      {d.sector_flow && (
        <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
          <b style={{ color: "var(--text-primary)" }}>Foreign money in {d.sector_flow.sector}:</b>{" "}
          FPIs were net {d.sector_flow.net_cr >= 0 ? "buyers" : "sellers"} of ₹{Math.abs(Math.round(d.sector_flow.net_cr)).toLocaleString("en-IN")} crore
          over the last {d.sector_flow.fortnights} fortnights to {d.sector_flow.period_end}
          {d.sector_flow.net_pct_of_holding !== null ? ` (${d.sector_flow.net_pct_of_holding > 0 ? "+" : ""}${d.sector_flow.net_pct_of_holding}% of what they hold there)` : ""},
          #{d.sector_flow.rank} of {d.sector_flow.of} sectors. <span style={{ color: "var(--text-dim)" }}>NSDL; for context, not part of Relative Strength or any score.</span>
        </div>
      )}
      {d.estimates && (
        <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
          <b style={{ color: "var(--text-primary)" }}>Analyst estimates:</b>{" "}
          consensus EPS for the {d.estimates.estimate_for} is ₹{d.estimates.eps_now.toFixed(2)}
          {d.estimates.revision_pct !== null ? `, ${d.estimates.revision_pct > 0 ? "+" : ""}${d.estimates.revision_pct.toFixed(1)}% over ${d.estimates.over}` : ""}
          {d.estimates.raised_30d !== null || d.estimates.cut_30d !== null ? ` (${d.estimates.raised_30d ?? 0} raised, ${d.estimates.cut_30d ?? 0} cut in 30 days)` : ""}
          {d.estimates.analysts ? `, ${d.estimates.analysts} analysts` : ""}.{" "}
          <span style={{ color: "var(--text-dim)" }}>{d.estimates.source}, {d.estimates.as_of}; for context, not part of any score.</span>
        </div>
      )}
      {d.market && <div className="text-xs" style={{ color: "var(--text-secondary)" }}><b style={{ color: "var(--text-primary)" }}>Sector:</b> {d.market.index} is {QUADRANT[d.market.quadrant].label.toLowerCase()} against the Nifty 50, price state {d.market.price_state?.toLowerCase() ?? "unknown"}. <span style={{ color: "var(--text-dim)" }}>From the Market Structure page; it changes no score.</span></div>}
      {d.trendline && <div className="text-xs" style={{ color: "var(--text-secondary)" }}><b style={{ color: "var(--text-primary)" }}>Trendline:</b> {trendlineText(d.trendline)}, {Math.abs(d.trendline.distance_pct).toFixed(1)}% {d.trendline.distance_pct >= 0 ? "under" : "above"} the line. <span style={{ color: "var(--text-dim)" }}>From the Trendline Pressure page; it changes no score.</span></div>}
      {d.risk && <RiskPanel risk={d.risk} />}
      {showConvergence && <CompanyKpis symbol={d.symbol} />}
      <div className="text-[11px] space-y-1" style={{ color: "var(--text-dim)" }}>
        {f?.double_in && <div>Doubling: {facts(f.double_in as Part)} · rates {JSON.stringify((f.double_in as Record<string, unknown>).growth_pct_per_year)}</div>}
        {bq && <div>Business quality from {bq.source ?? "no Screener history"} ({bq.years_on_record} years). Not measured: {bq.not_measured.join(", ")}.</div>}
      </div>
    </div>
  );
}
