// Stocks under a falling resistance line, before the breakout. An independent screen:
// nothing here reads into or feeds another score.
import { ChartLink } from "../../shared/components/ChartLink";
import { StockGlance } from "../../shared/components/StockGlance";
import { useCallback, useEffect, useState } from "react";
import { ArrowDown, ArrowLeft, ArrowUp, Check, CircleHelp, Download, RefreshCw, SlidersHorizontal, X } from "lucide-react";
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

export interface TrendlineRow { stock_id: string; symbol: string; company_name: string; sector: string | null; close: number; resistance: number; distance_pct: number; touches: number; quality: number; volume_ratio: number | null;
  dry_up: number | null; dried_up: boolean; accumulation: number | null; accumulating: boolean; improving: boolean; contraction: number | null; tightening: boolean; vcp: boolean; rsi: number | null; rs: number | null; pressure: number | null;
  status: string; proximity: string; stage: number | null; sub_stage: string | null; newly_near: boolean; market: MarketBrief | null }
export interface TrendlineOverview { total: number; statuses: Record<string, number>; improving: number; newly_near: number; as_of: string | null; sectors: string[]; recalculating: boolean }

const PAGE = 100;
const money = (v: number | null) => (v === null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 2 }));
const whole = (v: number | null) => (v === null ? "—" : v.toFixed(0));
type SortKey = "symbol" | "company_name" | "sector" | "close" | "resistance" | "distance_pct" | "touches" | "quality" | "volume_ratio" | "dry_up" | "accumulation" | "contraction" | "rsi" | "rs" | "pressure";

function Status({ status }: { status: string }) {
  const s = STATUS[status];
  return <span className="inline-flex items-center gap-1.5 whitespace-nowrap"><span className="w-2.5 h-2.5 rounded-sm" style={{ background: s.color }} /><span className="font-semibold">{s.label}</span></span>;
}

function Scored({ value, flag }: { value: number | null; flag: boolean }) {
  return <span className="inline-flex items-center justify-end gap-1 tabular-nums">{flag && <Check size={12} style={{ color: "var(--stage-2)" }} />}{whole(value)}</span>;
}

const LINE_STATE: Record<string, { label: string; color: string }> = {
  ACTIVE: { label: "Active", color: "var(--stage-2)" }, APPROACHING: { label: "Approaching", color: "var(--stage-3)" }, CANDIDATE: { label: "Candidate", color: "var(--accent-sky)" },
  BROKEN: { label: "Broken", color: "var(--stage-none)" }, RETIRED: { label: "Retired", color: "var(--stage-none)" }, SUPERSEDED: { label: "Superseded", color: "var(--stage-none)" },
};

// The stock's sequence of lines, one row a number, so the chart explains itself.
function Lifecycle({ lines }: { lines: LifeLine[] }) {
  const [all, setAll] = useState(false);
  const rows = lines.filter((l) => l.lead), shown = all ? rows : rows.slice(-6);
  const money = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const cell = "py-1.5 px-2";
  return (
    <div className="card-rich p-5 mb-4">
      <div className="flex items-center justify-between mb-2">
        <p className="eyebrow">Trendline lifecycle</p>
        {rows.length > 6 && <button className="stage-pill" style={{ padding: "2px 10px" }} aria-pressed={all} onClick={() => setAll(!all)}>{all ? "Latest 6" : `All ${rows.length}`}</button>}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead><tr className="text-[11px] text-left" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}>
            {["Trendline", "Status", "Resistance", "From high to high", "Touches", "Ended", "What happened"].map((h) => <th key={h} className={`${cell} font-semibold whitespace-nowrap`}>{h}</th>)}
          </tr></thead>
          <tbody>
            {shown.map((l) => {
              const live = l.state === "ACTIVE" || l.state === "APPROACHING", state = LINE_STATE[l.state], moved = lines.filter((x) => x.number === l.number).length - 1;
              const notes = [l.reason ? `${l.reason}.` : null, l.state === "CANDIDATE" && !l.confirmed ? "Price has not yet fallen far enough from its last high." : null, moved ? `Re-drawn ${moved} time${moved > 1 ? "s" : ""} as new highs formed.` : null, l.pokes ? `${l.pokes} intraday poke${l.pokes > 1 ? "s" : ""} above it, no close.` : null, l.next_number ? `Trendline ${l.next_number} took over.` : null].filter(Boolean);
              return <tr key={l.number} style={{ borderBottom: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}>
                <td className={`${cell} font-semibold`} style={{ color: "var(--text-primary)" }}>{l.number}</td>
                <td className={`${cell} whitespace-nowrap`}><span className="inline-block w-2 h-2 rounded-sm mr-1.5" style={{ background: state.color }} /><span style={{ color: live ? "var(--text-primary)" : undefined, fontWeight: live ? 600 : undefined }}>{state.label}</span></td>
                <td className={`${cell} tabular-nums whitespace-nowrap`} style={{ color: live ? "var(--text-primary)" : undefined }}>{l.ended_on ? "Historical" : `${money(l.resistance)}${l.distance_pct != null ? ` (${l.distance_pct >= 0 ? "" : "+"}${Math.abs(l.distance_pct).toFixed(1)}%)` : ""}`}</td>
                <td className={`${cell} tabular-nums whitespace-nowrap`}>{money(l.start_price)} → {money(l.second_price)}</td>
                <td className={`${cell} tabular-nums`}>{l.touches.length}</td>
                <td className={`${cell} tabular-nums whitespace-nowrap`}>{l.ended_on ?? "—"}</td>
                <td className={cell}>{notes.join(" ") || "—"}</td>
              </tr>;
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Detail({ row, onBack, timeframe: first }: { row: TrendlineRow; onBack: () => void; timeframe: string }) {
  const [timeframe, setTimeframe] = useState(first);
  const [data, setData] = useState<TrendlineStock | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => api.trendlineStock(row.stock_id, timeframe).then(setData).catch((e: Error) => setError(e.message)), [row.stock_id, timeframe]);
  useEffect(() => { setData(null); load(); }, [load]);
  const prices = useLiveTick("prices");
  useEffect(() => { if (prices) load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [prices]);
  const r = data?.reading;
  useExplain("tl.stock", data ? { stock_id: row.stock_id, timeframe } : null);
  const checks: [string, boolean][] = r ? [["Rose 20% or more first", (r.prior_advance_pct ?? 0) >= 20], ["Within 5% of the line", r.distance_pct >= 0 && r.distance_pct <= 5], ["Two or more touches", r.touches >= 2], ["Tightening", r.tightening], ["Volume dried up", r.dried_up], ["Accumulating", r.accumulating]] : [];
  const vcp = r?.detail.vcp;
  const PARTS: [string, string][] = [["quality", "Line quality"], ["proximity", "Closeness"], ["dry_up", "Volume dry-up"], ["accumulation", "Accumulation"], ["contraction", "Tightening"], ["relative_strength", "Relative strength"]];
  return (
    <div className="max-w-[1500px] mx-auto px-4 md:px-10 py-8 fade-in">
      <button onClick={onBack} className="stage-pill flex items-center gap-1.5 mb-5"><ArrowLeft size={13} /> Trendline Pressure</button>
      <div className="flex flex-wrap items-start justify-between gap-4 mb-4">
        <div>
          <p className="eyebrow mb-1">{row.symbol}{row.sector ? ` / ${row.sector}` : ""}</p>
          <h1 className="text-3xl font-bold mb-2 flex items-center gap-3">{row.company_name}<ChartLink symbol={row.symbol} stockId={row.stock_id} label /></h1>
          {r && <div className="flex flex-wrap items-center gap-4 text-sm"><Status status={r.status} />
            <span style={{ color: "var(--text-secondary)" }}>Pressure <b style={{ color: "var(--text-primary)" }}>{whole(r.pressure)}</b></span>
            <span style={{ color: "var(--text-secondary)" }}>Line quality <b style={{ color: "var(--text-primary)" }}>{whole(r.quality)}</b></span>
            <span style={{ color: "var(--text-secondary)" }}>Resistance <b style={{ color: "var(--text-primary)" }}>{money(r.resistance)}</b>, {r.distance_pct >= 0 ? `${r.distance_pct.toFixed(1)}% above price` : `${(-r.distance_pct).toFixed(1)}% below price`}</span>
            {r.stage && <span style={{ color: "var(--text-secondary)" }}>{r.sub_stage ?? `Stage ${r.stage}`}</span>}
          </div>}
        </div>
        <div className="flex gap-2">
          {[["1W", "Weekly"], ["1D", "Daily"]].map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={timeframe === k} onClick={() => setTimeframe(k)}>{name}</button>)}
        </div>
      </div>
      <div className="card-rich p-4 mb-4"><StockGlance stockId={row.stock_id} hide={["trendlines"]} /></div>
      {error && <p className="text-sm" style={{ color: "var(--stage-4)" }}>{error}</p>}
      {!data && !error && <p className="text-sm" style={{ color: "var(--text-dim)" }}>Loading…</p>}
      {data && !r && <p className="text-sm mb-4" style={{ color: "var(--text-secondary)" }}>No falling line on {timeframe === "1W" ? "weekly" : "daily"} candles right now.</p>}
      {r && <div className="grid lg:grid-cols-3 gap-4 mb-4">
        <div className="card-rich p-5 lg:col-span-2">
          <p className="eyebrow mb-2">Why this reading</p>
          {r.detail.why.map((w, i) => <p key={i} className="text-sm py-0.5" style={{ color: "var(--text-secondary)" }}>{w}</p>)}
        </div>
        <div className="card-rich p-5">
          <p className="eyebrow mb-2">Pre-Breakout needs all of these</p>
          {checks.map(([name, ok]) => <div key={name} className="flex items-center gap-2 text-[13px] py-0.5" style={{ color: ok ? "var(--text-primary)" : "var(--text-secondary)" }}>{ok ? <Check size={14} style={{ color: "var(--stage-2)" }} /> : <X size={14} style={{ color: "var(--text-dim)" }} />}{name}</div>)}
          {vcp && vcp.depths.length > 1 && <p className="text-xs mt-2" style={{ color: "var(--text-secondary)" }}>{vcp.found ? "VCP-like" : "Pullbacks"}: {vcp.depths.map((d) => `${d.toFixed(0)}%`).join(", then ")}{vcp.found && vcp.quieter ? ", on quieter volume" : ""}.</p>}
        </div>
      </div>}
      {data && data.lifecycle.length > 0 && <Lifecycle lines={data.lifecycle} />}
      {data && <div className="mb-4"><Beside><div className="card-white p-4"><TrendlineChart data={data} stockId={row.stock_id} onChanged={load} /></div></Beside></div>}
      {r && <div className="card-rich p-5">
        <p className="eyebrow mb-3">How the Pressure Score is made</p>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
          {PARTS.map(([key, name]) => {
            const v = r.detail.pressure_parts[key];
            return <div key={key}><div className="text-[11px]" style={{ color: "var(--text-secondary)" }}>{name}</div><div className="text-xl font-bold tabular-nums">{whole(v)}</div>
              <div className="h-1 rounded-sm mt-1" style={{ background: "var(--border-subtle)" }}><div className="h-1 rounded-sm" style={{ width: `${v ?? 0}%`, background: "var(--text-primary)" }} /></div></div>;
          })}
        </div>
      </div>}
    </div>
  );
}

export default function TrendlinePage({ initialStock = null }: { initialStock?: { stock_id: string; symbol: string; company_name: string; sector: string | null } | null } = {}) {
  const [timeframe, setTimeframe] = useState("1W");
  const [nifty, setNifty] = useState(false);
  const [overview, setOverview] = useState<TrendlineOverview | null>(null);
  const [rows, setRows] = useState<{ total: number; results: TrendlineRow[] } | null>(null);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("ACTIVE");
  const [search, setSearch] = useState("");
  const [sector, setSector] = useState("");
  const [stages, setStages] = useState("");
  const [rotation, setRotation] = useState("");
  const [minQuality, setMinQuality] = useState("");
  const [minTouches, setMinTouches] = useState("");
  const [flags, setFlags] = useState({ dried_up: false, accumulating: false, tightening: false, vcp: false });
  const [sortBy, setSortBy] = useState<SortKey>("pressure");
  const [order, setOrder] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(0);
  // the detail reads only the stock's id, symbol, name and sector, so a stock opened from elsewhere needs no list row
  const [picked, setPicked] = useState<TrendlineRow | null>(initialStock as TrendlineRow | null);
  const [guide, setGuide] = useState(false);
  const [method, setMethod] = useState(false);
  const [evidence, setEvidence] = useState(false);
  const [version, setVersion] = useState(0);
  const [cols, setCols] = useState<string[]>(() => (window.innerWidth > 1900 ? ["rotation"] : []));
  const screens = useLiveTick("screens");

  const scope: Record<string, string> = { timeframe };
  if (nifty) scope.nifty_500 = "true";
  useEffect(() => { api.trendlineOverview(scope).then(setOverview).catch((e: Error) => setError(e.message)); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [timeframe, nifty, version, screens]);
  useEffect(() => {
    if (!overview?.recalculating) return;
    const t = setInterval(() => api.trendlineOverview({ timeframe }).then((o) => { if (!o.recalculating) setVersion((v) => v + 1); setOverview(o); }).catch(() => undefined), 4000);
    return () => clearInterval(t);
  }, [overview?.recalculating, timeframe]);
  useEffect(() => { setPage(0); }, [timeframe, nifty, status, search, sector, stages, rotation, minQuality, minTouches, flags, sortBy, order]);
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
    const t = setTimeout(() => { api.trendlineScores(params).then((r) => { setRows(r); setError(""); }).catch((e: Error) => setError(e.message)); }, 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timeframe, nifty, status, search, sector, stages, rotation, minQuality, minTouches, flags, sortBy, order, page, version, screens]);

  useExplain(picked ? null : "tl.list", rows && { timeframe, status, nifty_500: nifty, ...flags, stages, q: search.trim() || null, sector: sector || null, rotation: rotation || null, min_quality: Number(minQuality), min_touches: Number(minTouches) });

  // the stock's chart and reading open in place, inside the frame
  if (picked) return <div className="stage-root dl-card" style={{ padding: 0, flex: "1 0 auto" }}><Detail row={picked} timeframe={timeframe} onBack={() => setPicked(null)} /></div>;

  const o = overview;
  const count = (k: string) => o?.statuses[k] ?? 0;
  const tiles: [string, number | undefined, string, () => void][] = [
    ["Lines found", o?.total, "every stock with a valid line", () => setStatus("ALL")], ["Developing", o ? count("DEVELOPING") : undefined, "within 8% of the line", () => setStatus("DEVELOPING")],
    ["Pre-Breakout", o ? count("PRE_BREAKOUT") : undefined, "every condition met", () => setStatus("PRE_BREAKOUT")], ["Breakouts confirmed", o ? count("CONFIRMED") : undefined, "close above, on volume", () => setStatus("CONFIRMED")],
    ["Accumulation improving", o?.improving, "among active setups", () => setStatus("ACTIVE")], ["Newly near the line", o?.newly_near, "moved within 5% lately", () => setStatus("ACTIVE")], ["Failed breakouts", o ? count("FAILED") : undefined, "closed back under", () => setStatus("FAILED")],
  ];
  const TILE_STATUS: Record<string, string> = { "Lines found": "ALL", Developing: "DEVELOPING", "Pre-Breakout": "PRE_BREAKOUT", "Breakouts confirmed": "CONFIRMED", "Failed breakouts": "FAILED" };
  const tileOn = Object.entries(TILE_STATUS).find(([, v]) => v === status)?.[0] ?? null;
  const Icon = order === "desc" ? ArrowDown : ArrowUp;
  const sort = (k: SortKey) => { if (sortBy === k) setOrder((v) => (v === "desc" ? "asc" : "desc")); else { setSortBy(k); setOrder(k === "distance_pct" ? "asc" : "desc"); } };
  const head = (k: SortKey, label: string, title?: string, left = false) => (
    <th key={k} title={title} onClick={() => sort(k)} className={left ? "" : "dl-r"} aria-sort={sortBy === k ? (order === "desc" ? "descending" : "ascending") : undefined}
        style={{ cursor: "pointer", userSelect: "none", color: sortBy === k ? "var(--sel-fg)" : undefined }}>{label}{sortBy === k && <Icon size={11} className="inline ml-0.5" />}</th>);
  const flag = (k: keyof typeof flags, label: string) => <button className="dl-toggle" aria-pressed={flags[k]} onClick={() => setFlags({ ...flags, [k]: !flags[k] })}>{label}</button>;
  const nFilters = [nifty, sector, stages, rotation, minQuality, minTouches, ...Object.values(flags)].filter(Boolean).length;
  const day = (t?: string | null) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  const clear = () => { setNifty(false); setSector(""); setStages(""); setRotation(""); setMinQuality(""); setMinTouches(""); setFlags({ dried_up: false, accumulating: false, tightening: false, vcp: false }); };
  const showRot = cols.includes("rotation");

  return (
    <>
      {guide && <TrendlineGuide onClose={() => setGuide(false)} />}
      <Slot name="top">{o?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Prices to {day(o.as_of)}</span>}</Slot>
      <Slot name="tabs">
        <Segmented label="Status" value={status} onChange={setStatus}
                   options={[["ACTIVE", "Active setups"], ["PRE_BREAKOUT", "Pre-Breakout"], ["DEVELOPING", "Developing"], ["BREAKING_OUT", "Breaking Out"], ["CONFIRMED", "Confirmed"], ["FAILED", "Failed"], ["EARLY", "Early Formation"], ["ALL", "All lines"]].map(([id, label]) => ({ id, label }))} />
        <Segmented blue label="Line timeframe" value={timeframe} onChange={setTimeframe} options={[{ id: "1W", label: "Weekly lines" }, { id: "1D", label: "Daily lines" }]} />
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Tightening under resistance, with selling drying up, before the breakout. The score shows how good a setup looks,
        not the chance it breaks out. So far, setups have not clearly beaten an ordinary stock: see Does it work?</p></Slot>
      <Slot name="right">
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
          <div className="dl-chips-wrap">{flag("tightening", "Tightening")}{flag("dried_up", "Dried up")}{flag("accumulating", "Accumulating")}{flag("vcp", "VCP")}</div>
          <div className="r" style={{ gap: 8, marginTop: 16 }}>
            <Button variant="panel" onClick={() => setGuide(true)}><CircleHelp size={14} /> How to read this</Button>
            <Button variant="panel" pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={14} /> Method</Button>
          </div>
        </Card>
      </Slot>

      {evidence && <div className="stage-root dl-card"><TrendlineEvidence timeframe={timeframe} nifty={nifty} /></div>}
      {method && <SettingsPanel title="Method" note="Saving rescans every stock, in under a minute. The evidence table stays as it was until the weekly backtest." load={() => api.trendlineSettings().then((r) => r.settings)}
        save={api.saveTrendlineSettings} onClose={() => setMethod(false)} onSaved={() => { setMethod(false); api.rescanTrendlines().then(() => setVersion((v) => v + 1)).catch((e: Error) => setError(e.message)); }} />}
      {o?.recalculating && <div className="dl-note r" style={{ gap: 6 }}><RefreshCw size={12} className="animate-spin" /> Rescanning every stock…</div>}

      <StatStrip label="Trendline counts" selected={tileOn} onPick={(label) => tiles.find((t) => t[0] === label)?.[3]()}
                 stats={tiles.map(([label, value, note]) => ({ id: label, label, value: value?.toLocaleString("en-IN") ?? "—", sub: note }))} />

      <section className="dl-tbl tight" aria-label="Trendline setups" style={{ flex: "1 0 auto" }}>
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 300px" }}>
            <div className="ttl">{rows ? `${rows.total.toLocaleString("en-IN")} ${rows.total === 1 ? "stock" : "stocks"}. Click one for its chart.` : "Loading…"}</div>
            <div className="dl-note">Tightening under resistance, with selling drying up, before the breakout.</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 210 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search company or symbol" aria-label="Search company or symbol" /></label>
            {nFilters > 0 && <span className="dl-tag blue" title="Filters set in the right column">Filters · {nFilters}</span>}
            <ColumnsPicker columns={[{ id: "rotation", label: "Sector rotation" }]} shown={cols} onChange={setCols} />
            <a className="dl-btn panel" href={api.trendlineExportUrl(filters)}><Download size={14} /> CSV</a>
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <div style={{ overflowX: "auto" }}>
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
                <tr key={r.stock_id} style={{ cursor: "pointer" }} onClick={() => setPicked(r)}>
                  <td><span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
                    <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{r.symbol}</span>
                      <span className="dl-nm" style={{ display: "block" }} title={r.company_name}>{r.company_name}{r.sector ? ` · ${r.sector}` : ""}</span></span></span></td>
                  <td><Tag tone={r.status === "PRE_BREAKOUT" || r.status === "BREAKING_OUT" ? "blue" : undefined}>{st?.label ?? r.status}</Tag></td>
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
                  <td className="mut" style={{ whiteSpace: "nowrap", maxWidth: 84, overflow: "hidden", textOverflow: "ellipsis" }} title={r.sub_stage ?? undefined}>{r.sub_stage?.replace(" Stage 2", "").replace("Stage 2 ", "") ?? (r.stage ? `Stage ${r.stage}` : "—")}</td>
                  {showRot && <td style={{ whiteSpace: "nowrap" }} title={r.market ? marketTitle(r.market) : "No sector index for this stock"}>{r.market ? QUADRANT[r.market.quadrant].label : <span className="mut">—</span>}</td>}
                </tr>);
              })}
              {rows && rows.results.length === 0 && <tr><td colSpan={17} className="mut" style={{ textAlign: "center", height: 80 }}>No stocks match.</td></tr>}
            </tbody>
          </table>
        </div>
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
