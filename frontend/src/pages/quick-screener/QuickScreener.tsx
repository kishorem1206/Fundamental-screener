import { useEffect, useState } from "react";
import { api } from "../../api";
import { req } from "../../api/client";
import ScoreScreener from "../../shared/components/ScoreScreener";
import { Download } from "lucide-react";
import { Slot } from "../../daylight/AppFrame";
import { Card } from "../../daylight/components";

interface Props {
  onAnalyse: (stockId: string) => void;
  totalStocks: number;
}

// Separate screen for the Yahoo-only quick analysis (its own table, never
// mixed with full-analysis scores). The scoring run fills this in gradually,
// so the coverage counter refreshes until every stock has a score.
export default function QuickScreener({ onAnalyse, totalStocks }: Props) {
  const [scored, setScored] = useState<number | null>(null);

  useEffect(() => {
    const load = () => api.getQuickScores({ limit: "1" }).then((r) => setScored(r.total)).catch(() => {});
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);

  // live: how far quick overall scores sit from the full analysis's, on every stock that has both (/api/quick-scores/agreement)
  const [agree, setAgree] = useState<{ n: number; mean_abs_diff: number | null; median_abs_diff: number | null; within_5: number } | null>(null);
  useEffect(() => { req<typeof agree>("/quick-scores/agreement").then(setAgree).catch(() => {}); }, []);

  return (
    <>
      <Slot name="top"><span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>
        {scored === null ? "—" : scored.toLocaleString("en-IN")} of {totalStocks > 0 ? totalStocks.toLocaleString("en-IN") : "all"} stocks scored</span></Slot>
      <Slot name="tabs"><a className="dl-btn tall dark" style={{ order: 1 }} href="/api/quick-scores/export.xlsx" download><Download size={15} /> Download Excel (all stocks)</a></Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Same six scores and sector weights as the full analysis, computed in seconds from consolidated Yahoo
        Finance statements. Profitability is unrefined and efficiency runs slightly high, so treat these as a shortlist, then run a full analysis on
        the ones that matter.</p></Slot>
      <Slot name="right">
        <Card hero>
          <div className="mut" style={{ fontSize: 12 }}>How close to the full analysis</div>
          <div style={{ fontSize: 22, fontWeight: 600, margin: "2px 0 8px" }}>{agree?.mean_abs_diff != null ? `±${agree.mean_abs_diff.toFixed(1)} points` : "—"}</div>
          <div className="mut" style={{ fontSize: 12, lineHeight: 1.45 }}>
            Same six scores and sector weights, from consolidated Yahoo Finance statements. {agree?.n
              ? `Average gap in the overall score on the ${agree.n.toLocaleString("en-IN")} companies with both (median ${agree.median_abs_diff?.toFixed(1)}; ${agree.within_5.toLocaleString("en-IN")} within 5 points).`
              : "Measured on the companies with both, once there are some."} Profitability is unrefined and efficiency runs slightly high.</div>
        </Card>
      </Slot>
      <ScoreScreener source="quick" onAnalyse={onAnalyse} framed />
    </>
  );
}
