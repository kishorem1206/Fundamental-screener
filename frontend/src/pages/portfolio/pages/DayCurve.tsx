// The holdings through one trading day, every five minutes (GET /api/portfolio/analytics/day-curve):
// the day's profit in ₹ or %, against the previous close or against the morning's first prices, with
// Nifty 50 beside it in % view. Rupees follow the Hide switch. Refreshes every two minutes while the
// market is open.
import { useEffect, useMemo, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, GREEN, RED, axisTick, fmtCurrency, tint, usePf, usePrivacy } from "../shared";

type Point = { t: string; value: number; pnl: number; pct: number; pnl_open: number; pct_open: number | null; nifty_pct: number | null; nifty_pct_open: number | null };
type Curve = { available: boolean; reason?: string; day?: string; sessions?: string[]; live?: boolean; base_value?: number; open_value?: number; holdings?: number;
  missing?: string[]; points?: Point[]; source?: string; note?: string; official_close?: boolean };

const minutes = (t: string) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const clock = (m: number) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}`;
const TICKS = [540, 600, 660, 720, 780, 840, 900, 960];   // 9:00 … 16:00
/** Round, evenly spaced ticks from lo to hi that include zero (about four steps). */
function niceTicks(lo: number, hi: number): number[] {
  const span = hi - lo || Math.abs(hi) || 1;
  const raw = span / 4, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= raw) ?? 10 * mag;
  const out: number[] = [];
  for (let v = Math.floor(lo / step) * step; v <= Math.ceil(hi / step) * step + step / 1e6; v += step) out.push(Number(v.toFixed(10)));
  return out;
}
const dayLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });

export default function DayCurve() {
  const { hidden } = usePrivacy();
  const [day, setDay] = useState<string>("");
  const [unit, setUnit] = useState<"pct" | "inr">("pct");
  const [base, setBase] = useState<"close" | "open">("close");
  const { data, loading, reload } = usePf<Curve>(`/analytics/day-curve${day ? `?day=${day}` : ""}`);
  useEffect(() => {
    if (!data?.live) return;
    const t = window.setInterval(() => { reload(); }, 120_000);
    return () => window.clearInterval(t);
  }, [data?.live, reload]);

  const rows = useMemo(() => (data?.points ?? []).map((p) => ({
    m: minutes(p.t), t: p.t,
    y: unit === "pct" ? (base === "close" ? p.pct : p.pct_open) : (base === "close" ? p.pnl : p.pnl_open),
    nifty: unit === "pct" ? (base === "close" ? p.nifty_pct : p.nifty_pct_open) : null,
  })), [data, unit, base]);
  const ys = rows.map((r) => r.y ?? 0);
  const last = rows.length ? rows[rows.length - 1] : null;
  // where zero sits in each gradient (offsets run over the shape's own height): green above, red below
  const hi = Math.max(0, ...ys), lo = Math.min(0, ...ys);
  const split = hi === lo ? 0.5 : hi / (hi - lo);                 // the area fills down to 0, so it spans lo..hi
  const yMax = ys.length ? Math.max(...ys) : 0, yMin = ys.length ? Math.min(...ys) : 0;
  const lineSplit = yMax <= 0 ? 0 : yMin >= 0 ? 1 : yMax / (yMax - yMin);   // the line spans only its own values
  const nifties = rows.map((r) => r.nifty).filter((v): v is number => v != null);
  const ticks = niceTicks(Math.min(lo, ...nifties), Math.max(hi, ...nifties));
  const decimals = ticks.length > 1 && Math.abs(ticks[1] - ticks[0]) < 0.1 ? 2 : 1;
  const show = (v: number | null | undefined) => (v == null ? "—" : unit === "pct" ? `${v > 0 ? "+" : ""}${v.toFixed(2)}%` : hidden ? "••••••" : `${v > 0 ? "+" : ""}${fmtCurrency(v)}`);
  const peak = rows.length ? rows.reduce((a, b) => ((b.y ?? -Infinity) > (a.y ?? -Infinity) ? b : a)) : null;
  const trough = rows.length ? rows.reduce((a, b) => ((b.y ?? Infinity) < (a.y ?? Infinity) ? b : a)) : null;

  const pill = (on: boolean) => ({ background: on ? tint("green", 0.15) : "transparent", color: on ? GREEN : "var(--pf-text-2)", border: `1px solid ${on ? tint("green", 0.3) : "var(--pf-border)"}` });
  return (
    <Card title={<span className="flex items-center gap-2">Through the day{data?.live && <span className="text-[10px] normal-case tracking-normal px-1.5 py-0.5 rounded" style={{ background: tint("green", 0.12), color: GREEN }}>live · 5 min</span>}</span>}
          right={
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              {(["pct", "inr"] as const).map((u) => <button key={u} onClick={() => setUnit(u)} className="px-2 py-0.5 rounded" style={pill(unit === u)}>{u === "pct" ? "%" : "₹"}</button>)}
              <span className="w-2" />
              {(["close", "open"] as const).map((b) => <button key={b} onClick={() => setBase(b)} className="px-2 py-0.5 rounded" style={pill(base === b)}
                title={b === "close" ? "Against the previous session's close" : "Against the day's first prices at 9:15"}>{b === "close" ? "vs prev close" : "vs 9:15 open"}</button>)}
              {data?.sessions && data.sessions.length > 1 && (
                <select value={day || data.day} onChange={(e) => setDay(e.target.value === data.sessions![0] ? "" : e.target.value)} aria-label="Day"
                        className="ml-1 rounded px-1.5 py-0.5" style={{ background: "transparent", border: "1px solid var(--pf-border)", color: "var(--pf-text-2)" }}>
                  {data.sessions.map((s) => <option key={s} value={s}>{dayLabel(s)}</option>)}
                </select>)}
            </div>}>
      {loading && !data && <div className="h-56 flex items-center justify-center text-xs text-slate-500">Reading the day's prices…</div>}
      {data && !data.available && <div className="h-24 flex items-center justify-center text-xs text-slate-500 text-center px-6">{data.reason}</div>}
      {data?.available && last && (
        <>
          <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1 mb-3">
            <div>
              <div className="text-[10px] uppercase tracking-widest text-slate-500">{dayLabel(data.day!)} · {base === "close" ? "since the previous close" : "since 9:15"}</div>
              <div className="text-2xl font-mono font-semibold tabular-nums" style={{ color: (last.y ?? 0) >= 0 ? GREEN : RED }}>{show(last.y)}</div>
            </div>
            {peak && trough && <div className="text-xs text-slate-500 font-mono tabular-nums">
              high <span style={{ color: (peak.y ?? 0) >= 0 ? GREEN : RED }}>{show(peak.y)}</span> at {peak.t} · low <span style={{ color: (trough.y ?? 0) >= 0 ? GREEN : RED }}>{show(trough.y)}</span> at {trough.t}
              {unit === "pct" && last.nifty != null && <> · Nifty 50 <span style={{ color: last.nifty >= 0 ? GREEN : RED }}>{show(last.nifty)}</span></>}</div>}
          </div>
          <div style={{ height: 240 }}>
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={rows} margin={{ top: 6, right: 12, bottom: 0, left: 4 }}>
                <defs>
                  <linearGradient id="pf-day-fill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset={0} stopColor={GREEN} stopOpacity={0.28} /><stop offset={split} stopColor={GREEN} stopOpacity={0.04} />
                    <stop offset={split} stopColor={RED} stopOpacity={0.04} /><stop offset={1} stopColor={RED} stopOpacity={0.28} />
                  </linearGradient>
                  <linearGradient id="pf-day-line" x1="0" y1="0" x2="0" y2="1">
                    <stop offset={lineSplit} stopColor={GREEN} /><stop offset={lineSplit} stopColor={RED} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="var(--pf-grid)" vertical={false} />
                <XAxis dataKey="m" type="number" domain={[540, 960]} ticks={TICKS} tickFormatter={clock} tick={axisTick} axisLine={false} tickLine={false} />
                <YAxis tick={axisTick} axisLine={false} tickLine={false} width={unit === "inr" ? 70 : 52}
                       domain={[ticks[0], ticks[ticks.length - 1]]} ticks={ticks} interval={0}
                       tickFormatter={(v: number) => (unit === "pct" ? `${v.toFixed(decimals)}%` : hidden ? "•••" : fmtCurrency(v))} />
                <ReferenceLine y={0} stroke="var(--pf-border-strong)" />
                <Tooltip content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const p = payload[0].payload as (typeof rows)[number];
                  return (
                    <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: "1px solid var(--pf-border-strong)", boxShadow: "var(--pf-shadow)" }}>
                      <div className="text-slate-500 mb-1">{p.t}</div>
                      <div className="font-mono" style={{ color: (p.y ?? 0) >= 0 ? GREEN : RED }}>Holdings {show(p.y)}</div>
                      {p.nifty != null && <div className="font-mono text-slate-400">Nifty 50 {show(p.nifty)}</div>}
                    </div>);
                }} />
                <Area type="monotone" dataKey="y" baseValue={0} stroke="url(#pf-day-line)" strokeWidth={2} fill="url(#pf-day-fill)" isAnimationActive={false} dot={false} />
                {unit === "pct" && <Line type="monotone" dataKey="nifty" stroke="var(--pf-muted)" strokeDasharray="4 4" strokeWidth={1.5} dot={false} isAnimationActive={false} />}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="text-[10px] text-slate-500 mt-2">
            {data.holdings} holdings{data.missing?.length ? ` (no price for ${data.missing.join(", ")})` : ""} · {data.source}{unit === "pct" ? " · dashed: Nifty 50" : ""}.
            {data.official_close ? " The 15:30 point is NSE's official close (the average price of the last half hour), so it can differ from the last trade before it." : ""} {data.note}
          </div>
        </>
      )}
    </Card>
  );
}
