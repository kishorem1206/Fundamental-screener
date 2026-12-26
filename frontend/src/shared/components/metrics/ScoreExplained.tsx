import type { ReactNode } from "react";
import type { ScoreBreakdown, ScorePart, ScoreRow, ScoreStep } from "../../../types/analysis";
import { fixed } from "../../lib/display";

/** How the overall score comes about, part by part (backend score_breakdown.py). One component for the report and the dashboard tab,
 *  which differ only in colours and card class. Every number is the backend's; nothing is added up here. */
export interface ScoreLook { card: string; text: string; muted: string; line: string; good: string; bad: string; soft: string; strong: string; weak: string; track: string; band: string; serif: string; dashed?: string; keep?: (text: string) => ReactNode }

const signed = (v: number): string => `${v > 0 ? "+" : v < 0 ? "−" : ""}${fixed(Math.abs(v), 1)}`;
const share = (v: number): string => `${Number.isInteger(v) ? v : fixed(v, 1)}%`;

/** A part of 65 or more is what the app calls good (scoring.py): green. Below that: amber. No score: the empty track. */
function Bar({ score, l }: { score: number | null; l: ScoreLook }) {
  return (
    <div role="img" aria-label={score == null ? "not measured" : `${fixed(score, 1)} of 100`} style={{ height: 8, borderRadius: 4, background: l.track, overflow: "hidden", minWidth: 60 }}>
      {score != null && <div style={{ height: "100%", width: `${Math.max(0, Math.min(100, score))}%`, background: score >= 65 ? l.strong : l.weak }} />}
    </div>
  );
}

const cell = (l: ScoreLook, right = false): React.CSSProperties => ({ padding: right ? "6px 0 6px 12px" : "6px 12px 6px 0", borderBottom: `1px solid ${l.line}`, fontSize: 12, color: l.text, textAlign: right ? "right" : "left", verticalAlign: "top" });
const head = (l: ScoreLook, right = false): React.CSSProperties => ({ ...cell(l, right), fontSize: 10.5, fontWeight: 600, color: l.muted, whiteSpace: "nowrap" });

const wide = (l: ScoreLook, right = false): React.CSSProperties => ({ ...cell(l, right), padding: right ? "11px 0 11px 12px" : "11px 12px 11px 0" });

function PartRows({ parts, l, indent = 0 }: { parts: ScorePart[]; l: ScoreLook; indent?: number }) {
  return (
    <>
      {parts.map((p) => (
        <tr key={p.key}>
          <td style={{ ...cell(l), paddingLeft: indent, fontWeight: p.parts ? 600 : 400 }}>
            {p.label}
            {p.rule && <div className="se-rule" style={{ fontSize: 10.5, fontWeight: 400, color: l.muted }}>{p.rule}</div>}
            {p.parts && p.parts.length > 0 && (
              <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 4, fontWeight: 400 }}><tbody><PartRows parts={p.parts} l={l} /></tbody></table>
            )}
          </td>
          <td style={cell(l, true)}>{p.value ?? "—"}</td>
          <td style={{ ...cell(l, true), fontWeight: 600 }}>{fixed(p.score, 1)}</td>
          <td style={cell(l, true)}>{share(p.share)}</td>
          <td style={cell(l, true)}>{fixed(p.points, 1)}</td>
        </tr>
      ))}
    </>
  );
}

function StepRow({ step, l }: { step: ScoreStep; l: ScoreLook }) {
  const made = step.key === "direction"
    ? step.parts.map((p) => `${p.label} ${p.value} (${signed(p.score)})`).join(", ")
    : step.parts.map((p) => `${p.label}${p.value ? `: ${p.value}` : ""} ${fixed(p.score, 0)} at ${share(p.share)}`).join("; ");
  return (
    <tr className="se-step">
      <td colSpan={4} style={cell(l)}>
        {step.label}
        <div style={{ fontSize: 10.5, fontWeight: 400, color: l.muted }}>
          {step.why}{made ? ` ${step.key === "direction" ? "Here" : "It is made of"}: ${made}.` : ""}
          {step.flags && step.flags.length > 0 ? ` Less ${step.flag_points} points for: ${step.flags.join(", ")}.` : ""}
          {step.parts_missing ? ` ${step.parts_missing}` : ""}{step.old_rule ? ` ${step.old_rule}` : ""}
        </div>
      </td>
      <td style={{ ...cell(l, true), fontWeight: 600, color: step.points < 0 ? l.bad : step.points > 0 ? l.good : l.text }}>{signed(step.points)}</td>
    </tr>
  );
}

function RowCard({ row, l }: { row: ScoreRow; l: ScoreLook }) {
  const total = (label: string, value: string, strong = false) => (
    <tr className={strong ? "se-final" : "se-avg"}><td colSpan={4} style={{ ...cell(l), fontWeight: strong ? 700 : 600, background: l.soft, paddingLeft: 8 }}>{label}</td><td style={{ ...cell(l, true), fontWeight: strong ? 700 : 600, background: l.soft, paddingRight: 8 }}>{value}</td></tr>
  );
  const title = (<>
    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "baseline", marginBottom: 6 }}>
      <h3 style={{ margin: 0, fontSize: 14, fontWeight: 600, color: l.text }}>{row.label}</h3>
      <span style={{ fontSize: 12.5, color: l.muted, whiteSpace: "nowrap" }}>{row.score == null ? "not measured" : <><b style={{ color: l.text, fontSize: 15 }}>{fixed(row.score, 1)}</b> of 100</>}</span>
    </div>
    {row.note && <p style={{ fontSize: 11.5, color: l.muted, margin: "0 0 6px" }}>{row.note}</p>}
  </>);
  const table = (row.parts.length > 0 || row.steps.length > 0);
  const score = row.score ?? 0;      // the table is drawn only when there is one
  const inHead = row.score != null && table && !!l.dashed;      // the report: the part's name is repeated with the table's head where its measures go on over a page
  return (
    <div className={row.score == null && l.dashed ? l.dashed : l.card} style={{ breakInside: row.parts.some((p) => p.parts?.length) || (inHead && row.parts.length > 3) ? "auto" : "avoid" }}>
      {!inHead && title}
      {row.score != null && table && (
        <div style={{ overflowX: "auto" }}>
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            {inHead && <colgroup><col style={{ width: "56%" }} /><col style={{ width: "14%" }} /><col /><col /><col /></colgroup>}
            <thead>{inHead && <tr><th colSpan={5} className="se-title">{title}</th></tr>}<tr><th style={head(l)}>Measure and its rule</th><th style={head(l, true)}>Figure</th><th style={head(l, true)}>Score</th><th style={head(l, true)}>Share</th><th style={head(l, true)}>Points</th></tr></thead>
            <tbody>
              <PartRows parts={row.parts} l={l} />
              {row.parts.length === 0 && total("None of its measures is on file: it starts at a neutral 50", "50.0")}
              {row.parts.length > 0 && row.average != null && total(row.steps.length ? "Average by share" : "Average by share = the score", fixed(row.average, 1), !row.steps.length)}
              {row.steps.map((s) => <StepRow key={s.key} step={s} l={l} />)}
              {row.steps.length > 0 && total(`${row.label} score${row.capped ? " (kept within 0 and 100)" : ""}`, fixed(score, 1), true)}
            </tbody>
          </table>
        </div>
      )}
      {row.score != null && row.parts.length === 0 && row.steps.length === 0 && !row.note && <p style={{ fontSize: 11.5, color: l.muted, margin: 0 }}>None of its measures is on file, so it stands at a neutral 50.</p>}
      {row.left_out.length > 0 && row.score != null && (
        <p style={{ fontSize: 11, color: l.muted, margin: "8px 0 0" }}>Left out, and its share spread over the others: {row.left_out.map((x) => `${x.label} (${x.why})`).join("; ")}.</p>
      )}
      {row.mismatch && <p style={{ fontSize: 11, color: l.bad, margin: "8px 0 0" }}>{row.mismatch}</p>}
    </div>
  );
}

/** `head` (the report): the section's heading, kept with the first table. */
export default function ScoreExplained({ data, look: l, head: heading }: { data: ScoreBreakdown; look: ScoreLook; head?: ReactNode }) {
  const d = data.deduction;
  // in the report a part without a score is explained under the table that leaves it out, not in a box of its own on the next page
  const aside = l.dashed ? data.rows.filter((r) => r.score == null && r.note) : [];
  const first = (
    <div className={l.card} style={{ breakInside: "avoid" }}>
      <div style={{ overflowX: "auto" }}>
        <table className="se-sum" style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead><tr><th style={head(l)}>Part</th><th style={{ ...head(l), width: "34%" }} aria-label="Score as a bar" /><th style={head(l, true)}>Score</th><th style={head(l, true)}>Share of the total</th><th style={head(l, true)}>Points it gives</th></tr></thead>
          <tbody>
            {data.rows.map((r) => (
              <tr key={r.key}>
                <td style={{ ...wide(l), fontWeight: 600, whiteSpace: "nowrap" }}>{r.label}</td>
                <td style={{ ...wide(l), verticalAlign: "middle" }}><Bar score={r.score} l={l} /></td>
                <td style={{ ...wide(l, true), fontWeight: 600, whiteSpace: "nowrap" }}>{r.score == null ? "not measured" : fixed(r.score, 1)}</td>
                <td style={wide(l, true)}>{r.score == null ? "left out" : share(r.share)}{r.score != null && Math.abs(r.share - r.weight) > 0.05 && <span style={{ color: l.muted }}> (set at {share(r.weight)})</span>}</td>
                <td style={{ ...wide(l, true), fontWeight: 600 }}>{r.score == null ? "—" : fixed(r.points, 1)}</td>
              </tr>
            ))}
            {d.checked && (
              <tr>
                <td colSpan={3} style={{ ...wide(l), fontWeight: 400, borderBottom: 0 }}>Promoter pledge and holding{d.flags.length > 0 && <div style={{ fontSize: 10.5, color: l.muted }}>{(l.keep ?? String)(d.flags.map((f) => f.description).join("; "))}</div>}</td>
                <td colSpan={2} style={{ ...wide(l, true), borderBottom: 0, color: d.points > 0 ? l.bad : l.text }}>{d.points > 0 ? signed(-d.points) : "nothing taken off"}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", background: l.band, color: "#fff", borderRadius: 10, padding: "12px 20px", marginTop: 6 }}>
        <span style={{ fontWeight: 600, fontSize: 13 }}>Overall score</span>
        <span style={{ fontFamily: l.serif, fontWeight: 600, fontSize: 28, lineHeight: 1.1 }}>{fixed(data.overall, 1)}</span>
      </div>
      <p style={{ fontSize: 11.5, color: l.muted, margin: "8px 0 0" }}>
        Score × share = points, rounded to add up to the total, so one can differ by 0.1. The shares are set for the company's sector. A part that cannot be measured is left out and the others share its weight.
        {data.adds_up ? " Added up again here, the parts give the overall score." : ` Added up again here, the parts give ${fixed(data.total, 1)}: see the note on the part that differs.`}
      </p>
      {aside.map((r) => <p key={r.key} style={{ fontSize: 11.5, color: l.muted, margin: "4px 0 0" }}><b style={{ color: l.text }}>{r.label}</b>. {r.note}</p>)}
    </div>
  );
  return (
    <div style={{ display: "grid", gap: 14 }}>
      {heading ? <div className="er-open">{heading}{first}</div> : first}
      <div style={{ display: "grid", gap: "14px 28px", alignItems: "start", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))" }}>
        {data.rows.filter((r) => !aside.includes(r)).map((r) => <RowCard key={r.key} row={r} l={l} />)}
      </div>
    </div>
  );
}
