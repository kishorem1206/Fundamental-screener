// Stocks under a falling resistance line, before the breakout. An independent screen:
// nothing here reads into or feeds another score.
import { openChart } from "../../shared/components/ChartLink";
import { StockGlance } from "../../shared/components/StockGlance";
import { useCallback, useEffect, useState } from "react";
import { Check, CircleHelp, Download, RefreshCw, SlidersHorizontal, X } from "lucide-react";
import { api } from "../../api";
import TrendlineChart, { type LifeLine, type TrendlineStock } from "./TrendlineChart";
import TrendlineGuide from "./TrendlineGuide";
import TrendlineEvidence from "./TrendlineEvidence";
import SettingsPanel from "../../shared/components/SettingsPanel";
import { TRENDLINE_STATUS as STATUS } from "../../shared/lib/trendlineStatus";
import { QUADRANT, marketTitle, type MarketBrief } from "../../shared/lib/marketStatus";
import { useLiveTick } from "../../shared/hooks/useLive";
import { Slot } from "../../daylight/AppFrame";
import { Bar, Button, Card, ColumnsPicker, Pager, ScoreCell, Segmented, StatStrip, Tag } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";
import { Beside } from "../../insights/Explain";
import { useExplain } from "../../insights/useExplain";
import { Applied, setOnes, SortTh, StockCell } from "../../daylight/ListParts";
import { StockView } from "../../daylight/StockView";
import { TableScroll } from "../../daylight/TableScroll";
import { rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../app/pageState";

export interface TrendlineRow { stock_id: string; symbol: string; company_name: string; sector: string | null; close: number; resistance: number; distance_pct: number; touches: number; quality: number; volume_ratio: number | null;
  dry_up: number | null; dried_up: boolean; accumulation: number | null; accumulating: boolean; improving: boolean; contraction: number | null; tightening: boolean; vcp: boolean; rsi: number | null; rs: number | null; pressure: number | null;
  status: string; proximity: string; stage: number | null; sub_stage: string | null; newly_near: boolean; market: MarketBrief | null }
export interface TrendlineOverview { total: number; statuses: Record<string, number>; improving: number; newly_near: number; as_of: string | null; sectors: string[]; recalculating: boolean }

const PAGE = 100;
const money = (v: number | null) => (v === null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 2 }));
const whole = (v: number | null) => (v === null ? "—" : v.toFixed(0));
type SortKey = "symbol" | "company_name" | "sector" | "close" | "resistance" | "distance_pct" | "touches" | "quality" | "volume_ratio" | "dry_up" | "accumulation" | "contraction" | "rsi" | "rs" | "pressure";

const LINE_STATE: Record<string, { label: string; color: string }> = {
  ACTIVE: { label: "Active", color: "var(--stage-2)" }, APPROACHING: { label: "Approaching", color: "var(--stage-3)" }, CANDIDATE: { label: "Candidate", color: "var(--accent-sky)" },
  BROKEN: { label: "Broken", color: "var(--stage-none)" }, RETIRED: { label: "Retired", color: "var(--stage-none)" }, SUPERSEDED: { label: "Superseded", color: "var(--stage-none)" },
};

// The stock's sequence of lines, one row a number, oldest first, so the chart explains itself.
function Lifecycle({ lines }: { lines: LifeLine[] }) {
  const [all, setAll] = useState(false);
  const rows = lines.filter((l) => l.lead), shown = all ? rows : rows.slice(-6);
  const money = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  return (
    <section className="dl-tbl" aria-label="Trendline lifecycle">
      <div className="head"><div><div className="ttl">Trendline lifecycle</div><div className="dl-note">Oldest first. A line ends before the next one takes over.</div></div>
        {rows.length > 6 && <Button variant="panel" pressed={all} onClick={() => setAll(!all)}>{all ? "Latest 6" : `All ${rows.length}`}</Button>}</div>
      <TableScroll label="Trendline lifecycle"><table>
        <thead><tr>{["Trendline", "Status", "Resistance", "From high to high", "Drawn on", "Touches", "Ended", "What happened"].map((h, i) => <th key={h} className={i ? h === "Touches" ? "dl-r" : "" : "dl-id"}>{h}</th>)}</tr></thead>
        <tbody>
          {shown.map((l) => {
            const live = l.state === "ACTIVE" || l.state === "APPROACHING", state = LINE_STATE[l.state], moved = lines.filter((x) => x.number === l.number).length - 1;
            const notes = [l.reason ? `${l.reason}.` : null, l.state === "CANDIDATE" && !l.confirmed ? "Price has not yet fallen far enough from its last high." : null, moved ? `Re-drawn ${moved} time${moved > 1 ? "s" : ""} as new highs formed.` : null, l.pokes ? `${l.pokes} intraday poke${l.pokes > 1 ? "s" : ""} above it, no close.` : null, l.next_number ? `Trendline ${l.next_number} took over.` : null].filter(Boolean);
            return <tr key={l.number} className={live ? "tl-live" : ""}>
              <td className="dl-id"><b>{l.number}</b></td>
              <td style={{ whiteSpace: "nowrap" }}><i className="st-dot" style={{ background: state.color }} />{state.label}</td>
              <td style={{ whiteSpace: "nowrap" }}>{l.ended_on ? "Historical" : `${money(l.resistance)}${l.distance_pct != null ? ` (${l.distance_pct >= 0 ? "" : "+"}${Math.abs(l.distance_pct).toFixed(1)}%)` : ""}`}</td>
              <td style={{ whiteSpace: "nowrap" }}>{money(l.start_price)} → {money(l.second_price)}</td>
              <td style={{ whiteSpace: "nowrap" }} className="mut">{l.start_date} → {l.second_date}</td>
              <td className="dl-r">{l.touches.length}</td>
              <td style={{ whiteSpace: "nowrap" }}>{l.ended_on ?? "—"}</td>
              <td className="tl-what">{notes.join(" ") || "—"}</td>
            </tr>;
          })}
        </tbody>
      </table></TableScroll>
    </section>
  );
}

function Detail({ row, onBack, timeframe: first, onGuide, covered }: { row: TrendlineRow; onBack: () => void; timeframe: string; onGuide: (part: string) => void; covered: boolean }) {
  const [timeframe, setTimeframe] = useState(first);
  const [got, setData] = useState<TrendlineStock | null>(null);
  const [error, setError] = useState("");
  const [wide, setWide] = useState(false);
  const load = useCallback(() => api.trendlineStock(row.stock_id, timeframe).then((d) => { setData(d); setError(""); }).catch((e: Error) => setError(e.message)), [row.stock_id, timeframe]);
  useEffect(() => { setData(null); load(); }, [load]);
  const prices = useLiveTick("prices");
  useEffect(() => { if (prices) load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [prices]);
  const data = got?.timeframe === timeframe ? got : null;      // a late answer for the other timeframe is never shown under this one's name
  const r = data?.reading, daily = timeframe === "1D";
  useExplain("tl.stock", data ? { stock_id: row.stock_id, timeframe } : null);
  const checks: [string, boolean][] = r ? [["Rose 20% or more first", (r.prior_advance_pct ?? 0) >= 20], ["Within 5% of the line", r.distance_pct >= 0 && r.distance_pct <= 5], ["Two or more touches", r.touches >= 2], ["Tightening", r.tightening], ["Volume dried up", r.dried_up], ["Accumulating", r.accumulating]] : [];
  const vcp = r?.detail.vcp;
  const PARTS: [string, string][] = [["quality", "Line quality"], ["proximity", "Closeness"], ["dry_up", "Volume dry-up"], ["accumulation", "Accumulation"], ["contraction", "Tightening"], ["relative_strength", "Relative strength"]];
  const says = r && [
    <Card key="why" title="Why this reading">{r.detail.why.map((w, i) => <p key={i} className="tl-why">{w}</p>)}</Card>,
    <Card key="needs" title="Pre-Breakout needs all of these" right={<button className="dl-link" onClick={() => onGuide("The statuses")}>What each status means</button>}>
      {checks.map(([name, ok]) => <div key={name} className="su-line"><span className="m" role="img" aria-label={ok ? "met" : "not met"} style={{ color: ok ? "var(--up-t)" : "var(--muted)" }}>{ok ? <Check size={14} /> : <X size={14} />}</span><span className={ok ? "" : "mut"}>{name}</span></div>)}
      {vcp && vcp.depths.length > 1 && <p className="dl-note" style={{ marginTop: 8 }}>{vcp.found ? "VCP-like" : "Pullbacks"}: {vcp.depths.map((d) => `${d.toFixed(0)}%`).join(", then ")}{vcp.found && vcp.quieter ? ", on quieter volume" : ""}.</p>}
    </Card>];
  return (
    <StockView symbol={row.symbol} of={row.company_name} onClose={onBack} covered={covered} tag={r && <Tag><i className="st-dot" style={{ background: STATUS[r.status].color }} />{STATUS[r.status].label}</Tag>}
      sub={<>{row.sector ? `${row.sector} · ` : ""}{daily ? "daily" : "weekly"} candles{r ? ` to ${r.as_of}` : ""}</>}
      actions={<><Segmented label="Line timeframe" value={timeframe} onChange={setTimeframe} options={[{ id: "1W", label: "Weekly" }, { id: "1D", label: "Daily" }]} />
        <button className="dl-btn" onClick={() => openChart(row.symbol, row.stock_id)}>Open in chart</button></>}>
      {error && <p className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</p>}
      {!data && !error && <p className="dl-card dl-note">Loading…</p>}
      {data && !r && <p className="dl-card dl-note">No falling line on {daily ? "daily" : "weekly"} candles right now.</p>}
      {r && <StatStrip label="This reading" stats={[
        { id: "pressure", label: "Pressure", value: whole(r.pressure) }, { id: "quality", label: "Line quality", value: whole(r.quality) },
        { id: "line", label: "Resistance", value: money(r.resistance), sub: r.distance_pct >= 0 ? `${r.distance_pct.toFixed(1)}% above price` : `${(-r.distance_pct).toFixed(1)}% below price` },
        ...(r.stage ? [{ id: "stage", label: "Stage", value: r.sub_stage ?? `Stage ${r.stage}` }] : [])]} />}
      {data && <div className={says && !wide ? "tr-cols" : "tr-one"}>
        <Beside><Card title={daily ? "Daily lines" : "Weekly lines"} right={<span className="r" style={{ gap: 12 }}><button className="dl-link" onClick={() => onGuide("Reading the chart")}>Reading the chart</button>
          {says && <Button className="tl-wide" variant="panel" pressed={wide} onClick={() => setWide(!wide)}>{wide ? "Smaller chart" : "Larger chart"}</Button>}</span>}>
          <TrendlineChart data={data} stockId={row.stock_id} onChanged={load} tall={wide} /></Card></Beside>
        {says && <div className="side">{says}</div>}
      </div>}
      {data && data.lifecycle.length > 0 && <Lifecycle lines={data.lifecycle} />}
      {r && <Card title="How the Pressure Score is made">
        <div className="tl-parts">
          {PARTS.map(([key, name]) => { const v = r.detail.pressure_parts[key]; return <div key={key}><div className="mut">{name}</div><b>{whole(v)}</b><Bar pct={v ?? 0} /></div>; })}
        </div>
      </Card>}
      <Card><StockGlance stockId={row.stock_id} hide={["trendlines"]} /></Card>
    </StockView>
  );
}

export default function TrendlinePage({ initialStock = null }: { initialStock?: { stock_id: string; symbol: string; company_name: string; sector: string | null } | null } = {}) {
  const [timeframe, setTimeframe] = useKept("tl:tf", "1W");
  const [nifty, setNifty] = useKept("tl:nifty", false);
  const [overview, setOverview] = useState<TrendlineOverview | null>(null);
  const [rows, setRows] = useState<{ total: number; results: TrendlineRow[] } | null>(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useKept("tl:status", "ACTIVE");
  const [search, setSearch] = useKept("tl:search", "");
  const [sector, setSector] = useKept("tl:sector", "");
  const [stages, setStages] = useKept("tl:stages", "");
  const [rotation, setRotation] = useKept("tl:rotation", "");
  const [minQuality, setMinQuality] = useKept("tl:minQuality", "");
  const [minTouches, setMinTouches] = useKept("tl:minTouches", "");
  const [flags, setFlags] = useKept("tl:flags", { dried_up: false, accumulating: false, tightening: false, vcp: false });
  const [sortBy, setSortBy] = useKept<SortKey>("tl:sort", "pressure");
  const [order, setOrder] = useKept<"desc" | "asc">("tl:order", "desc");
  const [page, setPage] = useKept("tl:page", 0);
  // the detail reads only the stock's id, symbol, name and sector, so a stock opened from elsewhere needs no list row
  const [picked, setPicked] = useDetail<TrendlineRow>("trendline", (x) => x.stock_id, initialStock as TrendlineRow | null);
  const [guide, setGuide] = useState<string | null>(null);      // the part of the guide it opens at; "" is its start
  const [method, setMethod] = useState(false);
  const [evidence, setEvidence] = useKept("tl:evidence", false);
  const [version, setVersion] = useState(0);
  const [cols, setCols] = useKept<string[]>("tl:cols", () => (window.innerWidth > 1900 ? ["rotation"] : []));
  const screens = useLiveTick("screens");

  const scope: Record<string, string> = { timeframe };
  if (nifty) scope.nifty_500 = "true";
  useEffect(() => { let off = false; api.trendlineOverview(scope).then((x) => { if (!off) setOverview(x); }).catch((e: Error) => { if (!off) setError(e.message); }); return () => { off = true; }; /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [timeframe, nifty, version, screens]);
  useEffect(() => {
    if (!overview?.recalculating) return;
    const t = setInterval(() => api.trendlineOverview({ timeframe }).then((o) => { if (!o.recalculating) setVersion((v) => v + 1); setOverview(o); }).catch(() => undefined), 4000);
    return () => clearInterval(t);
  }, [overview?.recalculating, timeframe]);
  useChanged(() => setPage(0), [timeframe, nifty, status, search, sector, stages, rotation, minQuality, minTouches, flags, sortBy, order]);
  useChanged(() => setRows(null), [timeframe]);      // the other timeframe's rows never stand under this one's name
  useKeepScroll("tl", !!rows);
  const close = useCallback(() => setPicked(null), [setPicked]);
  const filters: Record<string, string> = { ...scope, status, sort_by: sortBy, order };
  if (search.trim()) filters.q = search.trim();
  if (sector) filters.sector = sector;
  if (stages) filters.stages = stages;
  if (rotation) filters.rotation = rotation;
  if (minQuality) filters.min_quality = minQuality;
  if (minTouches) filters.min_touches = minTouches;
  Object.entries(flags).forEach(([k, v]) => { if (v) filters[k] = "true"; });
  useEffect(() => {
    const params = { ...filters, limit: String(PAGE), offset: String(page * PAGE) };
    let off = false;       // an answer to an earlier question is left alone
    const t = setTimeout(() => { api.trendlineScores(params).then((r) => { if (!off) { setRows(r); setError(""); } }).catch((e: Error) => { if (!off) setError(e.message); }); }, 200);
    return () => { off = true; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timeframe, nifty, status, search, sector, stages, rotation, minQuality, minTouches, flags, sortBy, order, page, version, screens]);

  useExplain(picked ? null : "tl.list", rows && { timeframe, status, nifty_500: nifty, ...flags, stages, q: search.trim() || null, sector: sector || null, rotation: rotation || null, min_quality: Number(minQuality), min_touches: Number(minTouches) });

  const o = overview;
  const count = (k: string) => o?.statuses[k] ?? 0;
  const tiles: [string, number | undefined, string, () => void][] = [
    ["Lines found", o?.total, "every stock with a valid line", () => setStatus("ALL")], ["Developing", o ? count("DEVELOPING") : undefined, "within 8% of the line", () => setStatus("DEVELOPING")],
    ["Pre-Breakout", o ? count("PRE_BREAKOUT") : undefined, "every condition met", () => setStatus("PRE_BREAKOUT")], ["Breakouts confirmed", o ? count("CONFIRMED") : undefined, "close above, on volume", () => setStatus("CONFIRMED")],
    ["Accumulation improving", o?.improving, "among active setups", () => setStatus("ACTIVE")], ["Newly near the line", o?.newly_near, "moved within 5% lately", () => setStatus("ACTIVE")], ["Failed breakouts", o ? count("FAILED") : undefined, "closed back under", () => setStatus("FAILED")],
  ];
  const TILE_STATUS: Record<string, string> = { "Lines found": "ALL", Developing: "DEVELOPING", "Pre-Breakout": "PRE_BREAKOUT", "Breakouts confirmed": "CONFIRMED", "Failed breakouts": "FAILED" };
  const tileOn = Object.entries(TILE_STATUS).find(([, v]) => v === status)?.[0] ?? null;
  const sort = (k: SortKey) => { if (sortBy === k) setOrder((v) => (v === "desc" ? "asc" : "desc")); else { setSortBy(k); setOrder(k === "distance_pct" ? "asc" : "desc"); } };
  const head = (k: SortKey, label: string, title?: string, left = false) => <SortTh key={k} k={k} title={title} right={!left} id={k === "symbol"} sort={{ key: sortBy, dir: order === "asc" ? 1 : -1 }} onSort={sort}>{label}</SortTh>;
  const flag = (k: keyof typeof flags, label: string) => <button key={k} className="dl-toggle" aria-pressed={flags[k]} onClick={() => setFlags({ ...flags, [k]: !flags[k] })}>{label}</button>;
  const day = (t?: string | null) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  const clear = () => { setNifty(false); setSector(""); setStages(""); setRotation(""); setMinQuality(""); setMinTouches(""); setFlags({ dried_up: false, accumulating: false, tightening: false, vcp: false }); };
  const TRAITS: [keyof typeof flags, string][] = [["tightening", "Tightening"], ["dried_up", "Dried up"], ["accumulating", "Accumulating"], ["vcp", "VCP"]];
  const set = setOnes([
    ["nifty", nifty, "Nifty 500", () => setNifty(false)], ["sector", sector, sector, () => setSector("")], ["stages", stages, stages === "12" ? "Stage 1 or 2" : `Stage ${stages}`, () => setStages("")],
    ["rotation", rotation, rotation && `Sector ${QUADRANT[rotation].label.toLowerCase()}`, () => setRotation("")], ["quality", minQuality, `Quality ${minQuality}+`, () => setMinQuality("")], ["touches", minTouches, `${minTouches}+ touches`, () => setMinTouches("")],
    ...TRAITS.map(([k, l]): [string, unknown, string, () => void] => [k, flags[k], l, () => setFlags({ ...flags, [k]: false })]), ["search", search.trim(), `“${search.trim()}”`, () => setSearch("")],
  ]);
  const clearAll = () => { clear(); setSearch(""); };
  const showRot = cols.includes("rotation");

  return (
    <>
      {picked && <Detail key={picked.stock_id} row={picked} timeframe={timeframe} onBack={close} onGuide={setGuide} covered={guide !== null} />}
      {guide !== null && <TrendlineGuide onClose={() => setGuide(null)} at={guide || undefined} />}
      <Slot name="top">{o?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Prices to {day(o.as_of)}</span>}</Slot>
      <Slot name="tabs">
        <Segmented label="Status" value={status} onChange={setStatus}
                   options={[["ACTIVE", "Active setups"], ["PRE_BREAKOUT", "Pre-Breakout"], ["DEVELOPING", "Developing"], ["BREAKING_OUT", "Breaking Out"], ["CONFIRMED", "Confirmed"], ["FAILED", "Failed"], ["EARLY", "Early Formation"], ["ALL", "All lines"]].map(([id, label]) => ({ id, label }))} />
        <Button className="tall" onClick={() => setGuide("")}><CircleHelp size={15} /> How to read this</Button>
        <Button className="tall" pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={15} /> Method</Button>
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Tightening under resistance, with selling drying up, before the breakout. The score shows how good a setup looks,
        not the chance it breaks out. So far, setups have not clearly beaten an ordinary stock: see Does it work?</p></Slot>
      <Slot name="right" label="Results and filters" count={set.length}>
        <Card hero>
          <div className="mut" style={{ fontSize: 12 }}>Does it work?</div>
          <div style={{ fontSize: 19, fontWeight: 600, margin: "2px 0 8px", lineHeight: 1.3 }}>Not clearly better than an ordinary stock, so far</div>
          <div className="mut" style={{ fontSize: 12, lineHeight: 1.45 }}>The pressure score ranks how good a setup looks, not the chance it breaks out. Read the test before leaning on it.</div>
          <button className="dl-toggle" aria-pressed={evidence} style={{ marginTop: 12, background: "var(--hero-track)", color: "var(--hero-text)" }} onClick={() => setEvidence(!evidence)}>
            {evidence ? "Hide the results" : "See the results ›"}</button>
        </Card>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={clear}>Clear</button>}>
          <div style={{ display: "grid", gap: 8 }}>
            <select className="dl-field" aria-label="Stocks" value={nifty ? "500" : ""} onChange={(e) => setNifty(e.target.value === "500")}><option value="">All stocks</option><option value="500">Nifty 500</option></select>
            <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}><option value="">All sectors</option>{o?.sectors.map((x) => <option key={x}>{x}</option>)}</select>
            <select className="dl-field" aria-label="Stage" value={stages} onChange={(e) => setStages(e.target.value)}><option value="">Any stage</option><option value="2">Stage 2</option><option value="12">Stage 1 or 2</option><option value="1">Stage 1</option></select>
            <select className="dl-field" aria-label="Sector rotation" title="From the Market Structure page. It changes no score." value={rotation} onChange={(e) => setRotation(e.target.value)}><option value="">Any sector rotation</option>{["LEADING", "IMPROVING", "WEAKENING", "LAGGING"].map((q) => <option key={q} value={q}>Sector {QUADRANT[q].label.toLowerCase()}</option>)}</select>
            <select className="dl-field" aria-label="Line quality" value={minQuality} onChange={(e) => setMinQuality(e.target.value)}><option value="">Any quality</option>{[60, 70, 80, 90].map((v) => <option key={v} value={v}>Quality {v}+</option>)}</select>
            <select className="dl-field" aria-label="Touches" value={minTouches} onChange={(e) => setMinTouches(e.target.value)}><option value="">Any touches</option><option value="3">3+ touches</option><option value="4">4+ touches</option></select>
          </div>
          <div className="dl-label">Setup traits</div>
          <div className="dl-chips-wrap">{TRAITS.map(([k, l]) => flag(k, l))}</div>
        </Card>
      </Slot>

      <div className="tl-top"><Segmented blue label="Line timeframe" value={timeframe} onChange={setTimeframe} options={[{ id: "1W", label: "Weekly lines" }, { id: "1D", label: "Daily lines" }]} />
      <p className="tl-says"><b>Not clearly better than an ordinary stock, so far.</b> The Pressure Score ranks how good a setup looks, not the chance it breaks out. <button className="dl-link" aria-expanded={evidence} onClick={() => setEvidence(!evidence)}>{evidence ? "Hide the test" : "Read the test"}</button></p></div>
      {evidence && <TrendlineEvidence timeframe={timeframe} nifty={nifty} />}
      {method && <SettingsPanel title="Method" note="Saving rescans every stock, in under a minute. The evidence table stays as it was until the weekly backtest." load={() => api.trendlineSettings().then((r) => r.settings)}
        save={api.saveTrendlineSettings} onClose={() => setMethod(false)} onSaved={() => { setMethod(false); api.rescanTrendlines().then(() => setVersion((v) => v + 1)).catch((e: Error) => setError(e.message)); }} />}
      {o?.recalculating && <div className="dl-note r" style={{ gap: 6 }}><RefreshCw size={12} className="animate-spin" /> Rescanning every stock…</div>}

      <StatStrip label="Trendline counts" selected={tileOn} onPick={(label) => tiles.find((t) => t[0] === label)?.[3]()}
                 stats={tiles.map(([label, value, note]) => ({ id: label, label, value: value?.toLocaleString("en-IN") ?? "—", sub: note }))} />

      <section className="dl-tbl tight" aria-label="Trendline setups" style={{ flex: "1 0 auto" }}>
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 300px" }}>
            <div className="ttl">{timeframe === "1D" ? "Daily lines" : "Weekly lines"} · {rows ? `${rows.total.toLocaleString("en-IN")} ${rows.total === 1 ? "stock" : "stocks"}. Click one for its chart.` : "Loading…"}</div>
            <div className="dl-note">Tightening under resistance, with selling drying up, before the breakout.</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 210 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search company or symbol" aria-label="Search company or symbol" /></label>
            <ColumnsPicker columns={[{ id: "rotation", label: "Sector rotation" }]} shown={cols} onChange={setCols} />
            <a className="dl-btn panel" href={api.trendlineExportUrl(filters)}><Download size={14} /> CSV</a>
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <Applied items={set} onClear={clearAll} />
        <TableScroll label="Trendline setups">
          <table>
            <thead><tr>
              {head("symbol", "Stock", "Sort by symbol; the footer sorts by company name or sector", true)}
              <th>Status</th>
              {head("pressure", "Pressure", "How good the setup looks, 0 to 100. Not the chance of a breakout.", true)}
              {head("close", "CMP")}{head("resistance", "Resist.", "Resistance: where the line is today")}{head("distance_pct", "To line", "% from price to the line. Negative means above it.")}
              {head("touches", "Touches")}{head("quality", "Quality", "Line quality, 0 to 100")}{head("volume_ratio", "Volume", "Latest bar against the 20-bar average")}
              {head("dry_up", "Dry-up", "Grey pill: volume has dried up")}{head("accumulation", "Accum.", "Grey pill: accumulation is positive")}{head("contraction", "Tight", "Grey pill: price is tightening")}
              {head("rsi", "RSI")}{head("rs", "RS", "Against the Nifty 500")}
              <th>Stage</th>
              {showRot && <th title="From the Market Structure page. Shown only: it changes no score.">Sector</th>}
            </tr></thead>
            <tbody>
              {(rows?.results ?? []).map((r) => {
                const st = STATUS[r.status];
                return (
                <tr key={r.stock_id} {...rowProps(r.stock_id, () => setPicked(r))} style={{ cursor: "pointer" }}>
                  <StockCell sym={r.symbol} name={r.company_name} more={r.sector} />
                  <td><Tag tone={r.status === "PRE_BREAKOUT" || r.status === "BREAKING_OUT" ? "blue" : undefined}><i className="st-dot" style={{ background: st?.color }} />{st?.label ?? r.status}</Tag></td>
                  <td><span className="r" style={{ gap: 8 }}><b style={{ fontWeight: 600, minWidth: 24 }}>{whole(r.pressure)}</b>{r.pressure !== null && <Bar pct={r.pressure} style={{ width: 34, height: 5 }} />}</span></td>
                  <td className="dl-r">{money(r.close)}</td>
                  <td className="dl-r">{money(r.resistance)}</td>
                  <td className="dl-r" style={r.distance_pct <= 0 ? { color: "var(--up-t)" } : undefined}>{r.distance_pct > 0 ? "" : "+"}{(-r.distance_pct).toFixed(1).replace(/^-/, "")}%</td>
                  <td className="dl-r">{r.touches}</td>
                  <td className="dl-r"><ScoreCell value={r.quality} /></td>
                  <td className="dl-r">{r.volume_ratio === null ? "—" : `${r.volume_ratio.toFixed(2)}x`}</td>
                  <td className="dl-r" title={r.dried_up ? "Volume has dried up" : undefined}><span className={`dl-hc ${r.dried_up ? "q4" : "q2"}`}>{whole(r.dry_up)}</span></td>
                  <td className="dl-r" title={r.accumulating ? "Accumulation is positive" : undefined}><span className={`dl-hc ${r.accumulating ? "q4" : "q2"}`}>{whole(r.accumulation)}</span></td>
                  <td className="dl-r" title={r.tightening ? "Price is tightening" : undefined}><span className={`dl-hc ${r.tightening ? "q4" : "q2"}`}>{whole(r.contraction)}</span></td>
                  <td className="dl-r">{whole(r.rsi)}</td>
                  <td className="dl-r" style={{ color: r.rs === null ? undefined : r.rs >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{r.rs === null ? "—" : `${r.rs > 0 ? "+" : ""}${r.rs.toFixed(0)}`}</td>
                  <td className="mut" style={{ whiteSpace: "nowrap" }} title={r.sub_stage ?? undefined}>{r.sub_stage?.replace(" Stage 2", "").replace("Stage 2 ", "") ?? (r.stage ? `Stage ${r.stage}` : "—")}</td>
                  {showRot && <td style={{ whiteSpace: "nowrap" }} title={r.market ? marketTitle(r.market) : "No sector index for this stock"}>{r.market ? QUADRANT[r.market.quadrant].label : <span className="mut">—</span>}</td>}
                </tr>);
              })}
              {rows && rows.results.length === 0 && <tr><td colSpan={17} className="mut"><div className="tr-none">No stocks match. {set.length > 0 && <button className="dl-link" onClick={clearAll}>Clear the filters</button>}</div></td></tr>}
            </tbody>
          </table>
        </TableScroll>
        <div className="foot">
          <span>Sector rotation sits under Columns. The score shows how good a setup looks, not the chance it breaks out. Sort by: <button className="mut" style={{ textDecoration: "underline" }} onClick={() => sort("company_name")}>name</button> · <button className="mut" style={{ textDecoration: "underline" }} onClick={() => sort("sector")}>sector</button>.</span>
          {rows && <span className="r" style={{ gap: 10, whiteSpace: "nowrap" }}>
            {rows.total ? `${(page * PAGE + 1).toLocaleString("en-IN")}–${Math.min((page + 1) * PAGE, rows.total).toLocaleString("en-IN")} of ${rows.total.toLocaleString("en-IN")}` : ""}
            {rows.total > PAGE && <Pager page={page} pages={Math.ceil(rows.total / PAGE)} onPage={setPage} />}</span>}
        </div>
      </section>
    </>
  );
}
