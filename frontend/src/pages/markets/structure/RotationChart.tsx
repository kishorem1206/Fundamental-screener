// Relative rotation graph: RS-Ratio across, RS-Momentum up, with each index's recent path.
// Hand-drawn SVG, because the four quadrants and trails need exact control.
import { useEffect, useMemo, useRef, useState } from "react";
import { Quad } from "../../../daylight/ListParts";
import { QUADRANT } from "../../../shared/lib/marketStatus";

export interface TrailPoint { date: string; x: number; y: number }
export interface RotationPoint { index_name: string; label: string; quadrant: string; rs_ratio: number; rs_momentum: number; trail: TrailPoint[] }

const AREAS: [string, string, string][] = [["LEADING", "right", "top"], ["IMPROVING", "left", "top"], ["WEAKENING", "right", "bottom"], ["LAGGING", "left", "bottom"]];
type Box = [x0: number, y0: number, x1: number, y1: number];
const meet = (a: Box, b: Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

/** `followed` is the one chosen on the page: the others' trails fade, their ends stay. Pointing at one, or reaching it with Tab, does the same for a moment. */
export default function RotationChart({ indices, picked, followed, onPick }: { indices: RotationPoint[]; picked: string | null; followed: string | null; onPick: (name: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(760);
  const [hover, setHover] = useState<string | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  const HEIGHT = width < 520 ? 420 : 520, PAD = 34;
  const moving = indices.filter((i) => i.quadrant !== "BENCHMARK");
  const xs = moving.flatMap((i) => i.trail.map((p) => p.x)), ys = moving.flatMap((i) => i.trail.map((p) => p.y));
  const spanX = Math.max(2, ...xs.map((v) => Math.abs(v - 100))) * 1.08, spanY = Math.max(2, ...ys.map((v) => Math.abs(v - 100))) * 1.08;
  const x = (v: number) => PAD + ((v - (100 - spanX)) / (2 * spanX)) * (width - 2 * PAD);
  const y = (v: number) => PAD + (1 - (v - (100 - spanY)) / (2 * spanY)) * (HEIGHT - 2 * PAD);
  const focus = hover ?? picked ?? followed;
  const shown = moving.find((i) => i.index_name === focus);
  const left = PAD, right = width - PAD, top = PAD, bottom = HEIGHT - PAD, midX = x(100), midY = y(100);
  // a name stands beside its dot, on the side where it covers no other name or dot; where none is free it waits for its dot to be pointed at
  const names = useMemo(() => {
    const ends = moving.flatMap((i) => { const e = i.trail[i.trail.length - 1]; return e ? [{ i, cx: x(e.x), cy: y(e.y) }] : []; });
    const taken: Box[] = [...ends.map((e): Box => [e.cx - 5, e.cy - 5, e.cx + 5, e.cy + 5]), ...AREAS.map(([q, side, end]): Box => { const w = QUADRANT[q].label.length * 8.6 + 10, y0 = end === "top" ? top : bottom - 20; return side === "right" ? [right - w, y0, right, y0 + 20] : [left, y0, left + w, y0 + 20]; })];
    const put = new Map<string, [number, number, "start" | "end" | "middle"]>();
    [...ends].sort((a, b) => Math.abs(b.cx - midX) + Math.abs(b.cy - midY) - Math.abs(a.cx - midX) - Math.abs(a.cy - midY)).forEach((e) => {
      const w = e.i.label.replace("Nifty ", "").length * 6.1 + 2;
      const at: [number, number, "start" | "end" | "middle"][] = [[e.cx + 8, e.cy + 4, "start"], [e.cx - 8, e.cy + 4, "end"], [e.cx, e.cy - 9, "middle"], [e.cx, e.cy + 17, "middle"], [e.cx + 7, e.cy - 7, "start"], [e.cx + 7, e.cy + 15, "start"], [e.cx - 7, e.cy - 7, "end"], [e.cx - 7, e.cy + 15, "end"]];
      const area = ([tx, ty, k]: (typeof at)[number]): Box => { const x0 = k === "start" ? tx : k === "end" ? tx - w : tx - w / 2; return [x0, ty - 10, x0 + w, ty + 3]; };
      const free = at.find((t) => { const b = area(t); return b[0] >= 2 && b[2] <= width - 2 && b[1] >= top - 12 && b[3] <= bottom + 2 && !taken.some((k) => meet(k, b)); });
      if (free) { put.set(e.i.index_name, free); taken.push(area(free)); }
    });
    return put;
  }, [indices, width]); // eslint-disable-line react-hooks/exhaustive-deps
  const waiting = moving.length - names.size;
  return (
    <div ref={box} className="ms-plot">
      <svg width={width} height={HEIGHT} role="group" aria-label={`Relative rotation graph of ${moving.length} indices against the benchmark. RS-Ratio across, RS-Momentum up. The same readings are in the ranking beside it`}>
        <rect x={midX} y={top} width={right - midX} height={midY - top} fill="var(--stage-2)" opacity={0.07} />
        <rect x={left} y={top} width={midX - left} height={midY - top} fill="var(--stage-1)" opacity={0.07} />
        <rect x={midX} y={midY} width={right - midX} height={bottom - midY} fill="var(--stage-3)" opacity={0.07} />
        <rect x={left} y={midY} width={midX - left} height={bottom - midY} fill="var(--stage-4)" opacity={0.07} />
        <line x1={midX} x2={midX} y1={top} y2={bottom} stroke="var(--border, var(--line))" />
        <line x1={left} x2={right} y1={midY} y2={midY} stroke="var(--border, var(--line))" />
        <text x={(left + right) / 2} y={HEIGHT - 6} textAnchor="middle" fontSize={11.5} fill="var(--muted)">RS-Ratio</text>
        <text x={12} y={(top + bottom) / 2} textAnchor="middle" fontSize={11.5} fill="var(--muted)" transform={`rotate(-90 12 ${(top + bottom) / 2})`}>RS-Momentum</text>
        {[100 - spanX, 100, 100 + spanX].map((v) => <text key={v} x={x(v)} y={bottom + 14} textAnchor="middle" fontSize={11} fill="var(--muted)">{v.toFixed(1)}</text>)}
        {[...moving].sort((a, b) => Number(a.index_name === focus) - Number(b.index_name === focus)).map((i) => {
          const on = focus === i.index_name, faded = !!shown && !on, color = QUADRANT[i.quadrant].color;
          const end = i.trail[i.trail.length - 1];
          if (!end) return null;
          const at = names.get(i.index_name) ?? (on ? ([x(end.x) > width - 130 ? x(end.x) - 9 : x(end.x) + 9, y(end.y) + 4, x(end.x) > width - 130 ? "end" : "start"] as const) : null);
          return (
            <g key={i.index_name} tabIndex={0} role="button" aria-label={`${i.label}: ${QUADRANT[i.quadrant].label}, RS-Ratio ${i.rs_ratio.toFixed(2)}, RS-Momentum ${i.rs_momentum.toFixed(2)}. Open its stocks`} data-index={i.index_name} style={{ cursor: "pointer" }}
               onPointerEnter={(e) => { if (e.pointerType !== "touch") setHover(i.index_name); }} onPointerLeave={() => setHover(null)} onFocus={(e) => { if (e.currentTarget.matches(":focus-visible")) setHover(i.index_name); }} onBlur={() => setHover(null)}
               onClick={() => onPick(i.index_name)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(i.index_name); } }}>
              <polyline points={i.trail.map((p) => `${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`).join(" ")} fill="none" stroke={color} strokeWidth={on ? 2.5 : 1.25} opacity={on ? 1 : faded ? 0.08 : 0.55} />
              {i.trail.slice(0, -1).map((p) => <circle key={p.date} cx={x(p.x)} cy={y(p.y)} r={on ? 2.2 : 1.3} fill={color} opacity={faded ? 0.08 : 0.6} />)}
              <circle cx={x(end.x)} cy={y(end.y)} r={12} fill="transparent" />
              <circle className="dot" cx={x(end.x)} cy={y(end.y)} r={on ? 6.5 : 5} fill={color} stroke="var(--card)" strokeWidth={1.5} opacity={faded ? 0.45 : 1} />
              {at && <text x={at[0]} y={at[1]} textAnchor={at[2]} fontSize={on ? 12.5 : 11.5} fontWeight={on ? 700 : 500} fill="var(--text)" opacity={faded ? 0.5 : 1} stroke="var(--card)" strokeWidth={3} paintOrder="stroke" strokeLinejoin="round">{i.label.replace("Nifty ", "")}</text>}
            </g>
          );
        })}
        {AREAS.map(([q, side, end]) => (
          <text key={q} x={side === "right" ? right - 8 : left + 8} y={end === "top" ? top + 16 : bottom - 8} textAnchor={side === "right" ? "end" : "start"} fontSize={11.5} fontWeight={600} fill="var(--soft)" style={{ pointerEvents: "none" }}>{QUADRANT[q].label.toUpperCase()}</text>
        ))}
      </svg>
      <p className="ms-now" aria-live="polite">{shown ? <><b>{shown.label}</b> <Quad q={shown.quadrant} /> <span>RS-Ratio {shown.rs_ratio.toFixed(2)} · RS-Momentum {shown.rs_momentum.toFixed(2)}</span> {shown.trail.length > 0 && <span className="mut">{shown.trail[0].date} to {shown.trail[shown.trail.length - 1].date}</span>}</>
        : <span className="mut">Each line is one index's path, ending in the dot. Point at one, or follow one above, to see it alone; click it for its stocks.{waiting > 0 ? ` ${waiting} crowded ${waiting === 1 ? "name is" : "names are"} left off until pointed at; the ranking has every one.` : ""}</span>}</p>
    </div>
  );
}
