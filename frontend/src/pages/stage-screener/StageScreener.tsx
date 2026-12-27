// Weinstein stage screener for every stock with prices. Independent of every other score:
// nothing here reads or feeds Quality, CANSLIM or the decisions.
import { ChartLink } from "../../shared/components/ChartLink";
import { useCallback, useEffect, useState } from "react";
import { CircleHelp, Download, RefreshCw, SlidersHorizontal, Star } from "lucide-react";
import { api } from "../../api";
import StageDetail from "./StageDetail";
import StageGuide from "./StageGuide";
import SettingsPanel from "../../shared/components/SettingsPanel";
import { TRENDLINE_STATUS, trendlineText, type TrendlineBrief } from "../../shared/lib/trendlineStatus";
import { QUADRANT, marketTitle, type MarketBrief } from "../../shared/lib/marketStatus";
import { useLiveTick } from "../../shared/hooks/useLive";
import { Slot } from "../../daylight/AppFrame";
import { Bar, Button, Card, ColumnsPicker, Note, Pager, Segmented, StatStrip, Tag } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";
import { useExplain } from "../../insights/useExplain";
import { Applied, setOnes, SortTh } from "../../daylight/ListParts";
import { TableScroll } from "../../daylight/TableScroll";
import { rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../app/pageState";

export interface StageRow { stock_id: string; symbol: string; company_name: string; sector: string | null; basic_industry: string | null; close: number | null; sma30: number | null;
  sma10: number | null; sma_slope_pct: number | null; sma_distance_pct: number | null; rs: number | null; rs_change: number | null; rsi: number | null; volume_ratio: number | null;
  high_52w: number | null; low_52w: number | null; high_distance_pct: number | null; resistance: number | null; support: number | null; confidence: number | null; stage: number | null;
  sub_stage: string | null; reason: string | null; prev_stage: number | null; stage_since: string | null; weeks_in_stage: number | null; weeks_above_sma: number | null;
  rs_improving: boolean | null; next_stage: number | null; opportunity: boolean; near_breakout: boolean; provisional: boolean; pending: number | null; watched: boolean; trendline: TrendlineBrief | null; market: MarketBrief | null }
export interface StageOverview { total: number; unclassified: number; stages: Record<string, number>; sub_stages: Record<string, number>; new_stage_2: number; stage_2_rs: number;
  opportunities: number; transition_watch: number; as_of: string | null; week_end: string | null; provisional: boolean; computed_at: string | null; new_weeks: number; recalculating: boolean; sectors: string[] }
export type { Setting as StageThreshold } from "../../shared/components/SettingsPanel";

type Preset = "" | "opportunities" | "new_stage_2" | "stage_2_rs" | "transition_watch" | "watchlist";
type SortKey = "symbol" | "company_name" | "sector" | "close" | "stage" | "confidence" | "sma30" | "sma_slope_pct" | "sma_distance_pct" | "rs" | "rsi" | "volume_ratio" | "high_distance_pct" | "weeks_in_stage";

export const STAGE_COLOR: Record<number, string> = { 1: "var(--stage-1)", 2: "var(--stage-2)", 3: "var(--stage-3)", 4: "var(--stage-4)" };
const STAGE_NAME: Record<number, string> = { 1: "Basing", 2: "Advancing", 3: "Topping", 4: "Declining" };
const SUBS = ["Early Stage 2", "Established Stage 2", "Late Stage 2", "Stage 2 Weakening"];
const PAGE = 100;
const money = (v: number | null) => (v === null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 2 }));
const signed = (v: number | null, unit = "%") => (v === null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(1)}${unit}`);

export function StageChip({ stage, sub }: { stage: number | null; sub?: string | null }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span className="w-2.5 h-2.5 rounded-sm flex-shrink-0" style={{ background: stage ? STAGE_COLOR[stage] : "var(--stage-none)" }} />
      <span>
        <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{stage ? `Stage ${stage}` : "Unclassified"}</span>
        {sub && <span className="block text-[10.5px] leading-tight" style={{ color: "var(--text-dim)" }}>{sub.replace(" Stage 2", "").replace("Stage 2 ", "")}</span>}
      </span>
    </span>
  );
}

export default function StageScreener({ onAnalyse, initialStock = null }: { onAnalyse?: (stockId: string) => void; initialStock?: string | null }) {
  const [overview, setOverview] = useState<StageOverview | null>(null);
  const [rows, setRows] = useState<{ total: number; results: StageRow[] } | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useKept("st:search", "");
  const [sector, setSector] = useKept("st:sector", "");
  const [stage, setStage] = useKept<number | null>("st:stage", null);
  const [rotation, setRotation] = useKept("st:rotation", "");
  const [sub, setSub] = useKept("st:sub", "");
  const [minConfidence, setMinConfidence] = useKept("st:conf", "");
  const [minRs, setMinRs] = useKept("st:rs", "");
  const [preset, setPreset] = useKept<Preset>("st:preset", "");
  const [sortBy, setSortBy] = useKept<SortKey>("st:sort", "confidence");
  const [order, setOrder] = useKept<"desc" | "asc">("st:order", "desc");
  const [page, setPage] = useKept("st:page", 0);
  const [selected, setSelected] = useDetail<string>("stage", (x) => x, initialStock);
  const [showThresholds, setShowThresholds] = useState(false);
  const [guide, setGuide] = useState(false);
  const [version, setVersion] = useState(0);
  const screens = useLiveTick("screens");

  const loadOverview = useCallback(() => api.stageOverview().then(setOverview).catch((e: Error) => setError(e.message)), []);
  useEffect(() => { loadOverview(); }, [loadOverview, version, screens]);
  useChanged(() => setPage(0), [search, sector, stage, sub, minConfidence, minRs, preset, sortBy, order, rotation]);
  useKeepScroll("st", !!rows);

  const filters: Record<string, string> = { sort_by: sortBy, order };
  if (search.trim()) filters.q = search.trim();
  if (sector) filters.sector = sector;
  if (stage !== null) filters.stage = String(stage);
  if (sub) filters.sub_stage = sub;
  if (minConfidence) filters.min_confidence = minConfidence;
  if (minRs) filters.min_rs = minRs;
  if (rotation) filters.rotation = rotation;
  if (preset === "watchlist") filters.watchlist = "true";
  else if (preset) filters.preset = preset;
  const key = JSON.stringify(filters);

  useEffect(() => {
    let off = false;       // an answer to an earlier question is left alone
    const t = setTimeout(() => {
      api.stageScores({ ...filters, limit: String(PAGE), offset: String(page * PAGE) }).then((r) => { if (!off) { setRows(r); setError(""); } })
        .catch((e: unknown) => { if (!off) setError(e instanceof Error ? e.message : "Could not load"); });
    }, 200);
    return () => { off = true; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, page, version, screens]);

  useExplain(selected ? null : "st.list", rows && { q: search.trim() || null, sector: sector || null, stage, sub_stage: sub || null, min_confidence: Number(minConfidence), min_rs: minRs === "" ? null : Number(minRs),
    preset: preset && preset !== "watchlist" ? preset : null, watchlist: preset === "watchlist", rotation: rotation || null });

  // while a recalculation runs, check every few seconds and reload when it ends
  useEffect(() => {
    if (!overview?.recalculating) return;
    const t = setInterval(() => api.stageOverview().then((o) => { setOverview(o); if (!o.recalculating) setVersion((v) => v + 1); }).catch(() => undefined), 3000);
    return () => clearInterval(t);
  }, [overview?.recalculating]);

  const recalculate = async () => {
    setShowThresholds(false);
    await api.recalculateStages().catch(() => undefined);
    loadOverview();
  };
  const sort = (k: SortKey) => {
    if (sortBy === k) setOrder((o) => (o === "desc" ? "asc" : "desc"));
    else { setSortBy(k); setOrder("desc"); }
  };
  const toggleWatch = async (r: StageRow) => {
    await api.stageWatch(r.stock_id, !r.watched);
    setVersion((v) => v + 1);
  };
  const clear = () => { setSearch(""); setSector(""); setStage(null); setSub(""); setMinConfidence(""); setMinRs(""); setPreset(""); };
  const [cols, setCols] = useKept<string[]>("st:cols", () => (window.innerWidth > 1900 ? ["volume", "rotation"] : []));
  const head = (k: SortKey, label: string, title?: string, left = false) => <SortTh key={k} k={k} title={title} right={!left} id={k === "symbol"} sort={{ key: sortBy, dir: order === "asc" ? 1 : -1 }} onSort={sort}>{label}</SortTh>;
  const back = useCallback(() => { setSelected(null); setVersion((v) => v + 1); }, [setSelected]);

  const o = overview;
  const SEG: Record<number, string> = { 0: "var(--stage-none)", ...STAGE_COLOR };      // the same four colours as on the chart, and one for no stage
  const day = (t?: string | null) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  const tiles: { id: string; label: string; dot?: string; value?: number; note: string; apply: () => void }[] = [
    { id: "all", label: "Stocks analysed", value: o?.total, note: `${o?.unclassified ?? 0} unclassified`, apply: clear },
    ...[1, 2, 3, 4].map((x) => ({ id: `s${x}`, label: `Stage ${x}`, dot: SEG[x], value: o?.stages[x], note: STAGE_NAME[x], apply: () => { clear(); setStage(x); } })),
    { id: "new_stage_2", label: "New Stage 2", value: o?.new_stage_2, note: `within ${o?.new_weeks ?? 4} weeks`, apply: () => { clear(); setPreset("new_stage_2"); } },
    { id: "stage_2_rs", label: "Stage 2, RS improving", value: o?.stage_2_rs, note: "against Nifty 500", apply: () => { clear(); setPreset("stage_2_rs"); } },
  ];
  const tileOn = preset === "new_stage_2" || preset === "stage_2_rs" ? preset : stage !== null && stage > 0 && !preset && !sub ? `s${stage}` : !preset && stage === null && !sub ? "all" : null;
  const presets: { key: Preset; label: string; count?: number }[] = [
    { key: "", label: "All stocks" }, { key: "opportunities", label: "Stage 2 opportunities", count: o?.opportunities }, { key: "new_stage_2", label: "New Stage 2", count: o?.new_stage_2 },
    { key: "stage_2_rs", label: "RS improving", count: o?.stage_2_rs }, { key: "transition_watch", label: "Transition watch", count: o?.transition_watch }, { key: "watchlist", label: "Watchlist" },
  ];
  const subMax = Math.max(1, ...SUBS.map((x) => o?.sub_stages[x] ?? 0));
  const nCols = 12 + (cols.includes("volume") ? 1 : 0) + (cols.includes("rotation") ? 1 : 0);

  const set = setOnes([
    ["stage", stage !== null, stage ? `Stage ${stage}` : "Unclassified", () => setStage(null)], ["sub", sub, sub, () => setSub("")], ["sector", sector, sector, () => setSector("")], ["rotation", rotation, rotation && `Sector ${QUADRANT[rotation].label.toLowerCase()}`, () => setRotation("")],
    ["conf", minConfidence, `Confidence ${minConfidence}+`, () => setMinConfidence("")], ["rs", minRs, minRs === "0" ? "RS above 0" : `RS +${minRs} or more`, () => setMinRs("")], ["search", search.trim(), `“${search.trim()}”`, () => setSearch("")],
  ]);
  const clearAll = () => { const p = preset; clear(); setRotation(""); setPreset(p); };

  return (
    <>
      {selected && <StageDetail stockId={selected} onBack={back} onAnalyse={onAnalyse} />}
      {guide && <StageGuide onClose={() => setGuide(false)} />}
      <Slot name="top">{o?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}
        title={o.provisional ? "This week is still open, so its stages are provisional until Friday's close" : "Weekly close"}>
        Prices to {day(o.as_of)}{o.provisional ? " · provisional" : ""}</span>}</Slot>
      <Slot name="tabs">
        <Segmented label="Lists" value={preset} onChange={(k) => { clear(); setPreset(k); }}
                   options={presets.map((x) => ({ id: x.key, label: <>{x.label}{x.count !== undefined && <span style={{ fontWeight: 400 }}> {x.count}</span>}</> }))} />
        <Button className="tall" onClick={() => setGuide(true)}><CircleHelp size={15} /> How to read this</Button>
        <Button className="tall" pressed={showThresholds} onClick={() => setShowThresholds(!showThresholds)}><SlidersHorizontal size={15} /> Thresholds</Button>
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Stan Weinstein's four stages, read from weekly prices. Every stage shows the conditions behind it.
        This is a separate read: it changes no other score.{o?.provisional ? " This week is still open, so its stages are provisional until Friday's close." : ""}</p></Slot>
      <Slot name="right" label="Market and filters" count={set.length}>
        <Card title="Where the market stands" right={
          <button className="mut r" style={{ fontSize: 12, gap: 5 }} disabled={o?.recalculating} onClick={recalculate}>
            <RefreshCw size={12} className={o?.recalculating ? "animate-spin" : ""} />{o?.recalculating ? "Recalculating…" : "Recalculate"}</button>}>
          {o && <>
            <div className="r" style={{ gap: 3, height: 12, marginBottom: 12 }} role="img" aria-label="Stocks in each stage">
              {[1, 2, 3, 4, 0].map((x) => { const n = x ? o.stages[x] : o.unclassified; return n ? <span key={x} style={{ flex: n, height: 12, borderRadius: 4, background: SEG[x] }} /> : null; })}
            </div>
            {[1, 2, 3, 4, 0].map((x) => {
              const n = x ? o.stages[x] : o.unclassified; const on = stage === x;
              return (
                <button key={x} aria-pressed={on} onClick={() => { setPreset(""); setSub(""); setStage(on ? null : x); }} className="r"
                        style={{ width: "100%", justifyContent: "space-between", padding: "6px 0", fontSize: 12.5, fontWeight: on ? 600 : 400 }} title={`Show ${x ? `Stage ${x}` : "Unclassified"}`}>
                  <span className="r" style={{ gap: 8 }}><i style={{ width: 8, height: 8, borderRadius: 9, background: SEG[x] }} />
                    <span className={x === 0 ? "mut" : ""}>{x ? `Stage ${x} · ${STAGE_NAME[x]}` : "Unclassified"}</span></span>
                  <span><b style={{ fontWeight: 600 }}>{n}</b> <span className="mut" style={{ fontSize: 11 }}>· {o.total ? Math.round((n / o.total) * 100) : 0}%</span></span>
                </button>
              );
            })}
          </>}
        </Card>
        <Card title="Inside Stage 2" sub="How mature the advance is">
          {SUBS.map((x) => (
            <button key={x} aria-pressed={sub === x} onClick={() => { setPreset(""); setStage(null); setSub(sub === x ? "" : x); }} className="r"
                    style={{ width: "100%", gap: 10, padding: "6px 0", fontSize: 12.5, fontWeight: sub === x ? 600 : 400 }}>
              <span style={{ flex: "0 0 150px", textAlign: "left" }} className={sub === x ? "" : "mut"}>{x.replace("Stage 2 Weakening", "Stage 2 weakening")}</span>
              <Bar pct={((o?.sub_stages[x] ?? 0) / subMax) * 100} style={{ flex: 1 }} />
              <b style={{ fontWeight: 600, minWidth: 34, textAlign: "right" }}>{o?.sub_stages[x] ?? 0}</b>
            </button>
          ))}
        </Card>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={() => { clear(); setRotation(""); }}>Clear</button>}>
          <div style={{ display: "grid", gap: 8 }}>
            <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{o?.sectors.map((x) => <option key={x}>{x}</option>)}</select>
            <select className="dl-field" aria-label="Stage" value={stage ?? ""} onChange={(e) => setStage(e.target.value === "" ? null : Number(e.target.value))}>
              <option value="">All stages</option>{[1, 2, 3, 4].map((x) => <option key={x} value={x}>Stage {x}</option>)}<option value={0}>Unclassified</option></select>
            <select className="dl-field" aria-label="Sector rotation" title="From the Market Structure page. It does not change the stage." value={rotation} onChange={(e) => setRotation(e.target.value)}>
              <option value="">Any sector rotation</option>{["LEADING", "IMPROVING", "WEAKENING", "LAGGING"].map((q) => <option key={q} value={q}>Sector {QUADRANT[q].label.toLowerCase()}</option>)}</select>
            <select className="dl-field" aria-label="Confidence" value={minConfidence} onChange={(e) => setMinConfidence(e.target.value)}>
              <option value="">Any confidence</option>{[60, 70, 80, 90].map((v) => <option key={v} value={v}>Confidence {v}+</option>)}</select>
            <select className="dl-field" aria-label="Relative strength" value={minRs} onChange={(e) => setMinRs(e.target.value)}>
              <option value="">Any RS</option><option value="0">RS above 0</option><option value="5">RS +5 or more</option><option value="10">RS +10 or more</option><option value="20">RS +20 or more</option></select>
          </div>
        </Card>
      </Slot>

      {showThresholds && <SettingsPanel title="Thresholds" note="Saving replays every stock's whole history with the new values, so past stages change too."
        load={() => api.stageThresholds().then((r) => r.thresholds)} save={api.saveStageThresholds} onClose={() => setShowThresholds(false)} onSaved={recalculate} />}

      <StatStrip label="Stage counts" selected={tileOn} onPick={(id) => tiles.find((t) => t.id === id)?.apply()}
                 stats={tiles.map((t) => ({ id: t.id, label: t.dot ? <><i className="st-dot" style={{ background: t.dot }} />{t.label}</> : t.label, value: t.value?.toLocaleString("en-IN") ?? "—", sub: t.note }))} />

      <section className="dl-tbl" aria-label="Stages" style={{ flex: "1 0 auto" }}>
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 300px" }}>
            <div className="ttl">{rows ? `${rows.total.toLocaleString("en-IN")} ${rows.total === 1 ? "stock" : "stocks"}` : "Loading…"}</div>
            <div className="dl-note">{preset === "opportunities" ? "Stage 2 above a rising 30-week average, relative strength improving, up weeks on heavier volume. Stocks near a new high or a recent breakout come first."
              : preset === "transition_watch" ? "Stocks showing most of the checks for their next stage. A watch, not a stage change."
              : "Stan Weinstein's four stages, read from weekly prices. A separate read: it changes no other score."}</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 210 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search company or symbol" aria-label="Search company or symbol" /></label>
            <ColumnsPicker columns={[{ id: "volume", label: "Volume" }, { id: "rotation", label: "Sector rotation" }]} shown={cols} onChange={setCols} />
            <a className="dl-btn panel" href={api.stageExportUrl(filters, "csv")}><Download size={14} /> CSV</a>
            <a className="dl-btn panel" href={api.stageExportUrl(filters, "xlsx")}><Download size={14} /> Excel</a>
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <div className="st-key" aria-label="The colours">{[1, 2, 3, 4].map((x) => <span key={x}><i className="st-dot" style={{ background: SEG[x] }} />Stage {x} {STAGE_NAME[x]}</span>)}<span><i className="st-dot none" />Unclassified</span></div>
        <Applied items={set} onClear={clearAll} />
        <TableScroll label="Stages">
          <table>
            <thead><tr>
              {head("symbol", "Stock", "Sort by symbol; the footer sorts by company name or sector", true)}
              {head("stage", "Stage", undefined, true)}
              {head("confidence", "Conf.", "Weight of this stage's conditions that are met, out of 100")}
              {head("close", "CMP", "Last weekly close")}
              {head("sma30", "30W SMA")}
              {head("sma_slope_pct", "Slope", "Change in the 30-week average over 4 weeks")}
              {head("sma_distance_pct", "From SMA")}
              {head("rs", "RS", "Mansfield relative strength against the Nifty 500: % above or below its own 52-week average")}
              {head("rsi", "RSI", "Weekly RSI 14")}
              {cols.includes("volume") && head("volume_ratio", "Volume", "This week's daily volume ÷ the 10 weeks before")}
              {head("high_distance_pct", "From 52W high")}
              {head("weeks_in_stage", "Stage change", "Previous stage, and weeks in this one", true)}
              <th title="From the Trendline Pressure page. Shown only: it does not change the stage.">Trendline</th>
              {cols.includes("rotation") && <th title="From the Market Structure page. Shown only: it does not change the stage.">Sector</th>}
            </tr></thead>
            <tbody>
              {(rows?.results ?? []).map((r) => (
                <tr key={r.stock_id} {...rowProps(r.stock_id, () => setSelected(r.stock_id))} style={{ cursor: "pointer" }}>
                  <td className="dl-id"><span className="r" style={{ gap: 8 }}>
                    <button className="st-star" onClick={(e) => { e.stopPropagation(); toggleWatch(r); }} aria-label={r.watched ? `Remove ${r.symbol} from watchlist` : `Add ${r.symbol} to watchlist`} aria-pressed={r.watched}>
                      <Star size={15} fill={r.watched ? "var(--blue)" : "none"} color={r.watched ? "var(--blue)" : "var(--neutral)"} /></button>
                    <span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
                    <span style={{ minWidth: 0 }}><span className="r" style={{ gap: 4 }}><span className="dl-sym">{r.symbol}</span><ChartLink symbol={r.symbol} stockId={r.stock_id} /></span>
                      <span className="dl-nm" style={{ display: "block" }} title={`${r.company_name} · ${r.basic_industry ?? r.sector ?? ""}`}>{r.company_name}{r.sector ? ` · ${r.sector}` : ""}</span></span></span></td>
                  <td title={r.stage ? r.reason ?? undefined : r.reason ?? undefined} style={{ whiteSpace: "nowrap" }}>
                    {r.stage ? <Tag tone={r.stage === 2 ? "blue" : undefined}><i className="st-dot" style={{ background: STAGE_COLOR[r.stage] }} />{r.stage === 2 && r.sub_stage ? r.sub_stage.replace("Stage 2 Weakening", "Stage 2 weakening") : `Stage ${r.stage}`}</Tag>
                      : <span className="mut"><i className="st-dot none" />Unclassified</span>}</td>
                  <td className="dl-r">{r.confidence === null ? "—" : r.confidence.toFixed(0)}</td>
                  <td className="dl-r">{money(r.close)}</td>
                  <td className="dl-r">{money(r.sma30)}</td>
                  <td className="dl-r">{signed(r.sma_slope_pct)}</td>
                  <td className="dl-r">{signed(r.sma_distance_pct)}</td>
                  <td className="dl-r" style={{ whiteSpace: "nowrap", fontWeight: 500, color: r.rs === null ? undefined : r.rs >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>
                    {signed(r.rs, "")}{r.rs_improving === null ? "" : r.rs_improving ? " ↑" : " ↓"}</td>
                  <td className="dl-r">{r.rsi === null ? "—" : r.rsi.toFixed(0)}</td>
                  {cols.includes("volume") && <td className="dl-r">{r.volume_ratio === null ? "—" : `${r.volume_ratio.toFixed(2)}x`}</td>}
                  <td className="dl-r mut">{signed(r.high_distance_pct)}</td>
                  <td style={{ whiteSpace: "nowrap" }}>
                    {r.stage ? <>{r.prev_stage ? `${r.prev_stage} → ${r.stage}` : `${r.stage}`} · {r.weeks_in_stage}w</> : "—"}
                    {r.pending ? <span className="dl-nm" style={{ display: "block" }}>→ {r.pending} pending</span> : r.next_stage ? <span className="dl-nm" style={{ display: "block" }}>watch → {r.next_stage}</span> : null}
                  </td>
                  <td style={{ whiteSpace: "nowrap" }} className={r.trendline ? "" : "mut"}>{r.trendline ? trendlineText(r.trendline) : "—"}</td>
                  {cols.includes("rotation") && <td style={{ whiteSpace: "nowrap" }} title={r.market ? marketTitle(r.market) : "No sector index for this stock"}>{r.market ? QUADRANT[r.market.quadrant].label : <span className="mut">—</span>}</td>}
                </tr>
              ))}
              {rows && rows.results.length === 0 && <tr><td colSpan={nCols} className="mut"><div className="tr-none">{preset === "watchlist" ? "Your watchlist is empty. Star a stock to add it." : "No stocks match."} {set.length > 0 && <button className="dl-link" onClick={clearAll}>Clear the filters</button>}</div></td></tr>}
            </tbody>
          </table>
        </TableScroll>
        <div className="foot">
          <span>Volume and sector rotation sit under Columns. Star a stock to add it to the watchlist. Sort by: <button className="mut" style={{ textDecoration: "underline" }} onClick={() => sort("company_name")}>name</button> · <button className="mut" style={{ textDecoration: "underline" }} onClick={() => sort("sector")}>sector</button>.</span>
          {rows && <span className="r" style={{ gap: 10, whiteSpace: "nowrap" }}>
            {rows.total ? `${(page * PAGE + 1).toLocaleString("en-IN")}–${Math.min((page + 1) * PAGE, rows.total).toLocaleString("en-IN")} of ${rows.total.toLocaleString("en-IN")}` : ""}
            {rows.total > PAGE && <Pager page={page} pages={Math.ceil(rows.total / PAGE)} onPage={setPage} />}</span>}
        </div>
      </section>
    </>
  );
}
