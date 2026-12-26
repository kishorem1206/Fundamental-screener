import { useState } from "react";
import {
  ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis, Tooltip, CartesianGrid, Cell, Customized,
} from "recharts";
import { axisTick, gridStroke, ChartEmptyState } from "./ChartCard";
import type { PeerEntry } from "../../types";

// Short display name for on-chart labels — full name still shows in the
// hover tooltip. Strips the common corporate suffixes so labels stay
// compact next to each dot rather than overlapping.
function shortName(name: string): string {
  return name.replace(/\s+(Ltd\.?|Limited|Inc\.?|Corporation|Corp\.?)$/i, "").trim();
}

// ── Label collision avoidance (2026-09-23 fix — peer labels were stacking
// on top of each other whenever several peers clustered close together,
// e.g. several IT-services peers all sitting near 10-15% revenue CAGR /
// 10-20x P/E). Recharts has no built-in label-collision handling for
// scatter charts, so this places the labels one by one in
// PIXEL space (via the chart's own computed point coordinates, read through
// the officially-supported `Customized` component — NOT a DOM hack) after
// every render, covering peers AND the subject star point together so they
// never overlap each other either. General-purpose: works for any cluster
// size/shape, not tuned to one chart's data. ──────────────────────────────

interface LabelBox {
  key: string;
  anchorX: number; anchorY: number; // the dot/bubble's real pixel center — labels never drift arbitrarily far from this
  cx: number; cy: number;           // label block's current center (mutated during resolution)
  width: number; height: number; radius: number; // radius of its own bubble
  name: string; valueText: string;
}

// Rough monospace-independent width estimate for a proportional sans-serif
// font — accurate enough for collision math, not for pixel-perfect layout.
function estimateTextWidth(text: string, fontSize: number, bold: boolean): number {
  return text.length * fontSize * (bold ? 0.62 : 0.54);
}

const LABEL_BLOCK_HEIGHT = 25;
const LABEL_PADDING = 3;

const overlap = (ax: number, ay: number, aw: number, ah: number, bx: number, by: number, bw: number, bh: number): boolean =>
  Math.abs(ax - bx) < (aw + bw) / 2 + LABEL_PADDING && Math.abs(ay - by) < (ah + bh) / 2 + LABEL_PADDING;

/** Puts each label at the first free place: above its bubble, beside it, below it, then further and further away. Free means inside the
 *  drawing, on no bubble or star, and on no label placed before. */
function placeLabels(boxes: LabelBox[], width: number, height: number): void {
  const placed: LabelBox[] = [];
  for (const b of [...boxes].sort((p, q) => p.anchorY - q.anchorY)) {
    const near = b.radius + b.height / 2 + 6, side = b.radius + b.width / 2 + 4;
    const spots: [number, number][] = [[0, -near], [side, 0], [-side, 0], [0, near]];
    for (let d = 14; d <= 154; d += 14) spots.push([0, -near - d], [side, -d], [-side, -d], [side, d], [-side, d], [0, near + d]);
    const free = spots.map(([dx, dy]) => [b.anchorX + dx, b.anchorY + dy]).find(([x, y]) =>
      x - b.width / 2 >= 0 && x + b.width / 2 <= width && y - b.height / 2 >= 0 && y + b.height / 2 <= height
      && !boxes.some((o) => overlap(x, y, b.width, b.height, o.anchorX, o.anchorY, 2 * o.radius, 2 * o.radius) && o !== b)
      && !placed.some((o) => overlap(x, y, b.width, b.height, o.cx, o.cy, o.width, o.height)));
    if (free) [b.cx, b.cy] = free;
    placed.push(b);
  }
}

// Loosely-typed on purpose: recharts doesn't export a precise TS shape for
// what it injects into a `Customized` render prop (it spreads the chart's
// internal `state`, confirmed via source — `formattedGraphicalItems` is a
// real, stable field, just not part of the public API surface/typings).
// Every access below is defensively guarded so a shape change in a future
// recharts version degrades to "no labels drawn" rather than a crash.
function PeerLabelsOverlay(props: Record<string, unknown>) {
  const items = props.formattedGraphicalItems as
    | Array<{ props?: { shape?: unknown; points?: Array<Record<string, unknown>> } }>
    | undefined;
  if (!Array.isArray(items)) return null;

  const boxes: LabelBox[] = [];
  items.forEach((graphicalItem, itemIdx) => {
    const points = graphicalItem?.props?.points;
    if (!Array.isArray(points)) return;
    points.forEach((point, pointIdx) => {
      const cx = point.cx;
      const cy = point.cy;
      const label = point.label;
      if (typeof cx !== "number" || typeof cy !== "number" || !Number.isFinite(cx) || !Number.isFinite(cy)) return;
      if (typeof label !== "string" || !label) return;
      const [name, valueText] = label.split("|");
      if (!name) return;
      const drawn = typeof point.height === "number" ? point.height / 2 : 6;
      const radius = graphicalItem.props?.shape === "star" ? drawn * 1.7 : drawn;   // a star reaches further than a dot of its size
      const initialCy = cy - Math.max(radius, 6) - (LABEL_BLOCK_HEIGHT / 2 + 4);
      const width = Math.max(
        estimateTextWidth(name, 13, true),
        estimateTextWidth(valueText ?? "", 12, false),
      ) + 4;
      boxes.push({
        key: `${itemIdx}-${pointIdx}`,
        anchorX: cx, anchorY: cy,
        cx, cy: initialCy,
        width, height: LABEL_BLOCK_HEIGHT, radius: Math.max(radius, 6),
        name, valueText: valueText ?? "",
      });
    });
  });

  if (boxes.length === 0) return null;
  const size = (v: unknown): number => (typeof v === "number" ? v : Infinity);
  placeLabels(boxes, size(props.width), size(props.height) - 40);   // 40: the axis under the drawing

  return (
    <g>
      {boxes.map((b) => {
        const displaced = Math.hypot(b.cx - b.anchorX, b.cy - b.anchorY) > b.radius + b.width / 2 + 10 || Math.abs(b.cy - b.anchorY) > b.radius + b.height;
        return (
          <g key={b.key}>
            {displaced && (
              <line
                x1={b.anchorX} y1={b.anchorY} x2={b.cx} y2={b.cy}
                stroke="var(--text-dim)" strokeWidth={0.75} strokeDasharray="2 2" opacity={0.55}
              />
            )}
            <text x={b.cx} y={b.cy - 2} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--text-secondary)">
              {b.name}
            </text>
            <text x={b.cx} y={b.cy + 11} textAnchor="middle" fontSize={12} fill="var(--text-dim)">
              {b.valueText}
            </text>
          </g>
        );
      })}
    </g>
  );
}

interface SubjectPoint {
  company_name: string;
  market_cap?: number | null;
  revenue_cagr_3y?: number | null;
  roce?: number | null;
  pe_ratio?: number | null;
}

interface Props {
  peers: PeerEntry[];
  subject: SubjectPoint | null;
  // Fixes the Y-axis metric and hides the interactive toggle buttons —
  // for a static, printed context (the editorial report) where a
  // clickable toggle can't do anything and would just render as a dead
  // control. The live dashboard's own usage never passes this, so its
  // interactive ROCE/P-E toggle is unchanged. `height` lets a caller ask
  // for a bigger chart than the dashboard's default 280px (added for the
  // same editorial-report use — "much bigger size to be clear").
  fixedMetric?: "roce" | "pe_ratio";
  height?: number;
  /** smallest and largest bubble area, in square pixels */
  bubbles?: [number, number];
  /** paper: a light edge round each bubble and small ones on top, so that two companies with nearly the same figures are both seen */
  outlined?: boolean;
}

const Y_OPTIONS = [
  { key: "roce" as const, label: "ROCE %" },
  { key: "pe_ratio" as const, label: "P/E" },
];

export default function PeerScatterChart({ peers, subject, fixedMetric, height = 280, bubbles = [40, 400], outlined = false }: Props) {
  const [yKeyState, setYKey] = useState<"roce" | "pe_ratio">("roce");
  const yKey = fixedMetric ?? yKeyState;

  const yUnit = yKey === "roce" ? "%" : "x";

  const toPoint = (p: SubjectPoint | PeerEntry) => {
    const yVal = p[yKey] ?? null;
    return {
      name: p.company_name,
      x: p.revenue_cagr_3y ?? null,
      y: yVal,
      z: p.market_cap ? p.market_cap / 1e9 : 4,
      // Unit baked in here (not passed separately to the label renderer)
      // since the collision-avoidance overlay below reads labels off the
      // chart's own computed points, not a per-point React prop.
      label: yVal !== null ? `${shortName(p.company_name)}|${yVal.toFixed(1)}${yUnit}` : shortName(p.company_name),
    };
  };

  const peerPoints = peers.map(toPoint).filter((p) => p.x !== null && p.y !== null);
  if (outlined) peerPoints.sort((a, b) => b.z - a.z);
  const subjectPoint = subject ? toPoint(subject) : null;
  const hasSubject = subjectPoint && subjectPoint.x !== null && subjectPoint.y !== null;

  return (
    <div>
      {!fixedMetric && (
        <div className="flex items-center justify-end gap-1 mb-2">
          {Y_OPTIONS.map((o) => (
            <button
              key={o.key}
              onClick={() => setYKey(o.key)}
              className="px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors"
              style={{
                background: yKey === o.key ? "rgba(var(--accent-gold-rgb),0.16)" : "transparent",
                color: yKey === o.key ? "var(--accent-gold-bright)" : "var(--text-dim)",
                border: `1px solid ${yKey === o.key ? "rgba(var(--accent-gold-rgb),0.35)" : "var(--border-subtle)"}`,
              }}
            >
              {o.label}
            </button>
          ))}
        </div>
      )}
      {peerPoints.length === 0 && !hasSubject ? (
        <ChartEmptyState message="No comparable peer metrics available" />
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <ScatterChart margin={{ top: 40, right: 16, left: 0, bottom: 6 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
            <XAxis type="number" dataKey="x" name="Revenue CAGR 3Y" unit="%"
                   tick={axisTick} axisLine={false} tickLine={false}
                   label={{ value: "Revenue CAGR 3Y (%)", position: "insideBottom", offset: -2, fill: "var(--text-dim)", fontSize: 12 }} />
            <YAxis type="number" dataKey="y" name={Y_OPTIONS.find((o) => o.key === yKey)!.label}
                   tick={axisTick} axisLine={false} tickLine={false} width={48} />
            <ZAxis type="number" dataKey="z" range={bubbles} name="Market Cap" unit="B" />
            <Tooltip
              cursor={{ strokeDasharray: "3 3", stroke: "var(--border-subtle)" }}
              contentStyle={{
                background: "var(--bg-card)", border: "1px solid var(--border-subtle)",
                borderRadius: 10, color: "var(--text-primary)", fontSize: 12,
              }}
              formatter={(value: number, name: string) => [
                name === "Market Cap" ? `₹${value.toFixed(1)}B` : `${value.toFixed(1)}${name.includes("CAGR") ? "%" : ""}`,
                name,
              ]}
              labelFormatter={() => ""}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const p = payload[0].payload as { name: string; x: number; y: number; z: number };
                return (
                  <div style={{
                    background: "var(--bg-card)", border: "1px solid var(--border-subtle)",
                    borderRadius: 10, padding: "8px 10px", fontSize: 12,
                  }}>
                    <p style={{ fontWeight: 600, color: "var(--text-primary)", marginBottom: 4 }}>{p.name}</p>
                    <p style={{ color: "var(--text-secondary)" }}>Rev CAGR 3Y: {p.x.toFixed(1)}%</p>
                    <p style={{ color: "var(--text-secondary)" }}>{Y_OPTIONS.find((o) => o.key === yKey)!.label}: {p.y.toFixed(1)}</p>
                    <p style={{ color: "var(--text-dim)" }}>Mkt Cap: ₹{p.z.toFixed(1)}B</p>
                  </div>
                );
              }}
            />
            <Scatter data={peerPoints} fill="var(--accent-gold)" fillOpacity={0.55} isAnimationActive={false}>
              {peerPoints.map((_, i) => <Cell key={i} fill="var(--accent-gold)" fillOpacity={outlined ? 0.8 : 0.55} {...(outlined ? { stroke: "var(--bg-card)", strokeWidth: 1.6 } : {})} />)}
            </Scatter>
            {hasSubject && (
              <Scatter data={[subjectPoint]} fill="var(--accent-yellow)" shape="star" isAnimationActive={false}>
                <Cell fill="var(--accent-yellow)" />
              </Scatter>
            )}
            <Customized component={PeerLabelsOverlay} />
          </ScatterChart>
        </ResponsiveContainer>
      )}
      <p className="text-[11px] mt-1" style={{ color: "var(--text-dim)" }}>
        Bubble size = market cap · <span style={{ color: "var(--accent-yellow)" }}>★</span> = subject company
      </p>
    </div>
  );
}
