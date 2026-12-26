import {
  ResponsiveContainer, ComposedChart, Bar, Line, ReferenceLine, XAxis, YAxis, Tooltip, CartesianGrid,
} from "recharts";
import { axisTick, axisWidth, gridStroke, chartTooltipStyle, ChartEmptyState } from "./ChartCard";

type SeriesInput = Record<string, number | null>;

interface Props {
  barData: SeriesInput;
  lineData: SeriesInput;
  barLabel: string;
  lineLabel: string;
  barColor?: string;
  lineColor?: string;
  barFormatter?: (v: number) => string;
  lineFormatter?: (v: number) => string;
  height?: number;
  // Optional second line, sharing the same right-hand axis as the first —
  // for percentage pairs like OPM %/NPM % this is the common case, so a
  // second axis would be redundant.
  lineData2?: SeriesInput;
  line2Label?: string;
  line2Color?: string;
  /** For paper: bars with an edge, the second line broken with square dots, and no line drawn across a year that is not on file. */
  paper?: { barEdge: string; axis: string; dot: string; zero: string };
}

/** A square, hollow dot: the second line is told from the first without its colour. */
const squareDot = (color: string, inside: string) => function SquareDot(p: { cx?: number; cy?: number | null; index?: number }) {
  return p.cx == null || p.cy == null ? <g key={p.index} /> : <rect key={p.index} x={p.cx - 3} y={p.cy - 3} width={6} height={6} fill={inside} stroke={color} strokeWidth={1.6} />;
};

export default function ComboTrendChart({
  barData, lineData, barLabel, lineLabel,
  barColor = "var(--accent-gold)", lineColor = "var(--accent-yellow)",
  barFormatter, lineFormatter, height = 240,
  lineData2, line2Label, line2Color = "var(--accent-green)", paper,
}: Props) {
  const years = Array.from(
    new Set([...Object.keys(barData || {}), ...Object.keys(lineData || {}), ...Object.keys(lineData2 || {})])
  ).sort();

  const points = years
    .map((y) => ({ year: y, bar: barData?.[y], line: lineData?.[y], line2: lineData2?.[y] }))
    .filter((p) => p.bar !== null && p.bar !== undefined);

  if (points.length === 0) return <ChartEmptyState />;

  const bf = barFormatter || ((v: number) => String(v));
  const lf = lineFormatter || ((v: number) => String(v));
  const under = (vs: (number | null | undefined)[]) => vs.some((v) => v != null && v < 0);
  const barsFall = under(points.map((p) => p.bar)), linesFall = under(points.flatMap((p) => [p.line, p.line2]));

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={points} margin={{ top: paper ? 10 : 4, right: 4, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
        <XAxis dataKey="year" tick={axisTick} axisLine={paper && !barsFall ? { stroke: paper.axis } : false} tickLine={false} />
        <YAxis yAxisId="bar" tick={axisTick} axisLine={false} tickLine={false} tickFormatter={bf} width={axisWidth(points.map((p) => p.bar), bf)} />
        <YAxis yAxisId="line" orientation="right" tick={axisTick} axisLine={false} tickLine={false} tickFormatter={lf} width={56} />
        {/* paper: where something falls below zero, zero is the line that counts */}
        {paper && barsFall && <ReferenceLine yAxisId="bar" y={0} stroke={paper.zero} strokeWidth={1} />}
        {paper && !barsFall && linesFall && <ReferenceLine yAxisId="line" y={0} stroke={paper.zero} strokeWidth={0.8} strokeDasharray="2 3" />}
        <Tooltip
          {...chartTooltipStyle}
          formatter={(v: number, name: string) =>
            [name === barLabel ? bf(v) : lf(v), name]
          }
        />
        <Bar yAxisId="bar" dataKey="bar" name={barLabel} fill={barColor} radius={paper ? 0 : [4, 4, 0, 0]} maxBarSize={paper ? 40 : 34}
             {...(paper ? { stroke: paper.barEdge, strokeWidth: 1, isAnimationActive: false } : {})} />
        <Line yAxisId="line" dataKey="line" name={lineLabel} stroke={lineColor} strokeWidth={2}
              dot={paper && !lineData2 ? squareDot(lineColor, paper.dot) : { r: 3, fill: lineColor, strokeWidth: 0, strokeDasharray: "0" }} activeDot={{ r: 5 }} connectNulls={!paper}
              {...(paper ? { isAnimationActive: false, strokeDasharray: lineData2 ? undefined : "6 3" } : {})} />
        {lineData2 && (
          <Line yAxisId="line" dataKey="line2" name={line2Label} stroke={line2Color} strokeWidth={2}
                dot={paper ? squareDot(line2Color, paper.dot) : { r: 3, fill: line2Color, strokeWidth: 0 }} activeDot={{ r: 5 }} connectNulls={!paper}
                {...(paper ? { isAnimationActive: false, strokeDasharray: "6 3" } : {})} />
        )}
      </ComposedChart>
    </ResponsiveContainer>
  );
}
