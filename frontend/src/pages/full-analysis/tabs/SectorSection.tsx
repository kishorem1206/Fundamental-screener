import { RANK_NOTE, isNeutralWord, rankText, statusWord } from "../../../shared/components/metrics/FigureNotes";
import { fixed } from "../../../shared/lib/display";
import type { PeerRank } from "../../../types/analysis";
import type { FullAnalysis } from "../../../types";
import { peBenchmarkCell } from "../peBenchmark";

const STATUS_CFG: Record<string, { color: string; label: string; score: number }> = {
  PASS: { color: "var(--accent-green)", label: "Pass", score: 100 },
  EXCELLENT: { color: "var(--accent-green)", label: "Excellent", score: 100 },
  GOOD: { color: "var(--accent-green)", label: "Good", score: 80 },
  ADEQUATE: { color: "var(--accent-gold)", label: "Adequate", score: 60 },
  FAIR: { color: "var(--accent-yellow)", label: "Fair", score: 40 },
  WARN: { color: "var(--accent-yellow)", label: "Warn", score: 40 },
  POOR: { color: "var(--accent-red)", label: "Poor", score: 20 },
  FAIL: { color: "var(--accent-red)", label: "Fail", score: 10 },
};

// Red-flag colours, the same as on the Risks tab. The rules use HIGH, MEDIUM and LOW.
const FLAG_RED = { bg: "rgba(var(--accent-red-rgb),0.1)", border: "rgba(var(--accent-red-rgb),0.3)", text: "var(--accent-red)", icon: "▲" };
const FLAG_CFG: Record<string, typeof FLAG_RED> = {
  CRITICAL: FLAG_RED,
  HIGH: FLAG_RED,
  MEDIUM: { bg: "rgba(var(--accent-yellow-rgb),0.08)", border: "rgba(var(--accent-yellow-rgb),0.25)", text: "var(--accent-yellow)", icon: "⚠" },
};
const FLAG_OTHER: typeof FLAG_RED = { bg: "rgba(var(--text-dim-rgb),0.1)", border: "rgba(var(--text-dim-rgb),0.2)", text: "var(--text-secondary)", icon: "⚠" };

function StatusDot({ status }: { status: "PASS" | "WARN" | "FAIL" | string }) {
  const c = STATUS_CFG[status?.toUpperCase()] || { color: "var(--text-secondary)", label: status, score: 0 };
  return (
    <span className="flex items-center gap-1.5 text-xs font-medium" style={{ color: c.color }}>
      <span className="w-2 h-2 rounded-full inline-block" style={{ background: c.color }} />
      {c.label}
    </span>
  );
}

// Compact horizontal bar showing where a metric's qualitative status falls
// on a 0–100 band, alongside its raw value — a quick visual read without
// implying false numeric precision for what's really a categorical status.
function MetricStatusBar({ status }: { status?: string }) {
  const c = status ? STATUS_CFG[status.toUpperCase()] : undefined;
  if (!c) return null;
  return (
    <div className="h-1.5 rounded-full mt-1.5" style={{ background: "var(--bg-input)", width: 96 }}>
      <div className="h-1.5 rounded-full" style={{ width: `${c.score}%`, background: c.color }} />
    </div>
  );
}

export default function SectorSection({ analysis }: { analysis: FullAnalysis }) {
  const sa = analysis.sector_analysis;
  if (!sa) {
    return (
      <div className="card p-6 text-center text-sm" style={{ color: "var(--text-muted)" }}>
        Sector analysis not available
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="card p-5">
        <div className="flex items-center gap-3 mb-1">
          <h2 className="text-base font-bold" style={{ color: "var(--text-primary)" }}>
            {sa.framework || "Generic"} Framework
          </h2>
          {sa.sector_matched && (
            <span className="badge badge-blue text-xs">Sector-Specific</span>
          )}
        </div>
        {sa.description && (
          <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{sa.description}</p>
        )}
      </div>

      {/* Key metrics */}
      {sa.key_metrics && sa.key_metrics.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold uppercase tracking-widest mb-4"
              style={{ color: "var(--text-dim)" }}>
            Sector Key Metrics
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-8">
            {sa.key_metrics.map((m: {
              name: string;
              label?: string;
              source_note?: string | null;
              value?: number | string | null;
              unit?: string;
              status?: string;
              threshold?: number;
              description?: string;
              sector_median?: number | null;
              sector_percentile?: number | null;
              sector_rank?: PeerRank | null;
              status_label?: string | null;
              sector_aggregate?: number | null;
            }) => (
              <div key={m.name} className="metric-row">
                <div className="flex-1 min-w-0">
                  <div className="text-sm" style={{ color: "var(--text-secondary)" }}>{m.label || m.name}</div>
                  {m.description && (
                    <div className="text-xs" style={{ color: "var(--text-dim)" }}>{m.description}</div>
                  )}
                  {m.source_note && <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>{m.source_note}</div>}
                </div>
                <div className="flex flex-col items-end gap-0.5 flex-shrink-0">
                  <div className="flex items-center gap-3">
                    {m.status && !isNeutralWord(m) && <StatusDot status={m.status} />}
                    <span className="text-sm font-semibold tabular-nums"
                          style={{ color: "var(--text-primary)" }}>
                      {m.value !== null && m.value !== undefined ? `${m.value}${m.unit || ""}` : "—"}
                    </span>
                  </div>
                  {m.sector_median !== null && m.sector_median !== undefined && (
                    <div className="text-[11px] tabular-nums" style={{ color: "var(--text-dim)" }}>
                      {m.sector_aggregate != null
                        ? `vs peers ${peBenchmarkCell(m.sector_aggregate, m.sector_median)}`
                        : `vs peers' middle value ${fixed(m.sector_median, m.unit === "%" ? 1 : 2)}${m.unit || ""}`}
                      {rankText(m) !== "—" && <span> · {rankText(m)}</span>}
                    </div>
                  )}
                  {m.status && (isNeutralWord(m) ? <span className="text-[11px]" style={{ color: "var(--text-muted)" }}>{statusWord(m)?.toLowerCase()} for this industry</span> : <MetricStatusBar status={m.status} />)}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Red flags */}
      {sa.red_flags && sa.red_flags.length > 0 && (
        <div className="card p-5">
          <h3 className="text-xs font-semibold uppercase tracking-widest mb-3"
              style={{ color: "var(--text-dim)" }}>Sector Red Flags</h3>
          <div className="space-y-3">
            {sa.red_flags.map((rf: {
              name: string;
              triggered: boolean;
              severity?: string;
              message?: string;
            }, i: number) => {
              if (!rf.triggered) return null;
              const c = FLAG_CFG[rf.severity?.toUpperCase() ?? ""] ?? FLAG_OTHER;
              return (
                <div key={i} className="rounded-lg p-3" style={{ background: c.bg, border: `1px solid ${c.border}` }}>
                  <div className="flex items-center gap-2 text-sm font-medium" style={{ color: c.text }}>
                    <span>{c.icon}</span>
                    {rf.name}
                    {rf.severity && (
                      <span className="text-xs font-normal ml-auto">{rf.severity}</span>
                    )}
                  </div>
                  {rf.message && (
                    <p className="text-xs mt-1" style={{ color: "var(--text-muted)" }}>{rf.message}</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
