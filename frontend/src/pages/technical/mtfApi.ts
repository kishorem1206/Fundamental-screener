// Multi-timeframe RSI and MACD screeners (backend app/technical/mtf, routes /api/technical/mtf/{rsi|macd}/...).
import { TIMEFRAMES, type Timeframe } from "./bollingerApi";

export { TIMEFRAMES, type Timeframe };
export type Indicator = "rsi" | "macd";
const BASE = "/api/technical/mtf";

// [signal, direction, detail, ...indicator fields (MtfMatrix.cell), divergences]
export type MtfCell = (string | number | boolean | null | string[])[];
export interface MtfRow {
  id: string; sym: string; name: string; sector: string | null; mcap: number | null; mcap_cat: string | null; idx: string[];
  price?: number | null; chg?: number | null; vol?: number | null; rvol?: number | null; updated: string | null;
  tf: Partial<Record<Timeframe, MtfCell>>;
  score?: number; status?: string; status_label?: string; stage?: string; intraday?: boolean; limited?: boolean;
}
export interface MtfMatrix { indicator: string; timeframes: Timeframe[]; cell: string[]; scanned_at: string | null; rows: MtfRow[] }

export interface MtfSignal { class: string; label: string; direction: string; detail: string | null; reasons: string[] }
export interface Divergence { type: string; status: string; age: number; strength: number;
  p1: { date: string; price: number; rsi: number }; p2: { date: string; price: number; rsi: number } }
export interface MtfReading {
  status: "OK" | "INSUFFICIENT_DATA"; reason?: string; completed_candles: number; last_completed: string | null; in_progress: string | null;
  signal: MtfSignal; price?: number;
  // RSI
  rsi?: number; rsi_prev?: number; rsi_change?: number; rsi_3_ago?: number; direction?: string; zone?: string; momentum?: string;
  days_since_above_line?: number; divergences?: Divergence[]; rsi_max_20?: number; rsi_min_20?: number;
  // MACD
  macd?: number; signal_line?: number; histogram?: number; histogram_prev?: number; histogram_direction?: string; above_signal?: boolean;
  above_zero?: boolean; macd_pct_of_price?: number | null; last_cross?: string | null; last_cross_ago?: number | null;
  zero_cross?: string | null; histogram_rising_candles?: number;
  live?: { price: number; rsi?: number | null; macd?: number; histogram?: number; source: string; note: string };
}
export interface MtfConfluence {
  score: number; parts: Partial<Record<"htf" | "setup" | "intermediate" | "entry" | "risk", { points: number; max: number }>>;
  penalties: { kind: string; points: number; why: string }[]; coverage: string[]; intraday: boolean; limited_history: boolean;
  status: string; status_label: string; stage: string; status_reasons: string[]; reasons: string[];
}
export interface MtfStock { indicator: string; stock_id: string; symbol: string; company_name: string; as_of: string;
  timeframes: Record<Timeframe, MtfReading>; confluence: MtfConfluence }

export interface MtfChartCandle { t: string; o: number; h: number; l: number; c: number; v: number | null; done: boolean; partial: boolean; src: string;
  rsi?: number | null; macd?: number | null; signal?: number | null; hist?: number | null }
export interface MtfChartData { indicator: string; symbol: string; timeframe: Timeframe; candles: MtfChartCandle[]; divergences?: Divergence[]; lines?: number[] }

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))) as { detail?: string };
    throw new Error(d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
export const getMtfMatrix = (ind: Indicator) => get<MtfMatrix>(`/${ind}/matrix`);
export const getMtfStock = (ind: Indicator, symbol: string) => get<MtfStock>(`/${ind}/stock/${encodeURIComponent(symbol)}`);
export const getMtfChart = (ind: Indicator, symbol: string, tf: Timeframe, bars = 200) =>
  get<MtfChartData>(`/${ind}/chart/${encodeURIComponent(symbol)}?tf=${tf}&bars=${bars}`);

export const MTF_STATUS_COLOR: Record<string, string> = {
  ENTRY_TRIGGER_CONFIRMED: "rgb(var(--tw-green-400))", SETUP_CONFIRMED: "rgb(var(--tw-green-400))", STRONG_CONFLUENCE: "rgb(var(--tw-emerald-400))",
  ENTRY_TRIGGER_DEVELOPING: "rgb(var(--tw-teal-400))", SETUP_DEVELOPING: "rgb(var(--tw-sky-400))", EXTENDED: "rgb(var(--tw-orange-400))",
  BEARISH: "rgb(var(--tw-red-400))", WEAK_ALIGNMENT: "rgb(var(--tw-gray-500))", NEUTRAL: "rgb(var(--tw-gray-500))",
};
export const MTF_READINESS: [string, string][] = [
  ["ENTRY_TRIGGER_CONFIRMED", "Entry trigger confirmed"], ["SETUP_CONFIRMED", "Daily trigger confirmed"], ["ENTRY_TRIGGER_DEVELOPING", "Entry trigger developing"],
  ["STRONG_CONFLUENCE", "Strong confluence"], ["SETUP_DEVELOPING", "Setup developing"], ["EXTENDED", "Extended / chase risk"],
  ["WEAK_ALIGNMENT", "Weak alignment"], ["BEARISH", "Bearish"], ["NEUTRAL", "Neutral"],
];
export const MTF_PART_LABEL: Record<string, string> = {
  htf: "Higher timeframes", setup: "Setup", intermediate: "Intermediate (4H/2H/1H)", entry: "Entry refinement", risk: "Risk",
};
