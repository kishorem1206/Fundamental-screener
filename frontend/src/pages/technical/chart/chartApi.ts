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
  stock_id: string; symbol: string; name: string; tf: ChartTf; adjusted: string;
  intraday: boolean; fetched_intraday: Record<string, unknown> | null;
  candles: ChartCandle[]; sources: Record<string, number>; has_more: boolean;
  corporate_actions: { date: string; type: string; factor: number }[];
  live: { running: boolean; market_open: boolean; updated_at: string | null };
}

export function getCandles(symbol: string, tf: ChartTf, opts: { limit?: number; to?: number; since?: number } = {}) {
  const p = new URLSearchParams({ tf });
  if (opts.limit) p.set("limit", String(opts.limit));
  if (opts.to !== undefined) p.set("to", String(opts.to));
  if (opts.since !== undefined) p.set("since", String(opts.since));
  return req<CandlesResponse>(`/technical/chart/${encodeURIComponent(symbol)}/candles?${p.toString()}`);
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

export function getIndicators(symbol: string, tf: ChartTf, specs: IndicatorSpec[], limit: number) {
  const p = new URLSearchParams({ tf, limit: String(Math.min(5000, Math.max(1, limit))), specs: JSON.stringify(specs.map((s) => ({ key: s.key, id: s.id, params: s.params }))) });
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
