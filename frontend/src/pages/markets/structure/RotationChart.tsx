// Relative rotation graph: RS-Ratio across, RS-Momentum up, with each index's recent path.
// Hand-drawn SVG, because the four quadrants and trails need exact control.
import { useEffect, useRef, useState } from "react";
import { QUADRANT } from "../../../shared/lib/marketStatus";

export interface TrailPoint { date: string; x: number; y: number }
export interface RotationPoint { index_name: string; label: string; quadrant: string; rs_ratio: number; rs_momentum: number; trail: TrailPoint[] }

const HEIGHT = 480, PAD = 34;
const AREAS: [string, string, string][] = [["LEADING", "right", "top"], ["IMPROVING", "left", "top"], ["WEAKENING", "right", "bottom"], ["LAGGING", "left", "bottom"]];

export default function RotationChart({ indices, picked, onPick }: { indices: RotationPoint[]; picked: string | null; onPick: (name: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(760);
  const [hover, setHover] = useState<string | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  const moving = indices.filter((i) => i.quadrant !== "BENCHMARK");
  const xs = moving.flatMap((i) => i.trail.map((p) => p.x)), ys = moving.flatMap((i) => i.trail.map((p) => p.y));
  const spanX = Math.max(2, ...xs.map((v) => Math.abs(v - 100))) * 1.08, spanY = Math.max(2, ...ys.map((v) => Math.abs(v - 100))) * 1.08;
  const x = (v: number) => PAD + ((v - (100 - spanX)) / (2 * spanX)) * (width - 2 * PAD);
  const y = (v: number) => PAD + (1 - (v - (100 - spanY)) / (2 * spanY)) * (HEIGHT - 2 * PAD);
  const focus = hover ?? picked;
  const shown = hover ? moving.find((i) => i.index_name === hover) : null;
  const left = PAD, right = width - PAD, top = PAD, bottom = HEIGHT - PAD, midX = x(100), midY = y(100);
  return (
    <div ref={box} className="relative">
      <svg width={width} height={HEIGHT} role="img" aria-label="Relative rotation graph of indices against the benchmark">
        <rect x={midX} y={top} width={right - midX} height={midY - top} fill="var(--stage-2)" opacity={0.07} />
        <rect x={left} y={top} width={midX - left} height={midY - top} fill="var(--stage-1)" opacity={0.07} />
        <rect x={midX} y={midY} width={right - midX} height={bottom - midY} fill="var(--stage-3)" opacity={0.07} />
        <rect x={left} y={midY} width={midX - left} height={bottom - midY} fill="var(--stage-4)" opacity={0.07} />
        <line x1={midX} x2={midX} y1={top} y2={bottom} stroke="var(--border-subtle)" />
        <line x1={left} x2={right} y1={midY} y2={midY} stroke="var(--border-subtle)" />
        {AREAS.map(([q, side, end]) => (
          <text key={q} x={side === "right" ? right - 8 : left + 8} y={end === "top" ? top + 16 : bottom - 8} textAnchor={side === "right" ? "end" : "start"} fontSize={11} fontWeight={600} fill={QUADRANT[q].color}>{QUADRANT[q].label.toUpperCase()}</text>
        ))}
        <text x={(left + right) / 2} y={HEIGHT - 10} textAnchor="middle" fontSize={11} fill="var(--text-dim)">RS-Ratio</text>
        <text x={12} y={(top + bottom) / 2} textAnchor="middle" fontSize={11} fill="var(--text-dim)" transform={`rotate(-90 12 ${(top + bottom) / 2})`}>RS-Momentum</text>
        {[100 - spanX, 100, 100 + spanX].map((v) => <text key={v} x={x(v)} y={bottom + 14} textAnchor="middle" fontSize={10} fill="var(--text-dim)">{v.toFixed(1)}</text>)}
        {moving.map((i) => {
          const on = focus === i.index_name, faded = focus !== null && !on, color = QUADRANT[i.quadrant].color;
          const end = i.trail[i.trail.length - 1];
          if (!end) return null;
          return (
            <g key={i.index_name} opacity={faded ? 0.15 : 1} style={{ cursor: "pointer" }} onPointerEnter={() => setHover(i.index_name)} onPointerLeave={() => setHover(null)} onClick={() => onPick(i.index_name)}>
              <polyline points={i.trail.map((p) => `${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`).join(" ")} fill="none" stroke={color} strokeWidth={on ? 2.5 : 1.25} opacity={on ? 1 : 0.65} />
              {i.trail.slice(0, -1).map((p) => <circle key={p.date} cx={x(p.x)} cy={y(p.y)} r={on ? 2.2 : 1.3} fill={color} opacity={0.7} />)}
              <circle cx={x(end.x)} cy={y(end.y)} r={on ? 6 : 4.5} fill={color} stroke="var(--bg-card)" strokeWidth={1} />
              <text x={x(end.x) + 7} y={y(end.y) + 3.5} fontSize={on ? 12 : 10.5} fontWeight={on ? 700 : 500} fill="var(--text-primary)">{i.label.replace("Nifty ", "")}</text>
            </g>
          );
        })}
      </svg>
      {shown && (
        <div className="absolute top-2 left-2 text-[11px] rounded-lg px-3 py-2 pointer-events-none tabular-nums" style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}>
          <div className="font-semibold">{shown.label}</div>
          <div>RS-Ratio {shown.rs_ratio.toFixed(2)} · RS-Momentum {shown.rs_momentum.toFixed(2)}</div>
          <div style={{ color: QUADRANT[shown.quadrant].color }}>{QUADRANT[shown.quadrant].label}</div>
          <div style={{ color: "var(--text-dim)" }}>{shown.trail[0]?.date} to {shown.trail[shown.trail.length - 1]?.date}</div>
        </div>
      )}
    </div>
  );
}
