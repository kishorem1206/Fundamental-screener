// Opportunities, a page of its own (it was the Technical Screener's first tab until 25 Dec 2026): shortlists from the
// stored scans (backend app/technical/opportunities), each with its own table, sub-filters and ranking. Research shortlists,
// not buy or sell calls.
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { SignalChip } from "../technical/components/BollingerDetail";
import { OpportunityDetail } from "./OpportunityDetail";
import { CATEGORY_INFO, FAMILY_COLOR, getOpportunities, LABEL_COLOR, SETUP_LISTS, TIMING_COLOR, type CategoryKey, type OppDashboard, type OppGroup, type OppItem, type OppSettings, type TopItem } from "./opportunitiesApi";
import { METHODS } from "../setups/methods";
import { SETUPS, type SetupId } from "../setups/setupsApi";

import { showPicked, Slot } from "../../daylight/AppFrame";
import { Button, Card, Kpis, Note, Segmented, StatStrip, StatusTag, Tag } from "../../daylight/components";
import { TableScroll } from "../../daylight/TableScroll";
import { rowProps, useDetail, useKeepScroll, useKept } from "../../app/pageState";
import { NavIcon } from "../../daylight/icons";
import { names, useExplain } from "../../insights/useExplain";

/** The list a group has open, with the stocks that pass its filters. */
interface Shown { chosen: CategoryKey; shown: string[]; universe: string; by_sector: boolean }

const TFS = ["1M", "1W", "1D", "4H", "2H", "1H", "30M", "15M", "10M", "5M"];
const UNIVERSES = [["ALL", "All stocks"], ["nifty-50", "Nifty 50"], ["nifty-100", "Nifty 100"], ["nifty-200", "Nifty 200"], ["nifty-500", "Nifty 500"], ["nifty-total-market", "Total Market"]];
const SETTINGS_KEY = "opportunity_settings_v1";
const TIMING_LABEL: Record<string, string> = {
  ENTRY_TRIGGER_CONFIRMED: "Entry trigger confirmed", ENTRY_TRIGGER_DEVELOPING: "Entry trigger developing", APPROACHING_ENTRY: "Approaching entry",
  SETUP_DEVELOPING: "Setup developing", EXTENDED: "Extended / chase risk", INVALIDATED: "Setup invalidated",
};

const num = (v: unknown, d = 2) => (typeof v === "number" ? v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }) : "—");
const pct = (v: unknown, d = 2) => (typeof v === "number" ? `${v > 0 ? "+" : ""}${v.toFixed(d)}%` : "—");
const when = (t: string | null | undefined) => (t ? new Date(t).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");
const day = (t: string | null | undefined) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");
// Daylight colour rule: green and red only for direction and for confirmed / weak; everything else grey
const sign = (v: unknown) => ({ color: typeof v === "number" ? (v > 0 ? "var(--up-t)" : v < 0 ? "var(--dn-t)" : undefined) : undefined });
const tone = (text: string): "up" | "dn" | undefined => (/confirmed/i.test(text) ? "up" : /weak|invalid|failed|structural down/i.test(text) ? "dn" : undefined);

/** Tags are grey; the old per-label colours (LABEL_COLOR …) are no longer drawn, only confirmed (green) and weak (red). */
function Badge({ text }: { text: string; color?: string }) {
  return <Tag tone={tone(text)}>{text}</Tag>;
}
/** "Low" is quiet; anything more is bold (Daylight: no amber or orange). */
const Ext = ({ v }: { v: unknown }) => (v ? <span className={v === "Low" ? "mut" : ""} style={{ fontWeight: v === "Low" ? 400 : 600 }}>{String(v)}</span> : <span className="mut">—</span>);
/** Readiness as a dot and text: green when confirmed, red when weak, grey otherwise. */
const Ready = ({ text }: { text: string }) => {
  const t = tone(text);
  return <span className="r" style={{ gap: 8, whiteSpace: "nowrap", color: t === "up" ? "var(--up-t)" : t === "dn" ? "var(--dn-t)" : undefined }}>
    <i style={{ width: 7, height: 7, borderRadius: 9, flex: "none", background: t === "up" ? "var(--up)" : t === "dn" ? "var(--dn)" : "var(--neutral)" }} />{text}</span>;
};

interface Col { h: string; title?: string; right?: boolean; cell: (x: OppItem) => ReactNode; sort?: (x: OppItem) => number | string }
const c = <T = never,>(x: OppItem, k: string) => x.cols[k] as T;
const StockName = ({ sym, name }: { sym: string; name: string }) => (
  <span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{sym.slice(0, 1)}</span>
    <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{sym}</span><span className="dl-nm" style={{ display: "block" }} title={typeof name === "string" ? name : undefined}>{name}</span></span></span>);
const symbolCol: Col = { h: "Stock", cell: (x) => <StockName sym={x.sym} name={x.name} />, sort: (x) => x.sym };
const priceCol: Col = { h: "Price", right: true, cell: (x) => num(x.price), sort: (x) => x.price ?? -1 };
const chgCol: Col = { h: "Chg %", right: true, cell: (x) => <span style={sign(x.chg)}>{pct(x.chg)}</span>, sort: (x) => x.chg ?? -999 };

// the later screens' tables, from a compact spec: [header, cols key, format, tooltip?]
type Fmt = "num" | "num0" | "num1" | "pct" | "pct1" | "int" | "text" | "bool" | "list" | "ago";
const fmtCell = (v: unknown, f: Fmt): ReactNode => {
  if (v === null || v === undefined || v === "") return <span className="mut">—</span>;
  if (f === "num") return num(v); if (f === "num0") return num(v, 0); if (f === "num1") return num(v, 1);
  if (f === "pct") return <span style={sign(v)}>{pct(v)}</span>; if (f === "pct1") return <span style={sign(v)}>{pct(v, 1)}</span>;
  if (f === "bool") return v ? <span className="dl-up">yes</span> : "no";
  if (f === "list") return Array.isArray(v) && v.length ? <span className="mut">{v.join(", ")}</span> : <span className="mut">—</span>;
  if (f === "ago") return v === 0 ? "last session" : `${v} ago`;
  return <span className="">{String(v)}</span>;
};
const spec = (rows: [string, string, Fmt, string?][], status = "Status"): Col[] => [symbolCol, priceCol, chgCol,
  ...rows.map(([h, k, f, title]): Col => ({ h, title, right: !["text", "list", "bool"].includes(f), cell: (x) => fmtCell(x.cols[k], f),
    sort: f === "list" ? undefined : (x) => { const v = x.cols[k]; return typeof v === "number" ? v : typeof v === "boolean" ? Number(v) : String(v ?? ""); } })),
  { h: status, cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label }];
// E5: the Elliott lists share one layout (the daily count, its zone, where it fails)
const EW_COLS = spec([["Count", "setup", "text"], ["Zone low", "zone_low", "num"], ["Zone high", "zone_high", "num"], ["Rel.", "zone_n", "int", "independent Fibonacci relationships in the zone"],
  ["To zone", "zone_pct", "pct1", "negative: past the zone's near edge"], ["Fails at", "invalidation", "num"], ["To fail", "inval_pct", "pct1"], ["ATR", "inval_atr", "num1", "distance to where the count fails, in ATRs"],
  ["Close call", "close_call", "bool", "an alternate count scores within 10 points"]]);
// the named setups, from the Setups page's scan
const OWN_COLS: Record<SetupId, [string, string, Fmt, string?][]> = {
  qullamaggie: [["Tightness", "signs", "int", "of 3: higher lows, smaller ranges, quieter volume"]],
  minervini: [["Pullbacks", "pullbacks", "text", "how deep each one was, first to last"], ["RS", "rs", "int", "RS Rating, 1 to 99"]],
  livermore: [["Shape", "shape", "text", "the shape the rest made"], ["RS", "rs", "int", "RS Rating, 1 to 99"], ["Industry", "group_pct", "num0", "% of its industry's stocks above their 50-day average"]],
  zanger: [["Profit %", "profit_growth", "text", "profit per share, newest quarter against a year before"], ["Sales %", "sales_growth", "num0", "newest quarter against a year before"], ["RS", "rs", "int", "RS Rating, 1 to 99"]],
  kell: [["Phase", "phase", "text", "where the stock is in its price cycle"], ["RS", "rs", "int", "RS Rating, 1 to 99"], ["From 10-day %", "from_average_pct", "num1", "from its 10-day exponential average"]],
  harris: [["Candle", "candle", "text", "what the candle at the end of the pullback shows"], ["At", "held", "text", "the average or earlier high it came back to"], ["Room", "reward", "num1", "the way back to the old high against the way to the stop"], ["RS", "rs", "int", "RS Rating, 1 to 99"]],
  blueprint: [["Candle", "candle", "text", "which of the three entry candles it is"], ["At", "held", "text", "the average it rests at"], ["Phase", "cycle", "text", "the part of its price cycle: 1L is late phase 1, 2E is early phase 2"], ["RS", "rs", "int", "RS Rating, 1 to 99"]] };
const setupCols = (id: SetupId, more: [string, string, Fmt, string?][]) => spec([["Score", "score", "num0", "the Setups page's score: checks passed, and more for a longer rest"], ["Level", "level", "num", METHODS[id].level[0].toLowerCase() + METHODS[id].level.slice(1)], ...more, ["Rise before", "move_pct", "pct1"],
  ["Rest", "sessions", "int", "sessions"], ["Depth %", "depth_pct", "num1", "from the high of the rest to its low"], ...OWN_COLS[id], ["Checks", "checks", "text"], ["Ref. stop %", "risk_pct", "num1", "how far the reference stop is"]]);
const AT: [string, string, Fmt, string?][] = [["Below level %", "to_level_pct", "num1"]], BROKE: [string, string, Fmt, string?][] = [["Broke out", "broke_on", "text"], ["Volume ×", "break_volume", "num1", "that day against the 50-day average"]];
const SETUP_SIDES = ["Ready", "Breaking out"];   // the two lists of every named setup, in the order of SETUP_LISTS
const setupOf = (k: CategoryKey) => SETUPS.find((id) => SETUP_LISTS[id].includes(k));
const SETUP_TF = Object.fromEntries(Object.values(SETUP_LISTS).flat().map((k) => [k, "1D"]));
const GENERIC: Partial<Record<CategoryKey, Col[]>> = {
  ...Object.fromEntries(SETUPS.flatMap((id) => [[SETUP_LISTS[id][0], setupCols(id, AT)], [SETUP_LISTS[id][1], setupCols(id, BROKE)]])),
  ew_wave2: EW_COLS, ew_wave4: EW_COLS, ew_wave3: EW_COLS, ew_abc: EW_COLS, ew_fib: EW_COLS,
  resistance: spec([["Level", "level", "num"], ["Distance", "dist_pct", "pct"], ["Touches", "touches", "int"], ["Zone age", "age", "int", "sessions"], ["Broke", "broken_ago", "ago"],
    ["Break vol", "break_volume", "num"], ["Higher lows", "higher_lows", "bool"], ["Vol signs", "evidence", "int"]]),
  consolidation: spec([["ATR", "atr", "num"], ["ATR %", "atr_pct", "num"], ["ATR pctl", "atr_percentile", "num0", "percentile of the last year"], ["ATR change", "atr_change", "pct1", "over 20 sessions"],
    ["Duration", "duration", "int", "sessions in the lowest quarter"], ["20d range", "range20", "num1"], ["BW pctl", "bw_percentile", "num0"], ["Vol dry-up", "dry_up", "num"]], "Kind"),
  breakouts: spec([["Broke above", "kinds", "list"], ["Newest", "newest", "ago"], ["Level", "level", "num"], ["Above level", "over_pct", "pct"], ["Break vol", "volume", "num"],
    ["Close loc.", "close_loc", "num", "where the close sat in the candle's range"], ["Extension", "extension", "text"]]),
  high52: spec([["52W high", "high", "num"], ["Distance", "dist_pct", "pct"], ["New high", "new_high_ago", "ago"], ["20d range", "range20", "num1"], ["RS 3M", "rs_3m", "pct1"],
    ["RS line high", "rs_line_high", "bool"], ["Up/down vol", "up_down", "num"], ["vs 20 EMA", "dist_ema20", "pct1"]], "Kind"),
  expansion: spec([["BW change", "bw_change", "pct1", "over 5 sessions"], ["Bandwidth", "bandwidth", "num"], ["%B", "percent_b", "num"], ["RVOL", "rvol", "num"], ["Extension", "extension", "text"]], "Kind"),
  pullback: spec([["Depth", "depth", "pct1"], ["ATRs", "atrs", "num1"], ["Sessions", "sessions", "int"], ["vs 20 EMA", "ema20_dist", "pct1"], ["vs 50 EMA", "ema50_dist", "pct1"],
    ["Pullback vol", "volume", "num", "vs the advance before it"], ["LTF", "ltf", "list"]]),
  reclaim: spec([["Reclaimed", "reclaimed", "list"], ["Newest", "newest", "ago"], ["20/50 cross", "cross_ago", "ago"], ["RSI rising", "rsi_up", "bool"], ["MACD up", "macd_up", "bool"],
    ["RVOL", "rvol", "num"], ["200-day slope", "sma200_slope", "pct"]], "Kind"),
  middle: spec([["Middle", "middle", "num"], ["%B", "percent_b", "num"], ["Slope", "slope", "pct"], ["RVOL", "rvol", "num"]]),
  stage2: spec([["Weeks", "weeks", "int"], ["Confidence", "confidence", "num0"], ["Template", "template", "int", "of 7 daily trend conditions"], ["Mansfield RS", "rs", "num1"], ["vs 52W high", "dist_high", "pct1"]], "Stage"),
  golden: spec([["Crossed", "ago", "ago"], ["50/200 gap", "gap", "pct"], ["50 slope", "sma50_slope", "pct"], ["200 slope", "sma200_slope", "pct"], ["Price above", "above", "bool"], ["RS 3M", "rs_3m", "pct1"]]),
  trend: spec([["vs 20 EMA", "ema20_dist", "pct1"], ["50 EMA slope", "ema50_slope", "pct"], ["200 slope", "sma200_slope", "pct"], ["RS 3M", "rs_3m", "pct1"], ["Up/down vol", "up_down", "num"]]),
  rsi_div: spec([["TF", "tf", "text"], ["Strength", "strength", "num1", "of 10"], ["Age", "age", "int", "candles"], ["Previous low", "prev_low", "num"], ["Latest low", "latest_low", "num"],
    ["RSI lows", "prev_rsi", "num1"], ["→", "latest_rsi", "num1"], ["RSI now", "rsi", "num1"]], "Divergence"),
  macd_rev: spec([["MACD", "macd", "num"], ["Histogram", "histogram", "num"], ["Rising for", "streak", "int", "candles"], ["Cross", "cross_ago", "ago"], ["Above zero", "above_zero", "bool"],
    ["Also on", "aligned", "list"]], "Kind"),
  oversold: spec([["RSI", "rsi", "num1"], ["20-candle low", "rsi_low", "num1"], ["RSI rising", "rising", "bool"], ["MACD up", "hist_up", "bool"], ["Lower band", "lower_touch", "bool"],
    ["vs 50 EMA", "ema50_dist", "pct1"]], "State"),
  rr: spec([["Entry ref", "entry", "num"], ["Invalidation", "stop", "num"], ["Risk", "risk", "num1"], ["Target", "target", "num"], ["Reward", "reward", "num1"], ["Ratio", "ratio", "num"],
    ["Target from", "target_basis", "text"]], "Kind"),
};

const COLUMNS = {
  upper: [symbolCol, priceCol, chgCol,
    { h: "Upper BB", right: true, cell: (x) => num(c(x, "upper")), sort: (x) => c(x, "upper") ?? 0 },
    { h: "%B", right: true, cell: (x) => num(c(x, "percent_b")), sort: (x) => c(x, "percent_b") ?? 0 },
    { h: "Bandwidth", right: true, title: "Band width as % of the middle band", cell: (x) => `${num(c(x, "bandwidth"))}%`, sort: (x) => c(x, "bandwidth") ?? 0 },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "HTF trend", title: "Higher timeframes in a bullish Bollinger structure", right: true, cell: (x) => c(x, "trend"), sort: (x) => String(c(x, "trend")) },
    { h: "Type", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
    { h: "Freshness", cell: (x) => (c<number>(x, "run") === 1 ? <span className="dl-up">new (last candle)</span> : `${c(x, "run")} candles`), sort: (x) => c(x, "run") ?? 9 },
    { h: "Touch", cell: (x) => (c(x, "touch") === "close_above" ? "close above" : "high only"), sort: (x) => String(c(x, "touch")) },
    { h: "Confluence", right: true, cell: (x) => num(x.conf_score, 0), sort: (x) => x.conf_score ?? 0 },
    { h: "Extension", cell: (x) => <Ext v={c(x, "extension")} />, sort: (x) => String(c(x, "extension")) },
  ],
  monthly_lower: [symbolCol, priceCol,
    { h: "Monthly lower BB", right: true, cell: (x) => num(c(x, "lower")), sort: (x) => c(x, "lower") ?? 0 },
    { h: "Distance", right: true, title: "Current price vs the monthly lower band", cell: (x) => pct(c(x, "dist_lower_pct")), sort: (x) => c(x, "dist_lower_pct") ?? 99 },
    { h: "Monthly %B", right: true, cell: (x) => num(c(x, "percent_b")), sort: (x) => c(x, "percent_b") ?? 0 },
    { h: "Monthly RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "Weekly trend", cell: (x) => <span className="mut">{c(x, "weekly_trend")}</span>, sort: (x) => String(c(x, "weekly_trend")) },
    { h: "12M drawdown", right: true, cell: (x) => pct(c(x, "drawdown"), 1), sort: (x) => c(x, "drawdown") ?? 0 },
    { h: "State", cell: (x) => <Badge text={x.label.replace("Monthly lower band ", "").replace(" monthly lower band", "")} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
    { h: "Reversal", cell: (x) => <><Badge text={x.reversal ?? "—"} color={LABEL_COLOR[x.reversal ?? ""]} /> <span className="dl-nm">{c(x, "evidence")} sign{c<number>(x, "evidence") === 1 ? "" : "s"}</span></>, sort: (x) => c(x, "evidence") ?? 0 },
    { h: "Structure", cell: (x) => <span className={x.structure?.startsWith("Structural") ? "dl-dn" : "mut"}>{x.structure}</span>, sort: (x) => x.structure ?? "" },
  ],
  div_macd: [symbolCol, priceCol,
    { h: "RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "Divergence", cell: (x) => (c(x, "div_type") ? <span>{String(c(x, "div_type")).startsWith("HIDDEN") ? "hidden" : "regular"} · {num(c(x, "div_strength"), 1)}/10 · {c(x, "div_age")} ago</span> : "—"), sort: (x) => c(x, "div_strength") ?? 0 },
    { h: "Previous low", right: true, cell: (x) => (c(x, "prev_low") != null ? <>{num(c(x, "prev_low"))}<div className="dl-nm">RSI {num(c(x, "prev_rsi"), 1)}</div></> : "—"), sort: (x) => c(x, "prev_low") ?? 0 },
    { h: "Latest low", right: true, cell: (x) => (c(x, "latest_low") != null ? <>{num(c(x, "latest_low"))}<div className="dl-nm">RSI {num(c(x, "latest_rsi"), 1)}</div></> : "—"), sort: (x) => c(x, "latest_low") ?? 0 },
    { h: "MACD", right: true, cell: (x) => <>{num(c(x, "macd"), 3)}<div className="dl-nm">signal {num(c(x, "signal_line"), 3)}</div></>, sort: (x) => c(x, "macd") ?? 0 },
    { h: "Histogram", right: true, cell: (x) => <span style={sign(c(x, "histogram"))}>{num(c(x, "histogram"), 3)}</span>, sort: (x) => c(x, "histogram") ?? 0 },
    { h: "Cross age", right: true, cell: (x) => (c(x, "cross_ago") != null ? (c<number>(x, "cross_ago") === 0 ? "last candle" : `${c(x, "cross_ago")} ago`) : "—"), sort: (x) => c(x, "cross_ago") ?? 99 },
    { h: "Volume", right: true, title: "Relative volume on this timeframe", cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Setup", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  confluence: [symbolCol, priceCol,
    { h: "Score", right: true, cell: (x) => <span className="dl-hc qb">{num(c(x, "score"), 0)}</span>, sort: (x) => c(x, "score") ?? 0 },
    ...TFS.map((tf): Col => ({ h: tf, cell: (x) => { const ch = (c<Record<string, [string, string, string | null] | null>>(x, "chips") ?? {})[tf]; return ch ? <SignalChip small signal={ch[0]} direction={ch[1]} detail={ch[2]} /> : <span className="mut">—</span>; } })),
    { h: "BB setup", cell: (x) => <span className="mut">{String(c(x, "setup") ?? "—").replace(/_/g, " ").toLowerCase()}{c(x, "setup_detail") ? ` · ${c(x, "setup_detail")}` : ""}</span>, sort: (x) => String(c(x, "setup")) },
    { h: "RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "MACD", cell: (x) => <span className="mut">{String(c(x, "macd") ?? "—").replace(/_/g, " ").toLowerCase()}</span>, sort: (x) => String(c(x, "macd")) },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Entry readiness", cell: (x) => <Ready text={x.label} />, sort: (x) => x.label },
  ],
  refined: [symbolCol, priceCol,
    { h: "HTF trend", right: true, title: "1M/1W/1D in a bullish Bollinger structure", cell: (x) => c(x, "htf") ?? "—", sort: (x) => String(c(x, "htf")) },
    { h: "Setup", cell: (x) => <span className="">{x.setup_type ?? "—"}</span>, sort: (x) => x.setup_type ?? "" },
    { h: "LTF confirmation", cell: (x) => { const l = c<string[]>(x, "ltf") ?? []; return l.length ? <span className="mut">{l.join("; ")}</span> : <span className="mut">none yet</span>; } },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Reward:risk", right: true, title: "Reference only: reward to the daily (or weekly) upper band, risk to the daily middle band. Not a target or a stop.", cell: (x) => <span className={x.rr_ok ? "" : "dl-dn"}>{num(c(x, "rr"))}</span>, sort: (x) => c(x, "rr") ?? 0 },
    { h: "Entry readiness", cell: (x) => <Ready text={x.label} />, sort: (x) => x.timing_rank ?? -9 },
    { h: "Setup quality", right: true, title: "0–100, apart from timing: trend, setup, intermediate momentum, structure, volume, reward:risk, confluence", cell: (x) => num(x.quality, 0), sort: (x) => x.quality ?? -1 },
    { h: "Extension", cell: (x) => <Ext v={c(x, "extension")} />, sort: (x) => String(c(x, "extension")) },
  ],
  trendline: [symbolCol, priceCol, chgCol,
    { h: "Line today", right: true, title: "The active trendline's value on the last completed candle", cell: (x) => num(c(x, "line")), sort: (x) => c(x, "line") ?? 0 },
    { h: "Distance", right: true, cell: (x) => `${num(c(x, "dist_pct"))}%`, sort: (x) => c(x, "dist_pct") ?? 99 },
    { h: "Touches", right: true, cell: (x) => c(x, "touches"), sort: (x) => c(x, "touches") ?? 0 },
    { h: "Line age", right: true, cell: (x) => (c(x, "age_days") != null ? `${c(x, "age_days")} d` : "—"), sort: (x) => c(x, "age_days") ?? 0 },
    { h: "Volume trend", right: true, title: "Last 10 sessions vs the 20 before", cell: (x) => num(c(x, "volume_trend")), sort: (x) => c(x, "volume_trend") ?? 0 },
    { h: "Up/down vol", right: true, cell: (x) => num(c(x, "up_down")), sort: (x) => c(x, "up_down") ?? 0 },
    { h: "Compression", right: true, title: "The trendline engine's contraction score, 0–100", cell: (x) => num(c(x, "compression"), 0), sort: (x) => c(x, "compression") ?? 0 },
    { h: "Higher lows", cell: (x) => (c(x, "higher_lows") ? <span className="dl-up">yes</span> : "no"), sort: (x) => (c(x, "higher_lows") ? 1 : 0) },
    { h: "Stage", right: true, cell: (x) => c(x, "stage") ?? "—", sort: (x) => c(x, "stage") ?? 0 },
    { h: "Status", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  volume: [symbolCol, priceCol, chgCol,
    { h: "Below", cell: (x) => <span className="mut">{c(x, "kind")} {num(c(x, "level"))}</span>, sort: (x) => String(c(x, "kind")) },
    { h: "Distance", right: true, cell: (x) => `${num(c(x, "dist_pct"))}%`, sort: (x) => c(x, "dist_pct") ?? 99 },
    { h: "Signs", right: true, title: "Independent signs of participation", cell: (x) => c(x, "evidence"), sort: (x) => c(x, "evidence") ?? 0 },
    { h: "Up/down vol", right: true, cell: (x) => num(c(x, "up_down")), sort: (x) => c(x, "up_down") ?? 0 },
    { h: "Volume trend", right: true, cell: (x) => num(c(x, "volume_trend")), sort: (x) => c(x, "volume_trend") ?? 0 },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Delivery", right: true, title: "Delivery % over 10 sessions (change vs the 40 before)", cell: (x) => (c(x, "delivery") != null ? <>{num(c(x, "delivery"), 1)}%<div className="dl-nm">{pct(c(x, "delivery_trend"), 1).replace("%", " pp")}</div></> : "—"), sort: (x) => c(x, "delivery_trend") ?? -99 },
    { h: "ATR change", right: true, cell: (x) => pct(c(x, "atr_change"), 1), sort: (x) => c(x, "atr_change") ?? 0 },
    { h: "State", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  squeeze: [symbolCol, priceCol, chgCol,
    { h: "Bandwidth", right: true, cell: (x) => `${num(c(x, "bandwidth"))}%`, sort: (x) => c(x, "bandwidth") ?? 0 },
    { h: "Percentile", right: true, cell: (x) => num(c(x, "percentile"), 0), sort: (x) => c(x, "percentile") ?? 100 },
    { h: "%B", right: true, cell: (x) => num(c(x, "percent_b")), sort: (x) => c(x, "percent_b") ?? 0 },
    { h: "Middle band", cell: (x) => <span className="mut">{c(x, "middle") ?? "—"}</span>, sort: (x) => String(c(x, "middle")) },
    { h: "HTF trend", right: true, cell: (x) => c(x, "trend"), sort: (x) => String(c(x, "trend")) },
    { h: "20d range", right: true, cell: (x) => `${num(c(x, "range20"), 1)}%`, sort: (x) => c(x, "range20") ?? 99 },
    { h: "Compressed", right: true, title: "Sessions in a row with ATR in the lowest quarter of its year", cell: (x) => c(x, "compressed") ?? "—", sort: (x) => c(x, "compressed") ?? 0 },
    { h: "Vol dry-up", right: true, title: "Last 5 sessions' volume vs the 50 before", cell: (x) => num(c(x, "dry_up")), sort: (x) => c(x, "dry_up") ?? 9 },
    { h: "Direction", cell: (x) => <Badge text={x.label.replace(" squeeze", "")} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  retest: [symbolCol, priceCol, chgCol,
    { h: "Level", right: true, cell: (x) => num(c(x, "level")), sort: (x) => c(x, "level") ?? 0 },
    { h: "From", cell: (x) => <span className="mut">{c(x, "source")}</span>, sort: (x) => String(c(x, "source")) },
    { h: "Distance", right: true, title: "Close vs the broken level", cell: (x) => pct(c(x, "dist_pct")), sort: (x) => c(x, "dist_pct") ?? 99 },
    { h: "Broke", right: true, cell: (x) => (c(x, "broken_ago") != null ? `${c(x, "broken_ago")} sessions ago` : "—"), sort: (x) => c(x, "broken_ago") ?? 99 },
    { h: "Break vol", right: true, cell: (x) => num(c(x, "break_volume")), sort: (x) => c(x, "break_volume") ?? 0 },
    { h: "Vol since", right: true, title: "Volume since the break vs the 20 sessions before it (below 1: a quiet retest)", cell: (x) => num(c(x, "post_volume")), sort: (x) => c(x, "post_volume") ?? 9 },
    { h: "LTF", cell: (x) => { const l = c<string[]>(x, "ltf") ?? []; return l.length ? l.join(", ") : <span className="mut">—</span>; } },
    { h: "Status", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  rs: [symbolCol, priceCol, chgCol,
    ...(["1w", "1m", "3m", "6m"] as const).map((k): Col => ({ h: `vs N500 ${k.toUpperCase()}`, right: true, title: "Excess return over the Nifty 500 on the same dates", cell: (x) => <span style={sign(c(x, `rs_${k}`))}>{pct(c(x, `rs_${k}`), 1)}</span>, sort: (x) => c(x, `rs_${k}`) ?? -99 })),
    { h: "vs N50 3M", right: true, cell: (x) => <span style={sign(c(x, "rs_n50_3m"))}>{pct(c(x, "rs_n50_3m"), 1)}</span>, sort: (x) => c(x, "rs_n50_3m") ?? -99 },
    { h: "vs sector 3M", right: true, title: "Excess over the official NSE sector index", cell: (x) => (c(x, "rs_sector_3m") != null ? <span style={sign(c(x, "rs_sector_3m"))} title={String(c(x, "sector_index"))}>{pct(c(x, "rs_sector_3m"), 1)}</span> : "—"), sort: (x) => c(x, "rs_sector_3m") ?? -99 },
    { h: "RS line high", cell: (x) => (c(x, "rs_line_high") ? <span className="dl-up">yes</span> : "no"), sort: (x) => (c(x, "rs_line_high") ? 1 : 0) },
    { h: "Kind", cell: (x) => <span className="flex flex-wrap gap-1">{(x.kinds ?? [x.label]).map((k) => <Badge key={k} text={k} color={LABEL_COLOR[k]} />)}</span>, sort: (x) => x.label },
  ],
  ...(GENERIC as Record<string, Col[]>),
  entry_trigger: [] as Col[], ltf: [] as Col[],
} as Record<CategoryKey, Col[]>;

COLUMNS.entry_trigger = COLUMNS.refined;
COLUMNS.ltf = COLUMNS.refined;

// sub-filters: chips for the kinds inside each list (the ranked list first)
interface Chip { id: string; label: string; test: (x: OppItem) => boolean }
function chipsFor(key: CategoryKey, items: OppItem[]): Chip[] {
  const distinct = (f: (x: OppItem) => string | undefined) => [...new Set(items.map(f).filter(Boolean) as string[])];
  const all: Chip = { id: "all", label: "All", test: () => true };
  if (key === "div_macd") return [
    { id: "both", label: "Both signals", test: (x) => x.group === "both" },
    { id: "rsi_only", label: "RSI divergence only", test: (x) => x.group === "rsi_only" },
    { id: "macd_only", label: "MACD cross only", test: (x) => x.group === "macd_only" },
  ];
  if (key === "refined" || key === "entry_trigger" || key === "ltf") return [
    { id: "ranked", label: "Ranked candidates", test: (x) => x.rank != null },
    ...["ENTRY_TRIGGER_CONFIRMED", "ENTRY_TRIGGER_DEVELOPING", "APPROACHING_ENTRY", "SETUP_DEVELOPING", "EXTENDED", "INVALIDATED"]
      .filter((t) => items.some((x) => x.timing === t)).map((t) => ({ id: t, label: TIMING_LABEL[t], test: (x: OppItem) => x.timing === t })),
    { id: "rr", label: "Unfavourable reward:risk", test: (x) => !x.rr_ok && (x.timing_rank ?? 0) >= 1 },
  ];
  if (key === "retest") return [{ id: "ranked", label: "Retests (ranked)", test: (x) => x.rank != null },
    ...distinct((x) => x.label).map((l) => ({ id: l, label: l, test: (x: OppItem) => x.label === l }))];
  if (key === "rs") return [all, ...[...new Set(items.flatMap((x) => x.kinds ?? []))].map((k) => ({ id: k, label: k, test: (x: OppItem) => (x.kinds ?? []).includes(k) }))];
  if (key === "monthly_lower") return [all, ...distinct((x) => x.label).map((l) => ({ id: l, label: l.replace("Monthly lower band ", "").replace(" monthly lower band", "").replace(/^./, (m) => m.toUpperCase()), test: (x: OppItem) => x.label === l })),
    ...distinct((x) => x.reversal).map((l) => ({ id: l, label: l, test: (x: OppItem) => x.reversal === l })),
    { id: "healthy", label: "Not a structural downtrend", test: (x) => !x.structure?.startsWith("Structural") }];
  const ranked: Chip[] = items.some((x) => x.rank == null) ? [{ id: "ranked", label: "Ranked", test: (x) => x.rank != null }] : [];
  return [...ranked, all, ...distinct((x) => x.label).map((l) => ({ id: l, label: l, test: (x: OppItem) => x.label === l }))];
}
const DEFAULT_CHIP: Partial<Record<CategoryKey, string>> = { upper: "all", monthly_lower: "all", div_macd: "both", confluence: "all", refined: "ranked",
  trendline: "all", volume: "all", squeeze: "all", retest: "ranked", rs: "all" };   // the rest: "Ranked" when some are unranked, else all

function loadSettings(): Partial<OppSettings> {
  try { return JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? "{}") as Partial<OppSettings>; } catch { return {}; }
}

const UNIVERSE_SELECT = (value: string, onChange: (v: string) => void) => (
  <select className="dl-field" aria-label="Universe" value={value} onChange={(e) => onChange(e.target.value)}>{UNIVERSES.map(([id, l]) => <option key={id} value={id}>{l}</option>)}</select>);
const SEARCH = (value: string, onChange: (v: string) => void) => (
  <label className="dl-field" style={{ width: 190 }}><NavIcon.search /><input value={value} onChange={(e) => onChange(e.target.value)} placeholder="Search symbol or name" aria-label="Search symbol or name" /></label>);

function Section({ k, cat, timeframe, collapsible, onOpen, onShown }: { onShown?: (x: Shown) => void; k: CategoryKey; cat: OppDashboard["categories"][CategoryKey]; timeframe?: string; collapsible: boolean; onOpen: (x: OppItem, k: CategoryKey) => void }) {
  const [chip, setChip] = useKept(`opp:${k}:kind`, DEFAULT_CHIP[k] ?? "ranked");
  const [search, setSearch] = useKept(`opp:${k}:search`, "");
  const [universe, setUniverse] = useKept(`opp:${k}:universe`, "ALL");
  const [sector, setSector] = useKept(`opp:${k}:sector`, "");
  const [sort, setSort] = useKept<{ col: number; dir: 1 | -1 } | null>(`opp:${k}:sort`, null);
  const [all, setAll] = useKept(`opp:${k}:all`, false);
  const [open, setOpen] = useState(true);
  const cols = COLUMNS[k];
  const chips = useMemo(() => chipsFor(k, cat.items), [k, cat.items]);
  const active = chips.find((x) => x.id === chip) ?? chips[0];
  const sectors = useMemo(() => [...new Set(cat.items.map((x) => x.sector).filter(Boolean) as string[])].sort(), [cat.items]);
  const rows = useMemo(() => {
    const q = search.trim().toUpperCase();
    const picked = cat.items.filter((x) => active.test(x) && (!q || x.sym.includes(q) || x.name.toUpperCase().includes(q))
      && (universe === "ALL" || x.idx.includes(universe)) && (!sector || x.sector === sector));
    if (!sort) return picked;
    const f = cols[sort.col].sort!;
    return [...picked].sort((a, b) => { const p = f(a), q2 = f(b); return (typeof p === "string" ? p.localeCompare(String(q2)) : p - (q2 as number)) * sort.dir || a.sym.localeCompare(b.sym); });
  }, [cat.items, active, search, universe, sector, sort, cols]);
  const shown = all ? rows : rows.slice(0, cat.top);
  useEffect(() => onShown?.({ chosen: k, shown: names(rows.map((x) => x.sym)), universe, by_sector: !!sector }), [k, rows, universe, sector, onShown]);
  const info = CATEGORY_INFO[k];
  const narrowed = [search.trim(), universe !== "ALL", sector].filter(Boolean).length;
  const clear = () => { setSearch(""); setUniverse("ALL"); setSector(""); };
  return (
    <section id={`opp-${k}`} className="dl-tbl">
      <div className="head">
        <div style={{ minWidth: 0, maxWidth: 760 }}>
          <div className="ttl">{cat.title} <span className="mut" style={{ fontSize: 12.5 }}>· {info.short}{timeframe ? ` · ${timeframe}` : ""} · {cat.qualifying} qualifying</span></div>
          <div className="dl-note">{info.explain}</div>
        </div>
        {collapsible && <Button variant="panel" onClick={() => setOpen(!open)}>{open ? "Collapse" : "Expand"}</Button>}
      </div>
      {open && (<>
        {!(setupOf(k) && chips.length <= 2) && <div className="r" style={{ gap: 6, flexWrap: "wrap", padding: "0 8px 10px" }} role="group" aria-label="Kinds in this list">
          {chips.map((ch) => { const n = cat.items.filter(ch.test).length; return (
            <button key={ch.id} className="dl-toggle" aria-pressed={active.id === ch.id} onClick={() => setChip(ch.id)}>{ch.label} · {n}</button>); })}
        </div>}
        <div className="r" style={{ gap: 8, flexWrap: "wrap", padding: "0 8px 12px" }}>
          {SEARCH(search, setSearch)}
          {UNIVERSE_SELECT(universe, setUniverse)}
          <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}><option value="">All sectors</option>{sectors.map((x) => <option key={x}>{x}</option>)}</select>
          <select className="dl-field" aria-label="Sort" value={sort ? `${sort.col}:${sort.dir}` : ""} onChange={(e) => { const [a, b] = e.target.value.split(":"); setSort(e.target.value ? { col: Number(a), dir: Number(b) as 1 | -1 } : null); }}>
            <option value="">Sort: category rank</option>
            {cols.map((col, i) => (col.sort ? [<option key={`${i}d`} value={`${i}:-1`}>{col.h} ↓</option>, <option key={`${i}a`} value={`${i}:1`}>{col.h} ↑</option>] : null))}
          </select>
          {narrowed > 0 && <Button variant="panel" onClick={clear}>Clear {narrowed} filter{narrowed === 1 ? "" : "s"}</Button>}
          <span style={{ flex: 1 }} />
          {rows.length > cat.top && <Button variant="dark" onClick={() => setAll(!all)}>{all ? `Top ${cat.top}` : `View all ${rows.length}`}</Button>}
        </div>
        <TableScroll label={cat.title}>
          <table>
            <thead>
              <tr>
                <th className="dl-r">#</th>
                {cols.map((col, i) => (
                  <th key={col.h} title={col.title} aria-sort={sort?.col === i ? (sort.dir === 1 ? "ascending" : "descending") : undefined} className={`${col.right ? "dl-r" : ""}${i === 0 ? " dl-id" : ""}`}>
                    {col.sort ? <button onClick={() => setSort((x) => ({ col: i, dir: x?.col === i && x.dir === -1 ? 1 : -1 }))}>{col.h}{sort?.col === i ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button> : col.h}</th>))}
              </tr>
            </thead>
            <tbody>
              {shown.map((x, i) => (
                <tr key={x.id} {...rowProps(`${k}:${x.sym}`, () => onOpen(x, k))} style={{ cursor: "pointer" }}>
                  <td className="dl-r mut">{sort ? i + 1 : x.rank ?? "—"}</td>
                  {cols.map((col, j) => <td key={col.h} className={`${col.right ? "dl-r" : ""}${j === 0 ? " dl-id" : ""}`} style={col.h.length <= 3 ? { textAlign: "center" } : undefined}>{col.cell(x)}</td>)}
                </tr>))}
              {shown.length === 0 && <tr><td colSpan={cols.length + 1} className="mut"><div className="tr-none">{narrowed && cat.items.length ? <>No stock matches these filters. <button className="dl-link" onClick={clear}>Clear them</button></> : "No stock meets this category's rules today."}</div></td></tr>}
            </tbody>
          </table>
        </TableScroll>
        <div className="foot">
          <span>{k === "refined" ? "Ranked by entry timing first (confirmed, developing, approaching, setup developing), then setup quality. Extended, invalidated and unfavourable reward:risk setups are listed under their own filters, not ranked. Reward:risk uses band levels for reference only."
            : k === "div_macd" ? "Only stocks with both signals are ranked; the single-signal lists are for reference." : "Open a row for its reasons and levels."}</span>
          <span style={{ whiteSpace: "nowrap" }}>{shown.length} of {rows.length}</span>
        </div>
      </>)}
    </section>
  );
}

function SettingsPanel({ value, onApply, onClose }: { value: OppSettings; onApply: (s: Partial<OppSettings>) => void; onClose: () => void }) {
  const [s, setS] = useState<OppSettings>(value);
  const changed = (Object.keys(s) as (keyof OppSettings)[]).filter((k) => s[k] !== value[k]);
  const mark = (k: keyof OppSettings) => (changed.includes(k) ? <b style={{ color: "var(--sel-fg)", fontWeight: 600 }}> · changed</b> : null);
  const wrong = changed.filter((k) => typeof s[k] === "number" && !Number.isFinite(s[k] as number));
  const set = (k: keyof OppSettings, v: unknown) => setS((x) => ({ ...x, [k]: v }));
  const numField = (k: keyof OppSettings, label: string, step = 1) => (
    <label style={{ display: "block" }}><div className="dl-label" style={{ margin: "0 0 4px" }}>{label}{mark(k)}</div>
      <input type="number" step={step} value={s[k] as number} onChange={(e) => set(k, Number(e.target.value))} className="dl-field" style={{ width: "100%" }} /></label>);
  const tfField = (k: keyof OppSettings, label: string) => (
    <label style={{ display: "block" }}><div className="dl-label" style={{ margin: "0 0 4px" }}>{label}{mark(k)}</div>
      <select value={s[k] as string} onChange={(e) => set(k, e.target.value)} className="dl-field" style={{ width: "100%" }}>{TFS.map((t) => <option key={t}>{t}</option>)}</select></label>);
  const group = (title: string, body: ReactNode) => <fieldset><legend>{title}</legend>{body}</fieldset>;
  return (
    <Card className="opp-rules" title="Category rules" sub="The limits behind every list. Apply reads the lists again with these; closing leaves them as they are." right={<button className="dl-btn panel" aria-label="Close the rules" onClick={onClose}>Close</button>}>
      <div className="fields">
        {group("All", <>{numField("top", "Stocks per list")}{numField("min_value_cr", "Min traded value ₹ Cr", 0.5)}</>)}
        {group("Upper band", <>{tfField("upper_tf", "Timeframe")}{numField("fresh_window", "Fresh within candles")}{numField("ride_touches", "Max touches before (ride)")}</>)}
        {group("Monthly lower", <>{numField("monthly_proximity_pct", "Within % of the band", 0.5)}{numField("reversal_evidence", "Signs for reversal")}</>)}
        {group("Divergence + MACD", <>{tfField("div_tf", "Timeframe")}{numField("div_max_age", "Divergence within candles")}{numField("cross_max_age", "Cross within candles")}
          <label className="r" style={{ gap: 8 }}><input type="checkbox" checked={s.hidden_divergence} onChange={(e) => set("hidden_divergence", e.target.checked)} style={{ accentColor: "var(--blue)" }} /> Include hidden divergence</label></>)}
        {group("Confluence / entry", <>{numField("min_confluence", "Min confluence score")}{numField("min_reward_risk", "Min reward:risk", 0.1)}</>)}
        {group("Trendline / volume", <><label style={{ display: "block" }}><div className="dl-label" style={{ margin: "0 0 4px" }}>Trendline timeframe</div>
            <select value={s.trend_tf} onChange={(e) => set("trend_tf", e.target.value)} className="dl-field" style={{ width: "100%" }}><option>1D</option><option>1W</option></select></label>
          {numField("trend_max_dist", "Within % of the line", 0.5)}{numField("volume_min_evidence", "Signs of participation")}</>)}
        {group("Squeeze", <>{tfField("squeeze_tf", "Timeframe")}{numField("squeeze_max_pct", "Bandwidth percentile ≤")}</>)}
        {group("Strength / retest", <>{numField("rs_min_3m", "Min 3M excess vs Nifty 500 %", 0.5)}{numField("retest_max_dist", "Retest within %", 0.5)}</>)}
        {group("Top opportunities", numField("top_families", "Families counted"))}
        {group("Favourable R:R", <>{numField("min_struct_rr", "Min structural ratio", 0.1)}{numField("max_risk_pct", "Max risk to invalidation %", 0.5)}</>)}
      </div>
      <div className="r do">
        <Button variant="dark" onClick={() => onApply(s)} disabled={wrong.length > 0}>Apply</Button>
        <Button variant="panel" onClick={() => onApply({})}>Reset to defaults</Button>
        <span className="dl-note">{changed.length ? `${changed.length} changed, not applied yet` : "Nothing changed"}</span>
      </div>
    </Card>
  );
}

/** The families a stock is in, and the lists behind them; a long line opens in place. */
function Lists({ x, lists }: { x: TopItem; lists: string[] }) {
  const [all, setAll] = useState(false), long = lists.length > 5;
  return (
    <div className="opp-fam">
      <div>{x.families.map((f) => <span key={f.family} title={f.categories.map((c2) => `${c2.title} #${c2.rank} (${c2.label})`).join("\n")}><Tag>{f.label}</Tag></span>)}</div>
      <p title={lists.join(" · ")}>{(all || !long ? lists : lists.slice(0, 4)).join(" · ")}{long && <> · <button className="dl-link" aria-expanded={all} onClick={(e) => { e.stopPropagation(); setAll(!all); }}>{all ? "fewer" : `all ${lists.length} lists`}</button></>}</p>
    </div>
  );
}

function TopOpportunities({ items, top, onOpen }: { items: TopItem[]; top: number; onOpen: (x: TopItem) => void }) {
  const [minFam, setMinFam] = useKept("opp:top:families", "1");
  const [search, setSearch] = useKept("opp:top:search", "");
  const [universe, setUniverse] = useKept("opp:top:universe", "ALL");
  const [all, setAll] = useKept("opp:top:all", false);
  const rows = useMemo(() => {
    const q = search.trim().toUpperCase();
    return items.filter((x) => x.n_families >= Number(minFam) && (!q || x.sym.includes(q) || x.name.toUpperCase().includes(q)) && (universe === "ALL" || x.idx.includes(universe)));
  }, [items, minFam, search, universe]);
  const shown = all ? rows : rows.slice(0, top);
  const famCount = (n: number) => items.filter((x) => x.n_families >= n).length;
  return (
    <section className="dl-tbl" aria-label="Today's top opportunities">
      <div className="head">
        <div style={{ minWidth: 0, flex: "1 1 200px" }}>
          <div className="ttl">Today's top opportunities</div>
          <div className="dl-note" title={"One row per stock across every list. Screens that measure the same thing are one family and count once (a squeeze and a tight range are both contraction); the rank weighs a stock's three best families, then entry timing, extension, the structural reward:risk, volume and any bearish conflict."}>
            Where different conditions line up, one row per stock</div>
        </div>
        <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
          <Segmented blue label="Families" value={minFam} onChange={setMinFam}
                     options={[1, 2, 3].map((n) => ({ id: String(n), label: <>{n === 1 ? "Any" : `${n}+ families`} <span style={{ opacity: .7, fontWeight: 400 }}>{famCount(n)}</span></> }))} />
          {SEARCH(search, setSearch)}
          {UNIVERSE_SELECT(universe, setUniverse)}
          {rows.length > top && <Button variant="dark" onClick={() => setAll(!all)}>{all ? `Top ${top}` : `View all ${rows.length}`}</Button>}
        </div>
      </div>
      <TableScroll label="Today's top opportunities">
        <table className="opp-top">
          <thead>
            <tr>{["#", "Stock", "Price", "Chg %", "Score", "Entry readiness", "Extension", "Reward:risk", "Families and lists"].map((h, i) =>
              <th key={h} className={[2, 3, 7].includes(i) ? "dl-r" : i === 1 ? "dl-id" : ""} style={i === 4 ? { textAlign: "center" } : undefined}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {shown.map((x) => {
              const lists = x.families.flatMap((f) => f.categories.map((c2) => `${CATEGORY_INFO[c2.key]?.short ?? c2.title} #${c2.rank}`));
              return (
                <tr key={x.id} {...rowProps(`top:${x.sym}`, () => onOpen(x))} style={{ cursor: "pointer" }}>
                  <td className="mut">{x.rank}</td>
                  <td className="dl-id"><StockName sym={x.sym} name={x.name} /></td>
                  <td className="dl-r">{num(x.price)}</td>
                  <td className="dl-r"><span style={sign(x.chg)}>{pct(x.chg)}</span></td>
                  <td style={{ textAlign: "center" }} title={x.adjustments.map((a) => `${a.points > 0 ? "+" : ""}${a.points} ${a.why}`).join("\n") || "no adjustments"}>
                    <span className="dl-hc qb">{num(x.score, 0)}</span><div className="dl-nm" style={{ marginTop: 2 }}>{x.n_families} famil{x.n_families === 1 ? "y" : "ies"}</div></td>
                  <td>{x.timing_label ? <Ready text={x.timing_label} /> : <Ready text={x.readiness ?? "—"} />}</td>
                  <td><Ext v={x.extension} /></td>
                  <td className="dl-r" title={x.rr_text ?? "no structural target: nothing overhead, or no swing low"}>{num(x.rr)}</td>
                  <td><Lists x={x} lists={lists} /></td>
                </tr>);
            })}
            {shown.length === 0 && <tr><td colSpan={9} className="mut"><div className="tr-none">No stock meets these filters. <button className="dl-link" onClick={() => { setMinFam("1"); setSearch(""); setUniverse("ALL"); }}>Clear them</button></div></td></tr>}
          </tbody>
        </table>
      </TableScroll>
      <div className="foot">
        <span>Open a stock for the adjustments in its score and the lists behind each family. Reward:risk is structural (swing low or broken level to the next resistance) and is
          left empty when nothing sits overhead. A shortlist for research, not buy or sell calls.</span>
        <span style={{ whiteSpace: "nowrap" }}>{shown.length} of {rows.length}</span>
      </div>
    </section>
  );
}

/** A shorter list makes the page shorter, and at the end of the page the browser then slides everything down, away from
 * the button just pressed. The group keeps filling the window, so what was picked stays where it is. */
function holdPlace(e: { currentTarget: HTMLElement; target: EventTarget }) {
  if (!(e.target as Element).closest(".dl-stats, [role=group], .dl-field")) return;
  const box = e.currentTarget, { top, height } = box.getBoundingClientRect();
  box.style.minHeight = `${Math.max(0, Math.min(height, window.innerHeight - top))}px`;
}

function GroupBlock({ g, data, tfOf, onOpen, initial, onShown }: { onShown?: (x: Shown) => void; g: OppGroup; data: OppDashboard; tfOf: (k: CategoryKey) => string | undefined; onOpen: (x: OppItem, k: CategoryKey) => void; initial?: CategoryKey }) {
  const first = g.categories.find((k) => (data.categories[k]?.qualifying ?? 0) > 0) ?? g.categories[0];
  const [k, setK] = useKept<CategoryKey>(`opp:${g.id}:list`, initial && g.categories.includes(initial) ? initial : first);
  useEffect(() => { if (initial && g.categories.includes(initial)) setK(initial); }, [initial, g.categories]);
  // named setups: a name, then ready or breaking out; the second choice stays when another name is picked
  const setup = setupOf(k), side = setup ? SETUP_LISTS[setup].indexOf(k) : 0;
  return (
    <div id={`grp-${g.id}`} onClickCapture={holdPlace} onInputCapture={holdPlace} style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr)", alignContent: "start", gap: 12, scrollMarginTop: 8 }}>
      {setup ? (<>
        <div className="r" style={{ overflowX: "auto" }}><Segmented label="Named setup" value={setup} onChange={(id) => setK(SETUP_LISTS[id][side])} options={SETUPS.map((id) => ({ id, label: CATEGORY_INFO[SETUP_LISTS[id][0]].short.split(",")[0], title: `${METHODS[id].name}: ${METHODS[id].about}` }))} /></div>
        <div className="r" style={{ overflowX: "auto" }}><Segmented blue label="Ready or breaking out" value={k} onChange={setK}
          options={SETUP_LISTS[setup].map((ck, i) => ({ id: ck, label: `${SETUP_SIDES[i]} · ${data.categories[ck]?.qualifying ?? 0}`, title: CATEGORY_INFO[ck].explain }))} /></div>
      </>) : <StatStrip label={`${g.title} lists`} selected={k} onPick={(id) => setK(id as CategoryKey)}
          stats={g.categories.map((ck) => ({ id: ck, label: `${CATEGORY_INFO[ck].short}${tfOf(ck) ? ` · ${tfOf(ck)}` : ""}`, value: data.categories[ck]?.qualifying ?? 0, title: CATEGORY_INFO[ck].explain }))} />}
      {data.categories[k] && <Section key={k} k={k} cat={data.categories[k]} timeframe={tfOf(k)} collapsible={false} onOpen={onOpen} onShown={onShown} />}
    </div>
  );
}

export function OpportunitiesPage() {
  const [settings, setSettings] = useState<Partial<OppSettings>>(loadSettings);
  const [data, setData] = useState<OppDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [layout, setLayout] = useKept<"tabs" | "all">("opp:layout", "tabs");
  const [group, setGroup] = useKept("opp:group", "pre_breakout");
  const [jump, setJump] = useState<CategoryKey | undefined>();
  const [showSettings, setShowSettings] = useState(false);
  const [open, setOpen] = useDetail<{ sym: string; k: CategoryKey; row: string }>("opp", (x) => x.row);
  const close = useCallback(() => setOpen(null), [setOpen]);
  useKeepScroll("opp", !!data);
  const [find, setFind] = useState("");                       // the group list's own search, over the names of the lists
  const [shown, setShown] = useState<Shown | null>(null);
  const one = layout === "tabs"; // with every group on the page, no single list is the open one
  useExplain(open ? null : "opp.lists", data && (!one || shown) ? { settings, group: one ? group : null, ...(one ? shown : {}) } : null);

  const load = () => {
    setLoading(true); setError(null);
    getOpportunities(settings).then(setData).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [settings]);   // eslint-disable-line react-hooks/exhaustive-deps
  // while the market is open the intraday scans move every few minutes; re-read the (cached) lists every 5
  useEffect(() => {
    if (!data?.freshness.market_open) return;
    const t = window.setInterval(() => getOpportunities(settings).then(setData).catch(() => {}), 5 * 60 * 1000);
    return () => window.clearInterval(t);
  }, [data?.freshness.market_open, settings]);

  function apply(s: Partial<OppSettings>) {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); } catch { /* per-browser convenience only */ }
    setSettings(s); setShowSettings(false);
  }
  // a group (or one of its lists) picked in the right column opens below the top table and scrolls into view
  function focusGroup(id: string, k?: CategoryKey) {
    setGroup(id); setJump(k); showPicked();
    window.setTimeout(() => document.getElementById(`grp-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
  }
  const tfOf = (k: CategoryKey) => ({ ew_wave2: "1D", ew_wave4: "1D", ew_wave3: "1D", ew_abc: "1D", ew_fib: "1D", ...SETUP_TF, upper: data?.settings.upper_tf, div_macd: data?.settings.div_tf, monthly_lower: "1M", trendline: data?.settings.trend_tf, squeeze: data?.settings.squeeze_tf } as Partial<Record<CategoryKey, string>>)[k];
  const ctx = data?.context, b = ctx?.breadth;
  const fresh = data?.freshness;
  const groups = data?.groups ?? [];
  const picked = shown?.chosen ?? null;
  const lists = groups.reduce((n, g) => n + g.categories.length, 0);
  const clock = (t: string | null | undefined) => (t ? new Date(t).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" }) : "—");
  const refreshNote = data ? `Bollinger ${when(data.scanned.bollinger_at)}\nRSI/MACD ${when(data.scanned.mtf_at)}\nLists built ${when(data.computed_at)}` : "";

  return (
    <>
      <Slot name="tabs">
        <Button className="tall" pressed={showSettings} onClick={() => setShowSettings(!showSettings)} style={{ order: 1 }} title="The rules behind every list">
          <NavIcon.assumptions /> Rules</Button>
        <Button className="tall" onClick={load} disabled={loading} style={{ order: 1 }}>{loading ? "Loading…" : "↻ Reload"}</Button>
      </Slot>
      {data && <Slot name="top">
        <StatusTag live={fresh?.status === "current"} title={fresh?.market_open ? "The market is open; the lists re-read every 5 minutes" : "The last completed daily candle"}>
          {fresh?.market_open ? "Market open" : "Market closed"} · {day(data.as_of)}</StatusTag>
      </Slot>}
      <Slot name="info">
        <p style={{ fontWeight: 600 }}>Today's technical shortlists.</p>
        <p className="mut" style={{ marginTop: 4 }}>Every list is built from completed candles in the stored scans; a forming candle never qualifies a stock. A stock can sit in several lists.
          These are research shortlists of setups worth studying, not buy or sell calls.</p>
      </Slot>
      {data && groups.length > 0 && <Slot name="right" label="Setup groups">
        <Card title={`${groups.length} groups · ${lists} lists`} sub="Every stock scanned into setups, each ranked its own way. Completed candles only.">
          <label className="dl-field"><NavIcon.search /><input value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find a list" aria-label="Find a list" /></label>
          <div className="opp-nav" data-group-nav>
            {groups.map((g) => {
              const q = find.trim().toLowerCase(), hit = (k: CategoryKey) => !q || `${CATEGORY_INFO[k].short} ${data.categories[k]?.title ?? ""} ${g.title}`.toLowerCase().includes(q);
              const found = g.categories.filter(hit), on = group === g.id, unfolded = q ? found.length > 0 : on;
              const line = (k: CategoryKey, text: ReactNode) => <button key={k} className="li" aria-pressed={on && picked === k} title={CATEGORY_INFO[k].explain} onClick={() => focusGroup(g.id, k)}><span>{text}</span><b>{(data.categories[k]?.qualifying ?? 0).toLocaleString("en-IN")}</b></button>;
              return (
                <div key={g.id} data-group hidden={!!q && !found.length}>
                  <button className="g" aria-expanded={unfolded} aria-current={on ? "true" : undefined} onClick={() => focusGroup(g.id)}><span>{g.title}</span><small>{g.categories.length} lists</small></button>
                  {unfolded && (g.categories.some((k) => setupOf(k))
                    ? SETUPS.filter((id) => SETUP_LISTS[id].some((k) => found.includes(k))).map((id) => (
                      <div key={id} className="su"><span title={METHODS[id].about}>{CATEGORY_INFO[SETUP_LISTS[id][0]].short.split(",")[0]}</span>
                        {SETUP_LISTS[id].map((k, i) => <button key={k} className="li" aria-pressed={on && picked === k} title={CATEGORY_INFO[k].explain} onClick={() => focusGroup(g.id, k)}><span>{SETUP_SIDES[i]}</span><b>{data.categories[k]?.qualifying ?? 0}</b></button>)}</div>))
                    : found.map((k) => line(k, <>{CATEGORY_INFO[k].short}{tfOf(k) ? ` · ${tfOf(k)}` : ""}</>)))}
                </div>);
            })}
            {find.trim() && !groups.some((g) => g.categories.some((k) => `${CATEGORY_INFO[k].short} ${data.categories[k]?.title ?? ""} ${g.title}`.toLowerCase().includes(find.trim().toLowerCase()))) && <Note style={{ padding: "8px 4px" }}>No list has that name.</Note>}
          </div>
        </Card>
      </Slot>}

      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)", background: "var(--dn-soft)" }}>{error}</div>}
      {loading && !data && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Building today's shortlists…</div>}
      {data && (<>
        <Kpis items={[
          { id: "date", label: "Market date", value: day(data.as_of), sub: "last completed daily candle" },
          { id: "scanned", label: "Stocks scanned", value: data.scanned.stocks.toLocaleString("en-IN"),
            sub: `${data.scanned.intraday.toLocaleString("en-IN")} intraday${data.scanned.failed ? ` · ${data.scanned.failed} failed` : ""}` },
          { id: "ctx", label: "Market context", value: ctx?.condition ?? "—",
            sub: ctx ? `${b?.advances != null ? `${b.advances} up · ${b.declines} down` : ""}${ctx.condition_since ? ` · since ${day(ctx.condition_since)}` : ""}` : "not available" },
          { id: "breadth", label: "Breadth", value: b?.above_200 != null ? <>{num(b.above_200, 0)}<span style={{ fontSize: 12.5, fontWeight: 400 }}>% above 200-day</span></> : "—",
            sub: b?.new_highs != null ? `${b.new_highs} highs · ${b.new_lows} lows` : "" },
          { id: "refresh", label: "Last refresh", value: clock(data.computed_at), sub: `lists built · RSI ${clock(data.scanned.mtf_at)}`, title: refreshNote },
          { id: "fresh", label: "Data freshness",
            value: <span className="r" style={{ gap: 8, color: fresh?.status === "current" ? "var(--up-t)" : undefined }}>
              <i style={{ width: 10, height: 10, borderRadius: 9, background: fresh?.status === "current" ? "var(--up)" : "var(--neutral)" }} />{fresh?.status === "current" ? "Current" : "Delayed"}</span>,
            sub: `intraday to ${clock(fresh?.intraday_last)}${fresh?.market_open ? " · market open" : ""}${fresh?.notes.length ? ` · ${fresh.notes.length} note${fresh.notes.length === 1 ? "" : "s"}` : ""}`,
            title: fresh?.notes.join("\n") || undefined },
        ]} />
        {fresh?.notes.length ? <div className="dl-note" style={{ padding: "0 6px" }}>{fresh.notes.join(" · ")}</div> : null}

        {showSettings && <SettingsPanel value={data.settings} onApply={apply} onClose={() => setShowSettings(false)} />}

        <TopOpportunities items={data.top ?? []} top={data.settings.top} onOpen={(x) => setOpen({ row: `top:${x.sym}`, sym: x.sym, k: x.families[0]?.categories.slice().sort((p, q) => q.strength - p.strength)[0]?.key ?? "refined" })} />

        <div className="r" style={{ gap: 8, flexWrap: "wrap", marginTop: 4 }}>
          {layout === "tabs" && <div className="r" style={{ overflowX: "auto", maxWidth: "100%" }}><Segmented label="Setup group" value={group} onChange={(id) => focusGroup(id)} options={groups.map((g) => ({ id: g.id, label: g.title }))} /></div>}
          {layout === "all" && <nav className="opp-jump" aria-label="Go to a group">{groups.map((g) => <button key={g.id} className="dl-toggle" aria-pressed={group === g.id} onClick={() => focusGroup(g.id)}>{g.title}</button>)}</nav>}
          <span style={{ flex: 1 }} />
          <Button onClick={() => setLayout(layout === "tabs" ? "all" : "tabs")}>{layout === "tabs" ? "Show all groups" : "One group at a time"}</Button>
        </div>

        {(layout === "tabs" ? groups.filter((g) => g.id === group) : groups).map((g) => (<div key={g.id}>
          {layout === "all" && <h2 className="opp-h">{g.title}</h2>}
          <GroupBlock key={g.id} g={g} data={data} tfOf={tfOf} initial={g.id === group ? jump : undefined} onShown={one ? setShown : undefined} onOpen={(x, k) => setOpen({ row: `${k}:${x.sym}`, sym: x.sym, k })} /></div>))}
        <Note>Every list is built from completed candles in the stored scans; a forming candle never qualifies a stock. A stock can sit in several lists.
          These are research shortlists of setups worth studying, not buy or sell calls.</Note>
      </>)}
      {open && <OpportunityDetail symbol={open.sym} category={open.k} settings={settings} onClose={close} />}
    </>
  );
}
