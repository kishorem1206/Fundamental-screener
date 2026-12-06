// Daily Technical Opportunity Dashboard: the Technical Screener's landing page. Five independent shortlists from the
// stored scans (backend app/technical/opportunities), each with its own table, sub-filters and ranking. Research shortlists,
// not buy or sell calls.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { SignalChip } from "./BollingerDetail";
import { OpportunityDetail } from "./OpportunityDetail";
import { STATUS_COLOR } from "../bollingerApi";
import { CATEGORY_INFO, FAMILY_COLOR, getOpportunities, LABEL_COLOR, TIMING_COLOR, type CategoryKey, type OppDashboard, type OppGroup, type OppItem, type OppSettings, type TopItem } from "../opportunitiesApi";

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
const sign = (v: unknown) => ({ color: typeof v === "number" ? (v >= 0 ? "rgb(var(--tw-green-400))" : "rgb(var(--tw-red-400))") : undefined });

function Badge({ text, color }: { text: string; color?: string }) {
  return <span className="inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold whitespace-nowrap"
    style={{ color: color ?? "var(--text-secondary)", border: `1px solid ${color ?? "var(--border-subtle)"}`, background: "rgba(var(--overlay-rgb),0.04)" }}>{text}</span>;
}
const Ext = ({ v }: { v: unknown }) => (v ? <Badge text={String(v)} color={v === "High" ? "rgb(var(--tw-orange-400))" : v === "Moderate" ? "rgb(var(--tw-amber-400))" : "rgb(var(--tw-gray-500))"} /> : <>—</>);

interface Col { h: string; title?: string; right?: boolean; cell: (x: OppItem) => ReactNode; sort?: (x: OppItem) => number | string }
const c = <T = never,>(x: OppItem, k: string) => x.cols[k] as T;
const symbolCol: Col = { h: "Symbol", cell: (x) => <><div className="font-mono font-semibold text-gray-100">{x.sym}</div><div className="text-[10px] text-gray-500 truncate max-w-[170px]">{x.name}</div></>, sort: (x) => x.sym };
const priceCol: Col = { h: "Price", right: true, cell: (x) => num(x.price), sort: (x) => x.price ?? -1 };
const chgCol: Col = { h: "Chg %", right: true, cell: (x) => <span style={sign(x.chg)}>{pct(x.chg)}</span>, sort: (x) => x.chg ?? -999 };

// the later screens' tables, from a compact spec: [header, cols key, format, tooltip?]
type Fmt = "num" | "num0" | "num1" | "pct" | "pct1" | "int" | "text" | "bool" | "list" | "ago";
const fmtCell = (v: unknown, f: Fmt): ReactNode => {
  if (v === null || v === undefined || v === "") return <span className="text-gray-600">—</span>;
  if (f === "num") return num(v); if (f === "num0") return num(v, 0); if (f === "num1") return num(v, 1);
  if (f === "pct") return <span style={sign(v)}>{pct(v)}</span>; if (f === "pct1") return <span style={sign(v)}>{pct(v, 1)}</span>;
  if (f === "bool") return v ? <span className="text-green-300">yes</span> : "no";
  if (f === "list") return Array.isArray(v) && v.length ? <span className="text-gray-400">{v.join(", ")}</span> : <span className="text-gray-600">—</span>;
  if (f === "ago") return v === 0 ? "last session" : `${v} ago`;
  return <span className="text-gray-300">{String(v)}</span>;
};
const spec = (rows: [string, string, Fmt, string?][], status = "Status"): Col[] => [symbolCol, priceCol, chgCol,
  ...rows.map(([h, k, f, title]): Col => ({ h, title, right: !["text", "list", "bool"].includes(f), cell: (x) => fmtCell(x.cols[k], f),
    sort: f === "list" ? undefined : (x) => { const v = x.cols[k]; return typeof v === "number" ? v : typeof v === "boolean" ? Number(v) : String(v ?? ""); } })),
  { h: status, cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label }];
const GENERIC: Partial<Record<CategoryKey, Col[]>> = {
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
    { h: "Freshness", cell: (x) => (c<number>(x, "run") === 1 ? <span className="text-teal-300">new (last candle)</span> : `${c(x, "run")} candles`), sort: (x) => c(x, "run") ?? 9 },
    { h: "Touch", cell: (x) => (c(x, "touch") === "close_above" ? "close above" : "high only"), sort: (x) => String(c(x, "touch")) },
    { h: "Confluence", right: true, cell: (x) => num(x.conf_score, 0), sort: (x) => x.conf_score ?? 0 },
    { h: "Extension", cell: (x) => <Ext v={c(x, "extension")} />, sort: (x) => String(c(x, "extension")) },
  ],
  monthly_lower: [symbolCol, priceCol,
    { h: "Monthly lower BB", right: true, cell: (x) => num(c(x, "lower")), sort: (x) => c(x, "lower") ?? 0 },
    { h: "Distance", right: true, title: "Current price vs the monthly lower band", cell: (x) => pct(c(x, "dist_lower_pct")), sort: (x) => c(x, "dist_lower_pct") ?? 99 },
    { h: "Monthly %B", right: true, cell: (x) => num(c(x, "percent_b")), sort: (x) => c(x, "percent_b") ?? 0 },
    { h: "Monthly RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "Weekly trend", cell: (x) => <span className="text-gray-400">{c(x, "weekly_trend")}</span>, sort: (x) => String(c(x, "weekly_trend")) },
    { h: "12M drawdown", right: true, cell: (x) => pct(c(x, "drawdown"), 1), sort: (x) => c(x, "drawdown") ?? 0 },
    { h: "State", cell: (x) => <Badge text={x.label.replace("Monthly lower band ", "").replace(" monthly lower band", "")} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
    { h: "Reversal", cell: (x) => <><Badge text={x.reversal ?? "—"} color={LABEL_COLOR[x.reversal ?? ""]} /> <span className="text-[10px] text-gray-500">{c(x, "evidence")} sign{c<number>(x, "evidence") === 1 ? "" : "s"}</span></>, sort: (x) => c(x, "evidence") ?? 0 },
    { h: "Structure", cell: (x) => <span className={x.structure?.startsWith("Structural") ? "text-rose-300" : "text-gray-400"}>{x.structure}</span>, sort: (x) => x.structure ?? "" },
  ],
  div_macd: [symbolCol, priceCol,
    { h: "RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "Divergence", cell: (x) => (c(x, "div_type") ? <span>{String(c(x, "div_type")).startsWith("HIDDEN") ? "hidden" : "regular"} · {num(c(x, "div_strength"), 1)}/10 · {c(x, "div_age")} ago</span> : "—"), sort: (x) => c(x, "div_strength") ?? 0 },
    { h: "Previous low", right: true, cell: (x) => (c(x, "prev_low") != null ? <>{num(c(x, "prev_low"))}<div className="text-[10px] text-gray-500">RSI {num(c(x, "prev_rsi"), 1)}</div></> : "—"), sort: (x) => c(x, "prev_low") ?? 0 },
    { h: "Latest low", right: true, cell: (x) => (c(x, "latest_low") != null ? <>{num(c(x, "latest_low"))}<div className="text-[10px] text-gray-500">RSI {num(c(x, "latest_rsi"), 1)}</div></> : "—"), sort: (x) => c(x, "latest_low") ?? 0 },
    { h: "MACD", right: true, cell: (x) => <>{num(c(x, "macd"), 3)}<div className="text-[10px] text-gray-500">signal {num(c(x, "signal_line"), 3)}</div></>, sort: (x) => c(x, "macd") ?? 0 },
    { h: "Histogram", right: true, cell: (x) => <span style={sign(c(x, "histogram"))}>{num(c(x, "histogram"), 3)}</span>, sort: (x) => c(x, "histogram") ?? 0 },
    { h: "Cross age", right: true, cell: (x) => (c(x, "cross_ago") != null ? (c<number>(x, "cross_ago") === 0 ? "last candle" : `${c(x, "cross_ago")} ago`) : "—"), sort: (x) => c(x, "cross_ago") ?? 99 },
    { h: "Volume", right: true, title: "Relative volume on this timeframe", cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Setup", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  confluence: [symbolCol, priceCol,
    { h: "Score", right: true, cell: (x) => <b className="text-gray-100">{num(c(x, "score"), 0)}</b>, sort: (x) => c(x, "score") ?? 0 },
    ...TFS.map((tf): Col => ({ h: tf, cell: (x) => { const ch = (c<Record<string, [string, string, string | null] | null>>(x, "chips") ?? {})[tf]; return ch ? <SignalChip small signal={ch[0]} direction={ch[1]} detail={ch[2]} /> : <span className="text-gray-700">—</span>; } })),
    { h: "BB setup", cell: (x) => <span className="text-gray-400">{String(c(x, "setup") ?? "—").replace(/_/g, " ").toLowerCase()}{c(x, "setup_detail") ? ` · ${c(x, "setup_detail")}` : ""}</span>, sort: (x) => String(c(x, "setup")) },
    { h: "RSI", right: true, cell: (x) => num(c(x, "rsi"), 1), sort: (x) => c(x, "rsi") ?? 0 },
    { h: "MACD", cell: (x) => <span className="text-gray-400">{String(c(x, "macd") ?? "—").replace(/_/g, " ").toLowerCase()}</span>, sort: (x) => String(c(x, "macd")) },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Entry readiness", cell: (x) => <span style={{ color: STATUS_COLOR[String(c(x, "readiness"))] }}>{x.label}</span>, sort: (x) => x.label },
  ],
  refined: [symbolCol, priceCol,
    { h: "HTF trend", right: true, title: "1M/1W/1D in a bullish Bollinger structure", cell: (x) => c(x, "htf") ?? "—", sort: (x) => String(c(x, "htf")) },
    { h: "Setup", cell: (x) => <span className="text-gray-300">{x.setup_type ?? "—"}</span>, sort: (x) => x.setup_type ?? "" },
    { h: "LTF confirmation", cell: (x) => { const l = c<string[]>(x, "ltf") ?? []; return l.length ? <span className="text-gray-400">{l.join("; ")}</span> : <span className="text-gray-600">none yet</span>; } },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Reward:risk", right: true, title: "Reference only: reward to the daily (or weekly) upper band, risk to the daily middle band. Not a target or a stop.", cell: (x) => <span className={x.rr_ok ? "" : "text-orange-300"}>{num(c(x, "rr"))}</span>, sort: (x) => c(x, "rr") ?? 0 },
    { h: "Entry readiness", cell: (x) => <Badge text={x.label} color={TIMING_COLOR[x.timing ?? ""]} />, sort: (x) => x.timing_rank ?? -9 },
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
    { h: "Higher lows", cell: (x) => (c(x, "higher_lows") ? <span className="text-green-300">yes</span> : "no"), sort: (x) => (c(x, "higher_lows") ? 1 : 0) },
    { h: "Stage", right: true, cell: (x) => c(x, "stage") ?? "—", sort: (x) => c(x, "stage") ?? 0 },
    { h: "Status", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  volume: [symbolCol, priceCol, chgCol,
    { h: "Below", cell: (x) => <span className="text-gray-400">{c(x, "kind")} {num(c(x, "level"))}</span>, sort: (x) => String(c(x, "kind")) },
    { h: "Distance", right: true, cell: (x) => `${num(c(x, "dist_pct"))}%`, sort: (x) => c(x, "dist_pct") ?? 99 },
    { h: "Signs", right: true, title: "Independent signs of participation", cell: (x) => c(x, "evidence"), sort: (x) => c(x, "evidence") ?? 0 },
    { h: "Up/down vol", right: true, cell: (x) => num(c(x, "up_down")), sort: (x) => c(x, "up_down") ?? 0 },
    { h: "Volume trend", right: true, cell: (x) => num(c(x, "volume_trend")), sort: (x) => c(x, "volume_trend") ?? 0 },
    { h: "RVOL", right: true, cell: (x) => num(c(x, "rvol")), sort: (x) => c(x, "rvol") ?? 0 },
    { h: "Delivery", right: true, title: "Delivery % over 10 sessions (change vs the 40 before)", cell: (x) => (c(x, "delivery") != null ? <>{num(c(x, "delivery"), 1)}%<div className="text-[10px] text-gray-500">{pct(c(x, "delivery_trend"), 1).replace("%", " pp")}</div></> : "—"), sort: (x) => c(x, "delivery_trend") ?? -99 },
    { h: "ATR change", right: true, cell: (x) => pct(c(x, "atr_change"), 1), sort: (x) => c(x, "atr_change") ?? 0 },
    { h: "State", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  squeeze: [symbolCol, priceCol, chgCol,
    { h: "Bandwidth", right: true, cell: (x) => `${num(c(x, "bandwidth"))}%`, sort: (x) => c(x, "bandwidth") ?? 0 },
    { h: "Percentile", right: true, cell: (x) => num(c(x, "percentile"), 0), sort: (x) => c(x, "percentile") ?? 100 },
    { h: "%B", right: true, cell: (x) => num(c(x, "percent_b")), sort: (x) => c(x, "percent_b") ?? 0 },
    { h: "Middle band", cell: (x) => <span className="text-gray-400">{c(x, "middle") ?? "—"}</span>, sort: (x) => String(c(x, "middle")) },
    { h: "HTF trend", right: true, cell: (x) => c(x, "trend"), sort: (x) => String(c(x, "trend")) },
    { h: "20d range", right: true, cell: (x) => `${num(c(x, "range20"), 1)}%`, sort: (x) => c(x, "range20") ?? 99 },
    { h: "Compressed", right: true, title: "Sessions in a row with ATR in the lowest quarter of its year", cell: (x) => c(x, "compressed") ?? "—", sort: (x) => c(x, "compressed") ?? 0 },
    { h: "Vol dry-up", right: true, title: "Last 5 sessions' volume vs the 50 before", cell: (x) => num(c(x, "dry_up")), sort: (x) => c(x, "dry_up") ?? 9 },
    { h: "Direction", cell: (x) => <Badge text={x.label.replace(" squeeze", "")} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  retest: [symbolCol, priceCol, chgCol,
    { h: "Level", right: true, cell: (x) => num(c(x, "level")), sort: (x) => c(x, "level") ?? 0 },
    { h: "From", cell: (x) => <span className="text-gray-400">{c(x, "source")}</span>, sort: (x) => String(c(x, "source")) },
    { h: "Distance", right: true, title: "Close vs the broken level", cell: (x) => pct(c(x, "dist_pct")), sort: (x) => c(x, "dist_pct") ?? 99 },
    { h: "Broke", right: true, cell: (x) => (c(x, "broken_ago") != null ? `${c(x, "broken_ago")} sessions ago` : "—"), sort: (x) => c(x, "broken_ago") ?? 99 },
    { h: "Break vol", right: true, cell: (x) => num(c(x, "break_volume")), sort: (x) => c(x, "break_volume") ?? 0 },
    { h: "Vol since", right: true, title: "Volume since the break vs the 20 sessions before it (below 1: a quiet retest)", cell: (x) => num(c(x, "post_volume")), sort: (x) => c(x, "post_volume") ?? 9 },
    { h: "LTF", cell: (x) => { const l = c<string[]>(x, "ltf") ?? []; return l.length ? l.join(", ") : <span className="text-gray-600">—</span>; } },
    { h: "Status", cell: (x) => <Badge text={x.label} color={LABEL_COLOR[x.label]} />, sort: (x) => x.label },
  ],
  rs: [symbolCol, priceCol, chgCol,
    ...(["1w", "1m", "3m", "6m"] as const).map((k): Col => ({ h: `vs N500 ${k.toUpperCase()}`, right: true, title: "Excess return over the Nifty 500 on the same dates", cell: (x) => <span style={sign(c(x, `rs_${k}`))}>{pct(c(x, `rs_${k}`), 1)}</span>, sort: (x) => c(x, `rs_${k}`) ?? -99 })),
    { h: "vs N50 3M", right: true, cell: (x) => <span style={sign(c(x, "rs_n50_3m"))}>{pct(c(x, "rs_n50_3m"), 1)}</span>, sort: (x) => c(x, "rs_n50_3m") ?? -99 },
    { h: "vs sector 3M", right: true, title: "Excess over the official NSE sector index", cell: (x) => (c(x, "rs_sector_3m") != null ? <span style={sign(c(x, "rs_sector_3m"))} title={String(c(x, "sector_index"))}>{pct(c(x, "rs_sector_3m"), 1)}</span> : "—"), sort: (x) => c(x, "rs_sector_3m") ?? -99 },
    { h: "RS line high", cell: (x) => (c(x, "rs_line_high") ? <span className="text-green-300">yes</span> : "no"), sort: (x) => (c(x, "rs_line_high") ? 1 : 0) },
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

function Section({ k, cat, timeframe, collapsible, onOpen }: { k: CategoryKey; cat: OppDashboard["categories"][CategoryKey]; timeframe?: string; collapsible: boolean; onOpen: (x: OppItem, k: CategoryKey) => void }) {
  const [chip, setChip] = useState(DEFAULT_CHIP[k] ?? "ranked");
  const [search, setSearch] = useState("");
  const [universe, setUniverse] = useState("ALL");
  const [sector, setSector] = useState("");
  const [sort, setSort] = useState<{ col: number; dir: 1 | -1 } | null>(null);
  const [all, setAll] = useState(false);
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
  const input = "bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200";
  const info = CATEGORY_INFO[k];
  return (
    <section id={`opp-${k}`} className="tech-panel p-5 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-3xl">
          <p className="eyebrow mb-1">{info.short}{timeframe ? ` · ${timeframe}` : ""}</p>
          <h2 className="text-lg font-semibold">{cat.title} <span className="text-sm font-normal text-gray-500">· {cat.qualifying} qualifying</span></h2>
          <p className="text-xs text-gray-400 mt-1">{info.explain}</p>
        </div>
        {collapsible && <button className="stage-pill" onClick={() => setOpen(!open)}>{open ? "Collapse" : "Expand"}</button>}
      </div>
      {open && (<>
        <div className="flex flex-wrap gap-1.5">
          {chips.map((ch) => { const n = cat.items.filter(ch.test).length; return (
            <button key={ch.id} className="stage-pill" style={{ padding: "3px 10px", fontSize: 11 }} aria-pressed={chip === ch.id} onClick={() => setChip(ch.id)}>{ch.label} · {n}</button>); })}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search symbol or name" className={`${input} w-48`} />
          <select value={universe} onChange={(e) => setUniverse(e.target.value)} className={input}>{UNIVERSES.map(([id, l]) => <option key={id} value={id}>{l}</option>)}</select>
          <select value={sector} onChange={(e) => setSector(e.target.value)} className={input}><option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}</select>
          <select value={sort ? `${sort.col}:${sort.dir}` : ""} onChange={(e) => { const [a, b] = e.target.value.split(":"); setSort(e.target.value ? { col: Number(a), dir: Number(b) as 1 | -1 } : null); }} className={input}>
            <option value="">Sort: category rank</option>
            {cols.map((col, i) => (col.sort ? [<option key={`${i}d`} value={`${i}:-1`}>{col.h} ↓</option>, <option key={`${i}a`} value={`${i}:1`}>{col.h} ↑</option>] : null))}
          </select>
          <span className="flex-1" />
          <span className="text-xs text-gray-500">{shown.length} of {rows.length}</span>
          {rows.length > cat.top && <button className="stage-pill" onClick={() => setAll(!all)}>{all ? `Top ${cat.top}` : "View all"}</button>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead className="text-gray-500 border-b border-gray-800">
              <tr>
                <th className="px-2 py-2 text-right font-medium">#</th>
                {cols.map((col, i) => (
                  <th key={col.h} title={col.title} onClick={() => col.sort && setSort((s) => ({ col: i, dir: s?.col === i && s.dir === -1 ? 1 : -1 }))}
                    className={`px-2 py-2 font-medium whitespace-nowrap ${col.right ? "text-right" : "text-left"} ${col.sort ? "cursor-pointer hover:text-gray-300" : ""}`}>
                    {col.h}{sort?.col === i ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</th>))}
              </tr>
            </thead>
            <tbody>
              {shown.map((x, i) => (
                <tr key={x.id} onClick={() => onOpen(x, k)} className="border-b border-gray-900 cursor-pointer">
                  <td className="px-2 py-1.5 text-right text-gray-500">{sort ? i + 1 : x.rank ?? "—"}</td>
                  {cols.map((col) => <td key={col.h} className={`px-2 py-1.5 ${col.right ? "text-right" : "text-left"} ${col.h.length <= 3 ? "text-center" : ""}`}>{col.cell(x)}</td>)}
                </tr>))}
              {shown.length === 0 && <tr><td colSpan={cols.length + 1} className="py-8 text-center text-gray-600">No stock meets this category's rules today.</td></tr>}
            </tbody>
          </table>
        </div>
        {k === "refined" && <p className="text-[10px] text-gray-600">Ranked by entry timing first (confirmed, developing, approaching, setup developing), then setup quality. Extended, invalidated and unfavourable reward:risk setups are listed under their own filters, not ranked. Reward:risk uses band levels for reference only.</p>}
        {k === "div_macd" && <p className="text-[10px] text-gray-600">Only stocks with both signals are ranked; the single-signal lists are for reference.</p>}
      </>)}
    </section>
  );
}

function SettingsPanel({ value, onApply, onClose }: { value: OppSettings; onApply: (s: Partial<OppSettings>) => void; onClose: () => void }) {
  const [s, setS] = useState<OppSettings>(value);
  const set = (k: keyof OppSettings, v: unknown) => setS((x) => ({ ...x, [k]: v }));
  const input = "w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200";
  const numField = (k: keyof OppSettings, label: string, step = 1) => (
    <label className="block"><span className="block text-[10px] uppercase tracking-widest text-gray-500 mb-1">{label}</span>
      <input type="number" step={step} value={s[k] as number} onChange={(e) => set(k, Number(e.target.value))} className={input} /></label>);
  const tfField = (k: keyof OppSettings, label: string) => (
    <label className="block"><span className="block text-[10px] uppercase tracking-widest text-gray-500 mb-1">{label}</span>
      <select value={s[k] as string} onChange={(e) => set(k, e.target.value)} className={input}>{TFS.map((t) => <option key={t}>{t}</option>)}</select></label>);
  return (
    <div className="tech-panel p-5 space-y-4">
      <div className="flex justify-between"><h2 className="text-base font-semibold">Category rules</h2><button onClick={onClose} className="text-gray-500 hover:text-gray-200">×</button></div>
      <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-5 text-xs">
        <div className="space-y-2"><p className="eyebrow">All</p>{numField("top", "Stocks per list")}{numField("min_value_cr", "Min traded value ₹ Cr", 0.5)}</div>
        <div className="space-y-2"><p className="eyebrow">Upper band</p>{tfField("upper_tf", "Timeframe")}{numField("fresh_window", "Fresh within candles")}{numField("ride_touches", "Max touches before (ride)")}</div>
        <div className="space-y-2"><p className="eyebrow">Monthly lower</p>{numField("monthly_proximity_pct", "Within % of the band", 0.5)}{numField("reversal_evidence", "Signs for reversal")}</div>
        <div className="space-y-2"><p className="eyebrow">Divergence + MACD</p>{tfField("div_tf", "Timeframe")}{numField("div_max_age", "Divergence within candles")}{numField("cross_max_age", "Cross within candles")}
          <label className="flex items-center gap-2 text-gray-400"><input type="checkbox" checked={s.hidden_divergence} onChange={(e) => set("hidden_divergence", e.target.checked)} /> Include hidden divergence</label></div>
        <div className="space-y-2"><p className="eyebrow">Confluence / entry</p>{numField("min_confluence", "Min confluence score")}{numField("min_reward_risk", "Min reward:risk", 0.1)}</div>
        <div className="space-y-2"><p className="eyebrow">Trendline / volume</p>
          <label className="block"><span className="block text-[10px] uppercase tracking-widest text-gray-500 mb-1">Trendline timeframe</span>
            <select value={s.trend_tf} onChange={(e) => set("trend_tf", e.target.value)} className={input}><option>1D</option><option>1W</option></select></label>
          {numField("trend_max_dist", "Within % of the line", 0.5)}{numField("volume_min_evidence", "Signs of participation")}</div>
        <div className="space-y-2"><p className="eyebrow">Squeeze</p>{tfField("squeeze_tf", "Timeframe")}{numField("squeeze_max_pct", "Bandwidth percentile ≤")}</div>
        <div className="space-y-2"><p className="eyebrow">Strength / retest</p>{numField("rs_min_3m", "Min 3M excess vs Nifty 500 %", 0.5)}{numField("retest_max_dist", "Retest within %", 0.5)}</div>
        <div className="space-y-2"><p className="eyebrow">Top opportunities</p>{numField("top_families", "Families counted")}</div>
        <div className="space-y-2"><p className="eyebrow">Favourable R:R</p>{numField("min_struct_rr", "Min structural ratio", 0.1)}{numField("max_risk_pct", "Max risk to invalidation %", 0.5)}</div>
      </div>
      <div className="flex gap-2">
        <button className="stage-pill" aria-pressed onClick={() => onApply(s)}>Apply</button>
        <button className="stage-pill" onClick={() => onApply({})}>Reset to defaults</button>
      </div>
    </div>
  );
}

function TopOpportunities({ items, top, onOpen }: { items: TopItem[]; top: number; onOpen: (x: TopItem) => void }) {
  const [minFam, setMinFam] = useState(1);
  const [search, setSearch] = useState("");
  const [universe, setUniverse] = useState("ALL");
  const [all, setAll] = useState(false);
  const rows = useMemo(() => {
    const q = search.trim().toUpperCase();
    return items.filter((x) => x.n_families >= minFam && (!q || x.sym.includes(q) || x.name.toUpperCase().includes(q)) && (universe === "ALL" || x.idx.includes(universe)));
  }, [items, minFam, search, universe]);
  const shown = all ? rows : rows.slice(0, top);
  const input = "bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200";
  return (
    <section className="tech-panel p-5 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-3xl">
          <p className="eyebrow mb-1">Today's top opportunities</p>
          <h2 className="text-lg font-semibold">Where genuinely different conditions line up</h2>
          <p className="text-xs text-gray-400 mt-1">One row per stock across every list. Screens that measure the same thing are one family and count once (a squeeze and a tight range are both
            contraction); the rank weighs a stock's three best families, then entry timing, extension, the structural reward:risk, volume and any bearish conflict.</p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        {[1, 2, 3].map((n) => <button key={n} className="stage-pill" style={{ padding: "3px 10px", fontSize: 11 }} aria-pressed={minFam === n} onClick={() => setMinFam(n)}>
          {n === 1 ? "Any" : `${n}+ families`} · {items.filter((x) => x.n_families >= n).length}</button>)}
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search symbol or name" className={`${input} w-48`} />
        <select value={universe} onChange={(e) => setUniverse(e.target.value)} className={input}>{UNIVERSES.map(([id, l]) => <option key={id} value={id}>{l}</option>)}</select>
        <span className="flex-1" />
        <span className="text-xs text-gray-500">{shown.length} of {rows.length}</span>
        {rows.length > top && <button className="stage-pill" onClick={() => setAll(!all)}>{all ? `Top ${top}` : "View all"}</button>}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs tabular-nums">
          <thead className="text-gray-500 border-b border-gray-800">
            <tr>{["#", "Symbol", "Price", "Chg %", "Score", "Families and lists", "Entry readiness", "Extension", "Reward:risk"].map((h, i) =>
              <th key={h} className={`px-2 py-2 font-medium whitespace-nowrap ${[0, 2, 3, 4, 8].includes(i) ? "text-right" : "text-left"}`}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {shown.map((x) => (
              <tr key={x.id} onClick={() => onOpen(x)} className="border-b border-gray-900 cursor-pointer align-top">
                <td className="px-2 py-1.5 text-right text-gray-500">{x.rank}</td>
                <td className="px-2 py-1.5"><div className="font-mono font-semibold text-gray-100">{x.sym}</div><div className="text-[10px] text-gray-500 truncate max-w-[170px]">{x.name}</div></td>
                <td className="px-2 py-1.5 text-right">{num(x.price)}</td>
                <td className="px-2 py-1.5 text-right"><span style={sign(x.chg)}>{pct(x.chg)}</span></td>
                <td className="px-2 py-1.5 text-right" title={x.adjustments.map((a) => `${a.points > 0 ? "+" : ""}${a.points} ${a.why}`).join("\n") || "no adjustments"}>
                  <b className="text-gray-100">{num(x.score, 0)}</b><div className="text-[10px] text-gray-500">{x.n_families} famil{x.n_families === 1 ? "y" : "ies"}</div></td>
                <td className="px-2 py-1.5">
                  <div className="flex flex-wrap gap-1">{x.families.map((f) => (
                    <span key={f.family} title={f.categories.map((c2) => `${c2.title} #${c2.rank} (${c2.label})`).join("\n")}
                      className="rounded px-1.5 py-0.5 text-[10px] font-semibold" style={{ color: FAMILY_COLOR[f.family], border: `1px solid ${FAMILY_COLOR[f.family]}` }}>
                      {f.label}</span>))}</div>
                  <div className="text-[10px] text-gray-500 mt-0.5">{x.families.flatMap((f) => f.categories.map((c2) => `${CATEGORY_INFO[c2.key]?.short ?? c2.title} #${c2.rank}`)).join(" · ")}</div>
                </td>
                <td className="px-2 py-1.5">{x.timing_label ? <Badge text={x.timing_label} color={TIMING_COLOR[x.timing ?? ""]} /> : <span className="text-gray-500">{x.readiness ?? "—"}</span>}</td>
                <td className="px-2 py-1.5"><Ext v={x.extension} /></td>
                <td className="px-2 py-1.5 text-right" title={x.rr_text ?? "no structural target: nothing overhead, or no swing low"}>{num(x.rr)}</td>
              </tr>))}
            {shown.length === 0 && <tr><td colSpan={9} className="py-8 text-center text-gray-600">No stock meets these filters.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="text-[10px] text-gray-600">Hover a score for its adjustments and a family for the lists behind it. Reward:risk is structural (swing low or broken level to the next resistance) and is
        left empty when nothing sits overhead. A shortlist for research, not buy or sell calls.</p>
    </section>
  );
}

function GroupBlock({ g, data, tfOf, onOpen, initial }: { g: OppGroup; data: OppDashboard; tfOf: (k: CategoryKey) => string | undefined; onOpen: (x: OppItem, k: CategoryKey) => void; initial?: CategoryKey }) {
  const first = g.categories.find((k) => (data.categories[k]?.qualifying ?? 0) > 0) ?? g.categories[0];
  const [k, setK] = useState<CategoryKey>(initial && g.categories.includes(initial) ? initial : first);
  useEffect(() => { if (initial && g.categories.includes(initial)) setK(initial); }, [initial, g.categories]);
  return (
    <div id={`grp-${g.id}`} className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="text-base font-semibold">{g.title}</h2>
      </div>
      <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${Math.min(g.categories.length, 5)}, minmax(0, 1fr))` }}>
        {g.categories.map((ck) => (
          <button key={ck} onClick={() => setK(ck)} className="tech-tile px-3 py-2.5 text-left" style={k === ck ? { borderColor: "var(--border-accent)" } : undefined}>
            <div className="text-[11px] text-gray-400">{CATEGORY_INFO[ck].short}{tfOf(ck) ? ` · ${tfOf(ck)}` : ""}</div>
            <div className="text-2xl font-bold text-gray-100 tabular-nums" style={{ letterSpacing: "-0.03em" }}>{data.categories[ck]?.qualifying ?? 0}</div>
            <div className="text-[10px] text-gray-500 line-clamp-2">{CATEGORY_INFO[ck].explain}</div>
          </button>))}
      </div>
      {data.categories[k] && <Section key={k} k={k} cat={data.categories[k]} timeframe={tfOf(k)} collapsible={false} onOpen={onOpen} />}
    </div>
  );
}

export function OpportunityDashboard() {
  const [settings, setSettings] = useState<Partial<OppSettings>>(loadSettings);
  const [data, setData] = useState<OppDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [layout, setLayout] = useState<"tabs" | "all">("tabs");
  const [group, setGroup] = useState("pre_breakout");
  const [jump, setJump] = useState<CategoryKey | undefined>();
  const [showSettings, setShowSettings] = useState(false);
  const [open, setOpen] = useState<{ sym: string; k: CategoryKey } | null>(null);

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
  function focusGroup(id: string, k?: CategoryKey) {
    setGroup(id); setJump(k);
    if (layout === "all") document.getElementById(`grp-${id}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const tfOf = (k: CategoryKey) => ({ upper: data?.settings.upper_tf, div_macd: data?.settings.div_tf, monthly_lower: "1M", trendline: data?.settings.trend_tf, squeeze: data?.settings.squeeze_tf } as Partial<Record<CategoryKey, string>>)[k];
  const ctx = data?.context, b = ctx?.breadth;
  const fresh = data?.freshness;
  const groups = data?.groups ?? [];

  return (
    <main className="flex-1 min-w-0 overflow-y-auto p-5 space-y-4">
      {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
      {loading && !data && <div className="py-16 text-center text-gray-500 text-sm animate-pulse">Building today's shortlists…</div>}
      {data && (<>
        <div className="tech-panel p-4 grid gap-4 md:grid-cols-2 xl:grid-cols-5 text-xs">
          <div><p className="eyebrow mb-1">Market date</p><div className="text-lg font-semibold text-gray-100">{day(data.as_of)}</div>
            <div className="text-gray-500">last completed daily candle</div></div>
          <div><p className="eyebrow mb-1">Last refresh</p><div className="text-gray-200">Bollinger {when(data.scanned.bollinger_at)}</div>
            <div className="text-gray-200">RSI/MACD {when(data.scanned.mtf_at)}</div><div className="text-gray-500">lists built {when(data.computed_at)}</div></div>
          <div><p className="eyebrow mb-1">Stocks scanned</p><div className="text-lg font-semibold text-gray-100">{data.scanned.stocks.toLocaleString("en-IN")}</div>
            <div className="text-gray-500">{data.scanned.intraday.toLocaleString("en-IN")} with intraday candles{data.scanned.failed ? ` · ${data.scanned.failed} failed` : ""}</div></div>
          <div><p className="eyebrow mb-1">Market context</p>
            {ctx ? <><div className="text-gray-100 font-semibold">{ctx.condition ?? "—"}{ctx.condition_since ? <span className="font-normal text-gray-500"> since {day(ctx.condition_since)}</span> : null}</div>
              <div className="text-gray-400">{b?.advances != null ? `${b.advances} up / ${b.declines} down` : ""}{b?.above_200 != null ? ` · ${num(b.above_200, 0)}% above 200-day` : ""}</div>
              <div className="text-gray-500">{b?.new_highs != null ? `${b.new_highs} new highs, ${b.new_lows} new lows` : ""}</div></> : <div className="text-gray-500">not available</div>}</div>
          <div><p className="eyebrow mb-1">Data freshness</p>
            <Badge text={fresh?.status === "current" ? "Current" : "Delayed"} color={fresh?.status === "current" ? "rgb(var(--tw-green-400))" : "rgb(var(--tw-amber-400))"} />
            <div className="text-gray-400 mt-1">intraday to {when(fresh?.intraday_last)}{fresh?.market_open ? " · market open" : ""}</div>
            {fresh?.notes.map((n) => <div key={n} className="text-amber-300">{n}</div>)}</div>
        </div>

        <TopOpportunities items={data.top ?? []} top={data.settings.top} onOpen={(x) => setOpen({ sym: x.sym, k: x.families[0]?.categories.slice().sort((p, q) => q.strength - p.strength)[0]?.key ?? "refined" })} />

        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
          {groups.map((g) => (
            <button key={g.id} onClick={() => focusGroup(g.id)} className="tech-tile p-3 text-left" style={layout === "tabs" && group === g.id ? { borderColor: "var(--border-accent)" } : undefined}>
              <div className="text-[11px] font-semibold text-gray-300 mb-1">{g.title}</div>
              {g.categories.map((k) => (
                <div key={k} className="flex justify-between text-[11px] text-gray-400 hover:text-gray-200" onClick={(e) => { e.stopPropagation(); focusGroup(g.id, k); }}>
                  <span>{CATEGORY_INFO[k].short}</span><span className="tabular-nums text-gray-200">{data.categories[k]?.qualifying ?? 0}</span></div>))}
            </button>))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {layout === "tabs" && groups.map((g) => <button key={g.id} className="stage-pill" aria-pressed={group === g.id} onClick={() => focusGroup(g.id)}>{g.title}</button>)}
          <span className="flex-1" />
          <button className="stage-pill" onClick={() => setLayout(layout === "tabs" ? "all" : "tabs")}>{layout === "tabs" ? "Show all groups" : "One group at a time"}</button>
          <button className="stage-pill" aria-pressed={showSettings} onClick={() => setShowSettings(!showSettings)}>Rules</button>
          <button className="stage-pill" onClick={load} disabled={loading}>{loading ? "Loading…" : "Reload"}</button>
        </div>
        {showSettings && <SettingsPanel value={data.settings} onApply={apply} onClose={() => setShowSettings(false)} />}

        {(layout === "tabs" ? groups.filter((g) => g.id === group) : groups).map((g) => (
          <GroupBlock key={g.id} g={g} data={data} tfOf={tfOf} initial={g.id === group ? jump : undefined} onOpen={(x, k) => setOpen({ sym: x.sym, k })} />))}
        <p className="text-[10px] text-gray-600">Every list is built from completed candles in the stored scans; a forming candle never qualifies a stock. A stock can sit in several lists.
          These are research shortlists of setups worth studying, not buy or sell calls.</p>
      </>)}
      {open && <OpportunityDetail symbol={open.sym} category={open.k} settings={settings} onClose={() => setOpen(null)} />}
    </main>
  );
}
