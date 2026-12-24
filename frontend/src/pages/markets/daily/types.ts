// The Daily Market Intelligence session table (backend app/markets/daily/session.py, GET /api/daily/session).
export type DailyRow = {
  symbol: string; series: string; stock_id: string | null; name: string; sector: string | null; industry: string | null;
  mcap_cr: number | null; mcap_class: string | null; universes: string[]; watch: boolean;
  open: number | null; high: number | null; low: number | null; close: number | null; prev_close: number | null; change_pct: number | null;
  volume: number | null; avg_vol20: number | null; avg_vol50: number | null; rvol: number | null; volume_change_pct: number | null;
  turnover_cr: number | null; avg_turnover20_cr: number | null; trades: number | null;
  deliv_qty: number | null; deliv_pct: number | null; deliv_pct_prev: number | null; deliv_change_pp: number | null; deliv_avg20: number | null;
  rsi: number | null; ret5: number | null; ret20: number | null; rs20: number | null;
  // phase 2: closing strength, volume trend, nearness to highs, 52-week, weekly / monthly blocks
  clv: number | null; vol_trend: number | null; high20: number | null; from_high20_pct: number | null; breakout20: boolean | null; range10_pct: number | null;
  high52: number | null; low52: number | null; new_high52: boolean | null; new_low52: boolean | null; from_high52_pct: number | null; from_low52_pct: number | null;
  low52_sessions_ago: number | null; wk_change: number | null; wk_rvol: number | null; wk_clv: number | null; mo_change: number | null; mo_rvol: number | null;
  mo_clv: number | null; hist_high: number | null; from_hist_high_pct: number | null; hist_since: string | null; new_hist_high: boolean | null;
  // phase 3: accumulation signs and delivery trends (backend app/markets/daily/accumulation.py)
  etf: boolean; range20_pct: number | null; updown_vol: number | null; upday_vol_rising: boolean | null; downday_vol_falling: boolean | null;
  obv_days: number | null; adl_days: number | null; deliv_trend_pp: number | null; deliv_qty_ratio: number | null; deliv_vs_usual_pp: number | null;
  deliv_z: number | null; above_sma50: boolean | null; higher_low: boolean | null; atr_ratio: number | null; dryup: number | null; consolidating: boolean | null;
  acc_score: number | null; acc_reasons: [boolean | null, string][] | null; above20: boolean | null; above50: boolean | null;
  // phase 4: other engines' readings, merged in the browser from GET /api/daily/research (optional: not every stock has each)
  quality?: number | null; fw_class?: string | null; fw_action?: string | null; combined?: number | null; conv_class?: string | null; quick?: number | null;
  canslim?: number | null; stage?: number | null; sub_stage?: string | null; stage_weeks?: number | null; stage_near_breakout?: boolean | null;
  tl_d_status?: string | null; tl_d_distance?: number | null; tl_w_status?: string | null; tl_w_distance?: number | null;
  sector_index?: string | null; sector_quadrant?: string | null; sector_rank?: number | null; met?: number; checks?: [string, boolean | null, string][];
};
export type ResearchReading = Partial<Pick<DailyRow, "quality" | "fw_class" | "fw_action" | "combined" | "conv_class" | "quick" | "canslim" | "stage" | "sub_stage"
  | "stage_weeks" | "stage_near_breakout" | "tl_d_status" | "tl_d_distance" | "tl_w_status" | "tl_w_distance" | "sector_index" | "sector_quadrant" | "sector_rank">>;
export type Research = { stocks: Record<string, ResearchReading>; computed_at: string;
  // the shortlist's seven checks of each share, in the order of CHECKS (backend app/markets/daily/lists.py)
  checks: Record<string, (boolean | null)[]> };
/** What a section filters its table by, for the Explain button (backend app/markets/explain.py ListIn). */
export type ListChoice = { id?: string; rvol?: number; pv?: string; tight?: boolean; near_high?: boolean; frame?: string; change?: number; clv?: number; rsi?: boolean; breakout?: boolean; score?: number; met?: number; need?: string[] };
export type IndexMove = { available: boolean; close?: number; change_pct?: number | null; ret20?: number | null; provisional?: boolean; note?: string };
export type Breadth = { stocks: number; advances: number; declines: number; unchanged: number; above_20: number | null; above_50: number | null;
  above_200: number | null; new_highs: number; new_lows: number };
export type DailySession = {
  session: string | null; previous_session?: string | null; sessions_stored?: number; first_session?: string; reason?: string;
  indices: Record<string, IndexMove>; breadth: Record<string, Breadth>; rows: DailyRow[]; computed_at?: string; source?: string;
  // a live session from NSE's minute feed, before NSE's evening file (backend app/markets/daily/session.py get)
  provisional?: boolean; live_as_of?: string | null; market_open?: boolean;
  // each NSE sector's official Nifty index on the session (backend app/markets/daily/session.py _sector_indices)
  sector_indices?: Record<string, SectorIndex>;
};
export type SectorIndex = { index: string; kind: "official" | "closest"; available: boolean; close: number | null; change_pct: number | null;
  ret5: number | null; ret20: number | null; rs20?: number | null; provisional: boolean | null };
