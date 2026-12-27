// Daily candles with the rest shaded, its level and the reference stop. Hand-drawn SVG like the other detail charts.
// `mini` is the small card version: no volume, no axis figures, no pointer reading.
import { useEffect, useMemo, useRef, useState } from "react";
import { METHODS } from "./methods";
import { PHASE_INFO } from "./CycleMap";
import type { Average, SetupBar, SetupId, SetupReading } from "./setupsApi";
import { day, inr } from "./setupsView";

const UP = "var(--chart-up)", DOWN = "var(--chart-down)", INK = "var(--muted)", GRID = "var(--grid)";
const COLORS = ["var(--accent)", "var(--neutral)", "var(--text)"];

export function SetupChart({ setup, bars: all, reading, mini = false }: { setup: SetupId; bars: SetupBar[]; reading: SetupReading | null; mini?: boolean }) {
  const m = METHODS[setup], dips = reading?.dips, area = reading?.area, lines = m.averages.map((l, i) => ({ ...l, color: COLORS[i] }));
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(mini ? 300 : 800);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  const bars = useMemo(() => (mini ? all.slice(-90) : all), [all, mini]);
  const priceH = mini ? 118 : 340, volH = mini ? 0 : 64, right = mini ? 2 : 62, left = 2, axis = mini ? 0 : 20;

  const g = useMemo(() => {
    const plot = Math.max(width - left - right, 120), slot = plot / Math.max(bars.length, 1);
    const values = bars.flatMap((b) => [b.low, b.high]);
    const lo0 = Math.min(...values), hi0 = Math.max(...values), span = hi0 - lo0 || 1;
    const near = (reading ? [reading.level, reading.stop] : []).filter((v) => v > lo0 - span * 0.5 && v < hi0 + span * 0.5);
    const lo = Math.min(lo0, ...near) - span * 0.04, hi = Math.max(hi0, ...near) + span * 0.04;
    const top = Math.max(...bars.map((b) => b.volume), 1);
    return { plot, slot, body: Math.max(Math.min(slot * 0.62, 9), 1), lo, hi, x: (i: number) => left + slot * (i + 0.5),
             y: (v: number) => 4 + (1 - (v - lo) / (hi - lo || 1)) * (priceH - 8), vy: (v: number) => priceH + 14 + volH - (v / top) * volH };
  }, [bars, width, reading, priceH, volH, right]);

  if (bars.length < 2) return <div className="dl-note" style={{ padding: 16 }}>Not enough sessions to draw.</div>;
  const at = (d: string | undefined) => (d ? bars.findIndex((b) => b.date >= d) : -1);
  const from = reading ? at(reading.base.start) : -1, to = reading ? at(reading.base.end) : -1, broke = reading?.breakout ? at(reading.breakout.date) : -1;
  // Harris and Blueprint: the average the price came back to is drawn stronger and named in the legend
  const heldLine = reading?.held ? lines.find((l) => reading.held!.name.startsWith(l.name)) : undefined;
  const h = bars[hover ?? bars.length - 1], edge = left + g.plot;
  const line = (key: Average) => bars.map((b, i) => (b[key] == null ? "" : `${i && bars[i - 1][key] != null ? "L" : "M"}${g.x(i).toFixed(1)} ${g.y(b[key]!).toFixed(1)}`)).join("");
  // the two names beside the chart keep clear of each other, and the axis leaves out a number that would lie under one
  const levelY = reading ? g.y(reading.level) : null, stopY = reading ? g.y(reading.stop) : null;
  const stopName = levelY != null && stopY != null && Math.abs(stopY - levelY) < 12 ? levelY + (stopY < levelY ? -12 : 12) : stopY;
  const free = (y: number) => [levelY, stopName].every((n) => n == null || Math.abs(n - y) >= 11);
  const mark = (v: number, text: string, color: string, dash: string, nameY = g.y(v)) => (
    <g>
      <line x1={from >= 0 ? g.x(from) : left} x2={edge} y1={g.y(v)} y2={g.y(v)} stroke={color} strokeWidth={1.4} strokeDasharray={dash} />
      {!mini && <text x={edge + 4} y={nameY + 3.5} fontSize={10.5} fontWeight={600} fill={color}>{text}</text>}
    </g>);

  // Kell: the points of the cycle, named above the high on the way up and below the low on the way down, moved off each other
  const named: { i: number; x: number; text: string; up: boolean; y: number }[] = [], ends: Record<string, number> = {};
  for (const e of mini ? [] : reading?.events ?? []) {
    const { up, short } = PHASE_INFO[e.phase], i = at(e.date);
    if (i < 0) continue;
    const half = short.length * 3.2, x = Math.min(Math.max(g.x(i), left + half), edge - half), lane = [0, 1, 2, 3].find((k) => (ends[`${up}${k}`] ?? -1e9) < x - half) ?? 3;
    ends[`${up}${lane}`] = x + half + 4;
    const near = bars.slice(Math.max(i - 3, 0), i + 4), edgeOf = up ? g.y(Math.max(...near.map((b) => b.high))) - 6 - lane * 12 : g.y(Math.min(...near.map((b) => b.low))) + 13 + lane * 12;
    named.push({ i, x, text: short, up, y: Math.min(Math.max(edgeOf, 10), priceH - 2) });
  }

  // Minervini: the depth of each pullback under its low, a line lower where two would lie on each other
  const depths: Record<string, number> = {};
  for (const d of mini ? [] : dips ?? []) {
    const x = g.x(at(d.low_day)); let y = g.y(d.low) + 14;
    for (let n = 0; n < 4 && (dips ?? []).some((o) => depths[o.high_day] != null && Math.abs(g.x(at(o.low_day)) - x) < 30 && Math.abs(depths[o.high_day] - y) < 12); n++) y += 12;
    depths[d.high_day] = Math.min(y, priceH + 8);
  }
  // Kell: the last name of the cycle is where the stock is now; the ones before it are history
  const nowAt = reading?.phase && named.length && reading.events?.[reading.events.length - 1]?.phase === reading.phase ? named.length - 1 : -1;

  return (
    <div ref={box} style={{ width: "100%" }}>
      {!mini && (
        <div className="r" style={{ gap: 14, flexWrap: "wrap", fontSize: 12, color: INK, marginBottom: 6, fontVariantNumeric: "tabular-nums" }}>
          <b style={{ color: "var(--text)" }}>{day(h.date)}</b><span>Open {inr(h.open)}</span><span>High {inr(h.high)}</span><span>Low {inr(h.low)}</span><span>Close <b style={{ color: "var(--text)" }}>{inr(h.close)}</b></span>
          <span>Volume {h.volume.toLocaleString("en-IN")}</span>
          {lines.map((l) => <span key={l.key} className="r" style={{ gap: 5 }}><i style={{ width: 12, height: 2, background: l.color, display: "inline-block" }} />{l === heldLine ? <b style={{ color: "var(--text)" }}>{l.name} · came back to this one</b> : l.name}</span>)}
          {nowAt >= 0 && <span><b style={{ color: "var(--accent)" }}>{named[nowAt].text}</b> is where it is now; the grey names are earlier points</span>}
          {reading?.held && !heldLine && <span>Came back to: <b style={{ color: "var(--text)" }}>{reading.held.name}, ₹{inr(reading.held.price)}</b></span>}
        </div>)}
      <svg width={width} height={priceH + (mini ? 0 : volH + 14) + axis} role="img" aria-label="Daily prices with the rest, its level and the reference stop" style={{ display: "block" }}
           onMouseLeave={mini ? undefined : () => setHover(null)}
           onMouseMove={mini ? undefined : (e) => { const i = Math.floor((e.clientX - e.currentTarget.getBoundingClientRect().left - left) / g.slot); setHover(i >= 0 && i < bars.length ? i : null); }}>
        {!mini && [0, 0.25, 0.5, 0.75, 1].map((f) => { const v = g.lo + (g.hi - g.lo) * f; return <g key={f}><line x1={left} x2={edge} y1={g.y(v)} y2={g.y(v)} stroke={GRID} />
          {free(g.y(v)) && <text x={edge + 4} y={g.y(v) + 3} fontSize={10} fill={INK}>{v.toLocaleString("en-IN", { maximumFractionDigits: v < 100 ? 2 : 0 })}</text>}</g>; })}
        {from >= 0 && to >= from && <rect x={g.x(from) - g.slot / 2} width={Math.max((to - from + 1) * g.slot, 2)} y={g.y(reading!.base.level)} height={Math.max(g.y(reading!.base.low) - g.y(reading!.base.level), 2)} fill="var(--sel-bg)" opacity={0.75} />}
        {bars.map((b, i) => { const color = b.close >= b.open ? UP : DOWN, t = g.y(Math.max(b.open, b.close)); return (
          <g key={b.date}>
            <line x1={g.x(i)} x2={g.x(i)} y1={g.y(b.high)} y2={g.y(b.low)} stroke={color} />
            <rect x={g.x(i) - g.body / 2} y={t} width={g.body} height={Math.max(g.y(Math.min(b.open, b.close)) - t, 1)} fill={color} />
            {!mini && <rect x={g.x(i) - g.body / 2} y={g.vy(b.volume)} width={g.body} height={Math.max(priceH + 14 + volH - g.vy(b.volume), 0)} fill={b.close >= b.open ? "var(--chart-vol-up)" : "var(--chart-vol-down)"} />}
          </g>); })}
        {(mini ? [heldLine ?? lines[m.mini]] : lines).map((l) => <path key={l.key} d={line(l.key)} fill="none" stroke={l.color} strokeWidth={l === heldLine ? 2 : 1.3} />)}
        {area && at(area.start) >= 0 && at(area.end) >= 0 && <rect x={g.x(at(area.start)) - g.slot / 2} width={Math.max((at(area.end) - at(area.start) + 1) * g.slot, 2)} y={g.y(area.top)} height={Math.max(g.y(area.low) - g.y(area.top), 2)} fill="none" stroke="var(--accent)" strokeWidth={1.4} />}
        {dips?.map((d) => { const a = at(d.high_day), z = at(d.low_day); return a >= 0 && z >= a && bars[a].date === d.high_day ? (
          <g key={d.high_day}><line x1={g.x(a)} y1={g.y(d.high)} x2={g.x(z)} y2={g.y(d.low)} stroke="var(--accent)" strokeWidth={2} strokeLinecap="round" />
            {!mini && <text x={g.x(z)} y={depths[d.high_day]} textAnchor="middle" fontSize={10.5} fontWeight={600} fill="var(--accent)">{d.depth_pct.toFixed(0)}%</text>}</g>) : null; })}
        {reading && mark(reading.level, "Level", "var(--accent)", "")}
        {reading && !mini && mark(reading.stop, "Ref. stop", "var(--dn-t)", "5 4", stopName!)}
        {!mini && named.map((e, n) => (
          <text key={`${e.i}${e.text}`} x={e.x} y={e.y} textAnchor="middle" fontSize={n === nowAt ? 11.5 : 10} fontWeight={n === nowAt ? 700 : 500} fill={n === nowAt ? "var(--accent)" : INK}>{e.text}</text>))}
        {broke >= 0 && <path d={`M${g.x(broke)} ${g.y(bars[broke].low) + 5} l-4 7 h8 z`} fill="var(--up-t)" />}
        {!mini && bars.map((b, i) => (i && b.date.slice(0, 7) !== bars[i - 1].date.slice(0, 7) ? <text key={b.date} x={g.x(i)} y={priceH + volH + 30} fontSize={10} fill={INK}>{new Date(`${b.date}T00:00:00`).toLocaleDateString("en-IN", { month: "short", year: "2-digit" })}</text> : null))}
        {hover != null && <line x1={g.x(hover)} x2={g.x(hover)} y1={0} y2={priceH + volH + 14} stroke={INK} strokeDasharray="3 3" />}
      </svg>
    </div>
  );
}
