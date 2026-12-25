// Setups (backend app/technical/setups, routes /api/technical/setups/...): what past prices did and which checks pass. Not advice.

export const SETUPS = ["qullamaggie", "minervini", "livermore", "zanger", "kell", "harris", "blueprint"] as const;
export type SetupId = (typeof SETUPS)[number];
export const STATUSES = ["READY", "BREAKOUT", "BUILDING", "RISING", "EXTENDED", "FAILED"] as const;
export type SetupStatus = (typeof STATUSES)[number];
export type Limits = Record<string, number>;

export interface SetupBase {
  start: string; end: string; level: number; sessions: number; full: boolean; move_pct: number; move_from: string; low: number;
  depth_pct: number; held: number; volume_ratio: number; higher_lows?: boolean; range_ratio?: number; inside_day?: boolean;
}
/** Minervini: one pullback of the rest */
export interface Dip { high_day: string; high: number; low_day: string; low: number; depth_pct: number }
export type Average = "ema10" | "ema20" | "ema21" | "sma50" | "sma100" | "sma150" | "sma200";
/** The breakout of the last sessions; `fell_back` when the last close is back at or under the level, or under `floor` for a method that holds until one candle's low breaks */
export interface Breakout {
  date: string; age: number; close: number; above_pct: number; volume_ratio: number | null; strong_volume: boolean; floor?: number;
  fell_back: { date: string; sessions: number; close: number; volume_ratio: number | null; lowest: number } | null;
}
/** What a failed breakout is set beside: the Nifty 50 on the day it fell back, and how many past ones did the same */
export interface Failure { nifty_pct: number | null; past_fell_back_pct: number | null }
/** Kell: the points of the cycle, and how many stocks stand at each */
export type Phase = "reversal" | "pop" | "crossback" | "base" | "up" | "exhaustion" | "drop" | "crossback_down" | "base_down" | "down";
export interface CyclePoint { phase: Phase; name: string; stocks: number; leaders: number }
/** Harris and Blueprint: what the candle at the low shows */
export type Candle = "tail" | "gap" | "reversal" | "inside" | "tight" | "trigger" | "shakeout";
/** Blueprint: the part of the price cycle; null for a stock too new for a 200-day average */
export type CyclePart = "1" | "1L" | "2E" | "2" | "3" | "4";
export interface SetupReading {
  as_of: string; status: SetupStatus | "NONE"; eligible: boolean; close: number; level: number; to_level_pct: number | null;
  score?: number; points?: { checks: number; length: number }; checks: Record<string, boolean | null>; passed: number; of: number;
  signs?: number; risk_adr?: number | null;                                                                     // Qullamaggie only
  dips?: Dip[]; rs?: number | null; last_low?: number; from_year_high_pct?: number; from_year_low_pct?: number;    // Minervini only
  shape?: string | null; area?: { start: string; end: string; top: number; low: number; sessions: number; width_pct: number } | null; group_pct?: number | null; low?: number;      // Livermore
  against?: { own_3m: number | null; market_3m: number | null; own_1m: number | null; market_1m: number | null };
  growth?: { quarter: string; public: string; profit_growth: number | null; sales_growth: number | null; turned: boolean; profit: boolean } | null;                              // Zanger
  handle?: { start: string; high: number; low: number; depth_pct: number } | null; flag?: boolean;
  phase?: Phase; phase_since?: string; phase_sessions?: number; kind?: "pop" | "crossback" | "base" | Candle | null; from_average_pct?: number; week_ranges?: number; since_low?: number | null; heavy_volume?: number | null; events?: { date: string; phase: Phase }[];      // Kell
  candle?: { date: string; high: number; low: number; width_pct: number; volume_ratio: number | null } | null; held?: { name: string; price: number; gap_pct: number } | null; reward?: number | null; old_high?: number;      // Harris
  cycle?: CyclePart | null; widest_pct?: number | null; twice?: number | null; gap_day?: { date: string; open_pct: number; volume_ratio: number } | null;      // Blueprint
  breakout: Breakout | null;
  stop: number; risk_pct: number; adr_pct: number; value_cr: number; return_3m_pct: number | null;
  averages: Partial<Record<Average, number | null>>; base: SetupBase; break_day?: string | null;
}
interface Who { stock_id: string; symbol: string; name: string; sector: string | null; industry: string | null; market_cap: number | null; cap: string | null; indexes: string[] }
export type SetupRow = Who & SetupReading;
/** A stock without a setup, from a method that places every stock: what the table shows, without the checks and averages. */
export type PlacedRow = Who & Pick<SetupReading, "as_of" | "status" | "close" | "level" | "to_level_pct" | "score" | "passed" | "of" | "rs" | "breakout" | "risk_pct" | "adr_pct" | "value_cr" | "phase" | "phase_since" | "kind" | "from_average_pct" | "week_ranges"> & { base: Pick<SetupBase, "move_pct" | "sessions" | "depth_pct"> };
export type LeftOut = Who & { reason: string; break_day: string; sessions_since: number; sessions_needed: number };
/** The Nifty 500 against the average the method asks the market to be above */
export interface MarketNow { index: string; as_of: string; close: number; average: number; name: string; above: boolean; rising: boolean }
export interface SetupList {
  setup: SetupId; rows: SetupRow[]; others?: PlacedRow[]; cycle?: CyclePoint[]; left_out: LeftOut[]; counts: Partial<Record<SetupStatus | "NONE", number>>; read?: number; eligible?: number; all?: number; not_read?: Partial<Record<"new" | "quiet" | "break" | "no_prices", number>>; above_200_pct?: number | null; market?: MarketNow | null;
  as_of: string | null; computed_at: string | null; limits: Limits; defaults: Limits; changed: string[]; bounds: Record<string, [number, number]>; disclaimer: string;
}
export interface SetupBar { date: string; open: number; high: number; low: number; close: number; volume: number; ema10: number | null; ema20: number | null; ema21?: number | null; sma50: number | null; sma100?: number | null; sma150?: number | null; sma200?: number | null }
export interface PriceBreak { stock_id: string; day: string; move_pct: number; listed: string | null; text: string }
export interface Check { key: string; label: string; ok: boolean | null; detail: string }
export interface SetupStock {
  symbol: string; name: string; limits: Limits; disclaimer: string; break: PriceBreak | null; sessions: number; last_trade: string | null; traded_last_day: boolean;
  reading: SetupReading | null; failure: Failure | null; why_not: string | null; bars: SetupBar[];
  told?: Check[] | null;      // every check in words, from the server; the first two methods word theirs in setupsView.ts
}
export interface PastGroup {
  n: number; won_pct?: number; average?: number; middle?: number; average_win?: number | null; average_loss?: number | null; without_best_5pct?: number;
  days?: number; risk?: number; still_open?: number; against_20?: number | null; against_20_middle?: number | null; against_60?: number | null; against_60_middle?: number | null;
}
export interface PastResults { available: boolean; from?: string; to?: string; computed_at?: string; cost_pct?: number; stocks?: number; groups?: Record<string, Record<string, PastGroup>> }

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))) as { detail?: string };
    throw new Error(d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
const BASE = "/api/technical/setups";
const query = (limits: Limits) => { const q = new URLSearchParams(Object.entries(limits).map(([k, v]) => [k, String(v)])).toString(); return q ? `?${q}` : ""; };
/** `limits`: only the ones that differ from the standard */
export const getSetups = (id: SetupId, limits: Limits = {}) => get<SetupList>(`${BASE}/${id}${query(limits)}`);
export const getSetupStock = (id: SetupId, symbol: string, limits: Limits = {}) => get<SetupStock>(`${BASE}/${id}/${encodeURIComponent(symbol)}${query(limits)}`);
export const getPastResults = (id: SetupId) => get<PastResults>(`${BASE}/${id}/past-results`);
export const getPriceBreaks = (days = 365) => get<{ since: string; breaks: PriceBreak[] }>(`/api/prices/breaks?days=${days}`);
