import { useState, useEffect } from "react";
import { Check, X, MinusCircle } from "lucide-react";
import { api } from "../../../api";
import type { FullAnalysis, PiotroskiScore, SourceLedgerEntry } from "../../../types";
import ChartCard from "../../../shared/charts/ChartCard";
import RadarScoreChart from "../../../shared/charts/RadarScoreChart";
import DonutChart from "../../../shared/charts/DonutChart";
import type { DonutSlice } from "../../../shared/charts/DonutChart";
import { ValuationExtras } from "../../../shared/components/metrics/ValuationExtras";
import ScoreExplained from "../../../shared/components/metrics/ScoreExplained";
import { ScoreHistory } from "../../../shared/components/metrics/ScoreHistory";
import { fixed } from "../../../shared/lib/display";

const TIER_COLOR: Record<number, string> = { 1: "var(--accent-green)", 2: "var(--accent-gold)", 3: "var(--text-secondary)" };

function SourceLedgerTable({ ledger }: { ledger: SourceLedgerEntry[] }) {
  if (ledger.length === 0) return null;
  return (
    <div className="card-rich overflow-hidden">
      <div className="px-4 py-3" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <span className="eyebrow">Sources &amp; Evidence</span>
        <p className="text-[11px] mt-0.5" style={{ color: "var(--text-dim)" }}>
          Every data source used in this report, by reliability tier (1 = regulatory/exchange filing, 2 = high-quality secondary aggregator, 3 = context/industry).
        </p>
      </div>
      <div className="overflow-x-auto">
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--border-subtle)" }}>
              {["Source", "Used For", "Tier", "Date Range", "Facts"].map((h) => (
                <th key={h} style={{
                  padding: "6px 12px", fontSize: 11, fontWeight: 600, textTransform: "uppercase",
                  letterSpacing: "0.06em", color: "var(--text-dim)", background: "var(--bg-input)", textAlign: "left",
                }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ledger.map((e, i) => (
              <tr key={i} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                <td style={{ padding: "8px 12px", fontSize: 12.5, color: "var(--text-primary)", fontWeight: 500 }}>{e.source}</td>
                <td style={{ padding: "8px 12px", fontSize: 12.5, color: "var(--text-secondary)" }}>{e.used_for}</td>
                <td style={{ padding: "8px 12px" }}>
                  <span className="badge" style={{
                    color: TIER_COLOR[e.tier] || "var(--text-dim)", background: `color-mix(in srgb, ${TIER_COLOR[e.tier] || "var(--text-secondary)"} 9.4%, transparent)`,
                    border: `1px solid color-mix(in srgb, ${TIER_COLOR[e.tier] || "var(--text-secondary)"} 20.8%, transparent)`, fontSize: 10,
                  }}>Tier {e.tier}</span>
                </td>
                <td style={{ padding: "8px 12px", fontSize: 12, color: "var(--text-dim)" }}>
                  {e.date_from && e.date_to ? `${e.date_from.slice(0, 10)} – ${e.date_to.slice(0, 10)}` : e.date_from?.slice(0, 10) || "—"}
                </td>
                <td className="num" style={{ padding: "8px 12px", fontSize: 12.5, color: "var(--text-secondary)", textAlign: "right" }}>{e.fact_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PiotroskiCard({ piotroski }: { piotroski: PiotroskiScore }) {
  if (piotroski.score === null) {
    return (
      <div className="card-rich p-5 text-center text-sm" style={{ color: "var(--text-muted)" }}>
        Not enough year-over-year data to compute a Piotroski F-Score yet.
      </div>
    );
  }
  const color = piotroski.score >= 7 ? "var(--accent-green)" : piotroski.score >= 4 ? "var(--accent-yellow)" : "var(--accent-red)";
  return (
    <div className="card-rich p-5">
      <div className="flex items-start justify-between gap-4 mb-4">
        <div>
          <p className="eyebrow mb-1">Piotroski F-Score</p>
          <p className="text-xs" style={{ color: "var(--text-dim)" }}>
            Fundamental strength checklist, {piotroski.prior_fiscal_year} → {piotroski.fiscal_year} — every check computed
            here from this report's own numbers, not a third-party black box.
          </p>
        </div>
        <div className="text-center flex-shrink-0">
          <div className="num text-3xl font-bold" style={{ color }}>{piotroski.score}</div>
          <div className="text-xs" style={{ color: "var(--text-dim)" }}>of {piotroski.checks_available} evaluable</div>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-x-6 gap-y-2">
        {piotroski.components.map((c) => (
          <div key={c.key} className="flex items-start gap-2 py-1" title={c.detail}>
            {c.passed === true && <Check className="h-3.5 w-3.5 mt-0.5 flex-shrink-0" style={{ color: "var(--accent-green)" }} />}
            {c.passed === false && <X className="h-3.5 w-3.5 mt-0.5 flex-shrink-0" style={{ color: "var(--accent-red)" }} />}
            {c.passed === null && <MinusCircle className="h-3.5 w-3.5 mt-0.5 flex-shrink-0" style={{ color: "var(--text-dim)" }} />}
            <span className="text-xs leading-snug" style={{ color: c.passed === null ? "var(--text-dim)" : "var(--text-secondary)" }}>
              {c.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ScoreTile({ label, value, sub, color }: {
  label: string; value: string; sub?: string; color: string;
}) {
  return (
    <div className="rounded-xl p-4 text-center"
         style={{ background: `color-mix(in srgb, ${color} 7.1%, transparent)`, border: `1px solid color-mix(in srgb, ${color} 18.8%, transparent)` }}>
      <div className="text-xs uppercase tracking-widest mb-1" style={{ color: "var(--text-dim)" }}>
        {label}
      </div>
      <div className="num text-3xl font-bold" style={{ color }}>{value}</div>
      {sub && <div className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>{sub}</div>}
    </div>
  );
}

const CATEGORY_COLORS: Record<string, string> = {
  growth: "var(--accent-gold)", profitability: "var(--accent-green)", cash_flow: "var(--accent-yellow)",
  balance_sheet: "var(--accent-gold-bright)", efficiency: "var(--accent-sky)", valuation: "var(--accent-red)",
};
const CATEGORY_LABELS: Record<string, string> = {
  growth: "Growth", profitability: "Profitability", cash_flow: "Cash Flow",
  balance_sheet: "Balance Sheet", efficiency: "Efficiency", valuation: "Valuation",
};

export default function ScoresSection({ analysis }: { analysis: FullAnalysis }) {
  const s = analysis.scores;
  const overallScore = analysis.overall_score;
  const confidence = analysis.confidence_score;
  const dq = analysis.data_quality_score;
  const companyId = analysis.company_info?.stock_id || analysis.stock_id;
  const [sourceLedger, setSourceLedger] = useState<SourceLedgerEntry[]>([]);

  useEffect(() => {
    if (!companyId) return;
    api.getPremiumExtras(companyId)
      .then((r) => setSourceLedger(r.source_ledger || []))
      .catch(() => setSourceLedger([]));
  }, [companyId]);

  const scoreColor = (v: number | null | undefined) => {
    if (v === null || v === undefined) return "var(--text-dim)";
    if (v >= 75) return "var(--accent-green)";
    if (v >= 55) return "var(--accent-gold)";
    if (v >= 40) return "var(--accent-yellow)";
    return "var(--accent-red)";
  };

  // the share a part really has: one that was not measured has none, and the others carry its weight
  const shares: Record<string, number | null> = analysis.score_breakdown
    ? Object.fromEntries(analysis.score_breakdown.rows.map((r) => [r.key, r.score == null ? 0 : r.share / 100]))
    : { ...s?.weights };
  const weightSlices: DonutSlice[] = s?.weights
    ? Object.entries(shares)
        .filter(([, w]) => w !== null && w !== undefined && w > 0)
        .map(([key, w]) => ({
          name: s?.component_notes?.[key]?.label || CATEGORY_LABELS[key] || key.replace(/_/g, " "),
          value: w as number,
          color: CATEGORY_COLORS[key] || "var(--text-dim)",
        }))
    : [];

  return (
    <div className="space-y-5">
      {/* Top tiles */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <ScoreTile
          label="Composite Score"
          value={overallScore !== null && overallScore !== undefined ? `${fixed(overallScore, 0)}` : "—"}
          sub={s?.overall_rating || undefined}
          color={scoreColor(overallScore)}
        />
        <ScoreTile
          label="Confidence"
          value={confidence !== null && confidence !== undefined ? `${fixed(confidence, 0)} of 100` : "—"}
          sub="analysis quality"
          color="var(--accent-gold-bright)"
        />
        <ScoreTile
          label="Data Quality"
          value={dq !== null && dq !== undefined ? `${fixed(dq, 0)} of 100` : "—"}
          sub="data completeness"
          color="var(--accent-sky)"
        />
        {s?.sector_matched !== undefined && (
          <ScoreTile
            label="Sector Match"
            value={s.sector_matched ? "Yes" : "Generic"}
            sub={analysis.sector_analysis?.framework || undefined}
            color={s.sector_matched ? "var(--accent-green)" : "var(--accent-yellow)"}
          />
        )}
      </div>

      {/* R4: every method against the price, the reverse DCF and the normalized-profit bridge */}
      {companyId && <ChartCard eyebrow="Valuation views" title="Methods against the price · what the price implies · normalized profit"><ValuationExtras stockId={companyId} /></ChartCard>}

      {/* Radar + weight donut */}
      <div className="grid grid-cols-1 lg:grid-cols-5 gap-4">
        <div className="lg:col-span-3">
          <ChartCard eyebrow="Score Breakdown" title="Category scores (0–100)">
            <RadarScoreChart scores={s} />
            {s?.profitability_direction && s.profitability_direction.adjustment !== 0 && (
              <p className="text-xs mt-2" style={{ color: "var(--text-secondary)" }}>
                Profitability includes{" "}
                <b style={{ color: s.profitability_direction.adjustment < 0 ? "var(--accent-red)" : "var(--accent-green)" }}>
                  {s.profitability_direction.adjustment > 0 ? "+" : ""}{fixed(s.profitability_direction.adjustment, 1)} points
                </b>{" "}
                for direction: {Object.entries(s.profitability_direction.signals)
                  .map(([k, v]) => `${k.replace(/_/g, " ").replace("roce", "ROCE").replace("roe", "ROE").replace("roa", "ROA").replace("ebitda", "EBITDA").replace("pat", "PAT")} ${v.toLowerCase().replace(/_/g, " ")}`).join(", ")}.
                The level sets the score; a falling return or margin pulls it down and a rising one lifts it.
              </p>
            )}
            {Object.entries(s?.component_notes ?? {}).map(([key, n]) => n && (
              <p key={key} className="text-xs mt-2" style={{ color: "var(--text-secondary)" }}>
                <b>{CATEGORY_LABELS[key] || key}{n.label !== (CATEGORY_LABELS[key] || key) ? ` = ${n.label.toLowerCase()}` : ""}.</b> {n.note}
              </p>
            ))}
            {!!s?.refinement?.governance?.penalty && (
              <p className="text-xs mt-2" style={{ color: "var(--text-secondary)" }}>
                <b style={{ color: "var(--accent-red)" }}>−{fixed(s.refinement.governance.penalty, 1)} points</b> off the overall score for the promoters:{" "}
                {s.refinement.governance.flags.map((f) => f.points == null ? f.description.replace(/\.$/, "") : `${f.description} (−${fixed(f.points, 1)})`).join("; ")}.
              </p>
            )}
          </ChartCard>
        </div>
        <div className="lg:col-span-2">
          <ChartCard eyebrow="Composite Weighting" title="How the score is built">
            <DonutChart data={weightSlices} formatter={(v) => `${fixed(v * 100, 0)}%`} />
          </ChartCard>
        </div>
      </div>

      {analysis.score_breakdown && (
        <div>
          <h3 className="text-sm font-semibold mb-1" style={{ color: "var(--text-primary)" }}>How the score is made</h3>
          <p className="text-xs mb-3" style={{ color: "var(--text-dim)" }}>Each part, the measures inside it, their own scores and shares.</p>
          <ScoreExplained data={analysis.score_breakdown} look={{ card: "card-rich p-4", text: "var(--text-primary)", muted: "var(--text-secondary)", line: "var(--border-subtle)", good: "var(--accent-green)", bad: "var(--accent-red)", soft: "var(--bg-input)", strong: "var(--accent-green)", weak: "var(--accent-gold)", track: "var(--bg-input)", band: "#103d38", serif: "var(--font-display)" }} />
        </div>
      )}

      {companyId && <ScoreHistory stockId={companyId} height={220} />}

      {analysis.metrics?.piotroski && <PiotroskiCard piotroski={analysis.metrics.piotroski} />}

      <SourceLedgerTable ledger={sourceLedger} />

      {/* Red flags */}
      {s?.red_flags && s.red_flags.length > 0 && (
        <div className="card-rich p-5">
          <h3 className="text-xs font-semibold uppercase tracking-widest mb-3"
              style={{ color: "var(--text-dim)" }}>Red Flags Detected</h3>
          <div className="space-y-2">
            {s.red_flags.map((flag: string, i: number) => (
              <div key={i} className="flex items-start gap-2 text-sm"
                   style={{ color: "var(--t-f2c9bd)" }}>
                <span className="mt-0.5" style={{ color: "var(--accent-red)", flexShrink: 0 }}>▲</span>
                {flag}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
