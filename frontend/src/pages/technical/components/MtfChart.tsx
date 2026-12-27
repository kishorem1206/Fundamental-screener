// Candles with an indicator pane below, for the RSI and MACD pages. Hand-drawn SVG like BollingerChart / StageChart.
// RSI pane: the RSI line with 70 / 60 / 50 / 30 guides, and each divergence's two pivots joined on both panes.
// MACD pane: MACD and signal lines and the histogram. The forming candle is hollow and has no indicator value.
import { useEffect, useMemo, useRef, useState } from "react";
import type { Divergence, MtfChartCandle } from "../mtfApi";

const UP = "rgb(var(--tw-green-500))", DOWN = "rgb(var(--tw-red-500))", LINE = "rgb(var(--accent-sky-rgb))", SIG = "rgb(var(--tw-amber-400))";
const GRID = "rgba(var(--overlay-rgb),0.06)", INK = "var(--text-muted)";
const PRICE_H = 260, PANE_H = 150, GAP = 16, AXIS = 20, RIGHT = 58, LEFT = 6;

function path(points: (number | null | undefined)[], x: (i: number) => number, y: (v: number) => number) {
  let d = "", open = false;
  points.forEach((p, i) => {
    if (p == null) { open = false; return; }
    d += `${open ? "L" : "M"}${x(i).toFixed(1)} ${y(p).toFixed(1)}`;
    open = true;
  });
  return d;
}
const label = (t: string) => (t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);
// pivot dates come as "2026-11-19 13:15:00+05:30" (intraday) or "2026-11-19"; candle times as ISO with a "T"
const norm = (s: string) => s.replace("T", " ").slice(0, 16);
const sameDay = (a: string, b: string) => norm(a) === norm(b);

export function MtfChart({ candles, pane, divergences = [] }: { candles: MtfChartCandle[]; pane: "rsi" | "macd"; divergences?: Divergence[] }) {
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
    const lo = Math.min(...candles.map((c) => c.l)) * 0.995, hi = Math.max(...candles.map((c) => c.h)) * 1.005;
    const y = (v: number) => 8 + (1 - (v - lo) / (hi - lo || 1)) * (PRICE_H - 8);
    const top = PRICE_H + GAP;
    let pMin = 0, pMax = 100;
    if (pane === "macd") {
      const vals = candles.flatMap((c) => [c.macd, c.signal, c.hist]).filter((v): v is number => v != null);
      const m = Math.max(...vals.map(Math.abs), 1e-6);
      pMin = -m * 1.1; pMax = m * 1.1;
    }
    const py = (v: number) => top + (1 - (v - pMin) / (pMax - pMin)) * PANE_H;
    return { plot, slot, body, x, y, lo, hi, top, py, pMin, pMax, height: top + PANE_H + AXIS };
  }, [candles, width, pane]);

  if (candles.length < 2) return <div className="text-gray-600 text-xs p-4">Not enough candles to draw.</div>;
  const h = hover !== null ? candles[hover] : candles[candles.length - 1];
  const every = Math.max(1, Math.ceil(candles.length / Math.min(6, Math.max(2, Math.floor(width / 110)))));      // a date for every 110px, so they never touch
  const idx = (date: string) => candles.findIndex((c) => sameDay(c.t, date));
  const divLines = pane === "rsi" ? divergences.map((d) => ({ d, i1: idx(d.p1.date), i2: idx(d.p2.date) })).filter((x) => x.i1 >= 0 && x.i2 >= 0) : [];

  return (
    <div ref={box} className="w-full">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] mb-1 tabular-nums" style={{ color: INK }}>
        <span className="text-gray-300">{label(h.t)}{h.done ? "" : " · forming"}{h.partial ? " · partial" : ""}</span>
        <span>O {h.o.toFixed(2)} H {h.h.toFixed(2)} L {h.l.toFixed(2)} C <b className="text-gray-200">{h.c.toFixed(2)}</b></span>
        {pane === "rsi" ? <span style={{ color: LINE }}>RSI {h.rsi?.toFixed(2) ?? "—"}</span> : <>
          <span style={{ color: LINE }}>MACD {h.macd?.toFixed(3) ?? "—"}</span><span style={{ color: SIG }}>Signal {h.signal?.toFixed(3) ?? "—"}</span>
          <span>Histogram {h.hist?.toFixed(3) ?? "—"}</span></>}
        <span className="text-gray-600">{h.src}</span>
      </div>
      <svg width={width} height={g.height} onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
          const i = Math.floor((e.clientX - r.left - LEFT) / g.slot);
          setHover(i >= 0 && i < candles.length ? i : null);
        }}>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => {
          const v = g.lo + (g.hi - g.lo) * f;
          return <g key={f}><line x1={LEFT} x2={LEFT + g.plot} y1={g.y(v)} y2={g.y(v)} stroke={GRID} />
            <text x={LEFT + g.plot + 4} y={g.y(v) + 3} fontSize={11} fill={INK}>{v.toLocaleString("en-IN", { maximumFractionDigits: v < 100 ? 2 : 0 })}</text></g>;
        })}
        {candles.map((c, i) => {
          const color = c.c >= c.o ? UP : DOWN, top = g.y(Math.max(c.o, c.c)), bot = g.y(Math.min(c.o, c.c));
          return (
            <g key={c.t} opacity={c.partial ? 0.6 : 1}>
              <line x1={g.x(i)} x2={g.x(i)} y1={g.y(c.h)} y2={g.y(c.l)} stroke={color} />
              <rect x={g.x(i) - g.body / 2} y={top} width={g.body} height={Math.max(bot - top, 1)} fill={c.done ? color : "none"} stroke={color} strokeDasharray={c.done ? undefined : "2 1"} />
            </g>
          );
        })}
        {pane === "rsi" ? (<>
          {[70, 60, 50, 30].map((v) => (
            <g key={v}><line x1={LEFT} x2={LEFT + g.plot} y1={g.py(v)} y2={g.py(v)} stroke={v === 60 ? SIG : GRID} strokeDasharray={v === 60 ? "4 3" : undefined} />
              <text x={LEFT + g.plot + 4} y={g.py(v) + 3} fontSize={11} fill={INK}>{v}</text></g>))}
          <path d={path(candles.map((c) => c.rsi), g.x, g.py)} fill="none" stroke={LINE} strokeWidth={1.4} />
        </>) : (<>
          <line x1={LEFT} x2={LEFT + g.plot} y1={g.py(0)} y2={g.py(0)} stroke={GRID} />
          {candles.map((c, i) => (c.hist == null ? null : (
            <rect key={`h${c.t}`} x={g.x(i) - g.body / 2} width={g.body} y={Math.min(g.py(c.hist), g.py(0))} height={Math.max(Math.abs(g.py(c.hist) - g.py(0)), 1)}
              fill={c.hist >= 0 ? UP : DOWN} opacity={0.45} />)))}
          <path d={path(candles.map((c) => c.macd), g.x, g.py)} fill="none" stroke={LINE} strokeWidth={1.4} />
          <path d={path(candles.map((c) => c.signal), g.x, g.py)} fill="none" stroke={SIG} strokeWidth={1.2} />
          <text x={LEFT + g.plot + 4} y={g.py(0) + 3} fontSize={11} fill={INK}>0</text>
        </>)}
        {divLines.map(({ d, i1, i2 }, k) => {
          const bull = d.type.includes("BULLISH"), color = bull ? UP : DOWN;
          return (
            <g key={k} strokeDasharray={d.type.startsWith("HIDDEN") ? "4 3" : undefined}>
              <line x1={g.x(i1)} x2={g.x(i2)} y1={g.y(d.p1.price)} y2={g.y(d.p2.price)} stroke={color} strokeWidth={1.6} />
              <line x1={g.x(i1)} x2={g.x(i2)} y1={g.py(d.p1.rsi)} y2={g.py(d.p2.rsi)} stroke={color} strokeWidth={1.6} />
            </g>
          );
        })}
        {hover !== null && <line x1={g.x(hover)} x2={g.x(hover)} y1={0} y2={g.top + PANE_H} stroke="var(--text-dim)" strokeDasharray="3 3" />}
        {candles.map((c, i) => (i % every === 0 ? <text key={`x${c.t}`} x={g.x(i)} y={g.height - 6} fontSize={11} fill={INK} textAnchor={i === 0 ? "start" : "middle"}>{label(c.t)}</text> : null))}
        <text x={LEFT} y={g.top - 4} fontSize={11} fill={INK}>{pane === "rsi" ? "RSI 14" : "MACD 12/26/9"}</text>
      </svg>
      <p className="text-[10px] text-gray-600 mt-1">
        {pane === "rsi" ? "Dashed gold line: 60. Divergences join their two swing pivots on price and RSI (green bullish, red bearish; dashed hidden). " : "Blue MACD, gold signal, bars the histogram. "}
        A hollow dashed candle is still forming; faded candles are partial.</p>
    </div>
  );
}
