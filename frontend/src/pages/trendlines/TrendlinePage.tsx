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
      {data && <div className="card-white p-4 mb-4"><TrendlineChart data={data} stockId={row.stock_id} onChanged={load} /></div>}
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

  if (picked) return <div className="stage-root"><Detail row={picked} timeframe={timeframe} onBack={() => setPicked(null)} /></div>;

  const o = overview;
  const count = (k: string) => o?.statuses[k] ?? 0;
  const tiles: [string, number | undefined, string, () => void][] = [
    ["Lines found", o?.total, "Every stock with a valid line", () => setStatus("ALL")], ["Developing", o ? count("DEVELOPING") : undefined, "Within 8% of the line", () => setStatus("DEVELOPING")],
    ["Pre-Breakout", o ? count("PRE_BREAKOUT") : undefined, "Every condition met", () => setStatus("PRE_BREAKOUT")], ["Breakouts confirmed", o ? count("CONFIRMED") : undefined, "Close above, on volume", () => setStatus("CONFIRMED")],
    ["Accumulation improving", o?.improving, "Among active setups", () => setStatus("ACTIVE")], ["Newly near the line", o?.newly_near, "Moved within 5% lately", () => setStatus("ACTIVE")], ["Failed breakouts", o ? count("FAILED") : undefined, "Closed back under", () => setStatus("FAILED")],
  ];
  const Icon = order === "desc" ? ArrowDown : ArrowUp;
  const sort = (k: SortKey) => { if (sortBy === k) setOrder((v) => (v === "desc" ? "asc" : "desc")); else { setSortBy(k); setOrder(k === "distance_pct" ? "asc" : "desc"); } };
  const head = (k: SortKey, label: string, title?: string, left = false) => <th key={k} title={title} onClick={() => sort(k)} className={`${left ? "text-left" : "text-right"} py-2 px-2 font-semibold cursor-pointer select-none whitespace-nowrap`}>{label}{sortBy === k && <Icon size={11} className="inline ml-0.5" />}</th>;
  const flag = (k: keyof typeof flags, label: string) => <button className="stage-pill" aria-pressed={flags[k]} onClick={() => setFlags({ ...flags, [k]: !flags[k] })}>{label}</button>;

  return (
    <div className="stage-root">
      {guide && <TrendlineGuide onClose={() => setGuide(false)} />}
      <div className="max-w-[1500px] mx-auto px-4 md:px-10 py-8 fade-in">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
          <p className="eyebrow">Trendline Pressure</p>
          <p className="text-xs" style={{ color: "var(--text-secondary)" }}>{o?.as_of ? `Prices to ${o.as_of}` : ""}</p>
        </div>
        <div className="flex flex-wrap items-end justify-between gap-4 mb-6">
          <div>
            <h1 className="text-4xl font-bold mb-2">Stocks pressing a falling line.</h1>
            <p className="text-sm max-w-3xl" style={{ color: "var(--text-secondary)" }}>Tightening under resistance, with selling drying up, before the breakout. The score shows how good a setup looks, not the chance it breaks out. So far, setups have not clearly beaten an ordinary stock: see Does it work?</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button className="stage-pill flex items-center gap-1.5" onClick={() => setGuide(true)}><CircleHelp size={13} /> Explain</button>
            <button className="stage-pill" aria-pressed={evidence} onClick={() => setEvidence(!evidence)}>Does it work?</button>
            <button className="stage-pill flex items-center gap-1.5" aria-pressed={method} onClick={() => setMethod(!method)}><SlidersHorizontal size={13} /> Method</button>
            {[["1W", "Weekly lines"], ["1D", "Daily lines"]].map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={timeframe === k} onClick={() => setTimeframe(k)}>{name}</button>)}
          </div>
        </div>
        {evidence && <TrendlineEvidence timeframe={timeframe} nifty={nifty} />}
        {method && <SettingsPanel title="Method" note="Saving rescans every stock, in under a minute. The evidence table stays as it was until the weekly backtest." load={() => api.trendlineSettings().then((r) => r.settings)}
          save={api.saveTrendlineSettings} onClose={() => setMethod(false)} onSaved={() => { setMethod(false); api.rescanTrendlines().then(() => setVersion((v) => v + 1)).catch((e: Error) => setError(e.message)); }} />}
        {o?.recalculating && <p className="text-xs mb-3 flex items-center gap-1.5" style={{ color: "var(--text-secondary)" }}><RefreshCw size={12} className="animate-spin" /> Rescanning every stock…</p>}
        <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 py-5 mb-6" style={{ borderTop: "1px solid var(--border-subtle)", borderBottom: "1px solid var(--border-subtle)" }}>
          {tiles.map(([label, value, note, apply], i) => (
            <button key={label} onClick={apply} className="text-left px-4 py-1" style={i ? { borderLeft: "1px solid var(--border-subtle)" } : undefined}>
              <div className="text-xs mb-1.5" style={{ color: "var(--text-secondary)" }}>{label}</div>
              <div className="text-3xl font-bold tabular-nums" style={{ letterSpacing: "-0.03em" }}>{value?.toLocaleString("en-IN") ?? "—"}</div>
              <div className="text-[11px] mt-1" style={{ color: "var(--text-dim)" }}>{note}</div>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2 mb-3">
          {[["ACTIVE", "Active setups"], ["PRE_BREAKOUT", "Pre-Breakout"], ["DEVELOPING", "Developing"], ["BREAKING_OUT", "Breaking Out"], ["CONFIRMED", "Confirmed"], ["FAILED", "Failed"], ["EARLY", "Early Formation"], ["ALL", "All lines"]].map(([k, name]) => (
            <button key={k} className="stage-pill" aria-pressed={status === k} onClick={() => setStatus(k)}>{name}</button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2 mb-3">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search company or symbol…" className="rounded-lg px-3 py-1.5 text-xs w-56" />
          <select aria-label="Stocks" value={nifty ? "500" : ""} onChange={(e) => setNifty(e.target.value === "500")} className="rounded-lg px-3 py-1.5 text-xs"><option value="">All stocks</option><option value="500">Nifty 500</option></select>
          <select aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option value="">All sectors</option>{o?.sectors.map((s) => <option key={s}>{s}</option>)}</select>
          <select aria-label="Stage" value={stages} onChange={(e) => setStages(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option value="">Any stage</option><option value="2">Stage 2</option><option value="12">Stage 1 or 2</option><option value="1">Stage 1</option></select>
          <select aria-label="Sector rotation" title="From the Market Structure page. It changes no score." value={rotation} onChange={(e) => setRotation(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option value="">Any sector rotation</option>{["LEADING", "IMPROVING", "WEAKENING", "LAGGING"].map((q) => <option key={q} value={q}>Sector {QUADRANT[q].label.toLowerCase()}</option>)}</select>
          <select aria-label="Line quality" value={minQuality} onChange={(e) => setMinQuality(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option value="">Any quality</option>{[60, 70, 80, 90].map((v) => <option key={v} value={v}>Quality {v}+</option>)}</select>
          <select aria-label="Touches" value={minTouches} onChange={(e) => setMinTouches(e.target.value)} className="rounded-lg px-3 py-1.5 text-xs"><option value="">Any touches</option><option value="3">3+ touches</option><option value="4">4+ touches</option></select>
          {flag("tightening", "Tightening")}{flag("dried_up", "Dried up")}{flag("accumulating", "Accumulating")}{flag("vcp", "VCP")}
          <span className="flex-1" />
          <a className="stage-pill flex items-center gap-1.5" href={api.trendlineExportUrl(filters)}><Download size={13} /> CSV</a>
        </div>
        {error && <p className="text-sm mb-2" style={{ color: "var(--stage-4)" }}>{error}</p>}
        {!rows && !error && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Loading…</p>}
        {rows && <>
          <p className="text-xs mb-1" style={{ color: "var(--text-dim)" }}>{rows.total.toLocaleString("en-IN")} {rows.total === 1 ? "stock" : "stocks"}. Click one for its chart.</p>
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}>
                {head("symbol", "Symbol", undefined, true)}{head("company_name", "Company", undefined, true)}{head("sector", "Sector", undefined, true)}
                <th className="text-left py-2 px-2 font-semibold">Status</th>
                {head("pressure", "Pressure", "How good the setup looks, 0 to 100. Not the chance of a breakout.")}
                {head("close", "CMP")}{head("resistance", "Resistance", "Where the line is today")}{head("distance_pct", "To line", "% from price to the line. Negative means above it.")}
                {head("touches", "Touches")}{head("quality", "Quality", "Line quality, 0 to 100")}{head("volume_ratio", "Volume", "Latest bar against the 20-bar average")}
                {head("dry_up", "Dry-up", "Tick: volume has dried up")}{head("accumulation", "Accum.", "Tick: accumulation is positive")}{head("contraction", "Tight", "Tick: price is tightening")}{head("rsi", "RSI")}{head("rs", "RS", "Against the Nifty 500")}
                <th className="text-left py-2 px-2 font-semibold">Stage</th>
                <th className="text-left py-2 px-2 font-semibold" title="From the Market Structure page. Shown only: it changes no score.">Sector</th>
              </tr></thead>
              <tbody>
                {rows.results.map((r) => (
                  <tr key={r.stock_id} className="cursor-pointer" onClick={() => setPicked(r)} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                    <td className="py-2 px-2 font-semibold whitespace-nowrap">{r.symbol}</td>
                    <td className="py-2 px-2 max-w-[170px] truncate" title={r.company_name}>{r.company_name}</td>
                    <td className="py-2 px-2 max-w-[120px] truncate" style={{ color: "var(--text-secondary)" }}>{r.sector ?? "—"}</td>
                    <td className="py-2 px-2"><Status status={r.status} /></td>
                    <td className="py-2 px-2 text-right tabular-nums font-bold">{whole(r.pressure)}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{money(r.close)}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{money(r.resistance)}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{r.distance_pct > 0 ? "" : "+"}{(-r.distance_pct).toFixed(1).replace(/^-/, "")}%</td>
                    <td className="py-2 px-2 text-right tabular-nums">{r.touches}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{whole(r.quality)}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{r.volume_ratio === null ? "—" : `${r.volume_ratio.toFixed(2)}x`}</td>
                    <td className="py-2 px-2 text-right"><Scored value={r.dry_up} flag={r.dried_up} /></td>
                    <td className="py-2 px-2 text-right"><Scored value={r.accumulation} flag={r.accumulating} /></td>
                    <td className="py-2 px-2 text-right"><Scored value={r.contraction} flag={r.tightening} /></td>
                    <td className="py-2 px-2 text-right tabular-nums">{whole(r.rsi)}</td>
                    <td className="py-2 px-2 text-right tabular-nums">{r.rs === null ? "—" : `${r.rs > 0 ? "+" : ""}${r.rs.toFixed(0)}`}</td>
                    <td className="py-2 px-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{r.sub_stage?.replace(" Stage 2", "").replace("Stage 2 ", "") ?? (r.stage ? `Stage ${r.stage}` : "—")}</td>
                    <td className="py-2 px-2 whitespace-nowrap" title={r.market ? marketTitle(r.market) : "No sector index for this stock"} style={{ color: r.market ? QUADRANT[r.market.quadrant].color : "var(--text-dim)" }}>{r.market ? QUADRANT[r.market.quadrant].label : "—"}</td>
                  </tr>
                ))}
                {rows.results.length === 0 && <tr><td colSpan={18} className="py-6 text-center text-sm" style={{ color: "var(--text-dim)" }}>No stocks match.</td></tr>}
              </tbody>
            </table>
          </div>
          {rows.total > PAGE && <div className="flex items-center justify-end gap-3 mt-3 text-xs" style={{ color: "var(--text-secondary)" }}>
            <button disabled={page === 0} onClick={() => setPage(page - 1)} className="stage-pill" style={{ opacity: page === 0 ? 0.5 : 1 }}>Previous</button>
            <span>Page {page + 1} of {Math.ceil(rows.total / PAGE)}</span>
            <button disabled={(page + 1) * PAGE >= rows.total} onClick={() => setPage(page + 1)} className="stage-pill" style={{ opacity: (page + 1) * PAGE >= rows.total ? 0.5 : 1 }}>Next</button>
          </div>}
        </>}
      </div>
    </div>
  );
}
