// What makes each multi-timeframe page its own: signal colours, the matrix cell's fields, views, cards and columns.
// The page itself (components/MtfPage.tsx) is shared by RSI and MACD.
import type { Indicator, MtfCell, MtfRow, Timeframe } from "./mtfApi";

export interface Look { short: string; label: string; color: string }
export interface MtfView { id: string; label: string; hint: string; test: (c: MtfCell | undefined, r: MtfRow) => boolean; sort?: (a: MtfRow, b: MtfRow, tf: Timeframe) => number }
export interface MtfColumn { label: string; value: (c: MtfCell | undefined) => string; sort: (c: MtfCell | undefined) => number | string; title?: string }
export interface IndicatorConfig {
  id: Indicator; title: string; hint: string; settings: string;
  looks: Record<string, Look>;
  chip: (c: MtfCell) => string;                       // text inside a timeframe chip
  marker?: (c: MtfCell) => string | null;             // a small mark after the chip text (e.g. a divergence)
  bullishTf: (c: MtfCell | undefined) => boolean;     // for "higher timeframes bullish" and the confluence view
  views: MtfView[];
  cards: { label: string; view?: string; signals?: string[]; count: (c: MtfCell | undefined, r: MtfRow) => boolean; note?: string }[];
  columns: MtfColumn[];
  valueFilter: { label: string; min: number; max: number; step: number; read: (c: MtfCell | undefined) => number | null };
  divergenceFilter?: boolean;
  pane: "rsi" | "macd";
}

// cell = [signal, direction, detail, ...fields, divergences]; field positions per indicator
const SIG = 0, DIR = 1, DET = 2;
export const cellSignal = (c?: MtfCell) => (c?.[SIG] as string | undefined) ?? "";
export const cellDirection = (c?: MtfCell) => (c?.[DIR] as string | undefined) ?? "";
export const cellDetail = (c?: MtfCell) => (c?.[DET] as string | null | undefined) ?? null;
export const cellDivergences = (c?: MtfCell) => ((c?.[c.length - 1] as string[] | undefined) ?? []);

// ── RSI: [signal, direction, detail, rsi, rsi direction, momentum, last_completed, divergences] ─────────────────
const RSI = 3, RDIR = 4, MOM = 5;
const rsiOf = (c?: MtfCell) => (c?.[RSI] as number | null | undefined) ?? null;
const rsiDir = (c?: MtfCell) => (c?.[RDIR] as string | null | undefined) ?? null;
const BEARISH_RSI = new Set(["BEARISH_DIVERGENCE", "HIDDEN_BEARISH", "WEAK"]);
const rsiBull = (c?: MtfCell) => !!c && cellSignal(c) !== "INSUFFICIENT_DATA" && !BEARISH_RSI.has(cellSignal(c)) && (rsiOf(c) ?? 0) >= 50 && rsiDir(c) !== "Falling";
const count = (r: MtfRow, tfs: Timeframe[], f: (c?: MtfCell) => boolean) => tfs.filter((t) => f(r.tf[t])).length;
const CONSTRUCTIVE_STATUS = new Set(["STRONG_CONFLUENCE", "ENTRY_TRIGGER_DEVELOPING", "ENTRY_TRIGGER_CONFIRMED", "SETUP_DEVELOPING", "SETUP_CONFIRMED"]);
const DIV_SHORT: Record<string, string> = { REGULAR_BULLISH: "bull div", REGULAR_BEARISH: "bear div", HIDDEN_BULLISH: "hidden bull", HIDDEN_BEARISH: "hidden bear" };

export const RSI_CONFIG: IndicatorConfig = {
  id: "rsi", title: "RSI", settings: "RSI 14 (Wilder) · 60 as the momentum line · divergences from 3/3 swing pivots",
  hint: "Momentum and divergence together, on all ten timeframes",
  looks: {
    FRESH_BREAKOUT: { short: "BO", label: "Fresh breakout above 60", color: "rgb(var(--tw-green-400))" },
    BULLISH_DIVERGENCE: { short: "BD", label: "Bullish divergence", color: "rgb(var(--tw-emerald-400))" },
    APPROACHING_AGAIN: { short: "A2", label: "Back near 60", color: "rgb(var(--tw-teal-400))" },
    APPROACHING: { short: "AP", label: "Approaching 60", color: "rgb(var(--tw-teal-300))" },
    STRONG: { short: "ST", label: "Strong (60–70)", color: "rgb(var(--tw-sky-400))" },
    EXTENDED: { short: "EX", label: "Extended (≥ 70)", color: "rgb(var(--tw-orange-400))" },
    HIDDEN_BULLISH: { short: "HB", label: "Hidden bullish divergence", color: "rgb(var(--tw-emerald-300))" },
    HIDDEN_BEARISH: { short: "HS", label: "Hidden bearish divergence", color: "rgb(var(--tw-rose-300))" },
    BEARISH_DIVERGENCE: { short: "SD", label: "Bearish divergence", color: "rgb(var(--tw-red-400))" },
    OVERSOLD: { short: "OS", label: "Oversold (≤ 30)", color: "rgb(var(--tw-violet-400))" },
    WEAK: { short: "WK", label: "Weak (< 40, falling)", color: "rgb(var(--tw-rose-400))" },
    NEUTRAL: { short: "·", label: "Neutral", color: "rgb(var(--tw-gray-500))" },
    INSUFFICIENT_DATA: { short: "n/a", label: "Insufficient data", color: "rgb(var(--tw-gray-600))" },
  },
  chip: (c) => (rsiOf(c) != null ? (rsiOf(c) as number).toFixed(0) : "—"),
  marker: (c) => (cellDivergences(c).some((d) => d.includes("BULLISH")) ? "◆" : cellDivergences(c).length ? "◇" : null),
  bullishTf: rsiBull,
  views: [
    { id: "all", label: "All signals", hint: "Every scanned stock, highest RSI confluence score first", test: () => true },
    { id: "confluence", label: "MTF bullish confluence", hint: "RSI ≥ 50 and not falling on 1M, 1W and 1D, at least two of 4H/2H/1H the same, and a constructive readiness status",
      test: (_c, r) => count(r, ["1M", "1W", "1D"], rsiBull) === 3 && count(r, ["4H", "2H", "1H"], rsiBull) >= 2 && CONSTRUCTIVE_STATUS.has(r.status ?? "") },
    { id: "breakout", label: "Fresh breakouts", hint: "RSI closed above 60 on the last completed candle, for the first time in 20", test: (c) => cellSignal(c) === "FRESH_BREAKOUT" },
    { id: "approaching", label: "Approaching 60", hint: "RSI in 55–60, rising toward 60, or back there after being above it (it can still be falling)", test: (c) => ["APPROACHING", "APPROACHING_AGAIN"].includes(cellSignal(c)) },
    { id: "bull_div", label: "Bullish divergence", hint: "Price lower low, RSI higher low (confirmed first)", test: (c) => cellSignal(c) === "BULLISH_DIVERGENCE",
      sort: (a, b, tf) => Number(cellDetail(b.tf[tf]) === "confirmed") - Number(cellDetail(a.tf[tf]) === "confirmed") },
    { id: "hidden_bull", label: "Hidden bullish", hint: "Price higher low, RSI lower low: a continuation pattern in an uptrend", test: (c) => cellSignal(c) === "HIDDEN_BULLISH" },
    { id: "strong", label: "Strong momentum", hint: "RSI 60–70", test: (c) => cellSignal(c) === "STRONG" },
    { id: "extended", label: "Extended", hint: "RSI 70 or more: strong but stretched", test: (c) => cellSignal(c) === "EXTENDED",
      sort: (a, b, tf) => (rsiOf(b.tf[tf]) ?? 0) - (rsiOf(a.tf[tf]) ?? 0) },
    { id: "bear_div", label: "Bearish divergence", hint: "Price higher high, RSI lower high", test: (c) => cellSignal(c) === "BEARISH_DIVERGENCE" },
    { id: "oversold", label: "Oversold", hint: "RSI 30 or less: a level, not a buy signal", test: (c) => cellSignal(c) === "OVERSOLD",
      sort: (a, b, tf) => (rsiOf(a.tf[tf]) ?? 100) - (rsiOf(b.tf[tf]) ?? 100) },
    { id: "refine", label: "Entry refinement", hint: "2+ of 1M/1W/1D bullish, a bullish daily or weekly class, and a 15M/10M/5M fresh breakout, bullish divergence or approach to 60",
      test: (_c, r) => count(r, ["1M", "1W", "1D"], rsiBull) >= 2
        && (["1D", "1W"] as Timeframe[]).some((t) => cellDirection(r.tf[t]) === "bullish")
        && (["15M", "10M", "5M"] as Timeframe[]).some((t) => ["FRESH_BREAKOUT", "BULLISH_DIVERGENCE", "APPROACHING", "APPROACHING_AGAIN"].includes(cellSignal(r.tf[t])))
        && r.status !== "EXTENDED" },
  ],
  cards: [
    { label: "Fresh breakouts", view: "breakout", count: (c) => cellSignal(c) === "FRESH_BREAKOUT" },
    { label: "Approaching 60", view: "approaching", count: (c) => ["APPROACHING", "APPROACHING_AGAIN"].includes(cellSignal(c)) },
    { label: "Bullish divergence", view: "bull_div", count: (c) => cellSignal(c) === "BULLISH_DIVERGENCE" },
    { label: "Hidden bullish", view: "hidden_bull", count: (c) => cellSignal(c) === "HIDDEN_BULLISH" },
    { label: "Strong (60–70)", view: "strong", count: (c) => cellSignal(c) === "STRONG" },
    { label: "Extended (≥ 70)", view: "extended", count: (c) => cellSignal(c) === "EXTENDED" },
    { label: "Bearish divergence", view: "bear_div", count: (c) => cellSignal(c) === "BEARISH_DIVERGENCE" },
  ],
  columns: [
    { label: "RSI", value: (c) => (rsiOf(c) != null ? (rsiOf(c) as number).toFixed(1) : "—"), sort: (c) => rsiOf(c) ?? -1 },
    { label: "Direction", value: (c) => rsiDir(c) ?? "—", sort: (c) => ({ Rising: 2, Flat: 1, Falling: 0 }[rsiDir(c) ?? ""] ?? -1) },
    { label: "Momentum", value: (c) => ((c?.[MOM] as string | null) ?? "—").replace(/_/g, " ").toLowerCase(), sort: (c) => (c?.[MOM] as string) ?? "" },
    { label: "Divergence", value: (c) => cellDivergences(c).map((d) => DIV_SHORT[d] ?? d).join(", ") || "—", sort: (c) => cellDivergences(c).join(",") },
  ],
  valueFilter: { label: "RSI", min: 0, max: 100, step: 1, read: rsiOf },
  divergenceFilter: true,
  pane: "rsi",
};

// ── MACD: [signal, direction, detail, histogram, histogram direction, above zero, above signal, MACD % of price,
//          last_completed, histogram streak (+ rising / − falling candles), last cross ago, divergences] ───────────
const HIST = 3, HDIR = 4, ABOVE0 = 5, ABOVESIG = 6, MPCT = 7, STREAK = 9, CROSSAGO = 10;
const hist = (c?: MtfCell) => (c?.[HIST] as number | null | undefined) ?? null;
const hdir = (c?: MtfCell) => (c?.[HDIR] as string | null | undefined) ?? null;
const streak = (c?: MtfCell) => (c?.[STREAK] as number | null | undefined) ?? null;
const crossAgo = (c?: MtfCell) => (c?.[CROSSAGO] as number | null | undefined) ?? null;
const macdPct = (c?: MtfCell) => (c?.[MPCT] as number | null | undefined) ?? null;
const BEARISH_MACD = new Set(["BEARISH_CROSS", "ZERO_CROSS_DOWN", "STRONG_BEARISH"]);
const macdBull = (c?: MtfCell) => !!c && cellSignal(c) !== "INSUFFICIENT_DATA" && !BEARISH_MACD.has(cellSignal(c)) && c[ABOVESIG] === true;
const macdExtended = (c?: MtfCell) => (hist(c) ?? 0) > 0 && (streak(c) ?? 0) >= 8;
const MACD_LOOKS: Record<string, Look> = {
  BULLISH_CROSS: { short: "BX", label: "Bullish crossover", color: "rgb(var(--tw-green-400))" },
  ZERO_CROSS_UP: { short: "Z↑", label: "Crossed above zero", color: "rgb(var(--tw-emerald-400))" },
  STRONG_BULLISH: { short: "SB", label: "Strong bullish", color: "rgb(var(--tw-sky-400))" },
  BULLISH_FADING: { short: "BF", label: "Bullish, fading", color: "rgb(var(--tw-amber-400))" },
  BEARISH_FADING: { short: "TU", label: "Bearish, fading (turning up)", color: "rgb(var(--tw-teal-300))" },
  STRONG_BEARISH: { short: "SS", label: "Strong bearish", color: "rgb(var(--tw-rose-400))" },
  BEARISH_CROSS: { short: "SX", label: "Bearish crossover", color: "rgb(var(--tw-red-400))" },
  ZERO_CROSS_DOWN: { short: "Z↓", label: "Crossed below zero", color: "rgb(var(--tw-red-500))" },
  NEUTRAL: { short: "·", label: "Neutral", color: "rgb(var(--tw-gray-500))" },
  INSUFFICIENT_DATA: { short: "n/a", label: "Insufficient data", color: "rgb(var(--tw-gray-600))" },
};

export const MACD_CONFIG: IndicatorConfig = {
  id: "macd", title: "MACD", settings: "MACD 12/26/9 (EMA, close) · a cross counts for 3 candles",
  hint: "Signal-line and zero-line crosses and histogram momentum, on all ten timeframes",
  looks: MACD_LOOKS,
  chip: (c) => `${MACD_LOOKS[cellSignal(c)]?.short ?? "·"}${hdir(c) === "Rising" ? "↑" : hdir(c) === "Falling" ? "↓" : ""}`,
  marker: (c) => (c[ABOVE0] === true ? "+" : null),
  bullishTf: macdBull,
  views: [
    { id: "all", label: "All signals", hint: "Every scanned stock, highest MACD confluence score first", test: () => true },
    { id: "confluence", label: "MTF bullish confluence", hint: "MACD above its signal line with no bearish signal on 1M, 1W and 1D, at least two of 4H/2H/1H the same, and a constructive readiness status",
      test: (_c, r) => count(r, ["1M", "1W", "1D"], macdBull) === 3 && count(r, ["4H", "2H", "1H"], macdBull) >= 2 && CONSTRUCTIVE_STATUS.has(r.status ?? "") },
    { id: "bull_cross", label: "Bullish crossovers", hint: "MACD crossed above its signal line in the last 3 completed candles (most recent first)",
      test: (c) => cellSignal(c) === "BULLISH_CROSS", sort: (a, b, tf) => (crossAgo(a.tf[tf]) ?? 99) - (crossAgo(b.tf[tf]) ?? 99) },
    { id: "early", label: "Early crosses (below zero)", hint: "A bullish crossover while MACD is still below zero: the earliest turn, and the least confirmed",
      test: (c) => cellSignal(c) === "BULLISH_CROSS" && cellDetail(c) === "below zero" },
    { id: "zero_up", label: "Zero line up", hint: "The MACD line crossed above zero in the last 3 candles", test: (c) => cellSignal(c) === "ZERO_CROSS_UP" },
    { id: "turning", label: "Turning up", hint: "Histogram below zero but rising: bearish momentum fading, before any cross",
      test: (c) => cellSignal(c) === "BEARISH_FADING", sort: (a, b, tf) => (streak(b.tf[tf]) ?? 0) - (streak(a.tf[tf]) ?? 0) },
    { id: "strong", label: "Strong bullish", hint: "Histogram above zero and not falling", test: (c) => cellSignal(c) === "STRONG_BULLISH" },
    { id: "fading", label: "Bullish fading", hint: "Histogram above zero but falling: momentum cooling while still above the signal line", test: (c) => cellSignal(c) === "BULLISH_FADING" },
    { id: "extended", label: "Extended", hint: "Positive histogram rising for 8 or more candles: an old move", test: macdExtended,
      sort: (a, b, tf) => (streak(b.tf[tf]) ?? 0) - (streak(a.tf[tf]) ?? 0) },
    { id: "bear_cross", label: "Bearish crosses", hint: "MACD crossed below its signal line, or below zero, in the last 3 candles",
      test: (c) => ["BEARISH_CROSS", "ZERO_CROSS_DOWN"].includes(cellSignal(c)) },
    { id: "refine", label: "Entry refinement", hint: "2+ of 1M/1W/1D bullish, a bullish daily or weekly class, and a 15M/10M/5M bullish crossover, zero-line cross up or turn up",
      test: (_c, r) => count(r, ["1M", "1W", "1D"], macdBull) >= 2
        && (["1D", "1W"] as Timeframe[]).some((t) => cellDirection(r.tf[t]) === "bullish")
        && (["15M", "10M", "5M"] as Timeframe[]).some((t) => ["BULLISH_CROSS", "ZERO_CROSS_UP", "BEARISH_FADING"].includes(cellSignal(r.tf[t])))
        && r.status !== "EXTENDED" },
  ],
  cards: [
    { label: "Bullish crossovers", view: "bull_cross", count: (c) => cellSignal(c) === "BULLISH_CROSS" },
    { label: "Early crosses", view: "early", count: (c) => cellSignal(c) === "BULLISH_CROSS" && cellDetail(c) === "below zero" },
    { label: "Zero line up", view: "zero_up", count: (c) => cellSignal(c) === "ZERO_CROSS_UP" },
    { label: "Turning up", view: "turning", count: (c) => cellSignal(c) === "BEARISH_FADING" },
    { label: "Strong bullish", view: "strong", count: (c) => cellSignal(c) === "STRONG_BULLISH" },
    { label: "Extended", view: "extended", count: macdExtended },
    { label: "Bearish crosses", view: "bear_cross", count: (c) => ["BEARISH_CROSS", "ZERO_CROSS_DOWN"].includes(cellSignal(c)) },
  ],
  columns: [
    { label: "Histogram", value: (c) => (hist(c) != null ? (hist(c) as number).toFixed(2) : "—"), sort: (c) => hist(c) ?? -Infinity },
    { label: "Hist. trend", title: "Direction and how many candles in a row", value: (c) => (hdir(c) ? `${hdir(c)} (${Math.abs(streak(c) ?? 0)})` : "—"), sort: (c) => streak(c) ?? -Infinity },
    { label: "vs zero", value: (c) => (c?.[ABOVE0] == null ? "—" : c[ABOVE0] ? "above" : "below"), sort: (c) => (c?.[ABOVE0] ? 1 : 0) },
    { label: "Cross", title: "Candles since the last signal-line cross (within 20)", value: (c) => (crossAgo(c) == null ? "—" : crossAgo(c) === 0 ? "last candle" : `${crossAgo(c)} ago`), sort: (c) => -(crossAgo(c) ?? 99) },
    { label: "MACD % price", value: (c) => (macdPct(c) != null ? (macdPct(c) as number).toFixed(2) : "—"), sort: (c) => macdPct(c) ?? -Infinity },
  ],
  valueFilter: { label: "MACD % price", min: -20, max: 20, step: 0.1, read: macdPct },
  pane: "macd",
};
