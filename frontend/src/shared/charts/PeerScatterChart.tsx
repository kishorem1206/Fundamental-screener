import { useState } from "react";
import {
  ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis, Tooltip, CartesianGrid, Cell, Customized,
} from "recharts";
import { axisTick, gridStroke, ChartEmptyState } from "./ChartCard";
import type { PeerEntry } from "../../types";
import { fixed } from "../lib/display";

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
  lines: string[]; valueText: string;
}

// Rough monospace-independent width estimate for a proportional sans-serif
// font — accurate enough for collision math, not for pixel-perfect layout.
function estimateTextWidth(text: string, fontSize: number, bold: boolean, paper = false): number {
  return text.length * fontSize * (paper ? (bold ? 0.56 : 0.54) : bold ? 0.62 : 0.54);   // paper: closer to the letters, so that a line ends at its label
}

/** A long name on lines of about 30 letters, cut between words. */
function wrapName(name: string, most = 30): string[] {
  const lines: string[] = [];
  for (const word of name.split(" ")) {
    const last = lines[lines.length - 1];
    if (last !== undefined && last.length + word.length < most) lines[lines.length - 1] = `${last} ${word}`; else lines.push(word);
  }
  return lines;
}

const LINE = 13;
const LABEL_BLOCK_HEIGHT = 25;
const LABEL_PADDING = 3;

const overlap = (ax: number, ay: number, aw: number, ah: number, bx: number, by: number, bw: number, bh: number): boolean =>
  Math.abs(ax - bx) < (aw + bw) / 2 + LABEL_PADDING && Math.abs(ay - by) < (ah + bh) / 2 + LABEL_PADDING;

/** How far a point lies from a label's edge, and where on that edge its line would end. */
function reach(px: number, py: number, x: number, y: number, w: number, h: number): { far: number; ex: number; ey: number } {
  const ex = Math.min(x + w / 2, Math.max(x - w / 2, px)), ey = Math.min(y + h / 2, Math.max(y - h / 2, py));
  return { far: Math.hypot(px - ex, py - ey), ex, ey };
}

/** Whether the line from one point to another runs through a box. */
function crosses(x1: number, y1: number, x2: number, y2: number, x: number, y: number, w: number, h: number): boolean {
  let from = 0, to = 1;
  for (const [p, d, lo, hi] of [[x1, x2 - x1, x - w / 2, x + w / 2], [y1, y2 - y1, y - h / 2, y + h / 2]]) {
    if (d === 0) { if (p < lo || p > hi) return false; continue; }
    const a = (lo - p) / d, b = (hi - p) / d;
    from = Math.max(from, Math.min(a, b)); to = Math.min(to, Math.max(a, b));
  }
  return from < to;
}

const LEADER = 7;       // a label further than this from its bubble gets a line to it (paper); the nearest places stand 4 to 6 away

/** Paper: a label that could be read as another company's is worse than one a little further off. Nearer to its own bubble than to any other, or
 *  clear of all others with a line to its own; and no such line runs through a label or a bubble. */
function readsRight(b: LabelBox, x: number, y: number, boxes: LabelBox[], placed: LabelBox[], strict: boolean): boolean {
  const own = reach(b.anchorX, b.anchorY, x, y, b.width, b.height), gap = own.far - b.radius;
  for (const o of boxes) {
    if (o === b) continue;
    const other = reach(o.anchorX, o.anchorY, x, y, b.width, b.height).far - o.radius;
    if (other < (strict ? Math.max(6, gap) : 8)) return false;
    if (gap > LEADER && crosses(b.anchorX, b.anchorY, own.ex, own.ey, o.anchorX, o.anchorY, 2 * o.radius, 2 * o.radius)) return false;
  }
  return placed.every((o) => {
    if (gap > LEADER && crosses(b.anchorX, b.anchorY, own.ex, own.ey, o.cx, o.cy, o.width, o.height)) return false;
    const line = reach(o.anchorX, o.anchorY, o.cx, o.cy, o.width, o.height);
    return line.far - o.radius <= LEADER || !crosses(o.anchorX, o.anchorY, line.ex, line.ey, x, y, b.width, b.height);
  });
}

/** Puts each label at the first free place: above its bubble, beside it, below it, then further and further away. Free means inside the
 *  drawing, on no bubble or star, and on no label placed before. Returns how badly the labels read: 0 when each stands by its own bubble. */
function placeInOrder(order: LabelBox[], width: number, height: number, left: number): number {
  const placed: LabelBox[] = [];
  let bad = 0;
  for (const b of order) {
    const near = b.radius + b.height / 2 + 6, side = b.radius + b.width / 2 + 4;
    const spots: [number, number][] = [[0, -near], [side, 0], [-side, 0], [0, near]];
    for (let d = 14; d <= 154; d += 14) spots.push([0, -near - d], [side, -d], [-side, -d], [side, d], [-side, d], [0, near + d]);
    // paper: when none of these is free, every place of a fine grid, the nearest first
    if (left) spots.push(...GRID);
    const open = spots.map(([dx, dy]) => [b.anchorX + dx, b.anchorY + dy]).filter(([x, y]) =>
      x - b.width / 2 >= left && x + b.width / 2 <= width && y - b.height / 2 >= 0 && y + b.height / 2 <= height
      && !order.some((o) => overlap(x, y, b.width, b.height, o.anchorX, o.anchorY, 2 * o.radius, 2 * o.radius) && (o !== b || left > 0))
      && !placed.some((o) => overlap(x, y, b.width, b.height, o.cx, o.cy, o.width, o.height)));
    let at = open[0];
    if (left) {
      const best = open.find(([x, y]) => readsRight(b, x, y, order, placed, true)), fair = best ?? open.find(([x, y]) => readsRight(b, x, y, order, placed, false));
      at = fair ?? at;
      bad += best ? 0 : fair ? 1 : at ? 5 : 20;
      if (at) bad += Math.max(0, reach(b.anchorX, b.anchorY, at[0], at[1], b.width, b.height).far - b.radius - LEADER) / 60;
    }
    if (at) [b.cx, b.cy] = at;
    placed.push(b);
  }
  return bad;
}

const GRID: [number, number][] = [];
for (let dx = -480; dx <= 480; dx += 12) for (let dy = -180; dy <= 180; dy += 9) GRID.push([dx, dy]);
GRID.sort((p, q) => Math.hypot(p[0], p[1] * 1.6) - Math.hypot(q[0], q[1] * 1.6));

/** On paper the order matters: the first label takes the best place. Several orders are tried, and the one that reads best is kept. */
function placeLabels(boxes: LabelBox[], width: number, height: number, left = 0): void {
  if (!left) { placeInOrder([...boxes].sort((p, q) => p.anchorY - q.anchorY), width, height, 0); return; }
  const sorts: ((p: LabelBox, q: LabelBox) => number)[] = [
    (p, q) => q.height - p.height || q.width - p.width || p.anchorY - q.anchorY, (p, q) => p.anchorX - q.anchorX, (p, q) => q.anchorX - p.anchorX, (p, q) => p.anchorY - q.anchorY, (p, q) => q.anchorY - p.anchorY,
  ];
  let least = Infinity, kept: [number, number][] = [];
  for (const sort of sorts) for (let turn = 0; turn < boxes.length && least > 0; turn++) {
    const sorted = [...boxes].sort(sort), bad = placeInOrder([...sorted.slice(turn), ...sorted.slice(0, turn)], width, height, left);
    if (bad < least) { least = bad; kept = boxes.map((b) => [b.cx, b.cy]); }
  }
  boxes.forEach((b, i) => { if (kept[i]) [b.cx, b.cy] = kept[i]; });
}

// Loosely-typed on purpose: recharts doesn't export a precise TS shape for
// what it injects into a `Customized` render prop (it spreads the chart's
// internal `state`, confirmed via source — `formattedGraphicalItems` is a
// real, stable field, just not part of the public API surface/typings).
// Every access below is defensively guarded so a shape change in a future
// recharts version degrades to "no labels drawn" rather than a crash.
function PeerLabelsOverlay(props: Record<string, unknown>) {
  const items = props.formattedGraphicalItems as
    | Array<{ item?: { props?: { shape?: unknown } }; props?: { shape?: unknown; points?: Array<Record<string, unknown>> } }>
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
      const radius = (props.outlined ? graphicalItem.item?.props?.shape : graphicalItem.props?.shape) === "star" ? drawn * 1.7 : drawn;   // a star reaches further than a dot of its size
      const lines = props.outlined ? wrapName(name) : [name];      // paper has no hover: the whole name is printed
      const tall = LABEL_BLOCK_HEIGHT + LINE * (lines.length - 1);
      const initialCy = cy - Math.max(radius, 6) - (tall / 2 + 4);
      const width = Math.max(
        ...lines.map((l) => estimateTextWidth(l, 13, true, !!props.outlined)),
        estimateTextWidth(valueText ?? "", 12, false),
      ) + 4;
      boxes.push({
        key: `${itemIdx}-${pointIdx}`,
        anchorX: cx, anchorY: cy,
        cx, cy: initialCy,
        width, height: tall, radius: Math.max(radius, 6),
        lines, valueText: valueText ?? "",
      });
    });
  });

  if (boxes.length === 0) return null;
  const size = (v: unknown): number => (typeof v === "number" ? v : Infinity);
  placeLabels(boxes, size(props.width), size(props.height) - 40, props.outlined ? 52 : 0);   // 40: the axis under the drawing

  return (
    <g>
      {boxes.map((b) => {
        const end = props.outlined ? reach(b.anchorX, b.anchorY, b.cx, b.cy, b.width, b.height) : { far: 0, ex: b.cx, ey: b.cy };
        const displaced = props.outlined ? end.far - b.radius > LEADER : Math.hypot(b.cx - b.anchorX, b.cy - b.anchorY) > b.radius + b.width / 2 + 10 || Math.abs(b.cy - b.anchorY) > b.radius + b.height;
        return (
          <g key={b.key}>
            {displaced && (
              <line
                x1={b.anchorX} y1={b.anchorY} x2={end.ex} y2={end.ey}
                {...(props.outlined ? { stroke: "var(--text-secondary)", strokeWidth: 0.9 } : { stroke: "var(--text-dim)", strokeWidth: 0.75, strokeDasharray: "2 2", opacity: 0.55 })}
              />
            )}
            <text x={b.cx} y={b.cy - 2 - (LINE * (b.lines.length - 1)) / 2} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--text-secondary)">
              {b.lines.length === 1 ? b.lines[0] : b.lines.map((l, i) => <tspan key={i} x={b.cx} dy={i ? LINE : 0}>{i < b.lines.length - 1 ? `${l} ` : l}</tspan>)}
            </text>
            <text x={b.cx} y={b.cy + 11 + (LINE * (b.lines.length - 1)) / 2} textAnchor="middle" fontSize={12} fill="var(--text-dim)">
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
      label: yVal !== null ? `${shortName(p.company_name)}|${fixed(yVal, 1)}${yUnit}` : shortName(p.company_name),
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
                name === "Market Cap" ? `₹${fixed(value, 1)}B` : `${fixed(value, 1)}${name.includes("CAGR") ? "%" : ""}`,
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
                    <p style={{ color: "var(--text-secondary)" }}>Rev CAGR 3Y: {fixed(p.x, 1)}%</p>
                    <p style={{ color: "var(--text-secondary)" }}>{Y_OPTIONS.find((o) => o.key === yKey)!.label}: {fixed(p.y, 1)}</p>
                    <p style={{ color: "var(--text-dim)" }}>Mkt Cap: ₹{fixed(p.z, 1)}B</p>
                  </div>
                );
              }}
            />
            <Scatter data={peerPoints} fill="var(--accent-gold)" fillOpacity={0.55} isAnimationActive={false}>
              {peerPoints.map((_, i) => <Cell key={i} fill="var(--accent-gold)" fillOpacity={outlined ? 0.9 : 0.55} {...(outlined ? { stroke: "var(--bg-card)", strokeWidth: 1.6 } : {})} />)}
            </Scatter>
            {hasSubject && (
              <Scatter data={[subjectPoint]} fill="var(--accent-yellow)" shape="star" isAnimationActive={false}>
                <Cell fill="var(--accent-yellow)" {...(outlined ? { stroke: "var(--text-primary)", strokeWidth: 1 } : {})} />
              </Scatter>
            )}
            <Customized component={PeerLabelsOverlay} outlined={outlined} />
          </ScatterChart>
        </ResponsiveContainer>
      )}
      <p className="text-[11px] mt-1" style={{ color: "var(--text-dim)" }}>
        Bubble size = market cap · <span style={{ color: "var(--accent-yellow)" }}>★</span> = subject company
      </p>
    </div>
  );
}
