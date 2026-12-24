import { ChartLink } from "./ChartLink";
import { useEffect, useState } from "react";
import { useExplain } from "../../insights/useExplain";
import { GlanceName } from "./StockGlance";
import { ArrowDown, ArrowUp } from "lucide-react";
import { api } from "../../api";
import type { CompanyScoreRow, QuickGrowthKey, ScoreKey } from "../../types";
import { Slot } from "../../daylight/AppFrame";
import { Button, Card, Note, RangeSlider as DlRange, ScoreCell, Segmented } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";

type DisplayKey = ScoreKey | QuickGrowthKey;

const BASE_SCORES: { key: DisplayKey; label: string }[] = [
  { key: "growth", label: "Growth" },
  { key: "profitability", label: "Profitability" },
  { key: "cash_flow", label: "Cash Flow" },
  { key: "balance_sheet", label: "Balance Sheet" },
  { key: "efficiency", label: "Efficiency" },
  { key: "valuation", label: "Valuation" },
  { key: "overall", label: "Overall" },
];
// Quick Screener only — the two components blended into `growth` (see
// types.ts's QuickGrowthKey doc comment). Inserted right after "Growth" so
// the blend and its two ingredients sit together.
const QUICK_GROWTH_SPLIT: { key: DisplayKey; label: string }[] = [
  { key: "growth_annual", label: "Growth (Annual)" },
  { key: "growth_quarterly", label: "Growth (Quarterly)" },
];

const picksKey = (source: string) => `screener-picks-${source}`;
function loadPicks(source: string): CompanyScoreRow[] {
  try {
    return JSON.parse(localStorage.getItem(picksKey(source)) ?? "[]");
  } catch {
    return [];
  }
}
function savePicks(source: string, picks: CompanyScoreRow[]) {
  try {
    localStorage.setItem(picksKey(source), JSON.stringify(picks));
  } catch { /* private window: picks last until the page closes */ }
}

// short headers for the table (the full names stay in the header's tooltip and on the score filters)
const SHORT_HEAD: Record<string, string> = { growth: "Growth", growth_annual: "G. annual", growth_quarterly: "G. qtrly", profitability: "Profit.",
  cash_flow: "Cash flow", balance_sheet: "Balance", efficiency: "Effic.", valuation: "Value", overall: "Overall" };

type Range = [number, number];
const FULL: Range = [0, 100];
const emptyRanges = (scores: { key: DisplayKey }[]): Record<DisplayKey, Range> =>
  Object.fromEntries(scores.map((s) => [s.key, [...FULL]])) as Record<DisplayKey, Range>;
const isActive = (r: Range) => r[0] > FULL[0] || r[1] < FULL[1];

const MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];
// Recent IPOs only ever need a shortish lookback — a 15-year window keeps
// the year dropdown quick to scan instead of listing every year NSE has
// ever had a listing in.
const IPO_FILTER_YEARS = Array.from({ length: 15 }, (_, i) => new Date().getFullYear() - i);

const fmtDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—";

interface Props {
  // "full": scores from completed full analyses (row opens the analysis).
  // "quick": Yahoo-only quick scores, a separate table (row offers "Full analysis").
  source: "full" | "quick";
  onViewAnalysis?: (analysisId: string) => void;
  onAnalyse?: (stockId: string) => void;
  /** Daylight frame (Quick screener page): the source switch and actions go in the tabs row, the score filters in the right column */
  framed?: boolean;
}

const COPY = {
  full: {
    eyebrow: "Score Screener",
    title: "Filter analysed companies by score",
    hint: "Drag the handles on any score (0–100) — filters combine. Scores refresh each time a company is re-analysed.",
  },
  quick: {
    eyebrow: "Quick Screener",
    title: "Screen every stock on quick scores",
    hint: "Drag the handles on any score (0–100) — filters combine. Yahoo-only estimates; shortlist here, then run a full analysis.",
  },
} as const;

export default function ScoreScreener({ source, onViewAnalysis, onAnalyse, framed = false }: Props) {
  // Quick Screener adds the two growth components right after "Growth";
  // the full Score Screener (fa_company_scores has no equivalent columns
  // yet) sticks to the base six-plus-overall set.
  const SCORES: { key: DisplayKey; label: string }[] = source === "quick"
    ? [BASE_SCORES[0], ...QUICK_GROWTH_SPLIT, ...BASE_SCORES.slice(1)]
    : BASE_SCORES;

  const [ranges, setRanges] = useState<Record<DisplayKey, Range>>(() => emptyRanges(SCORES));
  const [sortBy, setSortBy] = useState<DisplayKey | "scored_at" | "ipo_listing_date">("overall");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [search, setSearch] = useState("");
  const [sector, setSector] = useState("");
  const [sectors, setSectors] = useState<string[]>([]);
  const [ipoOnly, setIpoOnly] = useState(false);
  // Month/year chooser, not a raw date input — "" = no cutoff on either.
  const [ipoSinceMonth, setIpoSinceMonth] = useState("");
  const [ipoSinceYear, setIpoSinceYear] = useState("");
  const ipoSince = ipoSinceMonth && ipoSinceYear ? `${ipoSinceYear}-${ipoSinceMonth}-01` : "";
  const [rows, setRows] = useState<CompanyScoreRow[]>([]);
  const [total, setTotal] = useState(0);
  // Stocks ticked along the way: they stay at the top whatever is searched or filtered next.
  const [picked, setPicked] = useState<CompanyScoreRow[]>(() => loadPicks(source));
  const [picksOnly, setPicksOnly] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getSectors().then((r) => setSectors(r.sectors)).catch(() => setSectors([]));
  }, []);

  // Reset filters when switching source (full <-> quick) — the two have
  // different filterable key sets (growth_annual/growth_quarterly are
  // Quick Screener only), so a stale range object from the other source
  // would carry keys the new source's SCORES list doesn't render.
  useEffect(() => {
    setRanges(emptyRanges(SCORES));
    setSortBy("overall");
    setPicked(loadPicks(source));
    setPicksOnly(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source]);

  useEffect(() => {
    const params: Record<string, string> = { sort_by: sortBy, order, limit: "100" };
    if (search.trim()) params.q = search.trim();
    if (sector) params.sector = sector;
    if (ipoOnly) params.ipo_only = "true";
    if (ipoOnly && ipoSince) params.ipo_since = ipoSince;
    for (const { key } of SCORES) {
      if (ranges[key][0] > FULL[0]) params[`min_${key}`] = String(ranges[key][0]);
      if (ranges[key][1] < FULL[1]) params[`max_${key}`] = String(ranges[key][1]);
    }
    const t = setTimeout(() => {
      (source === "quick" ? api.getQuickScores(params) : api.getCompanyScores(params))
        .then((r) => { setRows(r.results); setTotal(r.total); setError(""); })
        .catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed to load scores"));
    }, 300);
    return () => clearTimeout(t);
  }, [ranges, sortBy, order, search, sector, ipoOnly, ipoSince, source]);

  // The full-analysis list sits on a page with a summary of its own; ticked rows alone are the reader's own choice, not a list.
  useExplain(source === "quick" ? "qs.list" : null, picksOnly ? null : {
    q: search.trim() || undefined, sector: sector || undefined, ipo_only: ipoOnly, ipo_since: (ipoOnly && ipoSince) || undefined,
    ranges: Object.fromEntries(SCORES.filter(({ key }) => isActive(ranges[key])).map(({ key }) => [key, ranges[key]])) });

  const anyFilter = SCORES.some(({ key }) => isActive(ranges[key])) || search !== "" || sector !== "" || ipoOnly;
  const clickSort = (key: DisplayKey | "scored_at" | "ipo_listing_date") => {
    if (sortBy === key) setOrder((o) => (o === "desc" ? "asc" : "desc"));
    else { setSortBy(key); setOrder("desc"); }
  };
  const SortIcon = order === "desc" ? ArrowDown : ArrowUp;

  const updatePicks = (next: CompanyScoreRow[]) => {
    setPicked(next);
    savePicks(source, next);
    if (next.length === 0) setPicksOnly(false);
  };
  const togglePick = (r: CompanyScoreRow) =>
    updatePicks(picked.some((p) => p.stock_id === r.stock_id) ? picked.filter((p) => p.stock_id !== r.stock_id) : [...picked, r]);
  const clearPicks = () => updatePicks([]);

  // Newest scores where the stock is in the current results; the table's sort applies to picks too
  const latest = new Map(rows.map((r) => [r.stock_id, r]));
  const pickedRows = picked.map((p) => latest.get(p.stock_id) ?? p).sort((a, b) => {
    const x = a[sortBy as keyof CompanyScoreRow], y = b[sortBy as keyof CompanyScoreRow];
    if (x === null || x === undefined) return 1;
    if (y === null || y === undefined) return -1;
    return (x < y ? -1 : x > y ? 1 : 0) * (order === "desc" ? -1 : 1);
  });
  const pickedIds = new Set(picked.map((p) => p.stock_id));
  const otherRows = rows.filter((r) => !pickedIds.has(r.stock_id));
  const columns = SCORES.length + (source === "quick" ? 4 : 3) + (ipoOnly ? 1 : 0);

  const clearAll = () => { setRanges(emptyRanges(SCORES)); setSearch(""); setSector(""); setIpoOnly(false); setIpoSinceMonth(""); setIpoSinceYear(""); };
  const setIpo = (v: boolean) => { setIpoOnly(v); if (!v) { setIpoSinceMonth(""); setIpoSinceYear(""); } };
  // "Full analysis for N selected": one analysis per ticked stock (the last one opens, the rest run in the background list)
  const analyseSelected = () => {
    if (!onAnalyse || !picked.length) return;
    if (picked.length > 1 && !window.confirm(`Start a full analysis for each of the ${picked.length} ticked stocks?`)) return;
    picked.forEach((p) => onAnalyse(p.stock_id));
  };

  const renderRow = (r: CompanyScoreRow, pinned: boolean) => (
    <tr key={r.stock_id} style={{ cursor: source === "full" && r.analysis_id ? "pointer" : undefined, background: pinned ? "var(--row-hover)" : undefined }}
        onClick={() => source === "full" && r.analysis_id && onViewAnalysis?.(r.analysis_id)}>
      <td onClick={(e) => e.stopPropagation()} style={{ width: 28 }}>
        <input type="checkbox" checked={pinned} onChange={() => togglePick(r)} aria-label={`Pick ${r.company_name}`}
               title={pinned ? "Remove from your picks" : "Keep at the top"} style={{ accentColor: "var(--blue)", cursor: "pointer", width: 15, height: 15 }} />
      </td>
      <td>
        <span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
          <span style={{ minWidth: 0 }}>
            <span className="r" style={{ gap: 4 }}><GlanceName stockId={r.stock_id ?? r.symbol} className="dl-sym"><span>{r.symbol}</span></GlanceName><ChartLink symbol={r.symbol} stockId={r.stock_id ?? undefined} /></span>
            <span className="dl-nm" style={{ display: "block" }}>{r.company_name}{r.sector ? ` · ${r.sector}` : ""}</span>
          </span></span>
      </td>
      {ipoOnly && <td className="dl-r mut" style={{ whiteSpace: "nowrap" }}>{fmtDate(r.ipo_listing_date)}</td>}
      {SCORES.map(({ key }) => <td key={key} className="dl-r"><ScoreCell value={r[key]} main={key === "overall"} /></td>)}
      <td className="dl-r mut" style={{ whiteSpace: "nowrap" }}
          title={r.latest_quarter_end ? `Latest reported quarter at scoring: ${fmtDate(r.latest_quarter_end)}` : r.latest_fy ? `Yahoo data through ${r.latest_fy}` : undefined}>
        {r.scored_at ? new Date(r.scored_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—"}
      </td>
      {source === "quick" && <td className="dl-r"><Button variant="panel" style={{ height: 32 }} onClick={() => onAnalyse?.(r.stock_id)}>Full analysis</Button></td>}
    </tr>
  );

  const sourceSwitch = (
    <>
      <Segmented label="Which stocks" value={ipoOnly ? "ipo" : "all"} onChange={(v) => setIpo(v === "ipo")}
                 options={[{ id: "all", label: "All stocks" }, { id: "ipo", label: "Recent IPOs" }]} />
      {ipoOnly && (
        <span className="dl-pill" style={{ height: 44, gap: 6, fontSize: 12.5 }}>
          <span className="mut">Listed on/after</span>
          <select aria-label="Listed on or after: month" value={ipoSinceMonth} onChange={(e) => setIpoSinceMonth(e.target.value)} className="dl-field" style={{ height: 32 }}>
            <option value="">Month</option>{MONTHS.map((m, i) => <option key={m} value={String(i + 1).padStart(2, "0")}>{m}</option>)}</select>
          <select aria-label="Listed on or after: year" value={ipoSinceYear} onChange={(e) => setIpoSinceYear(e.target.value)} className="dl-field" style={{ height: 32 }}>
            <option value="">Year</option>{IPO_FILTER_YEARS.map((y) => <option key={y} value={String(y)}>{y}</option>)}</select>
          {(ipoSinceMonth || ipoSinceYear) && <button className="mut" title="Clear date" aria-label="Clear date" onClick={() => { setIpoSinceMonth(""); setIpoSinceYear(""); }}>×</button>}
        </span>
      )}
      {picked.length > 0 && onAnalyse && <Button className="tall" style={{ order: 2 }} onClick={analyseSelected}>Full analysis for {picked.length} selected</Button>}
    </>
  );
  const filters = (
    <Card className="dl-filters" title="Score filters" right={anyFilter ? <button className="mut" style={{ fontSize: 12 }} onClick={clearAll}>Reset</button> : undefined}>
      <Note>{COPY[source].hint}</Note>
      <div className={framed ? undefined : "dl-score-grid"}>
      {SCORES.map(({ key, label }) => (
        <div key={key}>
          <div className="r" style={{ justifyContent: "space-between", marginTop: 12, fontSize: 12.5 }}>
            <span>{label}</span><span className={isActive(ranges[key]) ? "" : "mut"} style={{ fontSize: 11.5, color: isActive(ranges[key]) ? "var(--sel-fg)" : undefined }}>{ranges[key][0]}–{ranges[key][1]}</span>
          </div>
          <DlRange min={0} max={100} value={ranges[key]} label={label} onChange={(v) => setRanges((r) => ({ ...r, [key]: v }))} />
        </div>
      ))}
      </div>
    </Card>
  );

  return (
    <>
      {framed ? <><Slot name="tabs">{sourceSwitch}</Slot><Slot name="right">{filters}</Slot></>
        : <><div className="r" style={{ gap: 8, flexWrap: "wrap" }}>{sourceSwitch}</div>{filters}</>}
      <section className="dl-tbl" aria-label={COPY[source].title} style={framed ? { flex: "1 0 auto" } : undefined}>
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 260px" }}>
            <div className="ttl">{COPY[source].title}</div>
            <div className="dl-note">{source === "quick" ? "Yahoo-only estimates. Shortlist here, then run a full analysis." : "Scores refresh each time a company is re-analysed."}</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 200 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or symbol" aria-label="Search name or symbol" /></label>
            <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{sectors.map((sec) => <option key={sec} value={sec}>{sec}</option>)}</select>
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th aria-label="Pick" style={{ width: 28 }} />
                <th>Company</th>
                {ipoOnly && <th className="dl-r" style={{ cursor: "pointer" }} onClick={() => clickSort("ipo_listing_date")}>Listed{sortBy === "ipo_listing_date" && <SortIcon size={11} className="inline ml-0.5" />}</th>}
                {SCORES.map(({ key, label }) => (
                  <th key={key} className="dl-r" title={label} style={{ cursor: "pointer", color: sortBy === key ? "var(--sel-fg)" : undefined }} onClick={() => clickSort(key)}
                      aria-sort={sortBy === key ? (order === "desc" ? "descending" : "ascending") : undefined}>
                    {SHORT_HEAD[key] ?? label}{sortBy === key && <SortIcon size={11} className="inline ml-0.5" />}</th>))}
                <th className="dl-r" style={{ cursor: "pointer" }} onClick={() => clickSort("scored_at")}>Scored{sortBy === "scored_at" && <SortIcon size={11} className="inline ml-0.5" />}</th>
                {source === "quick" && <th />}
              </tr>
            </thead>
            <tbody>
              {pickedRows.length > 0 && (
                <tr><td colSpan={columns} style={{ height: 38 }}>
                  <span style={{ fontWeight: 600 }}>Your picks ({pickedRows.length})</span>
                  <label className="mut" style={{ marginLeft: 16, cursor: "pointer" }}>
                    <input type="checkbox" checked={picksOnly} onChange={(e) => setPicksOnly(e.target.checked)} style={{ marginRight: 4, accentColor: "var(--blue)" }} />Only my picks</label>
                  <button onClick={clearPicks} className="mut" style={{ marginLeft: 16, textDecoration: "underline" }}>Clear picks</button>
                </td></tr>
              )}
              {pickedRows.map((r) => renderRow(r, true))}
              {!picksOnly && pickedRows.length > 0 && otherRows.length > 0 && <tr><td colSpan={columns} className="mut" style={{ height: 38, fontWeight: 600 }}>All results</td></tr>}
              {!picksOnly && otherRows.map((r) => renderRow(r, false))}
              {rows.length === 0 && pickedRows.length === 0 && !error && (
                <tr><td colSpan={columns} className="mut" style={{ textAlign: "center", height: 80 }}>
                  {source === "quick" ? "No scored companies match these filters yet." : "No analysed companies match these filters."}</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="foot">
          <span>{total.toLocaleString("en-IN")} {total === 1 ? "company" : "companies"} match{rows.length < total ? ` · showing top ${rows.length}` : ""}. Tick stocks to keep them at the top or send them to full analysis.</span>
          {anyFilter && <button className="mut" style={{ textDecoration: "underline", whiteSpace: "nowrap" }} onClick={clearAll}>Clear filters</button>}
        </div>
      </section>
    </>
  );
}
