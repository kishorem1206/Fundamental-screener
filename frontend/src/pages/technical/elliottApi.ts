// Elliott Wave screener (backend app/technical/elliott, routes /api/technical/elliott/...). One reading of the swings,
// not a fact: zones and projections are reference levels, not targets or stops.

export const EW_TFS = ["1M", "1W", "1D", "4H", "1H"] as const;
export type EwTf = (typeof EW_TFS)[number];
const BASE = "/api/technical/elliott";

/** a matrix cell as sent: the fields named in EwMatrix.cell, or only the status when the timeframe has no count */
export type EwRawCell = (string | number | boolean | null | (number | null)[])[];
export interface EwRow {
  id: string; sym: string; name: string; sector: string | null; mcap: number | null; mcap_cat: string | null; idx: string[];
  price: number | null; chg: number | null; traded: number | null; best: EwTf | null; total: number | null;
  intraday: boolean; limited: boolean; tf: Partial<Record<EwTf, EwRawCell>>;
}
export interface EwMatrix { timeframes: EwTf[]; cell: string[]; parts: string[]; scanned_at: string | null; disclaimer: string; rows: EwRow[] }

export interface EwPoint { i: number; date: string; price: number; label: string; confirmed?: boolean; confirmed_at?: string; kind?: "H" | "L"; t?: number }
export interface EwCheck { rule: string; ok: boolean; detail: string }
export interface EwRatio { name: string; value: number; nearest: number; band: number[]; fit: number; best?: boolean }
export interface EwLevel { price: number; label: string; base: string; kind: string; ratio?: number | null }
export interface EwZone { low: number; high: number; n: number; strength: number; single: boolean; members: EwLevel[] }
export interface EwLine { price: number; side: "above" | "below"; rule: string }
export interface EwInvalidation extends EwLine { hard?: EwLine; cap?: EwLine }
export interface EwCount {
  segments?: { label: string; children: EwPoint[]; rules: EwCheck[] }[]; age?: number;
  setup: string; name: string; family: "impulse" | "correction"; pattern: string; pattern_name: string; direction: "up" | "down";
  degree: string; rare: boolean; early: boolean; points: EwPoint[]; rules: EwCheck[]; ratios: EwRatio[]; fit: Record<string, number>;
  validity: number; zone: EwZone | Record<string, never>; levels: EwLevel[]; projection: { price: number; label: string } | null;
  structure_ref: { price: number; label: string } | null; invalidation: EwInvalidation; state: string;
  distance: { zone_pct: number | null; zone_atr: number | null; inval_pct: number | null; inval_atr: number | null };
  implication: "up" | "down"; context: "up" | "down"; completed_in_zone: boolean | null; why: string[];
  close_call?: boolean; close_call_against?: boolean; kept?: boolean;
}
export interface EwRejected { setup: string; name: string; pattern: string; direction: string; degree: string; points: EwPoint[]; broken: EwCheck[]; validity: number }
export interface EwReading {
  tf: EwTf; as_of: string | null; candles: number; status: "OK" | "INSUFFICIENT_DATA" | "NO_COUNT" | "DEVELOPING" | "REVIEW"; reason?: string; limited?: boolean;
  price?: number; atr?: number; leg?: "up" | "down" | null; ewo?: { now: number | null; rising: boolean | null };
  primary?: EwCount | null; alternates?: EwCount[]; rejected?: EwRejected[]; live_price?: number | null; intraday_partial?: number;
}
export interface EwParts {
  parts: Record<"structure" | "confluence" | "confirmation" | "agreement" | "room", number>; total: number;
  confirmation: { ewo: number | null; rsi: number | null; macd: number | null; lower_turn: boolean | null };
  agreement: { share: number | null; with: string[]; against: string[] } | null;
}
export interface EwChange { at: string | null; from: { setup: string; direction: string; anchor: string }; to: { setup: string; direction: string; anchor: string } | null; why: string }
export interface EwBroken { setup: string; name: string | null; pattern: string | null; direction: string | null; price: number; side: string; rule: string; at: string; anchor: string | null }
export interface EwStoredTf {
  stock_id: string; status: string; setup: string | null; direction: string | null; state: string | null; total: number | null;
  parts: EwParts | null; invalidated: EwBroken | null; history: EwChange[] | null; reading: EwReading; computed_at: string | null;
  last_completed: string | null; limited: boolean;
}
export interface EwStock {
  stock_id: string; symbol: string; company_name: string; disclaimer: string;
  summary: { best_tf: EwTf | null; setup: string | null; direction: string | null; state: string | null; total: number | null; intraday: boolean; limited: boolean } | null;
  timeframes: Partial<Record<EwTf, EwStoredTf>>;
}
export interface EwCandle { t: number; date: string; o: number; h: number; l: number; c: number; v: number | null; done: boolean; partial: boolean; ewo: number | null }

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))) as { detail?: string };
    throw new Error(d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
export const getElliottMatrix = () => get<EwMatrix>("/matrix?include_pending=true");
export const getElliottStock = (symbol: string) => get<EwStock>(`/stock/${encodeURIComponent(symbol)}`);
export const getElliottCandles = (symbol: string, tf: EwTf, bars = 300) =>
  get<{ symbol: string; timeframe: EwTf; candles: EwCandle[] }>(`/candles/${encodeURIComponent(symbol)}?tf=${tf}&bars=${bars}`);

// E6: how past readings went (weekly replay; display only, not used to set any rule)
export interface EwBaselineRow {
  timeframe: "1D" | "1W"; setup: "W2" | "W4" | "W3" | "C"; direction: "up" | "down"; grp: string; readings: number; held: number; failed: number;
  unresolved: number; held_pct: number | null; chance_pct: number | null; median_bars: number | null; first_date: string | null; last_date: string | null;
}
export interface EwBaseline { available: boolean; computed_at?: string | null; horizon?: Record<string, number>; note: string; rows: EwBaselineRow[] }
export const getElliottBaseline = () => get<EwBaseline>("/baseline");
