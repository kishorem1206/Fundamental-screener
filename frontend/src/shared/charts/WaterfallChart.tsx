import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, Cell, LabelList, ReferenceLine,
} from "recharts";
import { axisTick, axisWidth, gridStroke, ChartEmptyState } from "./ChartCard";

export interface WaterfallStep {
  label: string;
  value: number;
}

interface Props {
  steps: WaterfallStep[];
  formatter?: (v: number) => string;
  height?: number;
  /** For paper: a fine line carries each level to the next bar, zero is drawn, and a rise and a fall have an edge, so that they are told apart in grey. */
  paper?: { total: string; up: string; upEdge: string; down: string; downEdge: string; line: string };
}

const TOTAL_COLOR = "var(--accent-gold)";
const UP_COLOR = "var(--accent-green)";
const DOWN_COLOR = "var(--accent-yellow)";

// Standard bridge-chart construction: each declared `step` is a running total
// (e.g. Revenue, EBITDA, PAT); a connecting delta bar is synthesized between
// each pair showing the drop/rise from one total to the next.
//
// Real bug found 2026-09-15: the original version stacked a transparent
// "base" Bar under a colored "value" Bar (same stackId) to make the delta
// segment float — that never actually offset anything, so every delta bar
// rendered from zero exactly like the total bars, making the chart
// unreadable as a bridge (a company with a large expense base showed its
// "-> EBITDA" delta as a bar nearly as tall as Revenue itself, sitting on
// the baseline, rather than a short segment floating between EBITDA and
// Revenue's actual levels). Recharts supports range bars natively — a
// dataKey resolving to a [min, max] tuple draws a bar spanning exactly that
// range — which is what floating a delta segment actually requires.
function buildBars(steps: WaterfallStep[]) {
  const bars: { name: string; range: [number, number]; display: number; kind: "total" | "up" | "down" }[] = [];
  for (let i = 0; i < steps.length; i++) {
    const step = steps[i];
    bars.push({ name: step.label, range: [0, step.value], display: step.value, kind: "total" });
    if (i < steps.length - 1) {
      const next = steps[i + 1];
      const delta = next.value - step.value;
      const lo = Math.min(step.value, next.value);
      const hi = Math.max(step.value, next.value);
      bars.push({
        name: `→ ${next.label}`,
        range: [lo, hi],
        display: delta,
        kind: delta >= 0 ? "up" : "down",
      });
    }
  }
  return bars;
}

/** The figure over its bar; one line higher where it would touch the figure of the bar before. */
function paperLabel(fmt: (v: number) => string) {
  let end = -Infinity, base = 0;
  return function PaperLabel(p: { x?: number | string; y?: number | string; width?: number | string; height?: number | string; value?: number | string; index?: number }) {
    const text = fmt(Number(p.value)), wide = text.length * 6.6, mid = Number(p.x) + Number(p.width) / 2;
    const over = Math.min(Number(p.y), Number(p.y) + Number(p.height)) - 7;
    if (!p.index) { end = -Infinity; }
    const y = mid - wide / 2 < end + 3 && Math.abs(over - base) < 13 ? base - 13 : over;
    end = mid + wide / 2; base = y;
    return <text className="er-bar-label" x={mid} y={y} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--text-primary)" stroke="none">{text}</text>;
  };
}

export default function WaterfallChart({ steps, formatter, height = 240, paper }: Props) {
  const valid = steps.filter((s) => s.value !== null && s.value !== undefined && !Number.isNaN(s.value));
  if (valid.length < 2) return <ChartEmptyState message="Not enough data for a P&L bridge" />;

  const bars = buildBars(valid);
  const fmt = formatter || ((v: number) => String(v));
  const fill = (kind: "total" | "up" | "down") => paper ? paper[kind] : kind === "total" ? TOTAL_COLOR : kind === "up" ? UP_COLOR : DOWN_COLOR;
  // the level two neighbours share: a total's own value, then the value the change ends on
  const levels = paper ? bars.slice(0, -1).map((b, i) => ({ from: b.name, to: bars[i + 1].name, y: b.kind === "total" ? b.display : bars[i + 1].display })) : [];

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={bars} margin={{ top: paper ? 34 : 16, right: 8, left: 0, bottom: 0 }} barGap={2}>
        <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
        <XAxis dataKey="name" tick={axisTick} axisLine={false} tickLine={false} interval={0} />
        <YAxis tick={axisTick} axisLine={false} tickLine={false} tickFormatter={fmt} width={axisWidth(valid.map((s) => s.value), fmt)} />
        <Tooltip
          contentStyle={{
            background: "var(--bg-card)", border: "1px solid var(--border-subtle)",
            borderRadius: 10, color: "var(--text-primary)", fontSize: 12,
          }}
          formatter={(_v: number, _n: string, entry) => {
            const p = entry?.payload as (typeof bars)[number];
            return [fmt(p.display), p.kind === "total" ? "Total" : p.kind === "up" ? "Increase" : "Decrease"];
          }}
        />
        {paper && levels.map((l) => <ReferenceLine key={l.from} segment={[{ x: l.from, y: l.y }, { x: l.to, y: l.y }]} stroke={paper.line} strokeWidth={1} />)}
        {paper && <ReferenceLine y={0} stroke={paper.line} strokeWidth={1.2} />}
        <Bar dataKey="range" radius={paper ? 0 : [4, 4, 4, 4]} maxBarSize={paper ? 76 : undefined} isAnimationActive={!paper}>
          {bars.map((b, i) => (
            <Cell key={i} fill={fill(b.kind)} {...(paper && b.kind !== "total" ? { stroke: b.kind === "up" ? paper.upEdge : paper.downEdge, strokeWidth: 1.2 } : {})} />
          ))}
          <LabelList
            dataKey="display"
            position="top"
            formatter={(v: number) => fmt(v)}
            style={{ fill: "var(--text-secondary)", fontSize: 12 }}
            {...(paper ? { content: paperLabel(fmt) } : {})}
          />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
