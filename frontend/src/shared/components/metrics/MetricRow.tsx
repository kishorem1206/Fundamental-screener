// R0 (docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md): one way to show a metric everywhere.
// Each metric has three layers:
//   1. the value, in the number face;
//   2. a one-line definition under its name;
//   3. a hover with the detail (yearly series, source, basis).
// Peer context, an honesty chip, a range bar or a percentile can sit beside it.
// Display only: the component never computes or rounds a figure; callers pass the strings they already show.
import type { ReactNode } from "react";

export type ChipKind = "reported" | "notRated" | "provisional" | "coarse" | "consensus" | "theoretical" | "estimate";
const CHIP: Record<ChipKind, { label: string; color: string; title: string }> = {
  reported: { label: "Reported", color: "var(--text-secondary)", title: "As the source reports it; not recalculated here" },
  notRated: { label: "Not rated", color: "var(--text-dim)", title: "Shown for context; it does not feed any score" },
  provisional: { label: "Provisional", color: "var(--accent-yellow)", title: "Mapping or data still being confirmed" },
  coarse: { label: "Coarse", color: "var(--accent-yellow)", title: "Few data points behind this figure" },
  consensus: { label: "Consensus · third-party", color: "var(--accent-sky)", title: "Analyst consensus from a third party, shown with its source" },
  theoretical: { label: "Theoretical", color: "var(--accent-sky)", title: "Worked out from inputs alone; not a broker figure and never an order" },
  estimate: { label: "Estimate", color: "var(--accent-yellow)", title: "A model estimate, labelled as such" },
};

/** A small chip that says what kind of number this is. */
export function HonestyChip({ kind, label }: { kind: ChipKind; label?: string }) {
  const c = CHIP[kind];
  return <span className="chip-honest" title={c.title} style={{ ["--chip-c" as string]: c.color }}>{label ?? c.label}</span>;
}

export interface PeerContext {
  median?: string | null;       // already formatted
  p25?: string | null;
  p75?: string | null;
  n?: number | null;            // comparable peers
  label?: string;               // e.g. "Peer median", "Peer benchmark"
}

export interface MetricRowProps {
  label: string;
  definition?: string;          // one line, under the name
  value: string;                // already formatted; "—" when missing
  valueColor?: string;
  hover?: string;               // multi-line detail on hover (series, source, basis)
  chips?: ChipKind[];
  peer?: PeerContext;
  aside?: ReactNode;            // right-hand slot: a percentile bar, a range bar, a sparkline
  source?: string;              // one-line footer under the definition
}

/** label + definition | value | peer context | aside */
export function MetricRow({ label, definition, value, valueColor, hover, chips, peer, aside, source }: MetricRowProps) {
  const peerText = peer && (peer.median != null || peer.p25 != null)
    ? [peer.median != null ? `${peer.label ?? "Median"} ${peer.median}` : null,
       peer.p25 != null && peer.p75 != null ? `P25–P75 ${peer.p25}–${peer.p75}` : null,
       peer.n != null ? `n ${peer.n}` : null].filter(Boolean).join(" · ")
    : null;
  return (
    <div className="grid items-center gap-x-4 px-3 py-2" title={hover}
         style={{ gridTemplateColumns: "minmax(0, 1.6fr) minmax(0, 0.8fr) minmax(0, 1.2fr) auto", borderBottom: "1px solid var(--border-subtle)" }}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[13px]" style={{ color: "var(--text-secondary)" }}>{label}</span>
          {chips?.map((k) => <HonestyChip key={k} kind={k} />)}
        </div>
        {definition && <div className="metric-def">{definition}</div>}
        {source && <div className="metric-def" style={{ opacity: 0.8 }}>{source}</div>}
      </div>
      <div className="num text-right text-[14px] font-semibold" style={{ color: valueColor ?? "var(--text-primary)" }}>{value}</div>
      <div className="num text-right text-[12px]" style={{ color: "var(--text-dim)" }}>{peerText ?? ""}</div>
      <div className="justify-self-end">{aside}</div>
    </div>
  );
}

/** Column heads for a list of MetricRows (same grid). */
export function MetricHead({ cols }: { cols: [string, string, string, string] }) {
  return (
    <div className="grid gap-x-4 px-3 py-1.5" style={{ gridTemplateColumns: "minmax(0, 1.6fr) minmax(0, 0.8fr) minmax(0, 1.2fr) auto",
      background: "var(--bg-input)", borderBottom: "1px solid var(--border-subtle)" }}>
      {cols.map((c, i) => <span key={i} className={`text-[11px] font-semibold uppercase ${i ? "text-right" : ""}`} style={{ color: "var(--text-dim)", letterSpacing: "0.06em" }}>{c}</span>)}
    </div>
  );
}
