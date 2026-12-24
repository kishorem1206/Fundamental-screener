// Setups (backend app/technical/setups, routes /api/technical/setups/...): what past prices did and which checks pass. Not advice.

export type SetupId = "qullamaggie";
export const STATUSES = ["READY", "BREAKOUT", "BUILDING", "RISING", "EXTENDED", "FAILED"] as const;
export type SetupStatus = (typeof STATUSES)[number];
export type Limits = Record<string, number>;

export interface SetupBase {
  start: string; end: string; level: number; sessions: number; full: boolean; move_pct: number; move_from: string; low: number;
  depth_pct: number; held: number; higher_lows: boolean; range_ratio: number; volume_ratio: number; inside_day: boolean;
}
export interface SetupReading {
  as_of: string; status: SetupStatus | "NONE"; eligible: boolean; close: number; level: number; to_level_pct: number | null;
  score?: number; points?: { checks: number; length: number }; checks: Record<string, boolean | null>; passed: number; of: number; signs: number;
  breakout: { date: string; age: number; volume_ratio: number | null; strong_volume: boolean } | null;
  stop: number; risk_pct: number; risk_adr: number | null; adr_pct: number; value_cr: number; return_3m_pct: number | null;
  averages: { ema10: number | null; ema20: number | null; sma50: number | null; sma200: number | null }; base: SetupBase; break_day?: string | null;
}
interface Who { stock_id: string; symbol: string; name: string; sector: string | null; industry: string | null; market_cap: number | null; cap: string | null; indexes: string[] }
export type SetupRow = Who & SetupReading;
export type LeftOut = Who & { reason: string; break_day: string; sessions_since: number; sessions_needed: number };
export interface SetupList {
  setup: SetupId; rows: SetupRow[]; left_out: LeftOut[]; counts: Partial<Record<SetupStatus | "NONE", number>>; read?: number; eligible?: number; above_200_pct?: number | null;
  as_of: string | null; computed_at: string | null; limits: Limits; defaults: Limits; changed: string[]; bounds: Record<string, [number, number]>; disclaimer: string;
}
export interface SetupBar { date: string; open: number; high: number; low: number; close: number; volume: number; ema10: number | null; ema20: number | null; sma50: number | null }
export interface PriceBreak { stock_id: string; day: string; move_pct: number; listed: string | null; text: string }
export interface SetupStock {
  symbol: string; name: string; limits: Limits; disclaimer: string; break: PriceBreak | null; sessions: number; last_trade: string | null; traded_last_day: boolean;
  reading: SetupReading | null; why_not: string | null; bars: SetupBar[];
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
