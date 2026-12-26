import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, Legend } from "recharts";
import { axisTick, gridStroke, chartTooltipStyle, ChartEmptyState } from "./ChartCard";
import { dayIST } from "../lib/when";
import type { PeerPerformanceSeries } from "../../types";
import { fixed } from "../lib/display";

const COLORS = ["var(--accent-gold)", "var(--accent-green)", "var(--accent-red)", "#5a8fb8", "#8a6bbf", "var(--text-secondary)"];

function fmtDate(d: string) {
  return dayIST(d, { month: "short", day: "2-digit" }) ?? d;
}

export default function RebasedPerformanceChart({ series, colors = COLORS, curve = "monotone", height = 280, dashes }: { series: PeerPerformanceSeries[]; colors?: string[]; curve?: "monotone" | "linear"; height?: number; dashes?: string[] }) {
  if (series.length < 2) return <ChartEmptyState message="Not enough peer price history for a comparison" />;

  // Merge every series onto one row-per-date grid (Recharts needs one
  // array of objects, one key per line) — series share the same fetch
  // window so their point counts line up 1:1 by index.
  const pointCount = Math.min(...series.map((s) => s.points.length));
  const rows = Array.from({ length: pointCount }, (_, i) => {
    const row: Record<string, string | number> = { date: fmtDate(series[0].points[i].date) };
    for (const s of series) row[s.name] = s.points[i].value;
    return row;
  });

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={rows} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} vertical={false} />
        <XAxis dataKey="date" tick={axisTick} axisLine={false} tickLine={false} minTickGap={dashes ? 30 : undefined} />
        <YAxis tick={axisTick} axisLine={false} tickLine={false} width={44} domain={dashes ? ["auto", "auto"] : undefined} tickFormatter={(v) => `${v}`} />
        <Tooltip {...chartTooltipStyle} formatter={(v: number) => fixed(v, 1)} />
        <Legend wrapperStyle={{ fontSize: dashes ? 12 : 11 }} iconType={dashes ? "plainline" : undefined} iconSize={dashes ? 22 : undefined} />
        {series.map((s, i) => (
          <Line
            key={s.name} type={curve} dataKey={s.name}
            stroke={colors[i % colors.length]} strokeWidth={s.is_subject ? (dashes ? 2.8 : 2.5) : 1.5}
            strokeDasharray={dashes?.[i % dashes.length] || undefined}
            dot={false} isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
