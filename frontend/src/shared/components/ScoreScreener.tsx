import { ChartLink } from "./ChartLink";
import { useEffect, useState } from "react";
import { GlanceName } from "./StockGlance";
import { ArrowDown, ArrowUp } from "lucide-react";
import { api } from "../../api";
import type { CompanyScoreRow, QuickGrowthKey, ScoreKey } from "../../types";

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

type Range = [number, number];
const FULL: Range = [0, 100];
const emptyRanges = (scores: { key: DisplayKey }[]): Record<DisplayKey, Range> =>
  Object.fromEntries(scores.map((s) => [s.key, [...FULL]])) as Record<DisplayKey, Range>;
const isActive = (r: Range) => r[0] > FULL[0] || r[1] < FULL[1];

function RangeSlider({ value, onChange }: { value: Range; onChange: (v: Range) => void }) {
  const [lo, hi] = value;
  return (
    <div className="dual-range">
      <div className="dual-range-track" />
      <div className="dual-range-fill" style={{ left: `${lo}%`, right: `${100 - hi}%` }} />
      <input type="range" min={0} max={100} step={1} value={lo} aria-label="minimum"
             style={{ zIndex: lo > 90 ? 2 : 1 }}
             onChange={(e) => onChange([Math.min(Number(e.target.value), hi), hi])} />
      <input type="range" min={0} max={100} step={1} value={hi} aria-label="maximum"
             onChange={(e) => onChange([lo, Math.max(Number(e.target.value), lo)])} />
    </div>
  );
}

const scoreColor = (v: number | null) =>
  v === null ? "var(--text-dim)" : v >= 70 ? "var(--accent-green)" : v >= 50 ? "var(--accent-gold)" : "var(--accent-red)";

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

export default function ScoreScreener({ source, onViewAnalysis, onAnalyse }: Props) {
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

  const renderRow = (r: CompanyScoreRow, pinned: boolean) => (
              <tr key={r.stock_id} className={source === "full" && r.analysis_id ? "cursor-pointer" : ""}
                  onClick={() => source === "full" && r.analysis_id && onViewAnalysis?.(r.analysis_id)}
                  style={{ borderTop: "1px solid var(--border-subtle)", background: pinned ? "rgba(var(--accent-gold-rgb),0.07)" : undefined }}>
                <td className="py-2 pr-2" onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" checked={pinned} onChange={() => togglePick(r)} aria-label={`Pick ${r.company_name}`}
                         title={pinned ? "Remove from your picks" : "Keep at the top"} className="cursor-pointer" style={{ accentColor: "var(--accent-gold)" }} />
                </td>
                <td className="py-2 pr-3">
                  <GlanceName stockId={r.stock_id ?? r.symbol} className="font-semibold"><span style={{ color: "var(--text-primary)" }}>{r.company_name}</span></GlanceName>
                  <ChartLink symbol={r.symbol} stockId={r.stock_id ?? undefined} />
                  <div className="text-[11px]" style={{ color: "var(--text-dim)" }}>{r.symbol}{r.sector ? ` · ${r.sector}` : ""}</div>
                </td>
                {ipoOnly && (
                  <td className="text-right py-2 px-2 text-[11px] whitespace-nowrap" style={{ color: "var(--text-dim)" }}>
                    {fmtDate(r.ipo_listing_date)}
                  </td>
                )}
                {SCORES.map(({ key }) => (
                  <td key={key} className="text-right py-2 px-2 tabular-nums font-semibold" style={{ color: scoreColor(r[key]) }}>
                    {r[key] === null ? "—" : r[key]!.toFixed(0)}
                  </td>
                ))}
                <td className="text-right py-2 pl-3 text-[11px] whitespace-nowrap" style={{ color: "var(--text-dim)" }}
                    title={r.latest_quarter_end ? `Latest reported quarter at scoring: ${fmtDate(r.latest_quarter_end)}`
                      : r.latest_fy ? `Yahoo data through ${r.latest_fy}` : undefined}>
                  {fmtDate(r.scored_at)}
                </td>
                {source === "quick" && (
                  <td className="text-right py-2 pl-3">
                    <button className="text-[11px] px-2.5 py-1 rounded-md whitespace-nowrap"
                            onClick={() => onAnalyse?.(r.stock_id)}
                            style={{ color: "var(--accent-gold-bright)", border: "1px solid rgba(var(--accent-gold-rgb),0.35)" }}>
                      Full analysis
                    </button>
                  </td>
                )}
              </tr>
  );

  return (
    <div className="card-rich p-6">
      <div className="flex items-start justify-between gap-4 flex-wrap mb-4">
        <div>
          <p className="eyebrow">{COPY[source].eyebrow}</p>
          <h2 className="text-lg font-semibold" style={{ color: "var(--text-primary)" }}>
            {COPY[source].title}
          </h2>
          <p className="text-xs mt-1" style={{ color: "var(--text-dim)" }}>{COPY[source].hint}</p>
        </div>
        {anyFilter && (
          <button className="text-xs px-3 py-1.5 rounded-md" onClick={() => { setRanges(emptyRanges(SCORES)); setSearch(""); setSector(""); setIpoOnly(false); setIpoSinceMonth(""); setIpoSinceYear(""); }}
                  style={{ color: "var(--text-secondary)", border: "1px solid var(--border-subtle)" }}>
            Clear filters
          </button>
        )}
      </div>

      <div className="flex flex-wrap gap-3 mb-4">
        <input type="text" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or symbol…"
               className="rounded-md px-3 py-1.5 text-xs w-56"
               style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }} />
        <select value={sector} onChange={(e) => setSector(e.target.value)}
                className="rounded-md px-3 py-1.5 text-xs"
                style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}>
          <option value="">All sectors</option>
          {sectors.map((sec) => <option key={sec} value={sec}>{sec}</option>)}
        </select>
        <label className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs cursor-pointer select-none"
               style={{ background: ipoOnly ? "rgba(var(--accent-gold-rgb),0.12)" : "var(--bg-card)",
                        border: `1px solid ${ipoOnly ? "rgba(var(--accent-gold-rgb),0.45)" : "var(--border-subtle)"}`,
                        color: ipoOnly ? "var(--accent-gold-bright)" : "var(--text-secondary)" }}>
          <input type="checkbox" checked={ipoOnly}
                 onChange={(e) => { setIpoOnly(e.target.checked); if (!e.target.checked) { setIpoSinceMonth(""); setIpoSinceYear(""); } }}
                 className="accent-current" />
          Recent IPOs only
        </label>
        {ipoOnly && (
          <div className="flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs"
               style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}>
            <span>Listed on/after</span>
            <select value={ipoSinceMonth} onChange={(e) => setIpoSinceMonth(e.target.value)}
                    className="bg-transparent text-xs" style={{ color: "var(--text-primary)" }}>
              <option value="">Month</option>
              {MONTHS.map((m, i) => (
                <option key={m} value={String(i + 1).padStart(2, "0")}>{m}</option>
              ))}
            </select>
            <select value={ipoSinceYear} onChange={(e) => setIpoSinceYear(e.target.value)}
                    className="bg-transparent text-xs" style={{ color: "var(--text-primary)" }}>
              <option value="">Year</option>
              {IPO_FILTER_YEARS.map((y) => (
                <option key={y} value={String(y)}>{y}</option>
              ))}
            </select>
            {(ipoSinceMonth || ipoSinceYear) && (
              <button onClick={() => { setIpoSinceMonth(""); setIpoSinceYear(""); }}
                      className="text-xs" style={{ color: "var(--text-dim)" }} title="Clear date">
                ×
              </button>
            )}
          </div>
        )}
      </div>

      <div className={`grid grid-cols-2 md:grid-cols-4 ${source === "quick" ? "xl:grid-cols-9" : "xl:grid-cols-7"} gap-x-4 gap-y-3 mb-5`}>
        {SCORES.map(({ key, label }) => (
          <div key={key}>
            <div className="flex items-baseline justify-between mb-0.5">
              <p className="text-[11px] font-semibold" style={{ color: "var(--text-secondary)" }}>{label}</p>
              <p className="text-[11px] tabular-nums"
                 style={{ color: isActive(ranges[key]) ? "var(--accent-gold-bright)" : "var(--text-dim)" }}>
                {ranges[key][0]}–{ranges[key][1]}
              </p>
            </div>
            <RangeSlider value={ranges[key]} onChange={(v) => setRanges((r) => ({ ...r, [key]: v }))} />
          </div>
        ))}
      </div>

      {error && <p className="text-sm mb-3" style={{ color: "var(--accent-red)" }}>{error}</p>}
      <p className="text-xs mb-2" style={{ color: "var(--text-dim)" }}>
        {total} {total === 1 ? "company" : "companies"} match{rows.length < total ? ` · showing top ${rows.length}` : ""}
      </p>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr style={{ color: "var(--text-dim)" }} className="text-[11px] uppercase tracking-wide">
              <th className="w-6" aria-label="Pick" />
              <th className="text-left py-2 pr-3 font-semibold">Company</th>
              {ipoOnly && (
                <th className="text-right py-2 px-2 font-semibold cursor-pointer select-none whitespace-nowrap" onClick={() => clickSort("ipo_listing_date")}>
                  Listed{sortBy === "ipo_listing_date" && <SortIcon size={11} className="inline ml-0.5" />}
                </th>
              )}
              {SCORES.map(({ key, label }) => (
                <th key={key} className="text-right py-2 px-2 font-semibold cursor-pointer select-none whitespace-nowrap" onClick={() => clickSort(key)}>
                  {label}{sortBy === key && <SortIcon size={11} className="inline ml-0.5" />}
                </th>
              ))}
              <th className="text-right py-2 pl-3 font-semibold cursor-pointer select-none whitespace-nowrap" onClick={() => clickSort("scored_at")}>
                Scored{sortBy === "scored_at" && <SortIcon size={11} className="inline ml-0.5" />}
              </th>
              {source === "quick" && <th className="pl-3" />}
            </tr>
          </thead>
          <tbody>
            {pickedRows.length > 0 && (
              <tr>
                <td colSpan={columns} className="pt-3 pb-1.5 text-[11px]" style={{ color: "var(--accent-gold-bright)" }}>
                  <span className="font-semibold">Your picks ({pickedRows.length})</span>
                  <label className="ml-4 cursor-pointer select-none" style={{ color: "var(--text-secondary)" }}>
                    <input type="checkbox" checked={picksOnly} onChange={(e) => setPicksOnly(e.target.checked)} className="mr-1" style={{ accentColor: "var(--accent-gold)" }} />
                    Only my picks
                  </label>
                  <button onClick={clearPicks} className="ml-4 underline" style={{ color: "var(--text-dim)" }}>Clear picks</button>
                </td>
              </tr>
            )}
            {pickedRows.map((r) => renderRow(r, true))}
            {!picksOnly && pickedRows.length > 0 && otherRows.length > 0 && (
              <tr><td colSpan={columns} className="pt-3 pb-1.5 text-[11px] font-semibold" style={{ color: "var(--text-dim)" }}>All results</td></tr>
            )}
            {!picksOnly && otherRows.map((r) => renderRow(r, false))}
            {rows.length === 0 && pickedRows.length === 0 && !error && (
              <tr><td colSpan={columns} className="py-6 text-center text-sm" style={{ color: "var(--text-dim)" }}>
                {source === "quick" ? "No scored companies match these filters yet." : "No analysed companies match these filters."}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
