// The chart workspace's data calls (docs/specs/tradingview/CONTRACTS.md). Prices are the stored close, adjusted for
// splits and bonuses; the ADJ view (W1) adds dividends, computed by the backend from NSE's dividend amounts.
import { req } from "../../../api/client";

/** Notation (user, 7 Dec): small m = minutes (5m … 375m), H hours, D days, W weeks, capital M months (1M 2M 3M 4M 6M
 *  12M). The earlier forms still read and are converted by normalizeTf: "15M" (a multiple of 5 = minutes; no month
 *  count is one) and "3MO". */
export const CHART_TIMEFRAMES = ["5m", "10m", "15m", "30m", "45m", "1H", "2H", "4H", "1D", "1W", "1M"] as const;
export type ChartTf = string;
export const INTRADAY_TFS: ChartTf[] = ["5m", "10m", "15m", "30m", "45m", "1H", "2H", "4H"];
const MONTHS = [1, 2, 3, 4, 6, 12];

export function parseTf(tf: string): { kind: "min" | "day" | "week" | "month"; n: number } | null {
  const m = /^(\d{1,3})(m|M|H|D|W|MO)$/.exec(tf || "");
  if (!m) return null;
  const n = Number(m[1]), u = m[2];
  const minutes = n >= 5 && n <= 375 && n % 5 === 0 ? { kind: "min" as const, n } : null;
  if (u === "m") return minutes;
  if (u === "M") return MONTHS.includes(n) ? { kind: "month", n } : minutes;
  if (u === "H") return n >= 1 && n <= 6 ? { kind: "min", n: 60 * n } : null;
  if (u === "D") return n >= 1 && n <= 30 ? { kind: "day", n } : null;
  if (u === "W") return n >= 1 && n <= 26 ? { kind: "week", n } : null;
  return MONTHS.includes(n) ? { kind: "month", n } : null;
}
/** The chart's notation for any accepted form ("15M" → "15m", "3MO" → "3M"); unknown strings pass through. */
export function normalizeTf(tf: string): string {
  const p = parseTf(tf);
  if (!p) return tf;
  if (p.kind === "min") return /H$/.test(tf) ? tf : `${p.n}m`;
  return `${p.n}${p.kind === "day" ? "D" : p.kind === "week" ? "W" : "M"}`;
}
export const isIntraday = (tf: string) => parseTf(tf)?.kind === "min";
/** Daily, weekly and monthly candles that the comparison and the index charts line up with. */
export const isStandardDaily = (tf: string) => tf === "1D" || tf === "1W" || tf === "1M";
export function tfLabel(tf: string): string {
  const p = parseTf(tf);
  if (!p) return tf;
  if (p.kind === "min") return p.n % 60 === 0 ? `${p.n / 60} hour${p.n > 60 ? "s" : ""}` : `${p.n} minutes`;
  const unit = p.kind === "day" ? "day" : p.kind === "week" ? "week" : "month";
  return `${p.n} ${unit}${p.n > 1 ? "s" : ""}`;
}

export interface ChartCandle {
  t: number; o: number; h: number; l: number; c: number; v: number | null;
  done: boolean; partial: boolean; src: string;
}

export interface CandlesResponse {
  stock_id: string; symbol: string; name: string; tf: ChartTf; adjusted: string; is_index?: boolean;
  intraday: boolean; fetched_intraday: Record<string, unknown> | null;
  candles: ChartCandle[]; sources: Record<string, number>; has_more: boolean;
  corporate_actions: { date: string; type: string; factor: number }[];
  live: { running: boolean; market_open: boolean; updated_at: string | null };
}

const inflight = new Map<string, Promise<CandlesResponse>>();
/** Charts showing the same symbol and timeframe (a 2- or 4-chart layout) share one request while it is in flight. */
export function getCandles(symbol: string, tf: ChartTf, opts: { limit?: number; to?: number; since?: number; adj?: boolean; upto?: number } = {}) {
  const p = new URLSearchParams({ tf });
  if (opts.upto !== undefined) p.set("upto", String(opts.upto));
  if (opts.adj) p.set("adj", "true");
  if (opts.limit) p.set("limit", String(opts.limit));
  if (opts.to !== undefined) p.set("to", String(opts.to));
  if (opts.since !== undefined) p.set("since", String(opts.since));
  const url = `/technical/chart/${encodeURIComponent(symbol)}/candles?${p.toString()}`;
  if (!inflight.has(url)) inflight.set(url, req<CandlesResponse>(url).finally(() => inflight.delete(url)));
  return inflight.get(url)!;
}

/** The live refresh: candles from `since` replace the ones at or after it (the forming candle changes; a new one is
 *  appended when its bucket starts). Nothing else moves. */
export function mergeSince(cur: ChartCandle[], fresh: ChartCandle[]): ChartCandle[] {
  if (!fresh.length) return cur;
  const from = fresh[0].t;
  return [...cur.filter((c) => c.t < from), ...fresh];
}

export const LIVE_POLL_MS = 60_000;

// ── indicators (Phase 5) ───────────────────────────────────────────────────────────────────────────────────────────
export interface CatalogItem { id: string; label: string; group: string; pane: "price" | "own"; inputs: Record<string, number | string>; note: string; levels: number[]; intraday_only: boolean; daily_only: boolean;
  tab?: "indicators" | "strategies" | "profiles" | "patterns" | "options" | "fundamentals" | "scripts" }
/** A `source` input may name another indicator on the chart (W5: "apply to another indicator"). */
export interface SourceRef { study: string; params: Record<string, unknown>; line?: string; key?: string }
export type ParamValue = number | string | SourceRef;
export interface IndicatorSpec { key: string; id: string; params: Record<string, ParamValue>; color: string; visible: boolean;
  width?: number;                 // W5 style: main line width
  showOn?: string[];              // W5 visibility: interval units it shows on (m, H, D, W, M); absent = all
}
export interface Segment { t0: number; p0: number; t1: number; p1: number; text?: string; dash?: boolean }
export interface Marker { t: number; p: number; text: string; pos: "above" | "below"; dir: "up" | "down" | "" }
/** W6: a volume or TPO profile: rows [p0, p1, value, letters?] between two candle times. */
export interface Profile { t0: number; t1: number; kind: "volume" | "tpo"; rows: [number, number, number, string?][]; poc: number; vah: number; val: number }
export interface StrategyTrade { side: "long" | "short"; entry_t: number; entry: number; exit_t: number | null; exit: number; pnl: number; pnl_pct: number; bars: number; open?: boolean }
export interface StrategyResult { summary: [string, string][]; trades: StrategyTrade[]; equity: { t: number; v: number }[]; note: string }
export interface SeriesOut { id: string; pane: "price" | "own"; levels: number[]; params: Record<string, ParamValue>; lines: Record<string, { t: number; v: number }[]>; histogram: Record<string, { t: number; v: number }[]>;
  segments?: Segment[]; markers?: Marker[]; table?: [string, string][]; profiles?: Profile[]; strategy?: StrategyResult | null; note?: string | null }

export const getCatalog = () => req<{ indicators: CatalogItem[] }>("/technical/chart/indicators/catalog");

/** `to`: just after the last candle shown, so the values line up with the chart's candles and, in replay, nothing
 *  after the replay point is read. */
export function getIndicators(symbol: string, tf: ChartTf, specs: IndicatorSpec[], limit: number, to?: number, adj?: boolean, upto?: number | null) {
  const p = new URLSearchParams({ tf, limit: String(Math.min(5000, Math.max(1, limit))), specs: JSON.stringify(specs.map((s) => ({ key: s.key, id: s.id, params: s.params }))) });
  if (upto !== undefined && upto !== null) p.set("upto", String(upto));       // replay (W8): as of that moment
  else if (to !== undefined) p.set("to", String(to));
  if (adj) p.set("adj", "true");
  return req<{ series: Record<string, SeriesOut>; errors: Record<string, string> }>(`/technical/chart/${encodeURIComponent(symbol)}/indicators?${p.toString()}`);
}

// ── my scripts (W6) ───────────────────────────────────────────────────────────────────────────────────────────────
export interface Script { name: string; code: string; pane: "own" | "price"; updated_at: string; plots?: string[] }
export const listScripts = () => req<{ scripts: Script[] }>("/technical/chart/scripts");
export const saveScript = (name: string, code: string, pane: string) => req<Script>("/technical/chart/scripts", { method: "PUT", body: JSON.stringify({ name, code, pane }) });
export const deleteScript = (name: string) => req<{ deleted: boolean }>(`/technical/chart/scripts/${encodeURIComponent(name)}`, { method: "DELETE" });
export const checkScript = (code: string) => req<{ ok: boolean; plots?: string[]; error?: string }>("/technical/chart/scripts/check", { method: "POST", body: JSON.stringify({ code }) });

export interface Template { name: string; specs: IndicatorSpec[]; updated_at: string }
export const listTemplates = () => req<{ templates: Template[] }>("/technical/chart/templates");
export const saveTemplate = (name: string, specs: IndicatorSpec[]) => req<Template>("/technical/chart/templates", { method: "PUT", body: JSON.stringify({ name, specs }) });
export const deleteTemplate = (name: string) => req<{ deleted: boolean }>(`/technical/chart/templates/${encodeURIComponent(name)}`, { method: "DELETE" });

// ── drawings (Phase 6) ────────────────────────────────────────────────────────────────────────────────────────────
import type { Drawing } from "./drawings/DrawingsPrimitive";
import type { DrawStore } from "./drawings/workflow";
export const listDrawings = (symbol: string) => req<{ stock_id: string; drawings: Drawing[] }>(`/technical/chart/drawings?symbol=${encodeURIComponent(symbol)}`);
export const saveDrawing = (d: Drawing) => req<Drawing>("/technical/chart/drawings", { method: "PUT", body: JSON.stringify(d) });
export const saveDrawStore = (s: DrawStore) => req<DrawStore>("/technical/chart/drawing-prefs", { method: "PUT", body: JSON.stringify(s) });
export const deleteDrawing = (id: string) => req<{ deleted: boolean }>(`/technical/chart/drawings/${encodeURIComponent(id)}`, { method: "DELETE" });
/** W3 Image drawing: upload a picture (PNG, JPEG, WebP, GIF ≤ 2 MB) to the user's own store; returns its URL. */
export async function uploadChartImage(file: File): Promise<string> {
  const data = await new Promise<string>((ok, bad) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(",")[1] ?? "");
    r.onerror = () => bad(new Error("could not read the file"));
    r.readAsDataURL(file);
  });
  const out = await req<{ name: string; url: string }>("/technical/chart/images", { method: "POST", body: JSON.stringify({ content_type: file.type, data }) });
  return out.url;
}

// ── multi-timeframe matrix (Phase 7) ──────────────────────────────────────────────────────────────────────────────
export interface MtfRow {
  tf: ChartTf; status: string; candles: number; as_of: number | null; forming: ChartCandle | null; close?: number;
  ema20?: number | null; ema50?: number | null; sma200?: number | null; above_ema20?: boolean; above_ema50?: boolean; above_sma200?: boolean;
  trend?: "up" | "down" | "mixed"; momentum?: "up" | "down" | "neutral"; rsi?: number | null; macd_bull?: boolean; macd_hist?: number | null;
  bb_pct_b?: number | null; supertrend?: "up" | "down" | null; adx?: number | null; di?: string | null; rel_volume?: number | null;
  volume_confirms?: boolean; candle_dir?: "up" | "down"; breakout?: boolean; breakdown?: boolean; resistance?: number | null; support?: number | null;
}
export interface MtfMatrix { stock_id: string; rows: MtfRow[]; agreement: { trend_up: number; trend_down: number; mixed: number; timeframes: number }; rules: string; live: CandlesResponse["live"] }
export const getMtf = (symbol: string) => req<MtfMatrix>(`/technical/chart/${encodeURIComponent(symbol)}/mtf`);

// ── patterns (Phase 8) ────────────────────────────────────────────────────────────────────────────────────────────
export type PatternDir = "bullish" | "bearish" | "neutral";
export interface CandlePattern {
  id: string; name: string; t: number; t0: number; first: number; last: number; direction: PatternDir; high: number; low: number;
  volume_confirms: boolean | null; confirmation: string | null; prior_trend: string | null; confidence: "normal" | "lower"; reasons: string[];
}
export interface ChartPattern {
  id: string; name: string; direction: PatternDir; points: [number, number][]; lines: [number, number][][];
  levels: { price: number; label: string; from: number }[]; status: string; status_at: number | null;
  confidence: "normal" | "lower"; notes: string[]; needs_manual_confirmation: boolean;
}
export interface PatternRule { id: string; name: string; direction: string; candles: number; prior_trend: string | null; conditions: string; confirmation: string; limits: string }
export interface PatternsResponse { tf: ChartTf; candlestick: CandlePattern[]; chart: ChartPattern[]; note: string; errors?: string[] }
export const getPatternCatalog = () => req<{ candlestick: PatternRule[]; note: string }>("/technical/chart/patterns/catalog");
export const getPatterns = (symbol: string, tf: ChartTf, limit: number, to?: number, adj?: boolean) =>
  req<PatternsResponse>(`/technical/chart/${encodeURIComponent(symbol)}/patterns?tf=${tf}&limit=${Math.min(5000, Math.max(1, limit))}${to !== undefined ? `&to=${to}` : ""}${adj ? "&adj=true" : ""}`);

// ── sector and index analysis (Phase 9) ───────────────────────────────────────────────────────────────────────────
export const isIndex = (symbol: string) => symbol.toUpperCase().startsWith("IDX:");
export interface IndexInfo { name: string; symbol: string; bars: number; first: string; last: string; ohlc: boolean }
export interface RsLatest { date: string; rs_ratio: number | null; rs_momentum: number | null; quadrant: string | null; rel_1m: number | null; rel_3m: number | null; rel_6m: number | null; rel_12m: number | null }
export interface ComparePoint { t: number; date: string; ratio: number; close: number; index: number; rs_ratio: number | null; rs_momentum: number | null }
export interface CompareResponse { stock_id: string; against: string; against_id?: string; against_is_index?: boolean; tf: ChartTf; windows: number[]; points: ComparePoint[]; latest: RsLatest | null }
export interface BreadthRow { date: string; stocks: number; advances: number; declines: number; unchanged: number; new_highs: number; new_lows: number; above_20: number | null; above_50: number | null; above_200: number | null; bullish: number | null; bearish: number | null }
export interface PeerRow { stock_id: string; symbol: string; rel_1m: number | null; rel_3m: number; ret_3m: number; rank: number }
export interface SectorResponse {
  stock_id: string; is_index: boolean; sector: string | null; industry: string | null; basic_industry: string | null;
  sector_index: string | null; sector_index_kind: string | null; rs_benchmark: { index: string | null; kind: string } | null; compare_default: string;
  vs_sector: RsLatest | null; vs_market: RsLatest | null; vs_broad: RsLatest | null;
  breadth?: { sector: string; members: number; latest: BreadthRow | null; history: BreadthRow[] };
  peers?: { group: string | null; level: string | null; against?: string; rows: PeerRow[] };
}
let indexCache: Promise<{ indices: IndexInfo[] }> | null = null;
export const getIndices = () => (indexCache ??= req<{ indices: IndexInfo[] }>("/technical/chart/sector/indices").catch((e) => { indexCache = null; throw e; }));
export const getCompare = (symbol: string, against: string, tf: ChartTf) =>
  req<CompareResponse>(`/technical/chart/${encodeURIComponent(symbol)}/compare?against=${encodeURIComponent(against)}&tf=${tf}`);
const sectorCache = new Map<string, Promise<SectorResponse>>();
/** Kept for ten minutes per symbol: the Compare menu and the Sector panel share one read. */
export const getSector = (symbol: string) => {
  const key = `${symbol.toUpperCase()}|${Math.floor(Date.now() / 600_000)}`;
  if (!sectorCache.has(key)) sectorCache.set(key, req<SectorResponse>(`/technical/chart/${encodeURIComponent(symbol)}/sector`).catch((e) => { sectorCache.delete(key); throw e; }));
  return sectorCache.get(key)!;
};

// ── layouts (Phase 10) ────────────────────────────────────────────────────────────────────────────────────────────
import type { ChartType as ChartTypeId } from "./engine/transforms";
export interface ScaleState { mode: 0 | 1 | 2 | 3; invert: boolean; auto: boolean; left: boolean; lockRatio: boolean }
export const DEFAULT_SCALE: ScaleState = { mode: 0, invert: false, auto: true, left: false, lockRatio: false };
export interface CellState { symbol: string; tf: ChartTf; type: ChartTypeId; specs: IndicatorSpec[]; compare: string | null; overlays?: string[]; adj?: boolean; scale?: ScaleState; typeOpts?: TypeOpts }
export interface LayoutState { grid: 1 | 2 | 4; sync: { symbol: boolean; tf: boolean; crosshair: boolean }; active: number; charts: CellState[] }
export interface SavedLayout { name: string; layout: LayoutState; updated_at: string }
export const listLayouts = () => req<{ layouts: SavedLayout[] }>("/technical/chart/layouts");
export const saveLayout = (name: string, layout: LayoutState) => req<SavedLayout>("/technical/chart/layouts", { method: "PUT", body: JSON.stringify({ name, layout }) });
export const deleteLayout = (name: string) => req<{ deleted: boolean }>(`/technical/chart/layouts/${encodeURIComponent(name)}`, { method: "DELETE" });

// ── W1: events, screener signals, settings ───────────────────────────────────────────────────────────────────────
export interface ChartEvents {
  earnings: { date: string; purpose: string; status: string; quarter: string | null; upcoming: boolean }[];
  dividends: { date: string; amount: number | null; purpose: string }[];
  splits: { date: string; type: string; factor: number | null; purpose: string }[];
  source?: string;
}
export const getEvents = (symbol: string) => req<ChartEvents>(`/technical/chart/${encodeURIComponent(symbol)}/events`);
export interface TrendlineSignal { tf: string; number: number; lead: boolean; state: string; kind: string | null; start: { t: number; p: number }; end: { t: number; p: number }; resistance: number | null; distance_pct: number | null; quality: number | null }
export interface ChartSignals {
  stage: { stage: number | null; sub_stage: string | null; confidence: number | null; reason: string | null; since: string | null; weeks: number | null; as_of: string | null; provisional: boolean } | null;
  trendlines: TrendlineSignal[];
  bollinger: { tf: string; signal: string; direction: string; as_of: string | null }[];
  mtf: { indicator: string; tf: string; signal: string; direction: string; as_of: string | null }[];
  confluence: { indicator: string; score: number | null; status: string }[];
}
export const getSignals = (symbol: string) => req<ChartSignals>(`/technical/chart/${encodeURIComponent(symbol)}/signals`);

export interface ChartSettings {
  symbol?: { up?: string; down?: string; wickUp?: string; wickDown?: string; borderUp?: string; borderDown?: string };
  status?: { ohlc?: boolean; change?: boolean; volume?: boolean; indicatorValues?: boolean; signals?: boolean };
  scales?: { symbolLabel?: boolean; lastValue?: boolean; countdown?: boolean; highLow?: boolean };
  canvas?: { background?: string; gridVert?: boolean; gridHorz?: boolean; crosshair?: "normal" | "magnet" | "hidden"; watermark?: boolean;
    crosshairColor?: string; crosshairOpacity?: number; crosshairWidth?: number; crosshairStyle?: "solid" | "dashed" | "dotted" };
  drawing?: unknown;                 // templates, last looks, favourites: drawings/workflow.ts readStore, saved by saveDrawStore
  events?: { earnings?: boolean; dividends?: boolean; splits?: boolean; trendlines?: boolean };
}
export const getChartSettings = () => req<{ settings: ChartSettings; updated_at: string | null }>("/technical/chart/settings");
export const saveChartSettings = (settings: ChartSettings) => req<{ settings: ChartSettings }>("/technical/chart/settings", { method: "PUT", body: JSON.stringify({ settings }) });

// ── W2: price-built chart types and session profiles ──────────────────────────────────────────────────────────────
export interface TypeOpts { box?: number; reversal?: number; lines?: number; sessions?: number }
export interface ConstructItem {
  t: number; o?: number; h?: number; l?: number; c?: number; up?: boolean; forming?: boolean;
  v?: number; from?: number; thick?: boolean; top?: number; bottom?: number; box?: number; boxes?: number;
  row?: number; poc?: number; vah?: number; val?: number; rows?: { p: number; n: number; letters?: string }[];
}
export interface ConstructResponse { stock_id: string; type: string; items: ConstructItem[]; params: Record<string, number | null>; source: string; note: string | null }
export function getConstruct(symbol: string, type: string, tf: ChartTf, adj: boolean, o: TypeOpts = {}) {
  const p = new URLSearchParams({ type, tf });
  if (adj) p.set("adj", "true");
  for (const [k, v] of Object.entries(o)) if (v !== undefined && v !== null && !Number.isNaN(v)) p.set(k, String(v));
  return req<ConstructResponse>(`/technical/chart/${encodeURIComponent(symbol)}/construct?${p.toString()}`);
}


// ── alerts (W7) ───────────────────────────────────────────────────────────────────────────────────────────────────
export type AlertOp = "crossing" | "crossing_up" | "crossing_down" | "greater" | "less" | "entering_channel" | "exiting_channel" | "moving_up_pct" | "moving_down_pct";
export type AlertFrequency = "once" | "once_per_bar" | "once_per_bar_close" | "every_time";
export interface AlertSource { type: "price" | "indicator"; id?: string; params?: Record<string, unknown>; line?: string | null }
export interface AlertTarget { type: "value" | "indicator" | "drawing"; value?: number; id?: string; params?: Record<string, unknown>; line?: string | null; drawing_id?: string }
export interface AlertCondition { source: AlertSource; op: AlertOp; target: AlertTarget; pct?: number | null; bars?: number | null }
export interface AlertNotify { popup: boolean; sound: boolean; email: boolean }
export interface ChartAlert { id: number; stock_id: string; symbol: string; tf: string; condition: AlertCondition; frequency: AlertFrequency; expires_at: string | null;
  message: string | null; notify: AlertNotify; status: "active" | "paused" | "triggered" | "expired" | "error"; last_fired_bar: number | null; last_checked_at: string | null; created_at: string }
export interface AlertEvent { id: number; alert_id: number; fired_at: string; bar_t: number; price: number | null; text: string; delivery: Record<string, unknown>; seen: boolean }
export interface AlertBody { symbol: string; tf: string; condition: AlertCondition; frequency: AlertFrequency; expires_at: string | null; message: string; notify: AlertNotify }
export const listAlerts = () => req<{ alerts: ChartAlert[]; email_ready: boolean }>("/technical/chart/alerts");
export const createAlert = (b: AlertBody) => req<ChartAlert>("/technical/chart/alerts", { method: "POST", body: JSON.stringify(b) });
export const updateAlert = (id: number, b: Partial<AlertBody> | { status: string }) => req<ChartAlert>(`/technical/chart/alerts/${id}`, { method: "PATCH", body: JSON.stringify(b) });
export const deleteAlert = (id: number) => req<{ deleted: boolean }>(`/technical/chart/alerts/${id}`, { method: "DELETE" });
export const alertEvents = (sinceId = 0) => req<{ events: AlertEvent[] }>(`/technical/chart/alert-events?since_id=${sinceId}`);
export const markAlertsSeen = () => req<{ ok: boolean }>("/technical/chart/alert-events/seen", { method: "POST" });
export const checkAlertsNow = () => req<{ fired: number }>("/technical/chart/alerts/check", { method: "POST" });
export const parseAlert = (text: string) => req<{ condition?: AlertCondition; frequency?: AlertFrequency; tf?: string | null; explain?: string; question?: string; error?: string; provider?: string }>(
  "/technical/chart/alerts/parse", { method: "POST", body: JSON.stringify({ text }) });
export const testAlertEmail = () => req<{ result: string }>("/technical/chart/alerts/test-email", { method: "POST" });


// ── watchlists and market panels (W9) ────────────────────────────────────────────────────────────────────────────
export interface WatchItem { symbol: string; flag: string }
export interface Watchlist { id: number; name: string; items: WatchItem[]; updated_at: string }
export interface Quote { date: string; last: number; chg: number | null; chg_pct: number | null; volume: number | null }
export interface HotItem { symbol: string; last: number; chg_pct: number; value_cr: number; high52: boolean; low52: boolean }
export interface Hotlists { date: string | null; note?: string; gainers: HotItem[]; losers: HotItem[]; active: HotItem[]; highs: HotItem[]; lows: HotItem[] }
export interface NewsItem { headline: string; summary: string | null; url: string | null; published_at: string | null; source: string | null; symbols?: string[] }
export const listWatchlists = () => req<{ watchlists: Watchlist[] }>("/technical/chart/watchlists");
export const saveWatchlist = (w: { id?: number; name: string; items: WatchItem[] }) => req<Watchlist>("/technical/chart/watchlists", { method: "PUT", body: JSON.stringify(w) });
export const deleteWatchlist = (id: number) => req<{ deleted: boolean }>(`/technical/chart/watchlists/${id}`, { method: "DELETE" });
export const getQuotes = (symbols: string[]) => req<{ quotes: Record<string, Quote> }>(`/technical/chart/quotes?symbols=${encodeURIComponent(symbols.join(","))}`);
/** Quotes for any number of symbols, 300 a request (an index group can have about 750 members). */
export const getQuotesMany = async (symbols: string[]) => {
  const parts = await Promise.all(Array.from({ length: Math.ceil(symbols.length / 300) }, (_, i) => getQuotes(symbols.slice(i * 300, i * 300 + 300))));
  return { quotes: Object.assign({}, ...parts.map((p) => p.quotes)) as Record<string, Quote> };
};
// R8: read-only watchlist groups (the user's portfolio, every NSE index, each index's members)
export interface WatchGroups { portfolio: number; indices: number; index_lists: { code: string; name: string; members: number }[] }
export const getWatchGroups = () => req<WatchGroups>("/technical/chart/watchgroups");
export const getWatchGroup = (kind: string, code?: string) =>
  req<{ name: string | null; items: string[]; note: string }>(`/technical/chart/watchgroups/${kind}${code ? `?code=${encodeURIComponent(code)}` : ""}`);
export const getHotlists = () => req<Hotlists>("/technical/chart/hotlists");
export const getCalendar = (symbol?: string) => req<{ today: string; next_for_symbol: { date: string; purpose: string } | null; results: { symbol: string; date: string; purpose: string; eps_estimate: number | null; status: string }[]; economic_note: string }>(
  `/technical/chart/calendar${symbol ? `?symbol=${encodeURIComponent(symbol)}` : ""}`);
export const getNews = (symbol?: string) => req<{ company: NewsItem[]; market: NewsItem[] }>(`/technical/chart/news${symbol ? `?symbol=${encodeURIComponent(symbol)}` : ""}`);


// ── AI range (W10) ────────────────────────────────────────────────────────────────────────────────────────────────
export interface RangeFact { id: string; text: string; source: string; kind: string }
export interface RangeAnswer { facts: RangeFact[]; answer: string; provider: string | null; problems: string[]; note: string }
export const getRangeFacts = (symbol: string, tf: string, t0: number, t1: number) =>
  req<{ facts: RangeFact[] }>(`/technical/chart/range/facts?symbol=${encodeURIComponent(symbol)}&tf=${encodeURIComponent(tf)}&t0=${t0}&t1=${t1}`);
export const explainRange = (b: { symbol: string; tf: string; t0: number; t1: number; mode: string; question?: string }) =>
  req<RangeAnswer>("/technical/chart/range/explain", { method: "POST", body: JSON.stringify(b) });


// ── stock screens (W11) ───────────────────────────────────────────────────────────────────────────────────────────
export interface RatingRow { name: string; value: number | null; reading: "bullish" | "bearish" | "neutral" | "—"; note?: string }
export interface Counts { bullish: number; bearish: number; neutral: number }
export interface TechTf { as_of: number; close: number; mas: RatingRow[]; oscillators: RatingRow[]; counts: { ma: Counts; oscillators: Counts; summary: Counts }; error?: string }
export interface SeasonYear { year: number; return: number; partial: boolean; months: (number | null)[]; path: [number, number][] }
export interface Filing { type: string; kind: string; category: string; title: string; date: string | null; period: string | null; url: string | null }
export const getScreen = <T,>(screen: string, symbol: string) => req<T>(`/technical/chart/screen/${screen}?symbol=${encodeURIComponent(symbol)}`);


// ── W12: options, bonds, ETFs, community ────────────────────────────────────────────────────────────────────────────
export interface Greeks { delta: number; gamma: number; theta: number; vega: number }
export interface OptLeg { oi: number; chg_oi: number; volume: number; iv: number | null; ltp: number | null; chg: number; bid: number | null; ask: number | null; greeks?: Greeks | null }
export interface OptionChain { error?: string; symbol: string; expiry: string; expiries: string[]; timestamp: string; spot: number; atm: number; pcr: number | null;
  max_pain: number | null; call_oi: number; put_oi: number; rows: { strike: number; ce: OptLeg | null; pe: OptLeg | null }[]; source: string; lot_note: string; model?: string }
export interface Vol { error?: string; expiry: string; expiries: string[]; spot: number; smile: { strike: number; ce_iv: number | null; pe_iv: number | null }[]; atm_iv: { ce: number | null; pe: number | null }; hv: Record<string, number>; source: string }
export const getScreenX = <T,>(screen: string, symbol: string, expiry?: string) =>
  req<T>(`/technical/chart/screen/${screen}?symbol=${encodeURIComponent(symbol)}${expiry ? `&expiry=${encodeURIComponent(expiry)}` : ""}`);
export interface Note { id: number; title: string; body: string; kind: string; updated_at: string }
export const listNotes = (symbol: string) => req<{ notes: Note[]; chart_ideas: { id: string; text: string | null; at: number | null }[]; note: string }>(`/technical/chart/notes?symbol=${encodeURIComponent(symbol)}`);
export const saveNote = (n: { id?: number; symbol: string; title: string; body: string; kind: string }) => req<{ id: number }>("/technical/chart/notes", { method: "PUT", body: JSON.stringify(n) });
export const deleteNote = (id: number) => req<{ deleted: boolean }>(`/technical/chart/notes/${id}`, { method: "DELETE" });


// ── F&O history from NSE's daily files (read on demand) ──────────────────────────────────────────────────────────
export interface FoDay { date: string; underlying: number | null; call_oi: number; put_oi: number; pcr: number | null; near_expiry: string | null; near_pcr: number | null;
  max_pain: number | null; fut_oi: number; fut_close: number | null; basis_pct: number | null; option_volume: number; atm_iv: number | null }
export interface FoSummary { error?: string; symbol: string; days: FoDay[]; source: string; model: string; note: string }
export interface FoContract { error?: string; symbol: string; expiry: string; strike: number | null; type: string; days: { date: string; close: number; settle: number; oi: number; chg_oi: number; volume: number; underlying: number | null }[] }
export interface FoParticipants { error?: string; days: ({ date: string } & Record<string, Record<string, number> | string>)[]; source: string; note: string }
export const getFoSummary = (symbol: string, days = 60) => req<FoSummary>(`/technical/chart/fo/summary?symbol=${encodeURIComponent(symbol)}&days=${days}`);
export const getFoContract = (symbol: string, expiry: string, strike: number | null, type: string, days = 60) =>
  req<FoContract>(`/technical/chart/fo/contract?symbol=${encodeURIComponent(symbol)}&expiry=${encodeURIComponent(expiry)}${strike !== null ? `&strike=${strike}&type=${type}` : ""}&days=${days}`);
export const getFoParticipants = (days = 30) => req<FoParticipants>(`/technical/chart/fo/participants?days=${days}`);
