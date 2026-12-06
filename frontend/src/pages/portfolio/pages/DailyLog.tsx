// Daily log: the portfolio's value at every close since the first trade, rebuilt from the trades
// and the stored prices (nothing to capture), against Nifty 50 day by day, and by week, month and year.
import { useMemo, useState } from "react";
import { Download, TrendingDown, TrendingUp, Trophy, Zap } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AMBER, BLUE, BORDER, CARD_BG, ChartTooltip, GREEN, LoadingDot, MUTED, RED, axisTick, clr, downloadCsv, fmtCurrency, fmtPct, tooltipCursorLine, useDateRange, usePf, usePrivacy } from "../shared";
import type { DailyData, DayRow } from "../types";

type Period = "Daily" | "Weekly" | "Monthly" | "Yearly";
type Agg = { key: string; label: string; start: string; end: string; invested: number; value: number; pnl: number; total_pnl: number; total_return_pct: number;
  realised: number; growth: number; nifty: number | null; vs_nifty: number | null; nifty_close: number; days: number };

const isoWeek = (d: string) => { const x = new Date(`${d}T00:00:00`); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); };
const keyOf = (p: Period, d: string) => (p === "Weekly" ? isoWeek(d) : p === "Monthly" ? d.slice(0, 7) : d.slice(0, 4));
const labelOf = (p: Period, k: string) => {
  if (p === "Monthly") return new Date(`${k}-01T00:00:00`).toLocaleDateString("en-IN", { month: "long", year: "numeric" });
  if (p === "Yearly") return k;
  const a = new Date(`${k}T00:00:00`), b = new Date(a); b.setDate(a.getDate() + 6);
  return `${a.toLocaleDateString("en-IN", { day: "numeric", month: "short" })} – ${b.toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`;
};

function aggregate(days: DayRow[], p: Period): Agg[] {
  const groups = new Map<string, DayRow[]>();
  for (const d of days) { const k = keyOf(p, d.date); groups.set(k, [...(groups.get(k) ?? []), d]); }
  const out: Agg[] = [];
  let prevClose: number | null = null, prevRealised = 0;
  for (const [k, rows] of [...groups.entries()].sort((a, b) => a[0].localeCompare(b[0]))) {
    const last = rows[rows.length - 1];
    const growth = (rows.reduce((g, r) => g * (1 + r.day_return_pct / 100), 1) - 1) * 100;
    const base = prevClose ?? rows[0].nifty_close;
    const nifty = base ? ((last.nifty_close - base) / base) * 100 : null;
    out.push({ key: k, label: labelOf(p, k), start: rows[0].date, end: last.date, invested: last.invested_value, value: last.portfolio_value, pnl: last.pnl,
      total_pnl: last.total_pnl, total_return_pct: last.total_return_pct, realised: last.realised - prevRealised, growth, nifty, vs_nifty: nifty == null ? null : growth - nifty,
      nifty_close: last.nifty_close, days: rows.length });
    prevClose = last.nifty_close;
    prevRealised = last.realised;
  }
  return out.reverse();
}

function Stat({ icon: Icon, label, value, sub, color, progress }: { icon: typeof TrendingUp; label: string; value: string; sub?: React.ReactNode; color?: string; progress?: number }) {
  return (
    <div className="pf-card p-4">
      <div className="flex items-center gap-2 mb-2"><Icon className="w-3.5 h-3.5 text-slate-500" /><span className="text-xs uppercase tracking-widest text-slate-500">{label}</span></div>
      <div className="text-xl font-mono font-semibold" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>
      {progress != null && <div className="mt-2 h-1.5 rounded-full bg-white/[0.05] overflow-hidden"><div className="h-full rounded-full" style={{ width: `${progress}%`, background: GREEN }} /></div>}
      {sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}
    </div>
  );
}

export default function DailyLog() {
  const { range } = useDateRange();
  const { mask } = usePrivacy();
  const q = range.label === "All Time" ? "" : `?from=${range.from}&to=${range.to}`;
  const { data, loading } = usePf<DailyData>(`/analytics/daily${q}`);
  const [tab, setTab] = useState<"Log" | "Charts">("Log");
  const [period, setPeriod] = useState<Period>("Daily");
  const [chartPeriod, setChartPeriod] = useState<Exclude<Period, "Yearly">>("Monthly");
  const days = useMemo(() => data?.days ?? [], [data]);
  const scored = days.slice(1).filter((d) => d.alpha != null);
  const k = useMemo(() => {
    if (!days.length) return null;
    const last = days[days.length - 1], rest = days.slice(1);
    const best = rest.reduce((b, d) => (d.day_return_pct > b.day_return_pct ? d : b), rest[0] ?? last);
    const worst = rest.reduce((b, d) => (d.day_return_pct < b.day_return_pct ? d : b), rest[0] ?? last);
    const bestA = scored.reduce<DayRow | null>((b, d) => (!b || (d.alpha ?? 0) > (b.alpha ?? 0) ? d : b), null);
    const worstA = scored.reduce<DayRow | null>((b, d) => (!b || (d.alpha ?? 0) < (b.alpha ?? 0) ? d : b), null);
    return { last, best, worst, bestA, worstA, gain: rest.filter((d) => d.day_return_pct > 0).length, loss: rest.filter((d) => d.day_return_pct < 0).length,
      beat: scored.filter((d) => d.beat_nifty).length, avgAlpha: scored.length ? scored.reduce((s, d) => s + (d.alpha ?? 0), 0) / scored.length : 0 };
  }, [days, scored]);
  const rows = useMemo(() => (period === "Daily" ? [] : aggregate(days, period)), [days, period]);
  const chart = useMemo(() => {
    let tw = 1, n0: number | null = null;
    const daily = days.map((d, i) => { if (i) tw *= 1 + d.day_return_pct / 100; n0 ??= d.nifty_close; return { label: d.date, value: d.portfolio_value, invested: d.invested_value, total_pnl: d.total_pnl,
      growth: (tw - 1) * 100, nifty: n0 ? ((d.nifty_close - n0) / n0) * 100 : null }; });
    if (chartPeriod === "Daily") return daily;
    const ends = new Map<string, (typeof daily)[number]>();
    for (const r of daily) ends.set(keyOf(chartPeriod, r.label), r);
    return [...ends.values()];
  }, [days, chartPeriod]);
  const periodPnl = useMemo(() => aggregate(days, chartPeriod === "Daily" ? "Weekly" : chartPeriod).reverse().map((r) => ({ label: r.label, growth: r.growth, nifty: r.nifty })), [days, chartPeriod]);

  const exportCsv = () => period === "Daily"
    ? downloadCsv("daily-log", days.map((d) => ({ Date: d.date, Value: d.portfolio_value.toFixed(2), Invested: d.invested_value.toFixed(2), UnrealisedPnL: d.pnl.toFixed(2),
        RealisedToDate: d.realised.toFixed(2), TotalPnL: d.total_pnl.toFixed(2), "DayReturn%": d.day_return_pct.toFixed(3), NiftyClose: d.nifty_close, "NiftyDay%": d.nifty_day_pct?.toFixed(3) ?? "",
        Alpha: d.alpha?.toFixed(3) ?? "", BeatNifty: d.beat_nifty ?? "" })))
    : downloadCsv(`log-${period.toLowerCase()}`, rows.map((r) => ({ Period: r.label, Invested: r.invested.toFixed(2), Value: r.value.toFixed(2), UnrealisedPnL: r.pnl.toFixed(2),
        RealisedInPeriod: r.realised.toFixed(2), "Growth%": r.growth.toFixed(2), "Nifty%": r.nifty?.toFixed(2) ?? "", "VsNifty%": r.vs_nifty?.toFixed(2) ?? "", Days: r.days })));

  const th = "text-left px-4 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium whitespace-nowrap";
  const td = "px-4 py-2.5 font-mono text-xs";
  return (
    <div className="space-y-5 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <h1 className="text-xl font-semibold">Daily Portfolio Log</h1>
          <p className="text-xs text-slate-500 mt-0.5">{range.label} · {days.length} trading days, rebuilt from your trades and each day's close</p>
        </div>
        <button onClick={exportCsv} disabled={!days.length} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 hover:text-slate-100 transition-colors disabled:opacity-40" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}><Download className="h-3.5 w-3.5" />Export CSV</button>
      </div>
      {!!data?.price_basis_corrected.length && <p className="text-[11px] text-slate-500">Valued on your own trade prices where the stored history is on another basis: {data.price_basis_corrected.join(", ")}.</p>}
      <div className="flex gap-1" style={{ borderBottom: `1px solid ${BORDER}` }}>
        {(["Log", "Charts"] as const).map((t) => <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-4 py-2 text-sm font-medium transition-colors border-b-2 -mb-px ${tab === t ? "border-emerald-400 text-emerald-400" : "border-transparent text-slate-500 hover:text-slate-300"}`}>{t}</button>)}
      </div>
      {loading && !data ? <LoadingDot label="Rebuilding your daily values…" /> : !k ? <div className="pf-card p-12 text-center text-sm text-slate-500">No trades in {range.label}.</div> : tab === "Log" ? (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <Stat icon={TrendingUp} label="Current Value" value={mask(fmtCurrency(k.last.portfolio_value))} sub={`${fmtPct(k.last.total_return_pct)} on cost, realised included`} />
            <Stat icon={TrendingUp} label="Total P&L" value={mask(fmtCurrency(k.last.total_pnl))} color={clr(k.last.total_pnl)} sub={<>{mask(fmtCurrency(k.last.pnl))} unrealised · {mask(fmtCurrency(k.last.realised))} realised{data!.dividends.total ? <> · {mask(fmtCurrency(data!.dividends.total))} dividends</> : null}</>} />
            <Stat icon={TrendingUp} label="Best Day" value={fmtPct(k.best.day_return_pct)} sub={k.best.date} color={GREEN} />
            <Stat icon={TrendingDown} label="Worst Day" value={fmtPct(k.worst.day_return_pct)} sub={k.worst.date} color={RED} />
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <Stat icon={Trophy} label="Beat Nifty" value={`${k.beat} / ${scored.length}`} progress={scored.length ? (k.beat / scored.length) * 100 : 0} sub={scored.length ? `${((k.beat / scored.length) * 100).toFixed(0)}% of days` : "—"} />
            <Stat icon={Zap} label="Avg Daily Alpha" value={fmtPct(k.avgAlpha, 3)} sub="your day return − Nifty's" color={k.avgAlpha >= 0 ? BLUE : RED} />
            <Stat icon={TrendingUp} label="Best vs Nifty" value={fmtPct(k.bestA?.alpha)} color={GREEN} sub={k.bestA ? `${k.bestA.date} (${fmtPct(k.bestA.day_return_pct)} vs ${fmtPct(k.bestA.nifty_day_pct)})` : undefined} />
            <Stat icon={TrendingDown} label="Worst vs Nifty" value={fmtPct(k.worstA?.alpha)} color={RED} sub={k.worstA ? `${k.worstA.date} (${fmtPct(k.worstA.day_return_pct)} vs ${fmtPct(k.worstA.nifty_day_pct)})` : undefined} />
          </div>
          <div className="pf-card overflow-hidden">
            <div className="flex items-center justify-between gap-4 p-4 flex-wrap" style={{ borderBottom: `1px solid ${BORDER}` }}>
              <div className="flex gap-1">{(["Daily", "Weekly", "Monthly", "Yearly"] as Period[]).map((p) => <button key={p} onClick={() => setPeriod(p)} aria-pressed={period === p} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${period === p ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{p}</button>)}</div>
              <span className="text-xs text-slate-500">{k.gain} gain / {k.loss} loss days · <span style={{ color: GREEN }} className="font-medium">{k.beat}</span> / {scored.length} beat Nifty</span>
            </div>
            <div className="overflow-x-auto max-h-[560px] overflow-y-auto pf-scroll">
              {period === "Daily" ? (
                <table className="w-full text-sm">
                  <thead className="sticky top-0" style={{ background: "var(--pf-card)" }}><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["Date", "Value", "Unrealised P&L", "Return %", "Day %", "Nifty Close", "Nifty Day", "Alpha", "Beat"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
                  <tbody>{[...days].reverse().map((d) => (
                    <tr key={d.date} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                      <td className={`${td} text-slate-300`}>{d.date}</td><td className={`${td} text-slate-300`}>{mask(fmtCurrency(d.portfolio_value))}</td>
                      <td className={td} style={{ color: clr(d.pnl) }}>{mask(fmtCurrency(d.pnl))}</td>
                      <td className={td} style={{ color: clr(d.pnl) }}>{fmtPct(d.invested_value ? (d.pnl / d.invested_value) * 100 : 0)}</td>
                      <td className={td} style={{ color: clr(d.day_return_pct) }}>{fmtPct(d.day_return_pct)}</td>
                      <td className={`${td} text-slate-400`}>{d.nifty_close.toLocaleString("en-IN", { maximumFractionDigits: 1 })}</td>
                      <td className={td} style={{ color: clr(d.nifty_day_pct) }}>{fmtPct(d.nifty_day_pct)}</td>
                      <td className={td} style={{ color: d.alpha != null ? clr(d.alpha) : MUTED }}>{fmtPct(d.alpha)}</td>
                      <td className="px-4 py-2.5 text-xs">{d.beat_nifty == null ? <span className="text-slate-600">—</span> : d.beat_nifty ? <span style={{ color: GREEN }}>✓</span> : <span style={{ color: RED }}>✕</span>}</td>
                    </tr>))}</tbody>
                </table>
              ) : (
                <table className="w-full text-sm">
                  <thead className="sticky top-0" style={{ background: "var(--pf-card)" }}><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{[period.replace("ly", "").replace("Dai", "Day"), "Invested", "Value", "Unrealised P&L", "Realised in period", "Portfolio growth", "Nifty", "Vs Nifty", "Days"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
                  <tbody>{rows.map((r) => (
                    <tr key={r.key} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                      <td className="px-4 py-2.5 text-xs text-slate-300 whitespace-nowrap">{r.label}</td>
                      <td className={`${td} text-slate-400`}>{mask(fmtCurrency(r.invested))}</td><td className={`${td} text-slate-300`}>{mask(fmtCurrency(r.value))}</td>
                      <td className={td} style={{ color: clr(r.pnl) }}>{mask(fmtCurrency(r.pnl))}</td><td className={td} style={{ color: clr(r.realised) }}>{mask(fmtCurrency(r.realised))}</td>
                      <td className={td} style={{ color: clr(r.growth) }}>{fmtPct(r.growth)}</td><td className={td} style={{ color: clr(r.nifty) }}>{fmtPct(r.nifty)}</td>
                      <td className={`${td} font-semibold`} style={{ color: r.vs_nifty != null ? clr(r.vs_nifty) : MUTED }}>{fmtPct(r.vs_nifty)}</td>
                      <td className={`${td} text-slate-400`}>{r.days}d</td>
                    </tr>))}</tbody>
                </table>
              )}
            </div>
            <p className="px-4 py-2 text-[10px] text-slate-600" style={{ borderTop: `1px solid ${BORDER}` }}>Growth chains each day's return, so money you put in or took out does not count as gain or loss.</p>
          </div>
        </>
      ) : (
        <>
          <div className="flex gap-1">{(["Daily", "Weekly", "Monthly"] as const).map((f) => <button key={f} onClick={() => setChartPeriod(f)} aria-pressed={chartPeriod === f} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${chartPeriod === f ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{f}</button>)}</div>
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="pf-card p-5">
              <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Value and cost</div>
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={chart} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                  <defs><linearGradient id="pfValue" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={GREEN} stopOpacity={0.3} /><stop offset="95%" stopColor={GREEN} stopOpacity={0} /></linearGradient></defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
                  <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={40} />
                  <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={64} />
                  <Tooltip content={<ChartTooltip />} cursor={tooltipCursorLine} />
                  <Legend wrapperStyle={{ fontSize: 11, color: "var(--pf-muted)" }} />
                  <Area type="monotone" dataKey="value" name="Value" stroke={GREEN} fill="url(#pfValue)" strokeWidth={2} dot={false} />
                  <Area type="monotone" dataKey="invested" name="Cost" stroke={BLUE} fill="none" strokeWidth={1.5} strokeDasharray="4 4" dot={false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="pf-card p-5">
              <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Growth vs Nifty 50 (from the range's start)</div>
              <ResponsiveContainer width="100%" height={260}>
                <LineChart data={chart} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
                  <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={40} />
                  <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v.toFixed(0)}%`} width={44} />
                  <ReferenceLine y={0} stroke="var(--pf-border-strong)" />
                  <Tooltip content={<ChartTooltip kind="percent" />} cursor={tooltipCursorLine} />
                  <Legend wrapperStyle={{ fontSize: 11, color: "var(--pf-muted)" }} />
                  <Line type="monotone" dataKey="growth" name="Portfolio" stroke={GREEN} strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="nifty" name="Nifty 50" stroke={AMBER} strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="pf-card p-5">
            <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">{chartPeriod === "Daily" ? "Weekly" : chartPeriod} growth against Nifty 50</div>
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={periodPnl} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
                <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} minTickGap={24} />
                <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v.toFixed(0)}%`} width={44} />
                <ReferenceLine y={0} stroke="var(--pf-border-strong)" />
                <Tooltip content={<ChartTooltip kind="percent" />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
                <Legend wrapperStyle={{ fontSize: 11, color: "var(--pf-muted)" }} />
                <Bar dataKey="growth" name="Portfolio" radius={[3, 3, 0, 0]} maxBarSize={24}>{periodPnl.map((r, i) => <Cell key={i} fill={r.growth >= 0 ? GREEN : RED} />)}</Bar>
                <Bar dataKey="nifty" name="Nifty 50" fill={AMBER} radius={[3, 3, 0, 0]} maxBarSize={24} fillOpacity={0.6} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          {!!data && Object.keys(data.dividends.by_year).length > 0 && (
            <div className="pf-card p-5">
              <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Dividends (estimated from NSE's ex-dates)</div>
              <div className="flex flex-wrap gap-6 text-sm">
                {Object.entries(data.dividends.by_year).map(([fy, v]) => <div key={fy}><div className="text-[10px] text-slate-500">{fy}</div><div className="font-mono font-semibold" style={{ color: GREEN }}>{mask(fmtCurrency(v))}</div></div>)}
                <div><div className="text-[10px] text-slate-500">Top payers</div><div className="text-xs text-slate-400">{Object.entries(data.dividends.by_symbol).slice(0, 5).map(([s, v]) => `${s} ${mask(fmtCurrency(v))}`).join(" · ")}</div></div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
