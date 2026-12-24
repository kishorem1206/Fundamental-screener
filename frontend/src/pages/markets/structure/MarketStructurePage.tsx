// The market before the stock: overall condition, sector rotation, breadth and how leadership
// has behaved. Context only: nothing here feeds a score. Figures come from app/markets/structure/.
import { useCallback, useEffect, useMemo, useState } from "react";
import { CircleHelp, RefreshCw, SlidersHorizontal, X } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../../api";
import { QUADRANT } from "../../../shared/lib/marketStatus";
import MarketGuide from "./MarketGuide";
import MarketIndexDetail from "./MarketIndexDetail";
import RotationChart, { type RotationPoint } from "./RotationChart";
import SettingsPanel from "../../../shared/components/SettingsPanel";
import { useLiveTick } from "../../../shared/hooks/useLive";
import { useExplain } from "../../../insights/useExplain";

export interface MarketRow extends RotationPoint { group: string; members_id: string | null; rank: number | null; rel_1m: number | null; rel_3m: number | null; rel_6m: number | null; rel_12m: number | null; abs_1m: number | null; abs_3m: number | null;
  price_state: string | null; opportunity: string; weakening: string | null; reason: string | null; close: number | null; as_of: string }
export interface BreadthDay { date: string; stocks: number; advances: number; declines: number; unchanged: number; ad_ratio: number | null; above_20: number | null; above_50: number | null; above_150: number | null; above_200: number | null;
  new_highs: number; new_lows: number; bullish: number | null; bearish: number | null }
export interface MarketOverview { as_of: string | null; condition: string | null; condition_since: string | null; reasons: string[]; decided_by: string; indices: MarketRow[]; breadth: BreadthDay | null; breadth_week_ago: BreadthDay | null; sector_counts: Record<string, number>; recalculating: boolean }
export interface MarketRotation { as_of: string | null; indices: MarketRow[] }
interface Transition { from: string; to: string; events: number; held: number | null; mean_1m: number | null; beat_1m: number | null; mean_3m: number | null; beat_3m: number | null }
export interface MarketHistory { from: string | null; to?: string; sectors?: number; transitions?: Transition[]; lasted?: { quadrant: string; median_bars: number; reversed_in_5: number; spells: number }[]; normal?: { mean_1m: number; beat_1m: number; mean_3m: number; beat_3m: number };
  rankings?: { date: string; top: string[]; bottom: string[] }[]; regimes?: { by_condition: { condition: string; days: number; mean_3m: number | null; rose_3m: number | null }[]; changes: { date: string; condition: string }[]; days: { date: string; condition: string }[] } }
export interface ResearchRow { stock_id: string; symbol: string; company_name: string; combined: number | null; fundamental: number | null; technical: number | null; relative_strength: number | null; stage: number | null; market: { index: string; quadrant: string } | null }

type Tab = "structure" | "breadth" | "history";
type Level = "simple" | "standard" | "detailed";
const CONDITION_COLOR: Record<string, string> = { "Strong Bullish": "var(--stage-2)", Bullish: "var(--stage-2)", Consolidation: "var(--stage-3)", Weakening: "var(--stage-3)", Bearish: "var(--stage-4)" };
const UNIVERSES: [string, string][] = [["all", "All stocks"], ["nifty-50", "Nifty 50"], ["nifty-500", "Nifty 500"], ["nifty-midcap-150", "Midcap 150"], ["nifty-smallcap-250", "Smallcap 250"]];
const LINE_COLORS = ["var(--text-primary)", "var(--stage-1)", "var(--stage-2)", "var(--stage-3)", "var(--stage-4)"];
const METRICS: [keyof BreadthDay, string][] = [["above_20", "Above 20-day"], ["above_50", "Above 50-day"], ["above_150", "Above 150-day"], ["above_200", "Above 200-day"]];
const PRESETS: [string, string, string][] = [
  ["aligned", "Stock and sector aligned", "Technical 65+, relative strength 60+, in a Leading or Improving sector"], ["quality_stage2_leading", "Strong fundamentals, Stage 2, leading sector", "Fundamental 70+, Stage 2, sector Leading"],
  ["pre_breakout_improving", "Near a line, sector improving", "Weekly Pre-Breakout or Developing, sector Improving"], ["strong_in_weak_sector", "Strong stock, weak sector", "Technical 65+, sector Weakening or Lagging"],
  ["full_chain", "The full chain", "Sector Leading or Improving, Stage 2, near a line, volume dried up"],
];
const KINDS: Record<string, string> = { NEW: "Newly weakening", PERSISTENT: "Persistently weakening", RECOVERING: "Recovering" };
const GUIDE: Record<Tab, Record<Level, [string, string, string]>> = {
  structure: { simple: ["See which groups are ahead of the market", "Index prices", "Readings change as new prices arrive."], standard: ["Compare groups before individual stocks", "Constituents, breadth, rotation and price behaviour", "Composition and classifications can change between data refreshes."],
    detailed: ["Separate relative strength from price trend, then compare them", "RS line against the benchmark, 50 and 200-day averages, swing points, 55-day range", "20 and 10-bar windows are short, so daily quadrants reverse often. See History."] },
  breadth: { simple: ["See how many stocks are taking part", "Every stock's closing price", "Past index breadth uses today's members."], standard: ["Check whether a move is broad or narrow", "Advances, declines, averages, highs and lows", "Past index breadth uses today's members. All Stocks does not."],
    detailed: ["Compare participation across size groups over time", "Daily bars on the NSE calendar, gaps of up to 5 days carried", "Membership is stored from Oct 2026 and delisted stocks are missing, so past readings lean high."] },
  history: { simple: ["See how long sector leadership tends to last", "Past readings", "One market period."], standard: ["Measure how leadership has changed", "Daily quadrant moves and what followed", "About three years is one market period, and sectors move together."],
    detailed: ["Test transitions without look-ahead", "Events found from readings up to each date, then followed forward", "Events overlap and are not independent. Nothing here chose a threshold."] },
};
const signed = (v: number | null | undefined, unit = "%") => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}${unit}`);
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "var(--text-secondary)" : v > 0 ? "var(--stage-2)" : "var(--stage-4)");
const tip = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", fontSize: 12, color: "var(--text-primary)" };
const axis = { fontSize: 10, fill: "var(--text-dim)" };

function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return <div className="px-4 py-2"><div className="text-[11px]" style={{ color: "var(--text-secondary)" }}>{label}</div><div className="text-xl font-bold tabular-nums">{value}</div>{note && <div className="text-[11px]" style={{ color: "var(--text-dim)" }}>{note}</div>}</div>;
}

function Tag({ quadrant }: { quadrant: string }) {
  const q = QUADRANT[quadrant];
  return <span className="text-xs font-semibold px-2 py-0.5 rounded-md whitespace-nowrap" style={{ color: q.color, background: `color-mix(in srgb, ${q.color} 13%, transparent)` }}>{q.label}</span>;
}

function RankTable({ title, note, rows, detailed, onPick }: { title: string; note?: string; rows: MarketRow[]; detailed: boolean; onPick: (name: string) => void }) {
  const [sort, setSort] = useState<keyof MarketRow>("rank");
  const [down, setDown] = useState(false);
  if (!rows.length) return null;
  const sorted = [...rows].sort((a, b) => {
    const x = a[sort] as number | null, y = b[sort] as number | null;
    if (x == null) return 1;
    if (y == null) return -1;
    return (x > y ? 1 : x < y ? -1 : 0) * (down ? -1 : 1);
  });
  const head = (key: keyof MarketRow, label: string, left = false, hint?: string) => <th title={hint} onClick={() => { setDown(sort === key ? !down : false); setSort(key); }} className={`py-2 px-2 font-semibold cursor-pointer whitespace-nowrap ${left ? "text-left" : "text-right"}`}>{label}{sort === key ? (down ? " ▼" : " ▲") : ""}</th>;
  return (
    <div className="card-rich p-5 mb-5">
      <p className="eyebrow mb-1">{title}</p>
      {note && <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>{note}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}>
            {head("label", "Name", true)}{head("rank", "Rank")}{head("rs_ratio", "RS-Ratio")}{head("rs_momentum", "RS-Mom")}{head("rel_1m", "1M rel", false, "Against the benchmark, 1 month")}{head("rel_3m", "3M rel", false, "Against the benchmark, 3 months")}{head("abs_1m", "1M", false, "The index's own return")}{head("abs_3m", "3M", false, "The index's own return")}
            <th className="text-left py-2 px-2 font-semibold">Price state</th><th className="text-left py-2 px-2 font-semibold">Opportunity</th>{detailed && <th className="text-left py-2 px-2 font-semibold">Why</th>}
          </tr></thead>
          <tbody>
            {sorted.map((r) => (
              <tr key={r.index_name} onClick={() => onPick(r.index_name)} className="cursor-pointer" title={r.reason ?? undefined} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                <td className="py-2 px-2 font-semibold whitespace-nowrap">{r.label}</td><td className="text-right px-2 tabular-nums">{r.rank ?? "—"}</td><td className="text-right px-2 tabular-nums">{r.rs_ratio.toFixed(2)}</td><td className="text-right px-2 tabular-nums">{r.rs_momentum.toFixed(2)}</td>
                <td className="text-right px-2 tabular-nums" style={{ color: tone(r.rel_1m) }}>{signed(r.rel_1m)}</td><td className="text-right px-2 tabular-nums" style={{ color: tone(r.rel_3m) }}>{signed(r.rel_3m)}</td>
                <td className="text-right px-2 tabular-nums" style={{ color: "var(--text-secondary)" }}>{signed(r.abs_1m)}</td><td className="text-right px-2 tabular-nums" style={{ color: "var(--text-secondary)" }}>{signed(r.abs_3m)}</td>
                <td className="px-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{r.price_state ?? "—"}</td>
                <td className="px-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{r.opportunity}{r.weakening && <span className="ml-2 text-[11px]" style={{ color: "var(--text-dim)" }}>{KINDS[r.weakening]}</span>}</td>
                {detailed && <td className="px-2 text-xs" style={{ color: "var(--text-dim)", minWidth: 280 }}>{r.reason}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Heatmap({ rows, onPick }: { rows: MarketRow[]; onPick: (name: string) => void }) {
  const cell = (v: number | null) => {
    const strength = v == null ? 0 : Math.min(Math.abs(v) * 3, 45);
    return <td className="text-right px-3 py-1.5 tabular-nums" style={{ background: v == null ? undefined : `color-mix(in srgb, ${v >= 0 ? "var(--stage-2)" : "var(--stage-4)"} ${strength}%, transparent)` }}>{signed(v)}</td>;
  };
  return (
    <div className="overflow-auto" style={{ maxHeight: 480 }}>
      <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)" }}><th className="text-left py-2 px-2 font-semibold">Relative to the benchmark</th>{["1M", "3M", "6M", "12M"].map((h) => <th key={h} className="text-right px-3 font-semibold">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r) => <tr key={r.index_name} className="cursor-pointer" onClick={() => onPick(r.index_name)}><td className="py-1.5 px-2 whitespace-nowrap">{r.label}</td>{cell(r.rel_1m)}{cell(r.rel_3m)}{cell(r.rel_6m)}{cell(r.rel_12m)}</tr>)}</tbody></table>
    </div>
  );
}

function Research() {
  const [preset, setPreset] = useState(PRESETS[0][0]);
  const [data, setData] = useState<{ total: number; results: ResearchRow[] } | null>(null);
  const screens = useLiveTick("screens");
  useEffect(() => { api.marketResearch(preset).then(setData).catch(() => setData({ total: 0, results: [] })); }, [preset, screens]);
  useEffect(() => { setData(null); }, [preset]);
  const chosen = PRESETS.find((p) => p[0] === preset)!;
  return (
    <div className="card-rich p-5 mb-5">
      <p className="eyebrow mb-1">Sector and stock together</p>
      <p className="text-xs mb-3" style={{ color: "var(--text-secondary)" }}>Where a sector reading and your stock screens meet. These are research lists from your own screens, not advice. {chosen[2]}.</p>
      <div className="flex flex-wrap gap-2 mb-3">{PRESETS.map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={preset === k} onClick={() => setPreset(k)}>{name}</button>)}</div>
      {!data ? <p className="text-xs" style={{ color: "var(--text-dim)" }}>Loading…</p> : <>
        <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>{data.total} stocks{data.total > data.results.length ? `, showing ${data.results.length}` : ""}</p>
        <div className="overflow-auto" style={{ maxHeight: 360 }}>
          <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 px-2 font-semibold">Stock</th><th className="text-left px-2 font-semibold">Sector index</th><th className="text-left px-2 font-semibold">Rotation</th>{["Combined", "Fundamental", "Technical", "RS", "Stage"].map((h) => <th key={h} className="text-right px-2 font-semibold">{h}</th>)}</tr></thead>
            <tbody>{data.results.map((r) => <tr key={r.stock_id} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
              <td className="py-1.5 px-2 whitespace-nowrap"><span className="font-semibold">{r.symbol}</span><span className="ml-2 text-xs" style={{ color: "var(--text-dim)" }}>{r.company_name}</span></td><td className="px-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{r.market?.index}</td><td className="px-2">{r.market && <Tag quadrant={r.market.quadrant} />}</td>
              {[r.combined, r.fundamental, r.technical, r.relative_strength].map((v, i) => <td key={i} className="text-right px-2 tabular-nums">{v == null ? "—" : v.toFixed(0)}</td>)}<td className="text-right px-2 tabular-nums">{r.stage ?? "—"}</td></tr>)}</tbody></table>
        </div></>}
    </div>
  );
}

function Breadth() {
  const [days, setDays] = useState(250);
  const [picked, setPicked] = useState<string[]>(["all", "nifty-50", "nifty-500", "nifty-midcap-150", "nifty-smallcap-250"]);
  const [metric, setMetric] = useState<keyof BreadthDay>("above_200");
  const [focus, setFocus] = useState("all");
  const [data, setData] = useState<Record<string, BreadthDay[]> | null>(null);
  const screens = useLiveTick("screens");
  useEffect(() => { api.marketBreadth(UNIVERSES.map(([u]) => u).join(","), days).then(setData).catch(() => setData({})); }, [days, screens]);
  const name = (u: string) => UNIVERSES.find((x) => x[0] === u)?.[1] ?? u;
  const merged = useMemo(() => {
    if (!data) return [];
    const byDay = new Map<string, Record<string, string | number | null>>();
    picked.forEach((u) => (data[u] ?? []).forEach((d) => { const row = byDay.get(d.date) ?? { date: d.date }; row[u] = d[metric] as number | null; byDay.set(d.date, row); }));
    return [...byDay.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)));
  }, [data, picked, metric]);
  useExplain("ms.breadth", data ? { universe: focus } : null);
  if (!data) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>Loading…</p>;
  const series = (data[focus] ?? []).map((d) => ({ ...d, net: d.advances - d.declines, lows: -d.new_lows }));
  return <>
    <div className="card-rich p-5 mb-5 overflow-x-auto">
      <p className="eyebrow mb-2">Latest breadth by universe</p>
      <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 px-2 font-semibold">Universe</th>{["Advancing", "Declining", "A/D", "Above 20", "Above 50", "Above 150", "Above 200", "New highs", "New lows", "Bullish", "Bearish"].map((h) => <th key={h} className="text-right px-2 font-semibold whitespace-nowrap">{h}</th>)}</tr></thead>
        <tbody>{UNIVERSES.map(([u, label]) => { const d = data[u]?.[data[u].length - 1]; if (!d) return null; return <tr key={u} className="cursor-pointer" onClick={() => setFocus(u)} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
          <td className="py-2 px-2 font-semibold whitespace-nowrap">{label}{focus === u && " ●"}</td><td className="text-right px-2 tabular-nums">{d.advances}</td><td className="text-right px-2 tabular-nums">{d.declines}</td><td className="text-right px-2 tabular-nums">{d.ad_ratio?.toFixed(2) ?? "—"}</td>{[d.above_20, d.above_50, d.above_150, d.above_200].map((v, i) => <td key={i} className="text-right px-2 tabular-nums">{v == null ? "—" : `${v.toFixed(1)}%`}</td>)}
          <td className="text-right px-2 tabular-nums">{d.new_highs}</td><td className="text-right px-2 tabular-nums">{d.new_lows}</td><td className="text-right px-2 tabular-nums">{d.bullish == null ? "—" : `${d.bullish.toFixed(1)}%`}</td><td className="text-right px-2 tabular-nums">{d.bearish == null ? "—" : `${d.bearish.toFixed(1)}%`}</td></tr>; })}</tbody></table>
      <p className="text-[11px] mt-2" style={{ color: "var(--text-dim)" }}>Bullish: above both the 50 and 200-day averages. Bearish: below both. Click a row to chart it below.</p>
    </div>
    <div className="card-rich p-5 mb-5">
      <div className="flex flex-wrap items-center gap-2 mb-3">
        {METRICS.map(([k, label]) => <button key={k} className="stage-pill" aria-pressed={metric === k} onClick={() => setMetric(k)}>{label}</button>)}
        <span className="flex-1" />
        {[[125, "6M"], [250, "1Y"], [560, "All"]].map(([n, label]) => <button key={n} className="stage-pill" aria-pressed={days === n} onClick={() => setDays(n as number)}>{label}</button>)}
      </div>
      <div className="flex flex-wrap gap-2 mb-2">{UNIVERSES.map(([u, label]) => <button key={u} className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={picked.includes(u)} onClick={() => setPicked(picked.includes(u) ? picked.filter((x) => x !== u) : [...picked, u])}>{label}</button>)}</div>
      <div style={{ height: 320 }}><ResponsiveContainer width="100%" height="100%">
        <LineChart data={merged}><CartesianGrid stroke="var(--glass-hi)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} domain={[0, 100]} width={34} /><Tooltip contentStyle={tip} /><Legend wrapperStyle={{ fontSize: 11 }} />
          {picked.map((u) => <Line key={u} dataKey={u} name={name(u)} dot={false} strokeWidth={1.5} stroke={LINE_COLORS[UNIVERSES.findIndex((x) => x[0] === u)]} connectNulls />)}</LineChart>
      </ResponsiveContainer></div>
      <p className="text-[11px] mt-1" style={{ color: "var(--text-dim)" }}>% of stocks above the average. Index lines use today's members for past dates, which flatters them. All Stocks does not depend on membership.</p>
    </div>
    <div className="grid lg:grid-cols-2 gap-5 mb-5">
      <div className="card-rich p-5"><p className="eyebrow mb-2">{name(focus)}: advancing minus declining</p><div style={{ height: 220 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={series}><CartesianGrid stroke="var(--glass-hi)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} width={44} /><Tooltip contentStyle={tip} /><Bar dataKey="net" name="Net advancing" fill="var(--stage-1)" /></BarChart></ResponsiveContainer></div></div>
      <div className="card-rich p-5"><p className="eyebrow mb-2">{name(focus)}: new highs and new lows</p><div style={{ height: 220 }}><ResponsiveContainer width="100%" height="100%"><BarChart data={series} stackOffset="sign"><CartesianGrid stroke="var(--glass-hi)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} width={44} /><Tooltip contentStyle={tip} /><Bar dataKey="new_highs" name="New highs" fill="var(--stage-2)" stackId="a" /><Bar dataKey="lows" name="New lows (shown negative)" fill="var(--stage-4)" stackId="a" /></BarChart></ResponsiveContainer></div></div>
    </div>
  </>;
}

function History({ benchmark }: { benchmark: string }) {
  const [h, setH] = useState<MarketHistory | null>(null);
  useEffect(() => { setH(null); api.marketHistory(benchmark).then(setH).catch(() => setH({ from: null })); }, [benchmark]);
  useExplain("ms.history", h?.from ? { benchmark } : null);
  if (!h) return <p className="text-xs" style={{ color: "var(--text-dim)" }}>Loading…</p>;
  if (!h.from || !h.transitions) return <p className="text-sm" style={{ color: "var(--text-secondary)" }}>No history yet.</p>;
  const cell = "text-right px-2 py-1.5 tabular-nums";
  return <>
    <div className="card-rich p-5 mb-5 overflow-x-auto">
      <p className="eyebrow mb-1">What followed each move</p>
      <p className="text-xs mb-3 max-w-4xl" style={{ color: "var(--text-secondary)" }}>{h.sectors} sectors and themes from {h.from} to {h.to}, against {benchmark}. Each move is found from readings up to its date, then followed forward. Returns are relative to the benchmark. This is one market period, sectors move together and moves overlap, so the counts overstate the evidence.</p>
      <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 pr-2 font-semibold">Move</th>{["Times", "Still there 10 bars later", "1M average", "1M ahead", "3M average", "3M ahead"].map((x) => <th key={x} className="text-right px-2 font-semibold whitespace-nowrap">{x}</th>)}</tr></thead>
        <tbody>
          {h.normal && <tr style={{ borderBottom: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}><td className="py-1.5 pr-2">Any day, for comparison</td><td className={cell}>—</td><td className={cell}>—</td><td className={cell}>{signed(h.normal.mean_1m)}</td><td className={cell}>{h.normal.beat_1m.toFixed(0)}%</td><td className={cell}>{signed(h.normal.mean_3m)}</td><td className={cell}>{h.normal.beat_3m.toFixed(0)}%</td></tr>}
          {h.transitions.map((t) => <tr key={t.from + t.to} style={{ borderBottom: "1px solid var(--border-subtle)" }}><td className="py-1.5 pr-2 whitespace-nowrap"><Tag quadrant={t.from} /> → <Tag quadrant={t.to} /></td><td className={cell}>{t.events}</td><td className={cell}>{t.held == null ? "—" : `${t.held.toFixed(0)}%`}</td><td className={cell}>{signed(t.mean_1m)}</td><td className={cell}>{t.beat_1m == null ? "—" : `${t.beat_1m.toFixed(0)}%`}</td><td className={cell}>{signed(t.mean_3m)}</td><td className={cell}>{t.beat_3m == null ? "—" : `${t.beat_3m.toFixed(0)}%`}</td></tr>)}
        </tbody></table>
    </div>
    <div className="grid lg:grid-cols-2 gap-5 mb-5">
      <div className="card-rich p-5"><p className="eyebrow mb-1">How long a quadrant lasts</p><p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>On daily readings. Short spells mean most quadrant changes are noise, so weekly is the steadier view.</p>
        <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 font-semibold">Quadrant</th>{["Spells", "Median days", "Gone within 5 days"].map((x) => <th key={x} className="text-right px-2 font-semibold">{x}</th>)}</tr></thead>
          <tbody>{(h.lasted ?? []).filter((l) => l.quadrant !== "BENCHMARK").map((l) => <tr key={l.quadrant} style={{ borderBottom: "1px solid var(--border-subtle)" }}><td className="py-1.5"><Tag quadrant={l.quadrant} /></td><td className={cell}>{l.spells}</td><td className={cell}>{l.median_bars}</td><td className={cell}>{l.reversed_in_5.toFixed(0)}%</td></tr>)}</tbody></table></div>
      <div className="card-rich p-5"><p className="eyebrow mb-1">Market condition</p><p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>Days in each condition, and the Nifty 500 over the following 3 months. One period, and it says little about the next.</p>
        <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 font-semibold">Condition</th>{["Days", "3M average", "Rose"].map((x) => <th key={x} className="text-right px-2 font-semibold">{x}</th>)}</tr></thead>
          <tbody>{(h.regimes?.by_condition ?? []).map((c) => <tr key={c.condition} style={{ borderBottom: "1px solid var(--border-subtle)" }}><td className="py-1.5 font-semibold" style={{ color: CONDITION_COLOR[c.condition] }}>{c.condition}</td><td className={cell}>{c.days}</td><td className={cell}>{signed(c.mean_3m)}</td><td className={cell}>{c.rose_3m == null ? "—" : `${c.rose_3m.toFixed(0)}%`}</td></tr>)}</tbody></table></div>
    </div>
    <div className="grid lg:grid-cols-2 gap-5 mb-5">
      <div className="card-rich p-5 overflow-y-auto" style={{ maxHeight: 380 }}><p className="eyebrow mb-2">Sector rankings at each month end</p>
        <table className="w-full text-[13px]"><thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}><th className="text-left py-2 font-semibold">Date</th><th className="text-left px-2 font-semibold">Top 3</th><th className="text-left px-2 font-semibold">Bottom 3</th></tr></thead>
          <tbody>{(h.rankings ?? []).map((r) => <tr key={r.date} style={{ borderBottom: "1px solid var(--border-subtle)" }}><td className="py-1.5 tabular-nums whitespace-nowrap">{r.date}</td><td className="px-2 text-xs" style={{ color: "var(--text-secondary)" }}>{r.top.map((x) => x.replace("Nifty ", "")).join(", ")}</td><td className="px-2 text-xs" style={{ color: "var(--text-dim)" }}>{r.bottom.map((x) => x.replace("Nifty ", "")).join(", ")}</td></tr>)}</tbody></table></div>
      <div className="card-rich p-5 overflow-y-auto" style={{ maxHeight: 380 }}><p className="eyebrow mb-2">Market condition changes</p>
        {(h.regimes?.changes ?? []).map((c) => <div key={c.date} className="flex justify-between text-[13px] py-1 tabular-nums" style={{ borderBottom: "1px solid var(--border-subtle)" }}><span style={{ color: "var(--text-secondary)" }}>{c.date}</span><span style={{ color: CONDITION_COLOR[c.condition] }}>{c.condition}</span></div>)}</div>
    </div>
  </>;
}

export default function MarketStructurePage() {
  const [tab, setTab] = useState<Tab>("structure");
  const [level, setLevel] = useState<Level>("standard");
  const [benchmark, setBenchmark] = useState("Nifty 50");
  const [timeframe, setTimeframe] = useState("1D");
  const [period, setPeriod] = useState("1M");
  const [view, setView] = useState<"quadrant" | "heatmap">("quadrant");
  const [groups, setGroups] = useState("SECTOR");
  const [hidden, setHidden] = useState<string[]>([]);
  const [overview, setOverview] = useState<MarketOverview | null>(null);
  const [rotation, setRotation] = useState<MarketRotation | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const [marked, setMarked] = useState<string | null>(null);
  const [guideOpen, setGuideOpen] = useState(true);
  const [book, setBook] = useState(false);
  const [method, setMethod] = useState(false);
  const [version, setVersion] = useState(0);
  const screens = useLiveTick("screens");
  const [error, setError] = useState("");
  const [universe, setUniverse] = useState<{ index_name: string; label: string; group: string; enabled: boolean }[]>([]);
  useEffect(() => { api.marketOverview(benchmark).then(setOverview).catch((e: Error) => setError(e.message)); }, [benchmark, version, screens]);
  useEffect(() => { api.marketRotation(benchmark, timeframe, period).then(setRotation).catch((e: Error) => setError(e.message)); }, [benchmark, timeframe, period, version, screens]);
  useEffect(() => {
    if (!overview?.recalculating) return;
    const t = setInterval(() => api.marketOverview(benchmark).then((o) => { setOverview(o); if (!o.recalculating) setVersion((v) => v + 1); }).catch(() => undefined), 3000);
    return () => clearInterval(t);
  }, [overview?.recalculating, benchmark]);
  useEffect(() => { if (method) api.marketUniverse().then(setUniverse).catch(() => undefined); }, [method]);
  const rebuild = useCallback(() => { setMethod(false); api.rebuildMarket().then(() => setVersion((v) => v + 1)).catch((e: Error) => setError(e.message)); }, []);
  const inGroup = useCallback((r: MarketRow) => (groups === "ALL" ? true : groups === "SECTOR" ? r.group === "SECTOR" || r.group === "THEME" : r.group === "BROAD" || r.group === "SIZE"), [groups]);
  const all = useMemo(() => rotation?.indices ?? [], [rotation]);
  const shown = useMemo(() => all.filter((r) => inGroup(r) && !hidden.includes(r.quadrant)), [all, hidden, inGroup]);
  useExplain(picked || tab !== "structure" ? null : "ms.structure", overview?.as_of && rotation ? { benchmark, timeframe, group: groups } : null);
  if (picked) return <div className="stage-root"><MarketIndexDetail name={picked} benchmark={benchmark} onBack={() => setPicked(null)} /></div>;
  const o = overview, b = o?.breadth, ago = o?.breadth_week_ago, guide = GUIDE[tab][level], detailed = level === "detailed";
  const of = (label: string) => all.filter((r) => r.opportunity === label);
  return (
    <div className="stage-root">
      {book && <MarketGuide onClose={() => setBook(false)} />}
      <div className="max-w-[1500px] mx-auto px-4 md:px-10 py-6 fade-in">
        <div className="flex flex-wrap items-center gap-3 text-xs mb-3" style={{ color: "var(--text-secondary)" }}>
          <span className="eyebrow">Context</span>
          <button className="stage-pill" aria-pressed="true">India</button>
          <button className="stage-pill" disabled title="No US data is stored yet" style={{ opacity: 0.45 }}>US</button>
          <span style={{ color: "var(--border-subtle)" }}>|</span>
          {([["structure", "Market structure"], ["breadth", "Basket and breadth analysis"], ["history", "History"]] as [Tab, string][]).map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={tab === k} onClick={() => setTab(k)}>{name}</button>)}
          <span className="flex-1" />
          <select aria-label="Explanation level" value={level} onChange={(e) => setLevel(e.target.value as Level)} className="rounded-lg px-3 py-1.5 text-xs"><option value="simple">Simple view</option><option value="standard">Standard view</option><option value="detailed">Detailed view</option></select>
          <select aria-label="Benchmark" value={benchmark} onChange={(e) => setBenchmark(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option>Nifty 50</option><option>Nifty 500</option></select>
          <button className="stage-pill flex items-center gap-1.5" onClick={() => setBook(true)}><CircleHelp size={13} /> How to read this</button>
          <button className="stage-pill flex items-center gap-1.5" aria-pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={13} /> Method</button>
          <button className="stage-pill" aria-pressed={guideOpen} onClick={() => setGuideOpen(!guideOpen)}>Decision guide</button>
        </div>
        {error && <p className="text-sm mb-3" style={{ color: "var(--stage-4)" }}>{error}</p>}
        {o?.recalculating && <p className="text-xs mb-3 flex items-center gap-1.5" style={{ color: "var(--text-secondary)" }}><RefreshCw size={12} className="animate-spin" /> Rebuilding…</p>}
        {method && <>
          <SettingsPanel title="Method" note="Saving rebuilds the whole history in about 15 seconds." load={() => api.marketSettings().then((r) => r.settings)} save={api.saveMarketSettings} onClose={() => setMethod(false)} onSaved={rebuild} />
          <div className="card-rich p-5 mb-5"><p className="eyebrow mb-2">Indices on this page</p><div className="flex flex-wrap gap-2">
            {universe.map((u) => <button key={u.index_name} className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={u.enabled} onClick={() => api.saveMarketUniverse(u.index_name, !u.enabled).then(() => setUniverse(universe.map((x) => (x.index_name === u.index_name ? { ...x, enabled: !x.enabled } : x)))).catch((e: Error) => setError(e.message))}>{u.label}</button>)}
          </div><button className="stage-pill mt-3" onClick={rebuild}>Apply</button></div>
        </>}
        {guideOpen && <div className="card-rich p-5 mb-5">
          <div className="grid md:grid-cols-3 gap-5 text-sm">{(["Goal", "Evidence", "Limit"] as const).map((h, i) => <div key={h}><p className="eyebrow mb-1">{h}</p><p style={{ color: "var(--text-secondary)" }}>{guide[i]}</p></div>)}</div>
          <p className="text-[11px] mt-3" style={{ color: "var(--text-dim)" }}><b style={{ color: "var(--stage-2)" }}>Observed</b> is source data. <b style={{ color: "var(--stage-1)" }}>Calculated</b> is a rule or score. <b style={{ color: "var(--stage-3)" }}>Candidate</b> needs your judgement. Prices to {o?.as_of ?? "—"}.</p>
        </div>}
        <div className="min-w-0">
        {tab === "breadth" && <Breadth />}
        {tab === "history" && <History benchmark={benchmark} />}
        {tab === "structure" && <>
          {o?.condition && <div className="card-rich p-5 mb-5">
            <div className="flex flex-wrap items-start gap-6">
              <div className="min-w-[220px]"><p className="eyebrow mb-1">Market condition</p><div className="text-3xl font-bold" style={{ color: CONDITION_COLOR[o.condition] }}>{o.condition}</div>{o.condition_since && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Since {o.condition_since}</p>}{o.decided_by && <p className="text-xs mt-1" style={{ color: "var(--text-secondary)", maxWidth: 260 }}>Because {o.decided_by}.</p>}</div>
              <div className="flex-1 min-w-[280px] text-sm" style={{ color: "var(--text-secondary)" }}>{o.reasons.map((r) => <p key={r} className="py-0.5">{r}</p>)}</div>
            </div>
            {b && <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-8 mt-4 -mx-4" style={{ borderTop: "1px solid var(--border-subtle)" }}>
              <Tile label="Advance / decline" value={b.ad_ratio == null ? "—" : b.ad_ratio.toFixed(2)} note={`${b.advances} up, ${b.declines} down`} /><Tile label="Above 20-day" value={`${b.above_20?.toFixed(1)}%`} note={ago ? `${ago.above_20?.toFixed(1)}% a week ago` : undefined} />
              <Tile label="Above 50-day" value={`${b.above_50?.toFixed(1)}%`} note={ago ? `${ago.above_50?.toFixed(1)}% a week ago` : undefined} /><Tile label="Above 150-day" value={`${b.above_150?.toFixed(1)}%`} note={ago ? `${ago.above_150?.toFixed(1)}% a week ago` : undefined} />
              <Tile label="Above 200-day" value={`${b.above_200?.toFixed(1)}%`} note={ago ? `${ago.above_200?.toFixed(1)}% a week ago` : undefined} /><Tile label="New highs" value={String(b.new_highs)} /><Tile label="New lows" value={String(b.new_lows)} /><Tile label="Stocks read" value={b.stocks.toLocaleString("en-IN")} />
            </div>}
            <div className="grid md:grid-cols-4 gap-3 mt-3">{o.indices.map((r) => <button key={r.index_name} onClick={() => setPicked(r.index_name)} className="card-white p-3 text-left"><div className="text-sm font-semibold">{r.label}</div><div className="text-xs" style={{ color: "var(--text-secondary)" }}>{r.price_state ?? "—"}</div><div className="text-xs tabular-nums mt-1" style={{ color: "var(--text-dim)" }}>1M {signed(r.abs_1m)} · 3M {signed(r.abs_3m)}</div></button>)}</div>
          </div>}
          <div className="flex flex-wrap items-end justify-between gap-3 mb-3">
            <div><h1 className="text-3xl font-bold">Sector Rotation</h1><p className="text-sm" style={{ color: "var(--text-secondary)" }}>Relative strength against {benchmark}. Daily readings are short-window and change often: Weekly is steadier.</p></div>
            <div className="flex flex-wrap items-center gap-2">
              {["LEADING", "IMPROVING", "WEAKENING", "LAGGING"].map((q) => <button key={q} className="stage-pill" aria-pressed={!hidden.includes(q)} style={{ color: hidden.includes(q) ? "var(--text-dim)" : QUADRANT[q].color, background: "transparent", borderColor: QUADRANT[q].color }} onClick={() => setHidden(hidden.includes(q) ? hidden.filter((x) => x !== q) : [...hidden, q])}>{QUADRANT[q].label}</button>)}
              {([["quadrant", "Quadrant"], ["heatmap", "Heatmap"]] as const).map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={view === k} onClick={() => setView(k)}>{name}</button>)}
              {[["1D", "Daily"], ["1W", "Weekly"], ["1M", "Monthly"]].map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={timeframe === k} onClick={() => setTimeframe(k)}>{name}</button>)}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2 mb-3 text-xs" style={{ color: "var(--text-secondary)" }}>
            <span>Trail</span>{["1M", "3M", "6M", "12M"].map((k) => <button key={k} className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={period === k} onClick={() => setPeriod(k)}>{k}</button>)}
            <span className="ml-3">Show</span>{[["SECTOR", "Sectors and themes"], ["BROAD", "Broad and size"], ["ALL", "Everything"]].map(([k, name]) => <button key={k} className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={groups === k} onClick={() => setGroups(k)}>{name}</button>)}
          </div>
          <div className="card-rich p-5 mb-5 grid xl:grid-cols-[minmax(0,1fr)_340px] gap-5">
            <div className="min-w-0">{view === "quadrant" ? <RotationChart indices={shown} picked={marked} onPick={setPicked} /> : <Heatmap rows={shown} onPick={setPicked} />}</div>
            <div><p className="eyebrow mb-1">Full ranking</p><p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>Click a name to see its stocks.</p>
              <div className="overflow-y-auto pr-1" style={{ maxHeight: 440 }}>{all.filter(inGroup).map((r) => <button key={r.index_name} onClick={() => setPicked(r.index_name)} onMouseEnter={() => setMarked(r.index_name)} onMouseLeave={() => setMarked(null)} className="w-full flex items-center justify-between gap-2 py-1.5 text-left text-[13px]" style={{ borderBottom: "1px solid var(--border-subtle)" }}><span className="truncate"><span className="tabular-nums mr-2" style={{ color: "var(--text-dim)" }}>{r.rank ?? "—"}</span>{r.label}</span><Tag quadrant={r.quadrant} /></button>)}</div></div>
          </div>
          <RankTable title="Current leaders" rows={of("Leading")} detailed={detailed} onPick={setPicked} />
          <RankTable title="Emerging (improving)" rows={[...of("Emerging Leader"), ...of("Improving")]} detailed={detailed} onPick={setPicked} />
          <RankTable title="Fresh breakouts" rows={all.filter((r) => r.price_state === "Breakout")} detailed={detailed} onPick={setPicked} />
          <RankTable title="Weakening leaders" note="Still ahead of the benchmark but losing momentum, and leaders that have recovered within 10 days." rows={all.filter((r) => r.weakening)} detailed={detailed} onPick={setPicked} />
          <RankTable title="Consolidating" rows={of("Consolidating")} detailed={detailed} onPick={setPicked} />
          <RankTable title="Lagging" rows={[...of("Lagging"), ...of("Avoid / Underperforming")]} detailed={detailed} onPick={setPicked} />
          <Research />
        </>}
        </div>
      </div>
    </div>
  );
}
