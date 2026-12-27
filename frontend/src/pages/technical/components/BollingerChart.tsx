// Candles with Bollinger Bands (20, SMA, 2σ) and volume, for one timeframe. Hand-drawn SVG like StageChart:
// recharts has no candle mark. Band values come from the backend, computed on completed candles over the full
// history; the in-progress candle is drawn hollow and has no band value.
import { useEffect, useMemo, useRef, useState } from "react";
import type { ChartCandle } from "../bollingerApi";

const UP = "rgb(var(--tw-green-500))", DOWN = "rgb(var(--tw-red-500))", BAND = "rgb(var(--accent-sky-rgb))", MID = "rgb(var(--tw-amber-400))";
const GRID = "rgba(var(--overlay-rgb),0.06)", INK = "var(--text-muted)";
const PRICE_H = 300, VOL_H = 70, GAP = 14, AXIS = 20, RIGHT = 58, LEFT = 6;

function ticks(low: number, high: number, n: number) {
  const step = (high - low) / n || 1, mag = 10 ** Math.floor(Math.log10(step)), s = [1, 2, 2.5, 5, 10].find((m) => m * mag >= step)! * mag;
  const out = [];
  for (let v = Math.ceil(low / s) * s; v <= high; v += s) out.push(v);
  return out;
}

function line(points: (number | null)[], x: (i: number) => number, y: (v: number) => number) {
  let d = "", open = false;
  points.forEach((p, i) => {
    if (p === null) { open = false; return; }
    d += `${open ? "L" : "M"}${x(i).toFixed(1)} ${y(p).toFixed(1)}`;
    open = true;
  });
  return d;
}

const label = (t: string) => (t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);

export function BollingerChart({ candles }: { candles: ChartCandle[] }) {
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
    const values = candles.flatMap((c) => [c.h, c.l, c.up ?? c.h, c.lo ?? c.l]);
    const low = Math.min(...values) * 0.995, high = Math.max(...values) * 1.005;
    const y = (v: number) => 10 + (1 - (v - low) / (high - low || 1)) * (PRICE_H - 10);
    const volTop = PRICE_H + GAP, maxVol = Math.max(...candles.map((c) => c.v ?? 0), 1);
    const area = (() => {
      const pts = candles.map((c, i) => (c.up !== null && c.lo !== null ? { i, up: c.up, lo: c.lo } : null)).filter(Boolean) as { i: number; up: number; lo: number }[];
      if (pts.length < 2) return "";
      return `M${pts.map((p) => `${x(p.i).toFixed(1)} ${y(p.up).toFixed(1)}`).join(" L")} L${[...pts].reverse().map((p) => `${x(p.i).toFixed(1)} ${y(p.lo).toFixed(1)}`).join(" L")} Z`;
    })();
    return { plot, slot, body, x, y, low, high, volTop, maxVol, area, height: volTop + VOL_H + AXIS };
  }, [candles, width]);

  if (candles.length < 2) return <div className="text-gray-600 text-xs p-4">Not enough candles to draw.</div>;
  const h = hover !== null ? candles[hover] : candles[candles.length - 1];
  const every = Math.max(1, Math.ceil(candles.length / Math.min(6, Math.max(2, Math.floor(width / 110)))));      // a date for every 110px, so they never touch

  return (
    <div ref={box} className="w-full">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] mb-1 tabular-nums" style={{ color: INK }}>
        <span className="text-gray-300">{label(h.t)}{h.done ? "" : " · in progress"}{h.partial ? " · partial" : ""}</span>
        <span>O {h.o.toFixed(2)} H {h.h.toFixed(2)} L {h.l.toFixed(2)} C <b className="text-gray-200">{h.c.toFixed(2)}</b></span>
        <span style={{ color: BAND }}>Upper {h.up?.toFixed(2) ?? "—"}</span>
        <span style={{ color: MID }}>Middle {h.mid?.toFixed(2) ?? "—"}</span>
        <span style={{ color: BAND }}>Lower {h.lo?.toFixed(2) ?? "—"}</span>
        <span>Vol {h.v != null ? h.v.toLocaleString("en-IN") : "—"}</span>
        <span className="text-gray-600">{h.src}</span>
      </div>
      <svg width={width} height={g.height} onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const i = Math.floor((e.clientX - r.left - LEFT) / g.slot);
          setHover(i >= 0 && i < candles.length ? i : null);
        }}>
        {ticks(g.low, g.high, 5).map((v) => (
          <g key={v}>
            <line x1={LEFT} x2={LEFT + g.plot} y1={g.y(v)} y2={g.y(v)} stroke={GRID} />
            <text x={LEFT + g.plot + 4} y={g.y(v) + 3} fontSize={11} fill={INK}>{v.toLocaleString("en-IN")}</text>
          </g>
        ))}
        <path d={g.area} fill={BAND} opacity={0.07} />
        <path d={line(candles.map((c) => c.up), g.x, g.y)} fill="none" stroke={BAND} strokeWidth={1.2} />
        <path d={line(candles.map((c) => c.lo), g.x, g.y)} fill="none" stroke={BAND} strokeWidth={1.2} />
        <path d={line(candles.map((c) => c.mid), g.x, g.y)} fill="none" stroke={MID} strokeWidth={1.1} strokeDasharray="4 3" />
        {candles.map((c, i) => {
          const color = c.c >= c.o ? UP : DOWN, top = g.y(Math.max(c.o, c.c)), bot = g.y(Math.min(c.o, c.c));
          return (
            <g key={c.t} opacity={c.partial ? 0.6 : 1}>
              <line x1={g.x(i)} x2={g.x(i)} y1={g.y(c.h)} y2={g.y(c.l)} stroke={color} />
              <rect x={g.x(i) - g.body / 2} y={top} width={g.body} height={Math.max(bot - top, 1)} fill={c.done ? color : "none"} stroke={color}
                strokeDasharray={c.done ? undefined : "2 1"} />
              <rect x={g.x(i) - g.body / 2} width={g.body} y={g.volTop + VOL_H * (1 - (c.v ?? 0) / g.maxVol)} height={VOL_H * ((c.v ?? 0) / g.maxVol)}
                fill={color} opacity={0.45} />
            </g>
          );
        })}
        {hover !== null && <line x1={g.x(hover)} x2={g.x(hover)} y1={0} y2={g.volTop + VOL_H} stroke="var(--text-dim)" strokeDasharray="3 3" />}
        {candles.map((c, i) => (i % every === 0 ? <text key={`x${c.t}`} x={g.x(i)} y={g.height - 6} fontSize={11} fill={INK} textAnchor={i === 0 ? "start" : "middle"}>{label(c.t)}</text> : null))}
        <text x={LEFT} y={g.volTop - 3} fontSize={11} fill={INK}>Volume</text>
      </svg>
      <p className="text-[10px] text-gray-600 mt-1">Bands 20 · SMA · 2σ on completed candles. A hollow dashed candle is still forming; faded candles are partial (a gap in the source data).</p>
    </div>
  );
}
