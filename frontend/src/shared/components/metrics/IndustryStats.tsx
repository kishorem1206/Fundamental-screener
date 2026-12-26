// R3: a company against every listed company in its NSE basic industry (or its industry when the basic industry is
// small). Each ratio shows the median, P25–P75 and n, with a range bar that marks the company inside the middle
// half. A rank line follows: by the framework's quality score and by market cap.
// Display only: backend app/fundamental/framework/peer_stats.py reads the stored Screener figures; nothing feeds a
// score.
import { useEffect, useState } from "react";
import { req } from "../../../api/client";
import { MetricHead, MetricRow } from "./MetricRow";
import { RangeBar } from "./RangeBar";
import { fixed } from "../../lib/display";

interface Ratio { key: string; label: string; definition: string; higher_is_better: boolean; value: number | null; p25: number | null; median: number | null;
  p75: number | null; n: number; percentile: number | null; too_few: boolean }
interface Rank { rank: number | null; of: number; leader: string | null; leader_name: string | null; leader_value: number | null }
export interface IndustryStatsData { symbol: string; lender: boolean; level: string; group: string | null; companies: number; with_figures: number; basis: string | null; fiscal_year: string | null;
  ratios: Ratio[]; rank: { quality: Rank; market_cap: Rank }; source: string }

const PCT = new Set(["roce", "roe", "opm", "revenue_cagr_3y"]);
/** One format per ratio, used for the value and its peer figures alike. */
export function fmtRatio(key: string, v: number | null): string {
  if (v == null) return "—";
  if (PCT.has(key)) return `${fixed(v, 1)}%`;
  if (key === "fcf_to_pat") return `${fixed(v * 100, 0)}%`;
  if (key === "debtor_days") return `${fixed(v, 0)} d`;
  return `${fixed(v, 2)}x`;
}
const pctColor = (p: number | null) => (p == null ? "var(--text-dim)" : p >= 75 ? "var(--accent-green)" : p >= 50 ? "var(--accent-gold-bright)" : p >= 25 ? "var(--accent-yellow)" : "var(--accent-red)");

export function useIndustryStats(stockId: string | null) {
  const [data, setData] = useState<IndustryStatsData | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!stockId) return;
    let live = true;
    setData(null); setErr(null);
    req<IndustryStatsData>(`/technical/chart/screen/industry?symbol=${encodeURIComponent(stockId)}`).then((d) => live && setData(d)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  return { data, err };
}

export function IndustryStats({ stockId, compact = false }: { stockId: string; compact?: boolean }) {
  const { data, err } = useIndustryStats(stockId);
  if (err) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>{err}</p>;
  if (!data) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>Reading the industry…</p>;
  const levelWord = data.level === "basic_industry" ? "basic industry" : data.level === "industry" ? "industry (the basic industry has too few companies)" : "group";
  const q = data.rank.quality, m = data.rank.market_cap;
  return (
    <div data-testid="industry-stats">
      <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>
        Against the <b className="num">{data.with_figures}</b> of {data.companies} listed companies with {data.basis === "STANDALONE" ? "standalone" : "consolidated"} figures for the same year{data.fiscal_year ? ` (to ${data.fiscal_year.slice(0, 7)})` : ""} in the {levelWord} <b>{data.group ?? "—"}</b>
        {data.lender ? " · a lender: only the ratios that describe a lender" : ""}.
      </p>
      <MetricHead cols={["Ratio", "Company", "Median · P25–P75 · n", compact ? "" : "Within the middle half"]} />
      {data.ratios.map((r) => {
        const lo = Math.min(...[r.p25, r.value].filter((x): x is number => x != null)), hi = Math.max(...[r.p75, r.value].filter((x): x is number => x != null));
        const pad = (hi - lo) * 0.15 || Math.abs(hi) * 0.1 || 1;
        return (
          <MetricRow key={r.key} label={r.label} definition={r.definition} value={fmtRatio(r.key, r.value)}
            hover={r.too_few ? `Only ${r.n} companies have this figure; quartiles need at least 8.` : `Percentile in the group: ${r.percentile ?? "—"} (100 = best on this ratio)`}
            peer={r.too_few ? { median: `too few companies (${r.n})`, label: "" } : { median: fmtRatio(r.key, r.median), p25: fmtRatio(r.key, r.p25), p75: fmtRatio(r.key, r.p75), n: r.n }}
            aside={r.too_few || r.p25 == null || r.p75 == null ? null : (
              <span className="flex items-center gap-2">
                {!compact && <RangeBar lo={lo - pad} hi={hi + pad} bandLo={r.p25} bandHi={r.p75} value={r.value} width={110}
                                       title={`Band: P25–P75. Marker: this company.${r.higher_is_better ? "" : " Lower ranks higher."}`} />}
                <span className="num text-[12px] font-semibold" style={{ color: pctColor(r.percentile), minWidth: 24, textAlign: "right" }}>{r.percentile ?? "—"}</span>
              </span>)} />
        );
      })}
      <p className="text-xs mt-2" style={{ color: "var(--text-secondary)" }}>
        Rank by the framework's quality score: <b className="num">{q.rank ?? "—"}</b> of <span className="num">{q.of}</span>
        {q.leader_name ? <> · leader {q.leader_name} (<span className="num">{q.leader_value}</span>)</> : null}.
        {" "}By market cap: <b className="num">{m.rank ?? "—"}</b> of <span className="num">{m.of}</span>.
      </p>
      <p className="metric-def mt-1">
        {data.source}. P/E puts every company on the same closing price. Quartiles need at least 8 companies. The number at the right of each row is the company's percentile in the group (100 = best on that ratio). Display only: none of this feeds a score.
      </p>
    </div>
  );
}
