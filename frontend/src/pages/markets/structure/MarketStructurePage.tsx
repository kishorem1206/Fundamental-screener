// The market before the stock: overall condition, sector rotation, breadth and how leadership
// has behaved. Context only: nothing here feeds a score. Figures come from app/markets/structure/.
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { CircleHelp, Crosshair, RefreshCw, SlidersHorizontal } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../../api";
import { QUADRANT } from "../../../shared/lib/marketStatus";
import MarketGuide from "./MarketGuide";
import MarketIndexDetail from "./MarketIndexDetail";
import RotationChart, { type RotationPoint } from "./RotationChart";
import SettingsPanel from "../../../shared/components/SettingsPanel";
import { useLiveTick } from "../../../shared/hooks/useLive";
import { useExplain } from "../../../insights/useExplain";
import { axis, Swatch, tip } from "./chartParts";
import { onReturn, pushView, rowProps, useDetail, useKeepScroll, useKept } from "../../../app/pageState";
import { readParam, writeParams } from "../../../app/urlState";
import { Slot } from "../../../daylight/AppFrame";
import { Button, Card, Segmented, StatStrip } from "../../../daylight/components";
import { GuideNav } from "../../../daylight/Guide";
import { Quad, SortTh, StockCell } from "../../../daylight/ListParts";
import { TableScroll } from "../../../daylight/TableScroll";
import { openGlance } from "../../../shared/components/StockGlance";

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
const LINES: [color: string, dash?: string][] = [["var(--text)"], ["var(--stage-1)", "7 3"], ["var(--stage-2)"], ["var(--stage-3)", "2 3"], ["var(--stage-4)", "9 3 2 3"]];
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
const upDown = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? " dl-up" : " dl-dn");
const Q4 = ["LEADING", "IMPROVING", "WEAKENING", "LAGGING"] as const;
const TFS: [string, string][] = [["1D", "Daily"], ["1W", "Weekly"], ["1M", "Monthly"]];
const GROUPS: [string, string][] = [["SECTOR", "Sectors and themes"], ["BROAD", "Broad and size"], ["ALL", "Everything"]];
const opts = (xs: [string, string][]) => xs.map(([id, label]) => ({ id, label }));
const Pick = ({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) => <div className="da-pick"><span className="mut">{label}</span><Segmented blue label={label} value={value} options={opts(options)} onChange={onChange} /></div>;
const Wait = ({ text = "Loading…" }: { text?: string }) => <div className="dl-card tr-none" aria-busy="true"><span className="mut">{text}</span></div>;
const Condition = ({ name }: { name: string }) => <span className="ms-cond"><i className="st-dot" style={{ background: CONDITION_COLOR[name] }} />{name}</span>;
const Block = ({ id, title, note, children }: { id?: string; title: string; note?: string; children: ReactNode }) => (
  <section className="dl-tbl" aria-label={title} id={id}><div className="head"><div><div className="ttl">{title}</div>{note && <div className="dl-note">{note}</div>}</div></div>{children}</section>);

/** The ranking tables one under the other: the same columns at the same widths, so a figure stands under its like. */
function RankTable({ id, title, note, rows, detailed, followed, onFollow, onPick }: { id: string; title: string; note?: string; rows: MarketRow[]; detailed: boolean; followed: string | null; onFollow: (name: string | null) => void; onPick: (name: string) => void }) {
  const [sort, setSort] = useKept<{ key: keyof MarketRow; dir: 1 | -1 }>(`ms:sort:${id}`, { key: "rank", dir: 1 });
  if (!rows.length) return null;
  const sorted = [...rows].sort((a, b) => {
    const x = a[sort.key] as number | null, y = b[sort.key] as number | null;
    if (x == null) return 1;
    if (y == null) return -1;
    return (x > y ? 1 : x < y ? -1 : 0) * sort.dir;
  });
  const head = (key: keyof MarketRow, label: string, left = false, hint?: string, start = false) => <SortTh k={key} title={hint} id={left} right={!left} className={start ? "da-start" : undefined} sort={sort} onSort={(k) => setSort({ key: k, dir: sort.key === k && sort.dir === 1 ? -1 : 1 })}>{label}</SortTh>;
  return (
    <Block id={id} title={`${title} · ${rows.length}`} note={note}>
      <TableScroll label={title}>
        <table className={`ms-rank${detailed ? " why" : ""}`}>
          <thead><tr>
            {head("label", "Name", true)}{head("rank", "Rank")}{head("rs_ratio", "RS-Ratio", false, undefined, true)}{head("rs_momentum", "RS-Mom")}{head("rel_1m", "1M rel", false, "Against the benchmark, 1 month", true)}{head("rel_3m", "3M rel", false, "Against the benchmark, 3 months")}{head("abs_1m", "1M", false, "The index's own return", true)}{head("abs_3m", "3M", false, "The index's own return")}
            <th className="da-start">Price state</th><th>Opportunity</th>{detailed && <th>Why</th>}
          </tr></thead>
          <tbody>
            {sorted.map((r) => (
              <tr key={r.index_name} {...rowProps(`${id}:${r.index_name}`, () => onPick(r.index_name))} style={{ cursor: "pointer" }} title={r.reason ?? undefined} aria-current={followed === r.index_name || undefined}>
                <td className="dl-id"><span className="r" style={{ gap: 6 }}><Follow r={r} on={followed === r.index_name} onFollow={onFollow} /><span className="dl-sym">{r.label}</span></span></td><td className="dl-r">{r.rank ?? "—"}</td>
                <td className="dl-r da-start">{r.rs_ratio.toFixed(2)}</td><td className="dl-r">{r.rs_momentum.toFixed(2)}</td>
                <td className={`dl-r da-start${upDown(r.rel_1m)}`}>{signed(r.rel_1m)}</td><td className={`dl-r${upDown(r.rel_3m)}`}>{signed(r.rel_3m)}</td>
                <td className="dl-r da-start">{signed(r.abs_1m)}</td><td className="dl-r">{signed(r.abs_3m)}</td>
                <td className="da-start">{r.price_state ?? "—"}</td>
                <td>{r.opportunity}{r.weakening && <span className="dl-nm" style={{ display: "block" }}>{KINDS[r.weakening]}</span>}</td>
                {detailed && <td className="ms-because">{r.reason}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </TableScroll>
    </Block>
  );
}

/** Follows one index: its path stands out in the chart, and its row is marked in every table. */
const Follow = ({ r, on, onFollow }: { r: MarketRow; on: boolean; onFollow: (name: string | null) => void }) => (
  <button className="ms-follow" aria-pressed={on} aria-label={on ? `Stop following ${r.label}` : `Follow ${r.label}`} title={on ? "Stop following" : "Follow it in the chart and the tables"} onClick={(e) => { e.stopPropagation(); onFollow(on ? null : r.index_name); }}><Crosshair size={15} /></button>);

function Heatmap({ rows, followed, onFollow, onPick }: { rows: MarketRow[]; followed: string | null; onFollow: (name: string | null) => void; onPick: (name: string) => void }) {
  const cell = (v: number | null, k: string) => {
    const strength = v == null ? 0 : Math.min(Math.abs(v) * 3, 45);
    return <td key={k} className="dl-r" style={{ background: v == null ? undefined : `color-mix(in srgb, ${v >= 0 ? "var(--stage-2)" : "var(--stage-4)"} ${strength}%, transparent)` }}>{signed(v)}</td>;
  };
  return (
    <div className="dl-tbl flat ms-heat">
      <div className="ms-scale"><span>−15% or less</span><i aria-hidden /><span>+15% or more</span><span className="mut">against the benchmark; the sign is in every cell</span></div>
      <TableScroll label="Relative to the benchmark">
        <table><thead><tr><th className="dl-id">Relative to the benchmark</th>{["1M", "3M", "6M", "12M"].map((h) => <th key={h} className="dl-r">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r) => <tr key={r.index_name} {...rowProps(`heat:${r.index_name}`, () => onPick(r.index_name))} style={{ cursor: "pointer" }} aria-current={followed === r.index_name || undefined}>
            <td className="dl-id"><span className="r" style={{ gap: 6 }}><Follow r={r} on={followed === r.index_name} onFollow={onFollow} /><span className="dl-sym">{r.label}</span></span></td>{cell(r.rel_1m, "1")}{cell(r.rel_3m, "3")}{cell(r.rel_6m, "6")}{cell(r.rel_12m, "12")}</tr>)}</tbody></table>
      </TableScroll>
    </div>
  );
}

function Research() {
  const [preset, setPreset] = useKept("ms:preset", PRESETS[0][0]);
  const [got, setGot] = useState<{ preset: string; data: { total: number; results: ResearchRow[] } | null; error?: string } | null>(null);
  const screens = useLiveTick("screens");
  useEffect(() => { let off = false; api.marketResearch(preset).then((data) => { if (!off) setGot({ preset, data }); }).catch((e: Error) => { if (!off) setGot({ preset, data: null, error: e.message }); }); return () => { off = true; }; }, [preset, screens]);
  const chosen = PRESETS.find((p) => p[0] === preset)!, here = got?.preset === preset ? got : null, data = here?.data;
  return (
    <Block id="ms-together" title="Sector and stock together" note={`Where a sector reading and your stock screens meet. These are research lists from your own screens, not advice. ${chosen[2]}.`}>
      <div className="da-bar" style={{ paddingBottom: 10 }}><Segmented blue label="List" value={preset} onChange={setPreset} options={PRESETS.map(([id, label]) => ({ id, label }))} /></div>
      {!here ? <div className="tr-none" aria-busy="true"><span className="mut">Loading…</span></div> : !data ? <div className="tr-none" role="alert"><b>This list could not be read</b><span>{here.error}</span></div> : <>
        <p className="dl-note" style={{ padding: "0 16px 8px" }}>{data.total} stocks{data.total > data.results.length ? `, showing ${data.results.length}` : ""}</p>
        <TableScroll label="Sector and stock together">
          <table><thead><tr><th className="dl-id">Stock</th><th>Sector index</th><th>Rotation</th>{["Combined", "Fundamental", "Technical", "RS", "Stage"].map((h) => <th key={h} className="dl-r">{h}</th>)}</tr></thead>
            <tbody>{data.results.map((r) => <tr key={r.stock_id} {...rowProps(`research:${r.stock_id}`, () => openGlance(r.stock_id))} style={{ cursor: "pointer" }}>
              <StockCell sym={r.symbol} name={r.company_name} /><td>{r.market?.index ?? <span className="mut">—</span>}</td><td><Quad q={r.market?.quadrant} /></td>
              {[r.combined, r.fundamental, r.technical, r.relative_strength].map((v, i) => <td key={i} className="dl-r">{v == null ? "—" : v.toFixed(0)}</td>)}<td className="dl-r">{r.stage ?? "—"}</td></tr>)}
              {!data.results.length && <tr><td colSpan={8} className="mut"><div className="tr-none"><b>No stock meets this list now.</b><span>{chosen[2]}.</span></div></td></tr>}</tbody></table>
        </TableScroll></>}
    </Block>
  );
}

function Breadth() {
  const [days, setDays] = useKept("ms:days", "250");
  const [picked, setPicked] = useKept<string[]>("ms:universes", ["all", "nifty-50", "nifty-500", "nifty-midcap-150", "nifty-smallcap-250"]);
  const [metric, setMetric] = useKept<string>("ms:metric", "above_200");
  const [focus, setFocus] = useKept("ms:universe", "all");
  const [near, setNear] = useState<string | null>(null);
  const [data, setData] = useState<Record<string, BreadthDay[]> | null>(null);
  const [error, setError] = useState("");
  const screens = useLiveTick("screens");
  useEffect(() => { let off = false; api.marketBreadth(UNIVERSES.map(([u]) => u).join(","), Number(days)).then((d) => { if (!off) { setData(d); setError(""); } }).catch((e: Error) => { if (!off) { setData({}); setError(e.message); } }); return () => { off = true; }; }, [days, screens]);
  const name = (u: string) => UNIVERSES.find((x) => x[0] === u)?.[1] ?? u;
  const merged = useMemo(() => {
    if (!data) return [];
    const byDay = new Map<string, Record<string, string | number | null>>();
    picked.forEach((u) => (data[u] ?? []).forEach((d) => { const row = byDay.get(d.date) ?? { date: d.date }; row[u] = d[metric as keyof BreadthDay] as number | null; byDay.set(d.date, row); }));
    return [...byDay.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)));
  }, [data, picked, metric]);
  useExplain("ms.breadth", data ? { universe: focus } : null);
  if (!data) return <Wait />;
  if (error) return <div className="dl-card tr-none" role="alert"><b>Breadth could not be read</b><span>{error}</span></div>;
  const mine = data[focus] ?? [], last = mine[mine.length - 1];
  const series = mine.map((d) => ({ ...d, net: d.advances - d.declines, lows: -d.new_lows }));
  const plot = (chart: JSX.Element, height: number) => <div style={{ height }}><ResponsiveContainer width="100%" height="100%">{chart}</ResponsiveContainer></div>;
  const none = <div className="tr-none"><span className="mut">No stored breadth for {name(focus)}.</span></div>;
  return <>
    <Block title="Latest breadth by universe" note="Bullish: above both the 50 and 200-day averages. Bearish: below both. Click a row to chart it below.">
      <TableScroll label="Latest breadth by universe">
        <table><thead><tr><th className="dl-id">Universe</th>{["Advancing", "Declining", "A/D", "Above 20", "Above 50", "Above 150", "Above 200", "New highs", "New lows", "Bullish", "Bearish"].map((h) => <th key={h} className={`dl-r${["Above 20", "New highs", "Bullish"].includes(h) ? " da-start" : ""}`}>{h}</th>)}</tr></thead>
          <tbody>{UNIVERSES.map(([u, label]) => { const d = data[u]?.[data[u].length - 1]; if (!d) return null; return <tr key={u} {...rowProps(`breadth:${u}`, () => setFocus(u))} style={{ cursor: "pointer" }} aria-current={focus === u || undefined}>
            <td className="dl-id"><span className="dl-sym">{label}</span></td><td className="dl-r">{d.advances}</td><td className="dl-r">{d.declines}</td><td className="dl-r">{d.ad_ratio?.toFixed(2) ?? "—"}</td>{[d.above_20, d.above_50, d.above_150, d.above_200].map((v, i) => <td key={i} className={`dl-r${i === 0 ? " da-start" : ""}`}>{v == null ? "—" : `${v.toFixed(1)}%`}</td>)}
            <td className="dl-r da-start">{d.new_highs}</td><td className="dl-r">{d.new_lows}</td><td className="dl-r da-start">{d.bullish == null ? "—" : `${d.bullish.toFixed(1)}%`}</td><td className="dl-r">{d.bearish == null ? "—" : `${d.bearish.toFixed(1)}%`}</td></tr>; })}</tbody></table>
      </TableScroll>
    </Block>
    <Card title="Stocks above their average, %" sub="Index lines use today's members for past dates, which flatters them. All Stocks does not depend on membership.">
      <div className="da-bar ms-controls"><Pick label="Average" value={metric} options={METRICS as [string, string][]} onChange={setMetric} /><Pick label="Period" value={days} options={[["125", "6M"], ["250", "1Y"], ["560", "All"]]} onChange={setDays} /></div>
      <div className="ms-key pick" role="group" aria-label="Lines shown">{UNIVERSES.map(([u, label], i) => <button key={u} aria-pressed={picked.includes(u)} title={picked.includes(u) ? `Hide ${label}` : `Show ${label}`} onClick={() => setPicked(picked.includes(u) ? picked.filter((x) => x !== u) : [...picked, u])}
        onPointerEnter={() => setNear(u)} onPointerLeave={() => setNear(null)} onFocus={() => setNear(u)} onBlur={() => setNear(null)}><Swatch color={LINES[i][0]} dash={LINES[i][1]} />{label}</button>)}</div>
      {!picked.length ? <div className="tr-none"><span className="mut">No line chosen. Choose one above.</span></div> : plot(
        <LineChart data={merged} syncId="ms-breadth"><CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} domain={[0, 100]} width={44} /><Tooltip contentStyle={tip} />
          {picked.map((u) => { const [color, dash] = LINES[UNIVERSES.findIndex((x) => x[0] === u)], some = near && picked.includes(near); return <Line key={u} dataKey={u} name={name(u)} dot={false} strokeWidth={near === u ? 3 : 1.7} strokeOpacity={some && near !== u ? 0.2 : 1} stroke={color} strokeDasharray={dash} connectNulls isAnimationActive={false} />; })}</LineChart>, 320)}
    </Card>
    <p className="ms-basket"><b>{name(focus)}</b>{last ? <>: {last.stocks.toLocaleString("en-IN")} stocks read on {last.date}, {last.advances} up, {last.declines} down, {last.unchanged} unchanged. The two charts below share the dates of the one above.</> : ": nothing stored."}</p>
    <div className="ms-two">
      <Card title={`${name(focus)}: advancing minus declining`}>{!series.length ? none : plot(<BarChart data={series} syncId="ms-breadth"><CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} width={44} /><Tooltip contentStyle={tip} /><Bar dataKey="net" name="Net advancing" fill="var(--stage-1)" isAnimationActive={false} /></BarChart>, 220)}</Card>
      <Card title={`${name(focus)}: new highs and new lows`}>{!series.length ? none : plot(<BarChart data={series} stackOffset="sign" syncId="ms-breadth"><CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="date" tick={axis} minTickGap={70} /><YAxis tick={axis} width={44} /><Tooltip contentStyle={tip} /><Bar dataKey="new_highs" name="New highs" fill="var(--stage-2)" stackId="a" isAnimationActive={false} /><Bar dataKey="lows" name="New lows (shown negative)" fill="var(--stage-4)" stackId="a" isAnimationActive={false} /></BarChart>, 220)}</Card>
    </div>
  </>;
}

function History({ benchmark }: { benchmark: string }) {
  const [got, setGot] = useState<{ benchmark: string; h: MarketHistory; error?: string } | null>(null);
  useEffect(() => { let off = false; api.marketHistory(benchmark).then((h) => { if (!off) setGot({ benchmark, h }); }).catch((e: Error) => { if (!off) setGot({ benchmark, h: { from: null }, error: e.message }); }); return () => { off = true; }; }, [benchmark]);
  const h = got?.benchmark === benchmark ? got.h : null;
  useExplain("ms.history", h?.from ? { benchmark } : null);
  if (!h) return <Wait />;
  if (!h.from || !h.transitions) return <div className="dl-card tr-none" role={got?.error ? "alert" : undefined}><b>{got?.error ? "The history could not be read" : "No history yet."}</b>{got?.error && <span>{got.error}</span>}</div>;
  const cell = (v: string | number, start = false) => <td className={`dl-r${start ? " da-start" : ""}`}>{v}</td>, whole = (v: number | null) => (v == null ? "—" : `${v.toFixed(0)}%`);
  const names = (xs: string[]) => xs.map((x) => x.replace("Nifty ", "")).join(", ");
  return <>
    <GuideNav label="Parts of the history" parts={[["mh-after", "What followed"], ["mh-lasts", "How long it lasts"], ["mh-condition", "Market condition"], ["mh-ranks", "Month-end rankings"], ["mh-changes", "Condition changes"]]} />
    <Block id="mh-after" title="What followed each move" note={`${h.sectors} sectors and themes from ${h.from} to ${h.to}, against ${benchmark}. Each move is found from readings up to its date, then followed forward. Returns are relative to the benchmark. This is one market period, sectors move together and moves overlap, so the counts overstate the evidence.`}>
      <TableScroll label="What followed each move"><table><thead><tr><th className="dl-id">Move</th>{["Times", "Still there 10 bars later", "1M average", "1M ahead", "3M average", "3M ahead"].map((x) => <th key={x} className={`dl-r${x.endsWith("average") ? " da-start" : ""}`}>{x}</th>)}</tr></thead>
        <tbody>
          {h.normal && <tr><td className="dl-id mut">Any day, for comparison</td>{cell("—")}{cell("—")}{cell(signed(h.normal.mean_1m), true)}{cell(`${h.normal.beat_1m.toFixed(0)}%`)}{cell(signed(h.normal.mean_3m), true)}{cell(`${h.normal.beat_3m.toFixed(0)}%`)}</tr>}
          {h.transitions.map((t) => <tr key={t.from + t.to}><td className="dl-id" style={{ whiteSpace: "nowrap" }}><Quad q={t.from} /> → <Quad q={t.to} /></td>{cell(t.events)}{cell(whole(t.held))}{cell(signed(t.mean_1m), true)}{cell(whole(t.beat_1m))}{cell(signed(t.mean_3m), true)}{cell(whole(t.beat_3m))}</tr>)}
        </tbody></table></TableScroll>
    </Block>
    <div className="ms-two">
      <Block id="mh-lasts" title="How long a quadrant lasts" note="On daily readings. Short spells mean most quadrant changes are noise, so weekly is the steadier view.">
        <TableScroll label="How long a quadrant lasts"><table><thead><tr><th className="dl-id">Quadrant</th>{["Spells", "Median days", "Gone within 5 days"].map((x) => <th key={x} className="dl-r">{x}</th>)}</tr></thead>
          <tbody>{(h.lasted ?? []).filter((l) => l.quadrant !== "BENCHMARK").map((l) => <tr key={l.quadrant}><td className="dl-id"><Quad q={l.quadrant} /></td>{cell(l.spells)}{cell(l.median_bars)}{cell(`${l.reversed_in_5.toFixed(0)}%`)}</tr>)}</tbody></table></TableScroll></Block>
      <Block id="mh-condition" title="Market condition" note="Days in each condition, and the Nifty 500 over the following 3 months. One period, and it says little about the next.">
        <TableScroll label="Market condition"><table><thead><tr><th className="dl-id">Condition</th>{["Days", "3M average", "Rose"].map((x) => <th key={x} className="dl-r">{x}</th>)}</tr></thead>
          <tbody>{(h.regimes?.by_condition ?? []).map((c) => <tr key={c.condition}><td className="dl-id"><Condition name={c.condition} /></td>{cell(c.days)}{cell(signed(c.mean_3m))}{cell(whole(c.rose_3m))}</tr>)}</tbody></table></TableScroll></Block>
    </div>
    <Block id="mh-ranks" title="Sector rankings at each month end">
      <TableScroll label="Sector rankings at each month end"><table><thead><tr><th className="dl-id">Date</th><th>Top 3</th><th>Bottom 3</th></tr></thead>
        <tbody>{(h.rankings ?? []).map((r) => <tr key={r.date}><td className="dl-id" style={{ whiteSpace: "nowrap" }}>{r.date}</td><td>{names(r.top)}</td><td className="mut">{names(r.bottom)}</td></tr>)}</tbody></table></TableScroll></Block>
    <Card id="mh-changes" title="Market condition changes" className="ms-moves"><ul>{(h.regimes?.changes ?? []).map((c) => <li key={c.date}><span className="mut">{c.date}</span><Condition name={c.condition} /></li>)}</ul></Card>
  </>;
}

type Universe = { index_name: string; label: string; group: string; enabled: boolean }[];
/** Which indices this page reads: every one by name, searchable, with how many are chosen. A tick is saved at once, as before; Apply rebuilds. */
function Basket({ rows, onSet, onApply }: { rows: Universe; onSet: (u: Universe[number]) => void; onApply: () => void }) {
  const [q, setQ] = useState("");
  const [only, setOnly] = useState(false);
  const seen = rows.filter((u) => (!only || u.enabled) && u.label.toLowerCase().includes(q.trim().toLowerCase()));
  const GROUP: Record<string, string> = { SECTOR: "Sectors", THEME: "Themes", BROAD: "Broad", SIZE: "Size" };
  const kinds = [...new Set(rows.map((u) => u.group))];
  return (
    <fieldset className="ms-basket-list"><legend>Indices on this page</legend>
      <p className="dl-note"><b>{rows.filter((u) => u.enabled).length} of {rows.length} chosen.</b> A tick is saved at once. Apply rebuilds the page with them.</p>
      <div className="r" style={{ gap: 8, margin: "8px 0" }}><input className="dl-field" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find an index" aria-label="Find an index" style={{ flex: 1, minWidth: 0 }} /><button type="button" className="dl-toggle" aria-pressed={only} onClick={() => setOnly(!only)}>Chosen only</button></div>
      {kinds.map((k) => { const mine = seen.filter((u) => u.group === k); return mine.length > 0 && <div key={k}><h3>{GROUP[k] ?? k} <span className="mut">{mine.filter((u) => u.enabled).length} of {rows.filter((u) => u.group === k).length}</span></h3>
        {mine.map((u) => <label key={u.index_name} className="tick"><input type="checkbox" checked={u.enabled} onChange={() => onSet(u)} /><span>{u.label}</span></label>)}</div>; })}
      {rows.length > 0 && !seen.length && <p className="dl-note">No index of that name. <button type="button" className="dl-link" onClick={() => { setQ(""); setOnly(false); }}>Show all</button></p>}
      <button type="button" className="dl-btn dark" style={{ marginTop: 12 }} onClick={onApply}>Apply</button>
    </fieldset>);
}

const TABS: [Tab, string][] = [["structure", "Market structure"], ["breadth", "Basket and breadth analysis"], ["history", "History"]];

export default function MarketStructurePage() {
  const theTab = () => TABS.find(([k]) => k === readParam("market_tab"))?.[0];
  const [tab, putTab] = useKept<Tab>("ms:tab", () => theTab() ?? "structure");
  const go = (t: Tab) => { if (t !== tab) pushView({ market_tab: t === "structure" ? null : t }); putTab(t); };
  useEffect(() => { if (theTab()) putTab(theTab()!); else writeParams({ market_tab: tab === "structure" ? null : tab }); return onReturn(() => { if (readParam("section") === "market") putTab(theTab() ?? "structure"); }); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  const [level, setLevel] = useKept<Level>("ms:level", "standard");
  const [benchmark, setBenchmark] = useKept("ms:benchmark", "Nifty 50");
  const [timeframe, setTimeframe] = useKept("ms:tf", "1D");
  const [period, setPeriod] = useKept("ms:period", "1M");
  const [view, setView] = useKept<string>("ms:view", "quadrant");
  const [groups, setGroups] = useKept("ms:groups", "SECTOR");
  const [hidden, setHidden] = useKept<string[]>("ms:hidden", []);
  const [follow, setFollow] = useKept<string | null>("ms:follow", null);
  // what was asked stands with every answer, so one benchmark's or timeframe's figures are never shown under another's name
  const [overviewGot, setOverview] = useState<{ benchmark: string; o: MarketOverview } | null>(null);
  const [rotationGot, setRotation] = useState<{ benchmark: string; timeframe: string; period: string; r: MarketRotation } | null>(null);
  const [picked, setPicked] = useDetail<string>("ms:index", (x) => x);
  const [why, setWhy] = useState(false);
  const [marked, setMarked] = useState<string | null>(null);
  const [book, setBook] = useState<string | null>(null);
  const [method, setMethod] = useState(false);
  const [version, setVersion] = useState(0);
  const screens = useLiveTick("screens");
  const [error, setError] = useState("");
  const [universe, setUniverse] = useState<Universe>([]);
  const overview = overviewGot?.benchmark === benchmark ? overviewGot.o : null;
  useEffect(() => { let off = false; api.marketOverview(benchmark).then((o) => { if (!off) { setOverview({ benchmark, o }); setError(""); } }).catch((e: Error) => { if (!off) setError(e.message); }); return () => { off = true; }; }, [benchmark, version, screens]);
  useEffect(() => { let off = false; api.marketRotation(benchmark, timeframe, period).then((r) => { if (!off) setRotation({ benchmark, timeframe, period, r }); }).catch((e: Error) => { if (!off) setError(e.message); }); return () => { off = true; }; }, [benchmark, timeframe, period, version, screens]);
  useEffect(() => {
    if (!overview?.recalculating) return;
    let off = false;
    const t = setInterval(() => api.marketOverview(benchmark).then((o) => { if (off) return; setOverview({ benchmark, o }); if (!o.recalculating) setVersion((v) => v + 1); }).catch(() => undefined), 3000);
    return () => { off = true; clearInterval(t); };
  }, [overview?.recalculating, benchmark]);
  useEffect(() => { if (method) api.marketUniverse().then(setUniverse).catch(() => undefined); }, [method]);
  const rebuild = useCallback(() => { setMethod(false); api.rebuildMarket().then(() => setVersion((v) => v + 1)).catch((e: Error) => setError(e.message)); }, []);
  const inGroup = useCallback((r: MarketRow) => (groups === "ALL" ? true : groups === "SECTOR" ? r.group === "SECTOR" || r.group === "THEME" : r.group === "BROAD" || r.group === "SIZE"), [groups]);
  const right = rotationGot && rotationGot.benchmark === benchmark && rotationGot.timeframe === timeframe && rotationGot.period === period;
  const rotation = right ? rotationGot.r : null;
  const all = useMemo(() => rotation?.indices ?? [], [rotation]);
  const shown = useMemo(() => all.filter((r) => inGroup(r) && !hidden.includes(r.quadrant)), [all, hidden, inGroup]);
  const followed = shown.some((r) => r.index_name === follow) ? follow : null;      // an index that left the basket, or is hidden, is not followed
  const close = useCallback(() => setPicked(null), [setPicked]);
  useKeepScroll("market", tab === "structure" ? !!overview && !!rotation : false);
  useExplain(picked || tab !== "structure" ? null : "ms.structure", overview?.as_of && rotation ? { benchmark, timeframe, group: groups } : null);
  const o = overview, b = o?.breadth, ago = o?.breadth_week_ago, guide = GUIDE[tab][level], detailed = level === "detailed";
  const of = (label: string) => all.filter((r) => r.opportunity === label);
  const lists: [string, string, MarketRow[], string?][] = [
    ["ms-leaders", "Current leaders", of("Leading")], ["ms-emerging", "Emerging (improving)", [...of("Emerging Leader"), ...of("Improving")]], ["ms-breakouts", "Fresh breakouts", all.filter((r) => r.price_state === "Breakout")],
    ["ms-weakening", "Weakening leaders", all.filter((r) => r.weakening), "Still ahead of the benchmark but losing momentum, and leaders that have recovered within 10 days."],
    ["ms-consolidating", "Consolidating", of("Consolidating")], ["ms-lagging", "Lagging", [...of("Lagging"), ...of("Avoid / Underperforming")]],
  ];
  const week = (v: number | null | undefined) => (ago && v != null ? `${v.toFixed(1)}% a week ago` : undefined), share = (v: number | null) => (v == null ? "—" : `${v.toFixed(1)}%`);
  const ranking = all.filter(inGroup), group = GROUPS.find(([k]) => k === groups)![1].toLowerCase();
  const parts: [string, string][] = [["ms-condition", "Condition"], ["ms-rotation", "Rotation"], ...lists.filter(([, , r]) => r.length).map(([id, t, r]): [string, string] => [id, `${t} ${r.length}`]), ["ms-together", "Sector and stock"]];
  return (
    <>
      {picked && <MarketIndexDetail name={picked} benchmark={benchmark} onBack={close} />}
      {book !== null && <MarketGuide onClose={() => setBook(null)} at={book || undefined} />}
      {method && <SettingsPanel title="Method" note="Saving rebuilds the whole history in about 15 seconds." load={() => api.marketSettings().then((r) => r.settings)} save={api.saveMarketSettings} onClose={() => setMethod(false)} onSaved={rebuild}>
        <Basket rows={universe} onApply={rebuild} onSet={(u) => api.saveMarketUniverse(u.index_name, !u.enabled).then(() => setUniverse((all) => all.map((x) => (x.index_name === u.index_name ? { ...x, enabled: !x.enabled } : x)))).catch((e: Error) => setError(e.message))} />
      </SettingsPanel>}
      <Slot name="top">{o?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Prices to {o.as_of}</span>}</Slot>
      <Slot name="tabs">
        <Segmented label="Market structure" value={tab} onChange={(t) => go(t as Tab)} options={TABS.map(([id, label]) => ({ id, label }))} />
        <Button className="tall" onClick={() => setBook("")}><CircleHelp size={15} /> How to read this</Button>
        <Button className="tall" pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={15} /> Method</Button>
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>The market before the stock: its condition, which sectors lead, how many stocks take part, and how leadership has behaved. Context only: it feeds no score.</p></Slot>
      <Slot name="right" label="Decision guide">
        <Card title="Decision guide" right={<select className="dl-field" aria-label="Explanation level" value={level} onChange={(e) => setLevel(e.target.value as Level)}><option value="simple">Simple view</option><option value="standard">Standard view</option><option value="detailed">Detailed view</option></select>}>
          <dl className="ms-guide">{(["Goal", "Evidence", "Limit"] as const).map((h, i) => <div key={h}><dt>{h}</dt><dd>{guide[i]}</dd></div>)}</dl>
          <p className="dl-note"><b>Observed</b> is source data. <b>Calculated</b> is a rule or score. <b>Candidate</b> needs your judgement. Prices to {o?.as_of ?? "—"}.</p>
          {tab === "structure" && <p className="dl-note">The Detailed view adds the reason for each reading to the ranking tables.</p>}
        </Card>
      </Slot>

      <div className="da-bar ms-context">
        <div className="da-pick"><span className="mut">Market</span><div className="dl-seg dl-seg-card blue" role="group" aria-label="Market"><button aria-pressed="true">India</button><button disabled title="No US data is stored yet">US</button></div></div>
        {tab !== "breadth" && <Pick label="Benchmark" value={benchmark} options={[["Nifty 50", "Nifty 50"], ["Nifty 500", "Nifty 500"]]} onChange={setBenchmark} />}
      </div>
      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
      {o?.recalculating && <p className="dl-note r" style={{ gap: 6 }}><RefreshCw size={12} className="animate-spin" /> Rebuilding…{o.as_of ? ` The figures below are still those of ${o.as_of}.` : ""}</p>}
      {tab === "breadth" && <Breadth />}
      {tab === "history" && <History benchmark={benchmark} />}
      {tab === "structure" && <>
        <GuideNav label="Parts of this page" parts={parts} />
        {!o && !error && <Wait />}
        {o?.condition && <Card id="ms-condition" className="ms-condition">
          <div className="top">
            <div className="is"><span className="mut">Market condition</span><h2><Condition name={o.condition} /></h2><p className="mut">{o.condition_since && <span>Since {o.condition_since} · </span>}<span>prices to {o.as_of}</span></p></div>
            <div className={`why${why ? " all" : ""}`}><p><b>{o.decided_by ? `Because ${o.decided_by}.` : "What it was read from"}</b></p>{o.reasons.map((r) => <p key={r}>{r}</p>)}{o.reasons.length > 0 && <button className="dl-link da-all" aria-expanded={why} onClick={() => setWhy(!why)}>{why ? "Show less" : "Show the figures behind it"}</button>}</div>
          </div>
          {b && <StatStrip label="Breadth, all stocks" stats={[
            { id: "ad", label: "Advance / decline", value: b.ad_ratio == null ? "—" : b.ad_ratio.toFixed(2), sub: `${b.advances} up, ${b.declines} down` }, { id: "20", label: "Above 20-day", value: share(b.above_20), sub: week(ago?.above_20) }, { id: "50", label: "Above 50-day", value: share(b.above_50), sub: week(ago?.above_50) },
            { id: "150", label: "Above 150-day", value: share(b.above_150), sub: week(ago?.above_150) }, { id: "200", label: "Above 200-day", value: share(b.above_200), sub: week(ago?.above_200) }, { id: "nh", label: "New highs", value: String(b.new_highs) }, { id: "nl", label: "New lows", value: String(b.new_lows) }, { id: "n", label: "Stocks read", value: b.stocks.toLocaleString("en-IN") }]} />}
          <div className="ms-broad">{o.indices.map((r) => <button key={r.index_name} onClick={() => setPicked(r.index_name)}><b>{r.label}</b><span>{r.price_state ?? "—"}</span><span className="mut">1M {signed(r.abs_1m)} · 3M {signed(r.abs_3m)}</span></button>)}</div>
        </Card>}
        <section className="dl-card ms-rotation" id="ms-rotation" aria-label="Sector Rotation">
          <div className="t">Sector Rotation</div>
          <p className="dl-note">Relative strength against {benchmark}. Daily readings are short-window and change often: Weekly is steadier. <button className="dl-link" onClick={() => setBook("Relative strength")}>What RS-Ratio and RS-Momentum are</button> · <button className="dl-link" onClick={() => setBook("Quadrants")}>The four quadrants</button></p>
          <div className="da-bar ms-controls">
            <Pick label="View" value={view} options={[["quadrant", "Quadrant"], ["heatmap", "Heatmap"]]} onChange={setView} />
            <Pick label="Bars" value={timeframe} options={TFS} onChange={setTimeframe} />
            <Pick label="Trail" value={period} options={["1M", "3M", "6M", "12M"].map((k) => [k, k])} onChange={setPeriod} />
            <Pick label="Show" value={groups} options={GROUPS} onChange={setGroups} />
            <label className="da-pick"><span className="mut">Follow</span><select className="dl-field" aria-label="Follow one index" value={followed ?? ""} onChange={(e) => setFollow(e.target.value || null)}><option value="">All of them</option>{[...shown].filter((r) => r.quadrant !== "BENCHMARK").sort((x, y) => x.label.localeCompare(y.label)).map((r) => <option key={r.index_name} value={r.index_name}>{r.label}</option>)}</select></label>
          </div>
          <div className="ms-key pick" role="group" aria-label="Quadrants shown">{Q4.map((q) => <button key={q} aria-pressed={!hidden.includes(q)} title={hidden.includes(q) ? `Show ${QUADRANT[q].label}` : `Hide ${QUADRANT[q].label}`} onClick={() => setHidden(hidden.includes(q) ? hidden.filter((x) => x !== q) : [...hidden, q])}><Quad q={q} /></button>)}
            {followed && <button className="on" onClick={() => setFollow(null)} title="Show every trail again">Following {all.find((r) => r.index_name === followed)?.label} <span aria-hidden>✕</span></button>}</div>
          {!rotation ? (!error && <div className="tr-none" aria-busy="true" style={{ minHeight: 420 }}><span className="mut">Loading {TFS.find(([k]) => k === timeframe)![1].toLowerCase()} readings…</span></div>) : <>
          <p className="ms-basket">{shown.length} of {all.length} indices in the basket: {group}{hidden.length ? `, without ${hidden.map((q) => QUADRANT[q].label.toLowerCase()).join(" and ")}` : ""}. {TFS.find(([k]) => k === timeframe)![1]} bars, {period} trail, against {benchmark}{rotation.as_of ? `, to ${rotation.as_of}` : ""}.</p>
          <div className="ms-plan">
            {!shown.length ? <div className="tr-none"><b>Nothing to draw.</b><span>{all.length ? "Every quadrant that has an index here is hidden, or this group has none." : "No index has enough stored history for these bars."}</span>{hidden.length > 0 && <button className="dl-link" onClick={() => setHidden([])}>Show every quadrant</button>}</div>
              : view === "quadrant" ? <RotationChart indices={shown} picked={marked} followed={followed} onPick={setPicked} /> : <Heatmap rows={shown} followed={followed} onFollow={setFollow} onPick={setPicked} />}
            <div className="ms-ranks"><h3>Full ranking</h3><p className="dl-note">Click a name to see its stocks.</p>
              <ol>{ranking.map((r) => <li key={r.index_name} aria-current={followed === r.index_name || undefined} onPointerEnter={(e) => { if (e.pointerType !== "touch") setMarked(r.index_name); }} onPointerLeave={() => setMarked(null)}>
                <Follow r={r} on={followed === r.index_name} onFollow={setFollow} /><button data-row={r.index_name} onClick={() => setPicked(r.index_name)}><span className="mut">{r.rank ?? "—"}</span><span>{r.label}</span><Quad q={r.quadrant} /></button></li>)}</ol></div>
          </div></>}
        </section>
        {lists.map(([id, title, rows, note]) => <RankTable key={id} id={id} title={title} note={note} rows={rows} detailed={detailed} followed={followed} onFollow={setFollow} onPick={setPicked} />)}
        <Research />
      </>}
    </>
  );
}
