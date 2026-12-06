// The chart workspace's data calls (docs/specs/tradingview/CONTRACTS.md). Prices are the stored close, adjusted for
// splits and bonuses only; the backend never sends the dividend-adjusted column.
import { req } from "../../../api/client";

export const CHART_TIMEFRAMES = ["5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H", "1D", "1W", "1M"] as const;
export type ChartTf = (typeof CHART_TIMEFRAMES)[number];
export const INTRADAY_TFS: ChartTf[] = ["5M", "10M", "15M", "30M", "45M", "1H", "2H", "4H"];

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
export function getCandles(symbol: string, tf: ChartTf, opts: { limit?: number; to?: number; since?: number } = {}) {
  const p = new URLSearchParams({ tf });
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
export interface CatalogItem { id: string; label: string; group: string; pane: "price" | "own"; inputs: Record<string, number | string>; note: string; levels: number[]; intraday_only: boolean; daily_only: boolean }
export interface IndicatorSpec { key: string; id: string; params: Record<string, number | string>; color: string; visible: boolean }
export interface SeriesOut { id: string; pane: "price" | "own"; levels: number[]; params: Record<string, number | string>; lines: Record<string, { t: number; v: number }[]>; histogram: Record<string, { t: number; v: number }[]> }

export const getCatalog = () => req<{ indicators: CatalogItem[] }>("/technical/chart/indicators/catalog");

/** `to`: just after the last candle shown, so the values line up with the chart's candles and, in replay, nothing
 *  after the replay point is read. */
export function getIndicators(symbol: string, tf: ChartTf, specs: IndicatorSpec[], limit: number, to?: number) {
  const p = new URLSearchParams({ tf, limit: String(Math.min(5000, Math.max(1, limit))), specs: JSON.stringify(specs.map((s) => ({ key: s.key, id: s.id, params: s.params }))) });
  if (to !== undefined) p.set("to", String(to));
  return req<{ series: Record<string, SeriesOut>; errors: Record<string, string> }>(`/technical/chart/${encodeURIComponent(symbol)}/indicators?${p.toString()}`);
}

export interface Template { name: string; specs: IndicatorSpec[]; updated_at: string }
export const listTemplates = () => req<{ templates: Template[] }>("/technical/chart/templates");
export const saveTemplate = (name: string, specs: IndicatorSpec[]) => req<Template>("/technical/chart/templates", { method: "PUT", body: JSON.stringify({ name, specs }) });
export const deleteTemplate = (name: string) => req<{ deleted: boolean }>(`/technical/chart/templates/${encodeURIComponent(name)}`, { method: "DELETE" });

// ── drawings (Phase 6) ────────────────────────────────────────────────────────────────────────────────────────────
import type { Drawing } from "./drawings/DrawingsPrimitive";
export const listDrawings = (symbol: string) => req<{ stock_id: string; drawings: Drawing[] }>(`/technical/chart/drawings?symbol=${encodeURIComponent(symbol)}`);
export const saveDrawing = (d: Drawing) => req<Drawing>("/technical/chart/drawings", { method: "PUT", body: JSON.stringify(d) });
export const deleteDrawing = (id: string) => req<{ deleted: boolean }>(`/technical/chart/drawings/${encodeURIComponent(id)}`, { method: "DELETE" });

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
export const getPatterns = (symbol: string, tf: ChartTf, limit: number, to?: number) =>
  req<PatternsResponse>(`/technical/chart/${encodeURIComponent(symbol)}/patterns?tf=${tf}&limit=${Math.min(5000, Math.max(1, limit))}${to !== undefined ? `&to=${to}` : ""}`);

// ── sector and index analysis (Phase 9) ───────────────────────────────────────────────────────────────────────────
export const isIndex = (symbol: string) => symbol.toUpperCase().startsWith("IDX:");
export interface IndexInfo { name: string; symbol: string; bars: number; first: string; last: string; ohlc: boolean }
export interface RsLatest { date: string; rs_ratio: number | null; rs_momentum: number | null; quadrant: string | null; rel_1m: number | null; rel_3m: number | null; rel_6m: number | null; rel_12m: number | null }
export interface ComparePoint { t: number; date: string; ratio: number; close: number; index: number; rs_ratio: number | null; rs_momentum: number | null }
export interface CompareResponse { stock_id: string; against: string; tf: ChartTf; windows: number[]; points: ComparePoint[]; latest: RsLatest | null }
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
export interface CellState { symbol: string; tf: ChartTf; type: ChartTypeId; specs: IndicatorSpec[]; compare: string | null }
export interface LayoutState { grid: 1 | 2 | 4; sync: { symbol: boolean; tf: boolean; crosshair: boolean }; active: number; charts: CellState[] }
export interface SavedLayout { name: string; layout: LayoutState; updated_at: string }
export const listLayouts = () => req<{ layouts: SavedLayout[] }>("/technical/chart/layouts");
export const saveLayout = (name: string, layout: LayoutState) => req<SavedLayout>("/technical/chart/layouts", { method: "PUT", body: JSON.stringify({ name, layout }) });
export const deleteLayout = (name: string) => req<{ deleted: boolean }>(`/technical/chart/layouts/${encodeURIComponent(name)}`, { method: "DELETE" });
