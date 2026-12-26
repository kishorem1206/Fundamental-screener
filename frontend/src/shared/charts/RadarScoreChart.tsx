import {
  ResponsiveContainer, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar, Tooltip,
} from "recharts";
import { chartTooltipStyle, ChartEmptyState } from "./ChartCard";
import type { Scores } from "../../types";
import { fixed } from "../lib/display";

const CATEGORIES: { key: keyof Scores; label: string }[] = [
  { key: "growth", label: "Growth" },
  { key: "profitability", label: "Profitability" },
  { key: "cash_flow", label: "Cash Flow" },
  { key: "balance_sheet", label: "Balance Sheet" },
  { key: "efficiency", label: "Efficiency" },
  { key: "valuation", label: "Valuation" },
];

/** The scale's figures between two arms and level, for paper: turned on their side they could not be read. */
const UprightTick = ({ x, y, payload }: { x: number; y: number; payload: { value: number } }) => (
  <g><rect x={x - 10} y={y - 6} width={20} height={12} fill="var(--bg-card)" fillOpacity={0.85} /><text x={x} y={y} dy={3.5} textAnchor="middle" fontSize={10} fill="var(--text-dim)">{payload.value}</text></g>
);

/** A part's name; the one straight under the drawing stands clear of its corner. */
const NameTick = ({ x, y, cx, cy, textAnchor, payload }: { x: number; y: number; cx: number; cy: number; textAnchor: "start" | "middle" | "end"; payload: { value: string } }) => (
  <text x={x} y={y + (Math.abs(x - cx) < 5 ? (y > cy ? 7 : -2) : 0)} textAnchor={textAnchor} fontSize={15} fill="var(--text-secondary)">{payload.value}</text>
);

/** Between which two arms the scale's figures stand clearest of the drawn line. Halfway between arms of a and b the line is at 2ab·cos(half)/(a + b). */
function clearestGap(scores: number[]): number {
  const n = scores.length, half = Math.PI / n;
  const room = scores.map((a, i) => {
    const b = scores[(i + 1) % n], edge = a + b > 0 ? (2 * a * b * Math.cos(half)) / (a + b) : 0;
    return Math.min(...[25, 50, 75, 100].map((t) => Math.abs(edge - t)));
  });
  return room.indexOf(Math.max(...room));
}

export default function RadarScoreChart({ scores, height = 420, upright = false }: { scores: Scores | null; height?: number; upright?: boolean }) {
  if (!scores) return <ChartEmptyState message="No score breakdown available" />;

  const data = CATEGORIES.map(({ key, label }) => ({
    category: label,
    score: scores[key] as number | null,
  }));
  // a part that could not be measured is left off and named: at 0 it looked like the worst of all
  const known = data.filter((d) => d.score != null), left = data.filter((d) => d.score == null).map((d) => d.category);

  if (known.length < 3) return <ChartEmptyState message="No score breakdown available" />;

  return (
    <>
    <ResponsiveContainer width="100%" height={left.length ? height - 24 : height}>
      <RadarChart data={known} outerRadius={upright ? "70%" : "78%"}>
        <PolarGrid stroke="rgba(var(--overlay-rgb),0.08)" />
        <PolarAngleAxis dataKey="category" tick={upright ? NameTick : { fill: "var(--text-secondary)", fontSize: 15 }} />
        <PolarRadiusAxis angle={upright ? 90 - (360 / known.length) * (clearestGap(known.map((d) => d.score as number)) + 0.5) : 0} domain={[0, 100]} tick={upright ? UprightTick : { fill: "var(--text-dim)", fontSize: 12 }} axisLine={false} tickCount={5} />
        <Radar
          dataKey="score"
          stroke="var(--accent-gold)"
          strokeWidth={2.5}
          fill="var(--accent-gold)"
          fillOpacity={0.22}
          dot={{ r: 4, fill: "var(--accent-gold)", strokeWidth: 0, ...(upright ? { fillOpacity: 1 } : {}) }}
        />
        <Tooltip
          {...chartTooltipStyle}
          formatter={(v: number) => [fixed(v, 1), "Score"]}
        />
      </RadarChart>
    </ResponsiveContainer>
    {left.length > 0 && <p style={{ textAlign: "center", fontSize: 12, color: "var(--text-dim)", margin: 0 }}>Not measured, so not drawn: {left.join(", ")}</p>}
    </>
  );
}
