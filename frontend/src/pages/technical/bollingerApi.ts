// Multi-timeframe Bollinger Bands screener (backend app/technical/bollinger, routes under /api/technical/bollinger).
const BASE = "/api/technical/bollinger";

export const TIMEFRAMES = ["1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M"] as const;
export type Timeframe = (typeof TIMEFRAMES)[number];

// [signal, direction, detail, bandwidth %, percentile, %B, middle direction, extended, volume flag, relative volume, last completed]
export type Cell = [string, string, string | null, number | null, number | null, number | null, string | null, boolean | null, string | null, number | null, string | null];

export interface MatrixRow {
  id: string; sym: string; name: string; sector: string | null; mcap: number | null; mcap_cat: string | null; idx: string[];
  price?: number | null; chg?: number | null; vol?: number | null; rvol?: number | null; updated: string | null;
  tf: Partial<Record<Timeframe, Cell>>;
  // confluence (backend app/technical/bollinger/confluence.py)
  score?: number; status?: string; status_label?: string; stage?: string; intraday?: boolean; limited?: boolean;
}

export interface Confluence {
  score: number; parts: Partial<Record<"htf" | "setup" | "momentum" | "volume" | "entry", { points: number; max: number }>>;
  penalties: { kind: string; points: number; why: string }[]; coverage: string[]; intraday: boolean; limited_history: boolean;
  status: string; status_label: string; stage: string; status_reasons: string[]; reasons: string[];
}
export interface Matrix { timeframes: Timeframe[]; cell: string[]; scanned_at: string | null; rows: MatrixRow[] }

export interface TfSignal { class: string; label: string; direction: string; detail: string | null; reasons: string[]; volume: string | null; extended: boolean }
export interface TfMetrics {
  status: "OK" | "INSUFFICIENT_DATA"; reason?: string; completed_candles: number; last_completed: string | null; in_progress: string | null;
  price?: number; prev_close?: number | null; change_pct?: number | null; middle?: number; upper?: number; lower?: number;
  bandwidth_pct?: number; percent_b?: number; dist_middle_pct?: number; dist_upper_pct?: number; dist_lower_pct?: number | null;
  bandwidth_percentile?: number | null; percentile_window?: number; bandwidth_change_5_pct?: number | null; bandwidth_change_10_pct?: number | null;
  bandwidth_status?: string | null; squeeze_intensity?: number | null; middle_slope_pct?: number | null; middle_direction?: string | null;
  position?: string; trend_persistence?: number; volume?: number | null; volume_sma20?: number | null; relative_volume?: number | null;
  volume_basis?: string; momentum_5_pct?: number | null; momentum_10_pct?: number | null; rsi14?: number | null; partial_candles?: number;
  sources?: string[]; live?: { price: number; percent_b_vs_last_bands: number | null; outside: string | null; source: string; note: string };
  signal: TfSignal;
}
export interface Refinement {
  bias: "Bullish" | "Bearish" | "Mixed"; bias_reason: string; setup: string; location: string[]; trigger: string; confirmed: boolean;
  extension: "Low" | "Moderate" | "High"; extension_reason: string; invalidation: string[];
  levels: { name: string; value: number; timeframe: string }[]; summary: string; note: string;
}
export interface StockBands { stock_id: string; symbol: string; company_name: string; as_of: string; fetched_now: unknown; timeframes: Record<Timeframe, TfMetrics>;
  confluence: Confluence; refinement: Refinement }

export const STATUS_COLOR: Record<string, string> = {
  ENTRY_TRIGGER_CONFIRMED: "rgb(var(--tw-green-400))", BREAKOUT_CONFIRMED: "rgb(var(--tw-green-400))", STRONG_CONFLUENCE: "rgb(var(--tw-emerald-400))",
  ENTRY_TRIGGER_DEVELOPING: "rgb(var(--tw-teal-400))", PULLBACK_ENTRY_WATCH: "rgb(var(--tw-teal-300))", BREAKOUT_WATCH: "rgb(var(--tw-violet-400))",
  SQUEEZE_WATCH: "rgb(var(--tw-amber-400))", SETUP_DEVELOPING: "rgb(var(--tw-sky-400))", EXTENDED: "rgb(var(--tw-orange-400))",
  BEARISH: "rgb(var(--tw-red-400))", WEAK_ALIGNMENT: "rgb(var(--tw-gray-500))", NEUTRAL: "rgb(var(--tw-gray-500))",
};
export const PART_LABEL: Record<string, string> = {
  htf: "Higher timeframe context", setup: "Setup quality", momentum: "Momentum", volume: "Volume", entry: "Entry refinement",
};

export interface ChartCandle { t: string; o: number; h: number; l: number; c: number; v: number | null; done: boolean; partial: boolean; src: string;
  mid: number | null; up: number | null; lo: number | null }
export interface ChartData { symbol: string; timeframe: Timeframe; candles: ChartCandle[] }

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))) as { detail?: string };
    throw new Error(d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}

export const getBollingerMatrix = () => get<Matrix>("/matrix");
export const getBollingerStock = (symbol: string) => get<StockBands>(`/stock/${encodeURIComponent(symbol)}`);
export const getBollingerChart = (symbol: string, tf: Timeframe, bars = 200) =>
  get<ChartData>(`/chart/${encodeURIComponent(symbol)}?tf=${tf}&bars=${bars}`);

// ── signal look ──────────────────────────────────────────────────────────────
export const SIGNAL_LOOK: Record<string, { short: string; label: string; color: string }> = {
  SQUEEZE: { short: "SQ", label: "Squeeze", color: "rgb(var(--tw-amber-400))" },
  SQUEEZE_BUILDING: { short: "SB", label: "Squeeze building", color: "rgb(var(--tw-yellow-300))" },
  SQUEEZE_RELEASE: { short: "SR", label: "Squeeze release", color: "rgb(var(--tw-violet-400))" },
  BULLISH_BREAKOUT: { short: "BO", label: "Bullish breakout", color: "rgb(var(--tw-green-400))" },
  UPPER_BAND_RIDE: { short: "RIDE", label: "Upper band ride", color: "rgb(var(--tw-emerald-400))" },
  MIDDLE_BAND_PULLBACK: { short: "PB", label: "Middle band pullback", color: "rgb(var(--tw-teal-400))" },
  LOWER_BAND_REVERSAL_WATCH: { short: "RW", label: "Lower band reversal watch", color: "rgb(var(--tw-sky-400))" },
  LOWER_BAND_PRESSURE: { short: "LP", label: "Lower band pressure", color: "rgb(var(--tw-rose-400))" },
  BEARISH_BREAKDOWN: { short: "BD", label: "Bearish breakdown", color: "rgb(var(--tw-red-500))" },
  BAND_EXPANSION: { short: "EX", label: "Band expansion", color: "rgb(var(--tw-indigo-400))" },
  NEUTRAL: { short: "·", label: "Neutral", color: "rgb(var(--tw-gray-500))" },
  INSUFFICIENT_DATA: { short: "n/a", label: "Insufficient data", color: "rgb(var(--tw-gray-600))" },
};

export function arrow(direction: string | undefined | null): string {
  return direction === "bullish" ? "↑" : direction === "bearish" ? "↓" : "";
}
