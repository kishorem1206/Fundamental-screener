// The Opportunities page (backend app/technical/opportunities, /api/technical/opportunities).
import type { SetupId } from "../setups/setupsApi";

export type CategoryKey = "upper" | "monthly_lower" | "div_macd" | "confluence" | "refined" | "trendline" | "volume" | "squeeze" | "retest" | "rs"
  | "resistance" | "consolidation" | "breakouts" | "high52" | "expansion" | "pullback" | "reclaim" | "middle" | "stage2" | "golden" | "trend"
  | "rsi_div" | "macd_rev" | "oversold" | "rr" | "entry_trigger" | "ltf"
  | "ew_wave2" | "ew_wave4" | "ew_wave3" | "ew_abc" | "ew_fib"
  | "qm_ready" | "qm_breakout" | "vcp_ready" | "vcp_breakout" | "lv_ready" | "lv_breakout" | "zg_ready" | "zg_breakout" | "kl_ready" | "kl_breakout" | "hr_ready" | "hr_breakout" | "bp_ready" | "bp_breakout";
export const CATEGORY_KEYS: CategoryKey[] = ["trendline", "resistance", "volume", "squeeze", "consolidation", "breakouts", "rs", "high52", "upper", "expansion",
  "pullback", "retest", "reclaim", "middle", "stage2", "golden", "confluence", "trend", "rsi_div", "macd_rev", "div_macd", "monthly_lower", "oversold",
  "refined", "ltf", "rr", "entry_trigger", "ew_wave2", "ew_wave4", "ew_wave3", "ew_abc", "ew_fib", "qm_ready", "qm_breakout", "vcp_ready", "vcp_breakout", "lv_ready", "lv_breakout", "zg_ready", "zg_breakout", "kl_ready", "kl_breakout", "hr_ready", "hr_breakout", "bp_ready", "bp_breakout"];
/** The lists of each method of the Setups page: at the level, and past it. */
export const SETUP_LISTS: Record<SetupId, [CategoryKey, CategoryKey]> = { qullamaggie: ["qm_ready", "qm_breakout"], minervini: ["vcp_ready", "vcp_breakout"], livermore: ["lv_ready", "lv_breakout"], zanger: ["zg_ready", "zg_breakout"], kell: ["kl_ready", "kl_breakout"], harris: ["hr_ready", "hr_breakout"], blueprint: ["bp_ready", "bp_breakout"] };

type Cols = Record<string, unknown>;
export interface OppItem {
  id: string; sym: string; name: string; sector: string | null; mcap_cat: string | null; idx: string[];
  price: number | null; chg: number | null; value_cr: number | null; timeframe: string | null;
  conf_score: number | null; readiness: string | null;
  label: string; score: number; rank?: number | null; parts?: Record<string, number>;
  why: string[]; pending: string[]; invalidation: string[]; cols: Cols;
  group?: string; reversal?: string; structure?: string; timing?: string; timing_rank?: number; quality?: number | null;
  setup_type?: string; rr_ok?: boolean; summary?: string; kinds?: string[];
}
export interface TopFamily { family: string; label: string; best: number; categories: { key: CategoryKey; title: string; rank: number; label: string; strength: number }[] }
export interface TopItem {
  id: string; sym: string; name: string; sector: string | null; idx: string[]; price: number | null; chg: number | null; value_cr: number | null;
  rank: number; score: number; base: number; families: TopFamily[]; n_families: number; n_categories: number;
  timing: string | null; timing_label: string | null; readiness: string | null; extension: string | null; rr: number | null; rr_text: string | null;
  adjustments: { points: number; why: string }[]; why: string[];
}
export interface OppGroup { id: string; title: string; categories: CategoryKey[] }
export interface OppCategory { title: string; qualifying: number; items: OppItem[]; top: number; groups: Record<string, number> }
export interface OppSettings {
  top: number; min_value_cr: number; upper_tf: string; fresh_window: number; ride_touches: number;
  monthly_proximity_pct: number; reversal_evidence: number; div_tf: string; div_max_age: number; cross_max_age: number;
  hidden_divergence: boolean; min_confluence: number; min_reward_risk: number;
  trend_tf: string; trend_max_dist: number; volume_min_evidence: number; squeeze_tf: string; squeeze_max_pct: number;
  rs_min_3m: number; retest_max_dist: number; top_families: number; min_struct_rr: number; max_risk_pct: number;
}
export interface OppDashboard {
  as_of: string | null; computed_at: string;
  scanned: { stocks: number; intraday: number; bollinger_at: string | null; mtf_at: string | null; failed: number };
  previous_snapshot: string | null;
  freshness: { status: "current" | "delayed"; daily_as_of: string | null; intraday_last: string | null; intraday_lag_minutes: number | null; market_open: boolean; notes: string[] };
  context: { as_of: string | null; condition: string | null; condition_since: string | null; reasons: string[];
    breadth: { date?: string; stocks?: number; advances?: number; declines?: number; above_50?: number; above_200?: number; new_highs?: number; new_lows?: number } } | null;
  settings: OppSettings; categories: Record<CategoryKey, OppCategory>; groups: OppGroup[]; top: TopItem[];
}
export interface OppStock {
  symbol: string; name: string; sector: string | null; as_of: string | null; computed_at: string;
  categories: Partial<Record<CategoryKey, OppItem>>; top: TopItem | null; titles: Record<string, string>;
  structure: Record<string, unknown> | null;
  confluence: { score: number; status: string; status_label: string; stage: string; intraday: boolean; limited: boolean; reasons: string[] } | null;
  rsi_score: { score: number; status: string } | null; macd_score: { score: number; status: string } | null;
  refine: { bias: string; bias_reason: string; setup: string; location: string[]; trigger: string; confirmed: boolean; extension: string;
    extension_reason: string; invalidation: string[]; levels: { name: string; value: number; timeframe: string }[]; summary: string; note: string } | null;
  timeframes: Record<string, { bb: [string, string, string | null]; rsi: number | null; rsi_signal: string | null; macd_signal: string | null; last_completed: string | null }>;
}

const BASE = "/api/technical/opportunities";
const query = (s?: Partial<OppSettings>) => {
  const q = new URLSearchParams();
  Object.entries(s ?? {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") q.set(k, String(v)); });
  const t = q.toString();
  return t ? `?${t}` : "";
};
async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))) as { detail?: string };
    throw new Error(d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
export const getOpportunities = (s?: Partial<OppSettings>) => get<OppDashboard>(`${BASE}${query(s)}`);
export const getOpportunityStock = (symbol: string, s?: Partial<OppSettings>) => get<OppStock>(`${BASE}/stock/${encodeURIComponent(symbol)}${query(s)}`);

// what each category is for, in one line (the dashboard's section header)
export const CATEGORY_INFO: Record<CategoryKey, { short: string; explain: string }> = {
  upper: { short: "Fresh upper BB touches", explain: "Stocks whose last completed candle newly reached or closed above the upper Bollinger Band: a fresh run, not a long ride. A touch alone is not a buy signal." },
  monthly_lower: { short: "Monthly lower BB", explain: "Stocks at, through or near the monthly lower band, with the long-term structure and the signs of reversal shown apart. A lower band touch is not a buy signal." },
  div_macd: { short: "RSI divergence + MACD", explain: "A regular bullish RSI divergence AND a recent MACD bullish cross below zero, with the histogram improving, on the same timeframe." },
  confluence: { short: "High confluence", explain: "The highest multi-timeframe Bollinger confluence scores (0–100), with RSI and MACD alongside. Alignment, not timing." },
  refined: { short: "Refined entries", explain: "Setup quality kept apart from entry timing: favourable higher timeframes, a constructive setup, then how close the 4H/2H, 1H/30M and 15M/10M/5M charts are to a trigger." },
  trendline: { short: "Trendline watch", explain: "Price approaching the trendline engine's active falling resistance line (touching real highs exactly, broken only by a close), with volume, higher lows and tightening read alongside." },
  volume: { short: "Volume buildup", explain: "Participation growing below a resistance or trendline: up-day volume leading, recent volume or delivery % rising, OBV. Volume shows how much traded, not who bought." },
  squeeze: { short: "BB squeeze", explain: "Bandwidth in the lowest part of its range and not expanding, split into bullish, bearish and direction-neutral by price position and the higher timeframes." },
  retest: { short: "Breakout retest", explain: "A broken horizontal resistance or trendline being retested from above: is the old resistance holding as support, on lighter volume?" },
  resistance: { short: "Resistance watch", explain: "Horizontal resistance from 2+ swing highs within 1.5%: approaching, breakout developing or confirmed (last 5 sessions), retest, or failed." },
  consolidation: { short: "Tight range / ATR", explain: "ATR in the lowest quarter of its year for days, a narrow range and quieter volume; constructive consolidations are told apart from deteriorating ones." },
  breakouts: { short: "Fresh breakouts", explain: "A close above horizontal resistance, the 20-session range, the last swing high, the 52-week high, a trendline or the upper band, in the last 3 sessions." },
  high52: { short: "52-week highs", explain: "At or within 5% of the 52-week high: fresh highs, tight bases and consolidations near the high, with relative strength and volume. Highs are not penalised." },
  expansion: { short: "Band expansion", explain: "Daily Bollinger bandwidth widening with a bullish direction: squeeze releases and expansions, extended ones listed apart." },
  pullback: { short: "Healthy pullback", explain: "A controlled 2–15% pullback in an uptrend (rising 200-day and 50 EMA) toward the 20/50 EMA or middle band, on lighter volume." },
  reclaim: { short: "EMA reclaim", explain: "A close back above the 20 EMA, 50 EMA or 200-day after a spell below it, or a 20/50 EMA cross; short-term recovery told apart from a longer trend turning." },
  middle: { short: "Middle band recovery", explain: "The Bollinger engine's middle band pullback: a pullback to a rising middle band, recovering or still at it." },
  stage2: { short: "Stage 2", explain: "Weinstein Stage 2 from the stage scan (weekly 30-week average, structure, relative strength, volume), with a daily trend template; Stage 1 bases about to turn are a watch." },
  golden: { short: "Golden cross", explain: "The 50-day crossing above the 200-day in the last 20 sessions, or within 2% and closing with the 50 rising; confirmed when both rise with price above." },
  trend: { short: "Strong trend", explain: "Price above a rising 20 EMA > 50 EMA > 200-day with higher highs and lows; stretched trends (10%+ above the 20 EMA) listed apart." },
  rsi_div: { short: "RSI divergence", explain: "Regular bullish divergence on the weekly, daily or 4H chart from confirmed swing pivots: price lower low, RSI higher low." },
  macd_rev: { short: "MACD reversal", explain: "Early MACD improvement: histogram rising below zero, a bullish cross (below zero first) or a cross above zero; long moves left out." },
  oversold: { short: "Oversold recovery", explain: "RSI recently at 30 or below, split into still falling, oversold, stabilising and recovery confirmed. Oversold is a condition, not a buy signal." },
  rr: { short: "Favourable R:R", explain: "A structural reward:risk of 2 or more: invalidation at a swing low or broken level within 10%, target at the next resistance. A setup must be behind it." },
  entry_trigger: { short: "Trigger developing", explain: "Refined candidates whose 15M/10M/5M charts are approaching a trigger while 4H/2H momentum improves." },
  ltf: { short: "LTF confirmation", explain: "Refined candidates with 1H/30M structure favourable and a 15M/10M/5M signal in place." },
  rs: { short: "RS leaders", explain: "Return over the Nifty 500, Nifty 50 and the official sector index on the same dates (1W/1M/3M/6M), so rising with the market is not counted." },
  // E5: from the stored Elliott Wave scan (daily counts, rising structures only); one reading of the swings, not a fact
  ew_wave2: { short: "Wave 2 in zone", explain: "A daily count with wave 2 at, nearing or turning from its Fibonacci zone (50–85.4% of wave 1 with other relationships). One reading of the swings; the zone is a reference area, not a target or stop." },
  ew_wave4: { short: "Wave 4 in zone", explain: "A daily count with wave 4 at, nearing or turning from its Fibonacci zone (14.6–38.2% of wave 3, the prior fourth wave). One reading of the swings, not a fact." },
  ew_wave3: { short: "Early wave 3", explain: "A daily count with wave 3 developing and still before its first projection (161.8% of wave 1 and other relationships). The count can be wrong: it fails below the end of wave 2." },
  ew_abc: { short: "Correction completing", explain: "A falling correction completing: an ABC's C or a double three's Y at or turning from its zone, a triangle's E at its zone, or the correction just complete. A correction ends only once price confirms it." },
  ew_fib: { short: "Fib confluence 3+", explain: "A rising daily count testing a zone where 3 or more independent Fibonacci relationships meet (ratios of different swings, not one swing's ratios twice)." },
  // from the Setups page's stored scan, with its standard limits; they do not count toward the Top list
  qm_ready: { short: "Qullamaggie, ready", explain: "A strong rise, then a tight rest of two weeks to two months, with the price just under the top of the rest. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  qm_breakout: { short: "Qullamaggie, breaking out", explain: "Closed above the top of such a rest in the last five sessions and still close above it. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  vcp_ready: { short: "Minervini, ready", explain: "A leader in an uptrend, resting for two weeks or more in pullbacks that shrink each time, with the price just under the top of the last one. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  lv_ready: { short: "Livermore, ready", explain: "A stock in a longer rise and ahead of the Nifty 500, resting for two weeks or more and now quiet in a narrow area, with the price just under the top of that area. Standard limits of the Setups page. In the app's test about two in three such breakouts lost money." },
  lv_breakout: { short: "Livermore, breaking out", explain: "Closed above the top of such a narrow area in the last five sessions and still close above it. Standard limits of the Setups page. In the app's test about two in three such breakouts lost money." },
  zg_ready: { short: "Zanger, ready", explain: "Profit per share and sales up by half or more on a year before, an RS Rating of 90 or more, and a tight rest with rising lows, with the price just under the top of it. Standard limits of the Setups page. In the app's test, on few cases, about four in five such breakouts lost money." },
  zg_breakout: { short: "Zanger, breaking out", explain: "Closed above the top of such a rest, or of its handle, in the last five sessions and still close above it. Standard limits of the Setups page. In the app's test, on few cases, about four in five such breakouts lost money." },
  kl_ready: { short: "Kell, ready", explain: "A leader at one of three points of its price cycle: about to come back above its 10- and 20-day averages, at its first pullback to them, or near the top of a rest of two weeks or more. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  hr_ready: { short: "Harris, ready", explain: "A leader that fell back to an average or an earlier high, where a candle of the last three sessions shows the selling pausing or being taken up. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  hr_breakout: { short: "Harris, breaking out", explain: "Closed above the high of that candle in the last five sessions, and not under its low since. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  bp_ready: { short: "Blueprint, ready", explain: "A leader in an uptrend, or at the end of a base, that has rested for two weeks or more, is at a key average, and whose last day is one of the three entry candles. Standard limits of the Setups page. In the app's test about three in four such breakouts lost money." },
  bp_breakout: { short: "Blueprint, breaking out", explain: "Closed above the high of that candle in the last five sessions, and not under its low since. Standard limits of the Setups page. In the app's test about three in four such breakouts lost money." },
  kl_breakout: { short: "Kell, breaking out", explain: "Closed above the level of one of those three points in the last five sessions and still close above it. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
  vcp_breakout: { short: "Minervini, breaking out", explain: "Closed above the top of the last such pullback in the last five sessions and still close above it. Standard limits of the Setups page. In the app's test about seven in ten such breakouts lost money." },
};
export const FAMILY_COLOR: Record<string, string> = {
  pre_breakout: "rgb(var(--tw-teal-400))", participation: "rgb(var(--tw-cyan-400))", contraction: "rgb(var(--tw-violet-400))", breakout: "rgb(var(--tw-green-400))",
  strength: "rgb(var(--tw-amber-400))", trend: "rgb(var(--tw-sky-400))", pullback: "rgb(var(--tw-emerald-300))", reversal: "rgb(var(--tw-rose-300))", entry: "rgb(var(--tw-blue-400))",
  elliott: "rgb(var(--tw-indigo-300))",
};
export const TIMING_COLOR: Record<string, string> = {
  ENTRY_TRIGGER_CONFIRMED: "rgb(var(--tw-green-400))", ENTRY_TRIGGER_DEVELOPING: "rgb(var(--tw-teal-400))", APPROACHING_ENTRY: "rgb(var(--tw-sky-400))",
  SETUP_DEVELOPING: "rgb(var(--tw-gray-400))", EXTENDED: "rgb(var(--tw-orange-400))", INVALIDATED: "rgb(var(--tw-red-400))",
};
export const LABEL_COLOR: Record<string, string> = {
  "Fresh upper band touch": "rgb(var(--tw-teal-400))", "Upper band breakout": "rgb(var(--tw-green-400))", "Strong volume breakout": "rgb(var(--tw-emerald-400))",
  "Upper band ride": "rgb(var(--tw-sky-400))", "Extended / chase risk": "rgb(var(--tw-orange-400))",
  "Monthly lower band penetration": "rgb(var(--tw-rose-400))", "Monthly lower band touch": "rgb(var(--tw-amber-400))", "Approaching monthly lower band": "rgb(var(--tw-yellow-400))",
  "Reversal developing": "rgb(var(--tw-teal-400))", "No reversal confirmation": "rgb(var(--tw-gray-500))",
  "Pre-breakout": "rgb(var(--tw-green-400))", "Approaching the line": "rgb(var(--tw-teal-400))",
  "Building at resistance": "rgb(var(--tw-green-400))", "Building below resistance": "rgb(var(--tw-teal-400))",
  "Bullish squeeze": "rgb(var(--tw-green-400))", "Bearish squeeze": "rgb(var(--tw-rose-400))", "Direction-neutral squeeze": "rgb(var(--tw-gray-400))",
  "Holding the level": "rgb(var(--tw-green-400))", "Retesting the level": "rgb(var(--tw-teal-400))", "Failed breakout": "rgb(var(--tw-red-400))",
  "Consistent outperformer": "rgb(var(--tw-amber-400))", "Newly improving": "rgb(var(--tw-teal-400))", "Held up in the correction": "rgb(var(--tw-sky-400))",
  "Strength with a fresh setup": "rgb(var(--tw-green-400))",
  "RSI divergence + MACD cross": "rgb(var(--tw-green-400))", "RSI divergence only": "rgb(var(--tw-emerald-300))", "MACD cross below zero only": "rgb(var(--tw-sky-400))",
};
