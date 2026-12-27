// A stock's candles with its falling resistance line, numbered touches and EMAs, over volume,
// OBV, RSI and MACD on one time axis. Hand-drawn SVG: recharts has no candle mark.
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../api";

export interface ChartBar { date: string; open: number; high: number; low: number; close: number; volume: number }
export interface TrendlineStock { symbol: string; company_name: string; sector: string | null; timeframe: string; bars: ChartBar[]; emas: { label: string; values: (number | null)[] }[];
  volume_avg: (number | null)[]; obv: number[]; rsi: (number | null)[]; macd: (number | null)[]; macd_signal: (number | null)[]; line?: (number | null)[]; lifecycle: LifeLine[]; reading: Reading | null; stock_id?: string;
  manual: { start_date: string; start_price: number; end_date: string; end_price: number } | null }
export interface LifeLine { number: number; lead: boolean; state: string; kind: string | null; reason: string | null; start_date: string; start_price: number; second_date: string; second_price: number; slope: number; touches: { date: string; price: number }[];
  activated_on: string | null; ended_on: string | null; next_number: number | null; resistance: number; distance_pct: number | null; quality: number; confirmed: boolean; pokes: number }
export interface Reading { status: string; pressure: number | null; quality: number; touches: number; resistance: number; distance_pct: number; proximity: string; support: number | null; stage: number | null; sub_stage: string | null;
  rs: number | null; prior_advance_pct: number | null; dried_up: boolean; accumulating: boolean; tightening: boolean; vcp: boolean; as_of: string;
  detail: { line: { number: number; start: string; start_price: number; slope: number; break: string | null }; active_number: number | null; touches: { date: string; price: number }[]; quality: { score: number; parts: Record<string, number> }; vcp: { found: boolean; depths: number[]; quieter: boolean };
    pressure_parts: Record<string, number | null>; why: string[] } }

const UP = "var(--accent-green)", DOWN = "var(--accent-red)", INK = "var(--text-secondary)", GRID = "var(--glass-hi)", LINE = "var(--accent-red)";
const SECOND = "var(--accent-yellow)";
const EMA_COLORS = ["var(--stage-1)", "var(--neutral)", "var(--text-primary)"], PAST = "var(--text-dim)";
const FUTURE = 10, MINE = "var(--accent-sky)";   // bars of the line projected ahead of the last candle
const VOL_H = 66, OBV_H = 56, RSI_H = 66, MACD_H = 76, GAP = 20, RIGHT = 62, LEFT = 6, TOP = 8, AXIS = 22;

function ticks(low: number, high: number, n: number) {
  const step = (high - low) / n, mag = 10 ** Math.floor(Math.log10(step)), s = [1, 2, 2.5, 5, 10].find((m) => m * mag >= step)! * mag;
  const out = [];
  for (let v = Math.ceil(low / s) * s; v <= high; v += s) out.push(v);
  return out;
}

function path(points: (number | null)[], x: (i: number) => number, y: (v: number) => number) {
  let d = "", open = false;
  points.forEach((p, i) => {
    if (p === null) { open = false; return; }
    d += `${open ? "L" : "M"}${x(i).toFixed(1)} ${y(p).toFixed(1)}`;
    open = true;
  });
  return d;
}

type View = "active" | "candidates" | "all" | "manual";
interface Point { i: number; price: number }

export default function TrendlineChart({ data, stockId, onChanged, tall = false }: { data: TrendlineStock; stockId: string; onChanged: () => void; /** more height for the prices */ tall?: boolean }) {
  const PRICE_H = tall ? 560 : 360;
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(900);
  const [hover, setHover] = useState<number | null>(null);
  const [view, setView] = useState<View>("active");
  const [drag, setDrag] = useState<"a" | "b" | null>(null);
  const [mine, setMine] = useState<{ a: Point; b: Point } | null>(null);
  const daily = data.timeframe === "1D";
  const [span, setSpan] = useState(daily ? 260 : 0);
  useEffect(() => { setSpan(daily ? 260 : 0); setHover(null); }, [daily, data.symbol]);
  useEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);

  const from = span ? Math.max(0, data.bars.length - span) : 0;
  const cut = <T,>(a: T[] | undefined) => (a ?? []).slice(from);
  const rows = cut(data.bars), line = cut(data.line), emas = data.emas.map((e) => ({ label: e.label, values: cut(e.values) })), avg = cut(data.volume_avg), obv = cut(data.obv), rsi = cut(data.rsi), macd = cut(data.macd), sig = cut(data.macd_signal);
  const plot = Math.max(width - LEFT - RIGHT, 200), slot = plot / (rows.length + FUTURE), body = Math.max(Math.min(slot * 0.62, 9), 1.2);
  const fullIndex = useMemo(() => new Map(data.bars.map((r, i) => [r.date, i])), [data.bars]);
  useEffect(() => {
    if (data.manual) {
      setMine({ a: { i: fullIndex.get(data.manual.start_date) ?? 0, price: data.manual.start_price }, b: { i: fullIndex.get(data.manual.end_date) ?? data.bars.length - 1, price: data.manual.end_price } });
    } else setMine(null);
  }, [data.manual, fullIndex, data.bars.length]);
  const x = (i: number) => LEFT + slot * (i + 0.5);
  const reading = data.reading;
  const live = data.lifecycle.find((l) => l.state === "ACTIVE" || l.state === "APPROACHING") ?? null;
  const waiting = data.lifecycle.filter((l) => l.state === "CANDIDATE");
  const gone = data.lifecycle.filter((l) => l !== live && l.state !== "CANDIDATE" && l.lead);
  const redraws = view === "all" ? data.lifecycle.filter((l) => l !== live && l.state !== "CANDIDATE" && !l.lead) : [];
  const shown = view === "candidates" || view === "all" ? waiting : [];
  const levels = [live?.resistance, reading?.support, ...shown.map((s) => s.resistance)].filter((v): v is number => v != null);
  const low = Math.min(...rows.map((r) => r.low), ...levels) * 0.97, high = Math.max(...rows.map((r) => r.high), ...levels) * 1.03;
  const y = (v: number) => TOP + 8 + (1 - (v - low) / (high - low)) * (PRICE_H - TOP - 8);
  const priceAt = (py: number) => low + (1 - (py - TOP - 8) / (PRICE_H - TOP - 8)) * (high - low);
  const lastBar = rows.length - 1, ahead = lastBar + FUTURE;
  const windowOf = (i: number) => i - from;
  // a straight line from a point, clipped to the price pane, projected past the last candle
  const segment = (start: number, price: number, slope: number) => {
    const s = Math.max(windowOf(start), 0), base = (i: number) => price + slope * (i - windowOf(start));
    return { x1: x(s), y1: y(base(s)), x2: x(lastBar), y2: y(base(lastBar)), x3: x(ahead), y3: y(base(ahead)) };
  };
  const startOf = (l: LifeLine) => fullIndex.get(l.start_date) ?? 0;
  // a line that ended, drawn from its start to the bar it ended on
  const ended = (l: LifeLine) => {
    const a = startOf(l), s = Math.max(a, from), end = fullIndex.get(l.ended_on ?? "") ?? data.bars.length - 1, at = (i: number) => l.start_price + l.slope * (i - a);
    return end <= from ? null : { x1: x(windowOf(s)), y1: y(at(s)), x2: x(windowOf(end)), y2: y(at(end)) };
  };
  const primary = live ? segment(startOf(live), live.start_price, live.slope) : null;
  const mySlope = mine ? (mine.b.price - mine.a.price) / Math.max(mine.b.i - mine.a.i, 1) : 0;
  const myLine = mine ? segment(mine.a.i, mine.a.price, mySlope) : null;
  const myNow = mine ? mine.a.price + mySlope * (data.bars.length - 1 - mine.a.i) : null;
  const closeNow = rows[lastBar].close;
  const startAdjust = () => {
    setView("manual");
    if (mine) return;
    const t = live?.touches ?? reading?.detail.touches ?? [];
    const first = t.length ? fullIndex.get(t[0].date) ?? 0 : Math.max(0, data.bars.length - 60);
    const last = t.length ? fullIndex.get(t[t.length - 1].date) ?? data.bars.length - 1 : data.bars.length - 1;
    setMine({ a: { i: first, price: t[0]?.price ?? rows[lastBar].high }, b: { i: last, price: t[t.length - 1]?.price ?? rows[lastBar].high } });
  };
  const saveMine = async () => {
    if (!mine || mine.b.i <= mine.a.i) return;
    await api.saveTrendlineManual({ stock_id: stockId, timeframe: data.timeframe, start_date: data.bars[mine.a.i].date, start_price: Number(mine.a.price.toFixed(2)), end_date: data.bars[mine.b.i].date, end_price: Number(mine.b.price.toFixed(2)) });
    onChanged();
  };
  const clearMine = async () => { await api.deleteTrendlineManual(stockId, data.timeframe); setMine(null); onChanged(); };
  const volTop = PRICE_H + GAP, maxVol = Math.max(...rows.map((r) => r.volume), 1);
  const obvTop = volTop + VOL_H + GAP, obvLow = Math.min(...obv), obvHigh = Math.max(...obv);
  const yObv = (v: number) => obvTop + (1 - (v - obvLow) / Math.max(obvHigh - obvLow, 1)) * OBV_H;
  const rsiTop = obvTop + OBV_H + GAP;
  const yRsi = (v: number) => rsiTop + (1 - v / 100) * RSI_H;
  const macdTop = rsiTop + RSI_H + GAP;
  const macdValues = [...macd, ...sig].filter((v): v is number => v !== null), macdMax = Math.max(...macdValues.map(Math.abs), 1) * 1.1;
  const yMacd = (v: number) => macdTop + (1 - (v + macdMax) / (2 * macdMax)) * MACD_H;
  const height = macdTop + MACD_H + AXIS;
  const index = useMemo(() => new Map(rows.map((r, i) => [r.date, i])), [rows]);
  const circles = (list: { date: string; price: number }[], key: string, stroke: string) => list.map((t, n) => {
    const at = index.get(t.date);
    if (at === undefined) return null;
    return <g key={key + t.date}><circle cx={x(at)} cy={y(t.price) - 9} r={7.5} fill="var(--bg-card)" stroke={stroke} strokeWidth={1.5} /><text x={x(at)} y={y(t.price) - 6} textAnchor="middle" fontSize={10} fontWeight={700} fill="var(--text-primary)">{n + 1}</text></g>;
  });
  // the number of a line, on the line itself, as on a hand-marked chart
  const tag = (l: LifeLine, px: number, py: number, color: string) => <text x={px} y={py - 6} textAnchor="middle" fontSize={12} fontWeight={700} fill={color}>{`Line ${l.number}`}</text>;
  const months: { i: number; label: string }[] = [];
  rows.forEach((r, i) => {
    const d = new Date(r.date), prev = i ? new Date(rows[i - 1].date) : null;
    if (prev && d.getMonth() !== prev.getMonth() && d.getMonth() % (rows.length > 90 ? 3 : 2) === 0 && x(i) - (months.length ? x(months[months.length - 1].i) : -99) >= 48) months.push({ i, label: d.toLocaleDateString("en-IN", { month: "short", year: "2-digit" }) });
  });
  const h = hover !== null ? rows[hover] : null;
  const move = (clientX: number, clientY: number) => {
    const rect = box.current!.getBoundingClientRect();
    const at = Math.min(rows.length - 1, Math.max(0, Math.floor((clientX - rect.left - LEFT) / slot)));
    if (drag && mine) {
      setMine({ ...mine, [drag]: { i: at + from, price: priceAt(clientY - rect.top) } });
      return;
    }
    setHover(at);
  };
  const label = (top: number, text: string) => <text x={LEFT} y={top - 6} fontSize={10} fill={INK}>{text}</text>;
  const key = (color: string, text: string, dashed?: boolean) => <span className="flex items-center gap-1"><span className="w-4 inline-block" style={{ borderTop: `2px ${dashed ? "dashed" : "solid"} ${color}` }} />{text}</span>;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mb-2 text-xs" style={{ color: INK }}>
        {key(LINE, "Active line")}{key(SECOND, "Candidate", true)}{key(PAST, "Broken or ended", true)}{emas.map((e, i) => <span key={e.label}>{key(EMA_COLORS[i], e.label)}</span>)}
        <span>① touches · ▲ where a line broke</span>
        <span className="ch-spans">{(daily ? [["6M", 130], ["1Y", 260], ["All", 0]] : [["1Y", 52], ["2Y", 104], ["All", 0]] as [string, number][]).map(([name, n]) => (
          <button key={name} className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={span === n} onClick={() => { setSpan(n as number); setHover(null); }}>{name}</button>
        ))}</span>
      </div>
      <div className="flex flex-wrap items-center gap-2 mb-2 text-xs" style={{ color: "var(--text-secondary)" }}>
        {([["active", "Active line"], ["candidates", `Candidates (${waiting.length})`], ["all", "All lines"]] as [View, string][]).map(([k, name]) => <button key={k} className="stage-pill" style={{ padding: "3px 12px" }} aria-pressed={view === k} onClick={() => setView(k)}>{name}</button>)}
        <button className="stage-pill" style={{ padding: "3px 12px" }} aria-pressed={view === "manual"} onClick={startAdjust}>Adjust line</button>
        {view === "manual" && <><button className="stage-pill" style={{ padding: "3px 12px" }} onClick={saveMine}>Save my line</button>{data.manual && <button className="stage-pill" style={{ padding: "3px 12px" }} onClick={clearMine}>Remove</button>}</>}
        <span className="flex-1" />
        {live ? <span className="tabular-nums">Trendline {live.number} active · Resistance <b style={{ color: "var(--text-primary)" }}>{live.resistance.toLocaleString("en-IN")}</b> · Price <b style={{ color: "var(--text-primary)" }}>{closeNow.toLocaleString("en-IN")}</b> · {Math.abs(live.distance_pct ?? 0).toFixed(1)}% {(live.distance_pct ?? 0) >= 0 ? "to the line" : "above the line"}</span>
          : <span>No active line · Price <b style={{ color: "var(--text-primary)" }}>{closeNow.toLocaleString("en-IN")}</b></span>}
      </div>
      {view === "manual" && <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>Drag the two blue handles.{myNow !== null ? ` Your line stands at ${myNow.toFixed(2)} today, ${(((myNow - closeNow) / closeNow) * 100).toFixed(1)}% from the price.` : ""} Your line is for your own reading: the status and score still use the detected line.</p>}
      <div ref={box} className="relative" style={{ touchAction: drag ? "none" : "pan-y" }} onPointerMove={(e) => move(e.clientX, e.clientY)} onPointerUp={() => setDrag(null)} onPointerLeave={() => { setHover(null); setDrag(null); }}>
        <svg width={width} height={height} role="img" aria-label={`${data.symbol} chart with resistance line, EMAs, volume, OBV, RSI and MACD`}>
          {ticks(low, high, 6).map((v) => <g key={v}><line x1={LEFT} x2={LEFT + plot} y1={y(v)} y2={y(v)} stroke={GRID} /><text x={LEFT + plot + 6} y={y(v) + 3} fontSize={10} fill={INK}>{v.toLocaleString("en-IN")}</text></g>)}
          {reading?.support != null && <g><line x1={LEFT} x2={LEFT + plot} y1={y(reading.support)} y2={y(reading.support)} stroke={UP} strokeDasharray="4 4" /><text x={LEFT + 4} y={y(reading.support) + 12} fontSize={10} fill={INK}>Support {reading.support.toLocaleString("en-IN")}</text></g>}
          {rows.map((r, i) => {
            const up = r.close >= r.open, color = up ? UP : DOWN, yo = y(r.open), yc = y(r.close);
            return (
              <g key={r.date}>
                <line x1={x(i)} x2={x(i)} y1={y(r.high)} y2={y(r.low)} stroke={color} />
                <rect x={x(i) - body / 2} y={Math.min(yo, yc)} width={body} height={Math.max(Math.abs(yc - yo), 1)} fill={color} />
                <rect x={x(i) - body / 2} y={volTop + VOL_H * (1 - r.volume / maxVol)} width={body} height={Math.max(VOL_H * (r.volume / maxVol), 1)} fill={color} opacity={0.5} />
              </g>
            );
          })}
          {emas.map((e, i) => <path key={e.label} d={path(e.values, x, y)} fill="none" stroke={EMA_COLORS[i]} strokeWidth={1.5} />)}
          {redraws.map((l, n) => {
            const g = ended(l);
            return g && <line key={`r${n}`} x1={g.x1} y1={g.y1} x2={g.x2} y2={g.y2} stroke={PAST} strokeWidth={1} strokeDasharray="2 4" />;
          })}
          {gone.map((l) => {
            const g = ended(l), at = index.get(l.ended_on ?? "");
            return g && <g key={`g${l.number}`}><line x1={g.x1} y1={g.y1} x2={g.x2} y2={g.y2} stroke={PAST} strokeWidth={2} strokeDasharray="6 4" />{tag(l, (g.x1 + g.x2) / 2, (g.y1 + g.y2) / 2, INK)}{circles(l.touches, `g${l.number}`, PAST)}
              {at !== undefined && l.state === "BROKEN" && <text x={x(at)} y={y(rows[at].low) + 15} textAnchor="middle" fontSize={13} fill="var(--text-primary)">▲</text>}</g>;
          })}
          {shown.map((l) => {
            const g = segment(startOf(l), l.start_price, l.slope);
            return <g key={`c${l.number}`}><line x1={g.x1} y1={g.y1} x2={g.x3} y2={g.y3} stroke={SECOND} strokeWidth={1.5} strokeDasharray="6 4" />{circles(l.touches, `c${l.number}`, SECOND)}
              {tag(l, (g.x1 + g.x3) / 2, (g.y1 + g.y3) / 2, SECOND)}<text x={LEFT + plot - 2} y={g.y3 + 13} textAnchor="end" fontSize={10} fill={INK}>{l.resistance.toLocaleString("en-IN")}</text></g>;
          })}
          {primary && live && <g><line x1={primary.x1} y1={primary.y1} x2={primary.x2} y2={primary.y2} stroke={LINE} strokeWidth={2.5} /><line x1={primary.x2} y1={primary.y2} x2={primary.x3} y2={primary.y3} stroke={LINE} strokeWidth={2} strokeDasharray="5 4" />{tag(live, (primary.x1 + primary.x2) / 2, (primary.y1 + primary.y2) / 2, LINE)}
            <text x={LEFT + plot - 2} y={primary.y3 - 6} textAnchor="end" fontSize={11} fontWeight={700} fill={LINE}>{live.resistance.toLocaleString("en-IN")}</text></g>}
          {live && circles(live.touches, "p", LINE)}
          {myLine && (view === "manual" || data.manual) && <line x1={myLine.x1} y1={myLine.y1} x2={myLine.x3} y2={myLine.y3} stroke={MINE} strokeWidth={2} />}
          {view === "manual" && mine && (["a", "b"] as const).map((k) => (
            <circle key={k} aria-label={k === "a" ? "First handle" : "Second handle"} cx={x(windowOf(mine[k].i))} cy={y(mine[k].price)} r={8} fill={MINE} stroke="var(--bg-card)" strokeWidth={2} style={{ cursor: "grab" }} onPointerDown={(e) => { e.preventDefault(); setDrag(k); }} />
          ))}

          {label(volTop, "Volume, with its 20-bar average")}
          <path d={path(avg, x, (v) => volTop + VOL_H * (1 - v / maxVol))} fill="none" stroke="var(--text-primary)" strokeWidth={1.5} />
          {label(obvTop, "On-balance volume (OBV): rising while price goes sideways suggests accumulation")}
          <path d={path(obv, x, yObv)} fill="none" stroke={EMA_COLORS[0]} strokeWidth={2} />
          {label(rsiTop, "RSI (14)")}
          {[30, 70].map((v) => <g key={v}><line x1={LEFT} x2={LEFT + plot} y1={yRsi(v)} y2={yRsi(v)} stroke={GRID} /><text x={LEFT + plot + 6} y={yRsi(v) + 3} fontSize={10} fill={INK}>{v}</text></g>)}
          <path d={path(rsi, x, yRsi)} fill="none" stroke={EMA_COLORS[0]} strokeWidth={2} />
          {label(macdTop, "MACD (12, 26, 9)")}
          <line x1={LEFT} x2={LEFT + plot} y1={yMacd(0)} y2={yMacd(0)} stroke="var(--stage-none)" />
          {macd.map((m, i) => (m === null || sig[i] === null ? null : <rect key={i} x={x(i) - body / 2} y={Math.min(yMacd(0), yMacd(m - sig[i]!))} width={body} height={Math.max(Math.abs(yMacd(0) - yMacd(m - sig[i]!)), 1)} fill={m >= sig[i]! ? UP : DOWN} opacity={0.5} />))}
          <path d={path(macd, x, yMacd)} fill="none" stroke={EMA_COLORS[0]} strokeWidth={1.5} />
          <path d={path(sig, x, yMacd)} fill="none" stroke={EMA_COLORS[1]} strokeWidth={1.5} />
          {months.map((m) => <text key={m.i} x={x(m.i)} y={height - 6} textAnchor="middle" fontSize={10} fill={INK}>{m.label}</text>)}
          {hover !== null && !drag && <line x1={x(hover)} x2={x(hover)} y1={0} y2={height - AXIS} stroke="var(--text-primary)" strokeDasharray="2 3" />}
        </svg>
        {h && hover !== null && !drag && (
          <div className="absolute top-3 text-[11px] rounded-lg px-3 py-2 pointer-events-none tabular-nums"
               style={{ [x(hover) > width / 2 ? "left" : "right"]: RIGHT + 8, background: "var(--bg-card)", border: "1px solid var(--border-subtle)", boxShadow: "0 4px 14px rgba(0,0,0,0.18)", color: "var(--text-primary)" } as React.CSSProperties}>
            <div className="font-semibold mb-0.5">{h.date}</div>
            <div>O {h.open} · H {h.high} · L {h.low} · C {h.close}</div>
            {line[hover] != null && <div>Line {line[hover]}</div>}
            <div>{emas.map((e) => `${e.label} ${e.values[hover] ?? "—"}`).join(" · ")}</div>
            <div>RSI {rsi[hover] ?? "—"} · Volume {h.volume.toLocaleString("en-IN")}</div>
          </div>
        )}
      </div>
    </div>
  );
}
