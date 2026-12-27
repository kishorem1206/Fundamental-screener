// Candles with the Elliott count drawn on them and the Elliott wave oscillator below. Hand-drawn SVG like MtfChart.
// The primary count is a solid line with its wave labels (the running point marked "?"), the Fibonacci zone a grey band
// from the last swing on, the first projection a dotted line, the invalidation a dashed red line, alternates dashed
// and faint. Colours are theme tokens: greys do the work, red only for the level that breaks the count.
import { useEffect, useMemo, useRef, useState } from "react";
import type { EwCandle, EwCount } from "../elliottApi";
import { inr } from "../elliottView";

const UP = "rgb(var(--tw-green-500))", DOWN = "rgb(var(--tw-red-500))";
const WAVE = "var(--text)", ALT = "var(--muted)", INVALID = "var(--dn-t)", PROJ = "var(--text-muted)";
const ZONE = "rgba(var(--overlay-rgb),0.10)", ZONE_EDGE = "rgba(var(--overlay-rgb),0.28)";
const GRID = "rgba(var(--overlay-rgb),0.06)", INK = "var(--text-muted)";
const PRICE_H = 320, PANE_H = 110, GAP = 18, AXIS = 20, RIGHT = 64, LEFT = 6;

const label = (t: string) => (t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);

export interface ElliottChartProps {
  candles: EwCandle[];
  count?: EwCount | null;
  alternates?: EwCount[];
  showAlternates?: boolean;
  showZone?: boolean;
  showProjection?: boolean;
}

/** candle index of each point (by its candle date); -1 when the point is outside the candles shown */
export function pointIndex(candles: { date: string }[], points: { date: string }[]): number[] {
  const at = new Map(candles.map((c, i) => [c.date, i]));
  return points.map((p) => at.get(p.date) ?? -1);
}

export function ElliottChart({ candles, count, alternates = [], showAlternates = true, showZone = true, showProjection = false }: ElliottChartProps) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);

  const g = useMemo(() => {
    const plot = Math.max(width - LEFT - RIGHT, 200);
    const slot = plot / Math.max(candles.length, 1), body = Math.max(Math.min(slot * 0.62, 9), 1.2);
    const x = (i: number) => LEFT + slot * (i + 0.5);
    const prices = candles.flatMap((c) => [c.l, c.h]);
    const extra: number[] = [];
    if (count) {
      extra.push(count.invalidation.price);
      if (showZone && "low" in count.zone) extra.push(count.zone.low, count.zone.high);
      if (showProjection && count.projection) extra.push(count.projection.price);
    }
    const lo0 = Math.min(...prices), hi0 = Math.max(...prices), span = hi0 - lo0 || 1;
    // a level far from the candles widens the scale only so far (it is still labelled at the edge)
    const near = extra.filter((v) => v > lo0 - span * 0.6 && v < hi0 + span * 0.6);
    const lo = Math.min(lo0, ...near) - span * 0.03, hi = Math.max(hi0, ...near) + span * 0.03;
    const y = (v: number) => 10 + (1 - (v - lo) / (hi - lo || 1)) * (PRICE_H - 14);
    const top = PRICE_H + GAP;
    const vals = candles.map((c) => c.ewo).filter((v): v is number => v != null);
    const m = Math.max(...vals.map(Math.abs), 1e-9);
    const py = (v: number) => top + (1 - (v + m * 1.1) / (2 * m * 1.1)) * PANE_H;
    return { plot, slot, body, x, y, lo, hi, top, py, height: top + PANE_H + AXIS };
  }, [candles, width, count, showZone, showProjection]);

  if (candles.length < 2) return <div className="text-gray-600 text-xs p-4">Not enough candles to draw.</div>;
  const h = hover !== null ? candles[hover] : candles[candles.length - 1];
  const every = Math.max(1, Math.ceil(candles.length / Math.min(6, Math.max(2, Math.floor(width / 110)))));      // a date for every 110px, so they never touch
  const right = LEFT + g.plot;
  const clampY = (v: number) => Math.min(Math.max(g.y(v), 2), PRICE_H);

  // where the primary has a point on the same candle, an alternate's label is stacked beyond the primary's (the n-th
  // alternate one row further), or left out when it says the same: a triangle's D and E, or a double three's Y, sit on
  // the primary's later swings and would otherwise never show
  const primaryAt = new Map<number, string>();
  if (count) pointIndex(candles, count.points).forEach((i, k) => { if (i >= 0) primaryAt.set(i, count.points[k].label); });
  const wave = (c: EwCount, main: boolean, key: string, n = 0) => {
    const idx = pointIndex(candles, c.points);
    const pts = c.points.map((p, k) => ({ p, i: idx[k] })).filter((x) => x.i >= 0);
    if (pts.length < 2 || pts.some(({p}, i) => i > 0 && c.points.indexOf(p) !== c.points.indexOf(pts[i-1].p) + 1)) return null;
    const d = pts.map((x, k) => `${k ? "L" : "M"}${g.x(x.i).toFixed(1)} ${g.y(x.p.price).toFixed(1)}`).join("");
    return (
      <g key={key} opacity={main ? 1 : 0.55}>
        <path d={d} fill="none" stroke={main ? WAVE : ALT} strokeWidth={main ? 1.6 : 1.1} strokeDasharray={main ? undefined : "5 4"} />
        {pts.filter(({ p, i }) => main || primaryAt.get(i) !== p.label).map(({ p, i }, k) => {
          const all = c.points, at = all.indexOf(p);
          const peak = at > 0 ? p.price > all[at - 1].price : all.length > 1 && p.price > all[1].price;
          const out = !main && primaryAt.has(i) ? (n + 1) * 12 : 0;
          const ty = g.y(p.price) + (peak ? -7 - out : 14 + out);
          return (
            <g key={`${key}${k}`}>
              <circle cx={g.x(i)} cy={g.y(p.price)} r={main ? 2.6 : 2} fill={main ? WAVE : ALT} />
              <text x={g.x(i)} y={ty} fontSize={main ? 12 : 10} fontWeight={main ? 700 : 500} fill={main ? WAVE : ALT} textAnchor="middle">
                {main ? `${p.label}${p.confirmed === false ? "?" : ""}` : `(${p.label})`}</text>
            </g>
          );
        })}
      </g>
    );
  };

  const last = count ? pointIndex(candles, count.points).filter((i) => i >= 0) : [];
  const zoneFrom = last.length >= 2 ? g.x(last[last.length - 2]) : LEFT;
  const zone = count && showZone && "low" in count.zone ? count.zone : null;
  const inv = count?.invalidation;

  return (
    <div ref={box} className="w-full">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] mb-1 tabular-nums" style={{ color: INK }}>
        <span className="text-gray-300">{label(h.date)}{h.done ? "" : " · forming"}{h.partial ? " · partial" : ""}</span>
        <span>O {inr(h.o)} H {inr(h.h)} L {inr(h.l)} C <b className="text-gray-200">{inr(h.c)}</b></span>
        <span>EWO {h.ewo?.toFixed(2) ?? "—"}</span>
      </div>
      <svg width={width} height={g.height} role="img" aria-label="Elliott count on the candles" onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const i = Math.floor((e.clientX - r.left - LEFT) / g.slot);
          setHover(i >= 0 && i < candles.length ? i : null);
        }}>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => {
          const v = g.lo + (g.hi - g.lo) * f;
          return <g key={f}><line x1={LEFT} x2={right} y1={g.y(v)} y2={g.y(v)} stroke={GRID} />
            <text x={right + 4} y={g.y(v) + 3} fontSize={11} fill={INK}>{v.toLocaleString("en-IN", { maximumFractionDigits: v < 100 ? 2 : 0 })}</text></g>;
        })}
        {zone && (
          <g aria-label="Fibonacci zone">
            <rect x={zoneFrom} width={Math.max(right - zoneFrom, 2)} y={clampY(zone.high)} height={Math.max(clampY(zone.low) - clampY(zone.high), 2)} fill={ZONE} stroke={ZONE_EDGE} />
            <text x={right - 4} y={clampY(zone.high) - 3} fontSize={11} fill={INK} textAnchor="end">
              zone ₹{inr(zone.low)}–{inr(zone.high)} · {zone.single ? "single relationship" : `${zone.n} independent relationships`}</text>
          </g>
        )}
        {candles.map((c, i) => {
          const color = c.c >= c.o ? UP : DOWN, top = g.y(Math.max(c.o, c.c)), bot = g.y(Math.min(c.o, c.c));
          return (
            <g key={c.t} opacity={c.partial ? 0.6 : 0.85}>
              <line x1={g.x(i)} x2={g.x(i)} y1={g.y(c.h)} y2={g.y(c.l)} stroke={color} />
              <rect x={g.x(i) - g.body / 2} y={top} width={g.body} height={Math.max(bot - top, 1)} fill={c.done ? color : "none"} stroke={color} strokeDasharray={c.done ? undefined : "2 1"} />
            </g>
          );
        })}
        {count && showProjection && count.projection && (
          <g aria-label="First projection">
            <line x1={zoneFrom} x2={right} y1={clampY(count.projection.price)} y2={clampY(count.projection.price)} stroke={PROJ} strokeDasharray="2 3" />
            <text x={zoneFrom + 4} y={clampY(count.projection.price) - 3} fontSize={11} fill={PROJ}>{count.projection.label} · ₹{inr(count.projection.price)}</text>
          </g>
        )}
        {inv && (
          <g aria-label="Invalidation">
            <line x1={LEFT} x2={right} y1={clampY(inv.price)} y2={clampY(inv.price)} stroke={INVALID} strokeDasharray="6 4" strokeWidth={1.2} />
            <text x={LEFT + 4} y={clampY(inv.price) + (inv.side === "below" ? 12 : -4)} fontSize={11} fill={INVALID}>count invalid {inv.side} ₹{inr(inv.price)}</text>
          </g>
        )}
        {showAlternates && alternates.map((a, k) => wave(a, false, `alt${k}`, k))}
        {count && wave(count, true, "primary")}
        <line x1={LEFT} x2={right} y1={g.py(0)} y2={g.py(0)} stroke={GRID} />
        {candles.map((c, i) => (c.ewo == null ? null : (
          <rect key={`e${c.t}`} x={g.x(i) - g.body / 2} width={g.body} y={Math.min(g.py(c.ewo), g.py(0))} height={Math.max(Math.abs(g.py(c.ewo) - g.py(0)), 1)}
            fill={c.ewo >= 0 ? UP : DOWN} opacity={0.45} />)))}
        <text x={LEFT} y={g.top - 4} fontSize={11} fill={INK}>Elliott wave oscillator (SMA 5 − SMA 35 of the median price)</text>
        <text x={right + 4} y={g.py(0) + 3} fontSize={11} fill={INK}>0</text>
        {hover !== null && <line x1={g.x(hover)} x2={g.x(hover)} y1={0} y2={g.top + PANE_H} stroke="var(--text-dim)" strokeDasharray="3 3" />}
        {candles.map((c, i) => (i % every === 0 ? <text key={`x${c.t}`} x={g.x(i)} y={g.height - 6} fontSize={11} fill={INK} textAnchor={i === 0 ? "start" : "middle"}>{label(c.date)}</text> : null))}
      </svg>
      <p className="text-[10px] text-gray-600 mt-1">
        The solid line connects verified pivots. Grey band: the Fibonacci zone;
        dotted line: the first projection; dashed red line: where the count fails. Reference levels, not targets or stops.</p>
    </div>
  );
}
