// The Setups page's wording and pure helpers (tests/ui/setups.test.ts). It describes; it never says buy or sell.
import { inr } from "../technical/elliottView";
import type { Average, Failure, Limits, SetupId, SetupList, SetupReading, SetupRow, SetupStatus } from "./setupsApi";

export { inr };
export const METHOD_NAME: Record<SetupId, string> = { qullamaggie: "Qullamaggie breakout", minervini: "Minervini VCP" };
export const METHOD_ABOUT: Record<SetupId, string> = {
  qullamaggie: "A strong rise, a tight rest, then a close above it", minervini: "A leader in an uptrend whose pullbacks shrink, then a close above the last one" };

export const STATUS_INFO: Record<SetupStatus | "NONE", { label: string; tone?: "blue" | "up" | "dn"; hint: string }> = {
  READY: { label: "Ready", tone: "blue", hint: "The rest is tight and the price is just under the level" },
  BREAKOUT: { label: "Breaking out", tone: "up", hint: "Closed above the level in the last few sessions and is still above it" },
  BUILDING: { label: "Building", hint: "Resting after a strong rise, but not long or tight enough yet, or still too far under the level" },
  RISING: { label: "Rising", hint: "A strong rise with no rest yet" },
  EXTENDED: { label: "Well past", hint: "Broke out in the last few sessions and is already far above the level" },
  FAILED: { label: "Failed", tone: "dn", hint: "Closed above the level in the last few sessions and has fallen back under it" },
  NONE: { label: "No setup", hint: "No strong rise, too much of it given back, or the averages are lost" },
};
const VCP_HINT: Partial<Record<SetupStatus | "NONE", string>> = {
  READY: "Every rule of the pattern is met and the price is just under the level", BUILDING: "A leader in an uptrend with a pullback behind it, but the pattern is not complete",
  RISING: "A leader in an uptrend with no pullback yet, or already past its level", NONE: "Not in an uptrend, not a leader, or no strong rise before",
};
export const hintOf = (setup: SetupId, s: SetupStatus | "NONE") => (setup === "minervini" && VCP_HINT[s]) || STATUS_INFO[s].hint;
/** The averages a method follows, as the chart draws them. */
export const AVERAGES: Record<SetupId, { key: Average; name: string }[]> = {
  qullamaggie: [{ key: "ema10", name: "10-day" }, { key: "ema20", name: "20-day" }, { key: "sma50", name: "50-day" }], minervini: [{ key: "sma50", name: "50-day" }, { key: "sma150", name: "150-day" }, { key: "sma200", name: "200-day" }] };
export const n1 = (v: number | null | undefined, d = 1) => (v == null || !Number.isFinite(v) ? "—" : v.toFixed(d));
export const signed = (v: number | null | undefined, d = 1) => (v == null || !Number.isFinite(v) ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}%`);
export const day = (d: string | null | undefined) => (d ? new Date(`${d.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");

/** Where the price stands against the level, in words. */
export function levelText(r: Pick<SetupReading, "to_level_pct">): string {
  const v = r.to_level_pct;
  if (v == null) return "—";
  return v > 0 ? `${v.toFixed(1)}% below the level` : v < 0 ? `${(-v).toFixed(1)}% above the level` : "at the level";
}

/** The pullbacks of a rest, first to last: "14 → 7 → 5%". With a decimal when two in a row would look the same; `most` keeps the last few. */
export function dipsText(r: Pick<SetupReading, "dips">, most = 99): string {
  const all = r.dips ?? [], d = all.slice(-most).map((x) => x.depth_pct), whole = d.map((v) => v.toFixed(0));
  if (!d.length) return "none yet";
  return `${all.length > most ? "… " : ""}${(whole.some((v, i) => i > 0 && v === whole[i - 1]) ? d.map((v) => v.toFixed(1)) : whole).join(" → ")}%`;
}

export const count = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;

/** Every stock is considered; the few that cannot be read are told with the reason. `own`: the user has raised a limit. */
export function readText(l: Pick<SetupList, "all" | "read" | "eligible" | "not_read">, own: boolean): string {
  const n = l.not_read ?? {}, out = (l.all ?? 0) - (l.read ?? 0);
  const why = [n.new && `${n.new.toLocaleString("en-IN")} listed too recently`, n.quiet && `${n.quiet.toLocaleString("en-IN")} not traded in the last week`, n.break && `${n.break.toLocaleString("en-IN")} with an unexplained price jump`,
    n.no_prices && `${n.no_prices.toLocaleString("en-IN")} without prices`].filter(Boolean).join(", ");
  return `All ${(l.all ?? 0).toLocaleString("en-IN")} NSE stocks are considered. ${out > 0 ? `${count(out, "stock")} cannot be read${why ? `: ${why}` : ""}.` : ""}${own ? ` ${count(l.eligible ?? 0, "stock passes", "stocks pass")} your limits.` : ""}`.trim();
}

/** Rupees traded on a middle day; small amounts in lakh, so a thinly traded stock does not read as zero. */
export const tradedText = (cr: number) => (cr >= 0.095 ? `₹${n1(cr, cr < 10 ? 1 : 0)} Cr` : cr >= 0.005 ? `₹${Math.round(cr * 100)} lakh` : "under ₹1 lakh");

export interface Reason { key: string; label: string; weak: boolean; detail: string }
/** Why a breakout counts as failed, as far as prices show it: the lead sentence, then what was weak and what was not. */
export function failureOf(r: SetupReading, l: Limits, f: Failure | null): { lead: string; reasons: Reason[] } | null {
  const b = r.breakout, back = b?.fell_back;
  if (r.status !== "FAILED" || !b || !back) return null;
  const small = b.above_pct < r.adr_pct / 2, held = back.lowest > r.stop;
  return {
    lead: `Price closed above the level of ₹${inr(r.level)} on ${day(b.date)}, and closed back under it on ${day(back.date)}, ${count(back.sessions, "session")} later. A breakout that does not hold its level counts as failed, however many other checks pass.`,
    reasons: [
      { key: "volume", label: "Volume on the breakout day", weak: !b.strong_volume, detail: b.volume_ratio == null ? "Not known" : `${n1(b.volume_ratio)} times the 50-day average; ${l.volume_ratio} or more wanted` },
      { key: "margin", label: "Room above the level", weak: small, detail: `Closed ₹${inr(b.close)}, ${n1(b.above_pct)}% above it. ${small ? "That is little" : "That is a clear close"}: the stock moves ${n1(r.adr_pct)}% on an average day` },
      { key: "back", label: "The day it fell back", weak: true, detail: `Closed ₹${inr(back.close)}, ${n1((1 - back.close / r.level) * 100)}% under the level${back.volume_ratio == null ? "" : `, on ${n1(back.volume_ratio)} times the usual volume`}` },
      ...(f?.nifty_pct == null ? [] : [{ key: "market", label: "The market that day", weak: f.nifty_pct < 0, detail: `Nifty 50 ${signed(f.nifty_pct)}` }]),
      { key: "stop", label: "Reference stop", weak: !held, detail: `₹${inr(r.stop)}, ${held ? "not reached" : "reached"}. Lowest price since it fell back: ₹${inr(back.lowest)}` },
      ...(f?.past_fell_back_pct == null ? [] : [{ key: "past", label: "How common this is", weak: false, detail: `In our test, ${n1(f.past_fell_back_pct, 0)}% of past breakouts closed back under their level within ${l.breakout_days} sessions` }]),
    ] };
}

export interface Check { key: string; label: string; ok: boolean | null; detail: string }
/** Every check with its own number and the limit it was held against, in reading order. */
export function checkList(r: SetupReading, l: Limits): Check[] {
  const b = r.base, k = r.checks;
  const row = (key: string, label: string, detail: string): Check => ({ key, label, ok: k[key] ?? null, detail });
  const broke = r.breakout, none = "No breakout yet; not counted";
  const after = [
    row("breakout_volume", "Enough volume on the breakout day", broke ? `${n1(broke.volume_ratio)} times the 50-day average; ${l.volume_ratio} or more wanted` : none),
    row("holds_level", "Still above the level", !broke ? none : broke.fell_back ? `Closed back under it on ${day(broke.fell_back.date)}` : `Since the breakout on ${day(broke.date)}`),
  ];
  const recent = "Listed too recently for";
  if (r.dips) {
    const d = r.dips, last = d[d.length - 1], a = r.averages;
    return [
      row("averages_in_order", "Averages in order", `Close ₹${inr(r.close)}, ${([["50-day", a.sma50], ["150-day", a.sma150], ["200-day", a.sma200]] as const).filter(([, v]) => v != null).map(([t, v]) => `${t} ₹${inr(v)}`).join(", ")}; each above the next wanted${a.sma200 == null ? `. ${recent} the ${a.sma150 == null ? "150- and 200-day ones" : "200-day one"}` : ""}`),
      row("averages_rising", "Those averages rising", "The 50-day over 5 sessions, the 150-day over 10, the 200-day over 20"),
      row("near_year_high", "Near its high of a year", `${signed(r.from_year_high_pct)} from it; within ${n1(l.below_high_pct, 0)}% wanted`),
      row("above_year_low", "Well above its low of a year", `${signed(r.from_year_low_pct, 0)} from it; at least ${n1(l.above_low_pct, 0)}% wanted`),
      row("leader", "Stronger than most stocks", r.rs == null ? `${recent} an RS Rating; not counted` : `RS Rating ${r.rs}; ${l.min_rs} or more wanted`),
      row("prior_move", "Strong rise first", `Up ${n1(b.move_pct, 0)}% from the low of ${day(b.move_from)}; at least ${n1(l.min_move_pct, 0)}% wanted`),
      row("base_length", "Long enough rest", `${b.sessions}${b.full ? " or more" : ""} sessions since ${day(b.start)}; ${l.min_base} or more wanted`),
      row("pullbacks", "Enough pullbacks", `${d.length || "None"}; ${l.min_dips} or more wanted`),
      row("smaller_each_time", "Each pullback smaller", dipsText(r)),
      row("higher_lows", "Each low higher", d.length ? `Lows ${d.map((x) => `₹${inr(x.low)}`).join(", ")}` : "No pullback yet"),
      row("first_pullback", "First pullback not too deep", d.length ? `${n1(d[0].depth_pct)}%; ${n1(l.max_first_pct, 0)}% or less wanted` : "No pullback yet"),
      row("last_pullback", "Last pullback small", last ? `${n1(last.depth_pct)}%; ${n1(l.max_last_pct, 0)}% or less wanted` : "No pullback yet"),
      row("level_unbroken", "Level not closed above before", "The breakout is the first close above the level"),
      row("quieter", "Quieter volume", `Since the last pullback began, ${Math.round(b.volume_ratio * 100)}% of the 50-day average when the rest began; ${Math.round(l.dry_ratio * 100)}% or less wanted. Not needed for a status`),
      row("near_level", "Close to the level", `${levelText(r)}; within ${n1(l.near_pct, 0)}% below or ${n1(l.extended_pct, 0)}% above wanted`),
      row("stop_distance", "Last low not too far", `The low of the last pullback, ₹${inr(r.last_low)}; within ${n1(l.max_risk_pct, 0)}% wanted. Not needed for a status`),
      ...after,
    ];
  }
  return [
    row("prior_move", "Strong rise first", `Up ${n1(b.move_pct, 0)}% from the low of ${day(b.move_from)}; at least ${n1(l.min_move_pct, 0)}% wanted`),
    row("short_averages", "Above the 10- and 20-day averages", `₹${inr(r.averages.ema10)} and ₹${inr(r.averages.ema20)}`),
    row("above_50", "Above the 50-day average", `₹${inr(r.averages.sma50)}`),
    row("rising_200", "Above a rising 200-day average", r.averages.sma200 == null || k.rising_200 == null ? "Listed too recently to say; not counted" : `₹${inr(r.averages.sma200)}`),
    row("base_length", "Long enough rest", `${b.sessions}${b.full ? " or more" : ""} sessions since ${day(b.start)}; ${l.min_base} or more wanted${l.short_base < l.min_base ? `, or ${l.short_base} when all three tightness signs pass` : ""}`),
    row("held_gain", "Kept most of the rise", `${Math.max(0, Math.round(b.held * 100))}% kept at the low of the rest; at least ${Math.round(l.min_held * 100)}% wanted`),
    row("higher_lows", "Higher lows", "The later half of the rest against the earlier half"),
    row("tighter", "Smaller daily ranges", `Later ranges are ${Math.round((b.range_ratio ?? 1) * 100)}% of the earlier ones; ${Math.round(l.tight_ratio * 100)}% or less wanted`),
    row("quieter", "Quieter volume", `Later volume is ${Math.round(b.volume_ratio * 100)}% of the 50-day average at the start; ${Math.round(l.dry_ratio * 100)}% or less wanted`),
    row("near_level", "Close to the level", `${levelText(r)}; within ${n1(l.near_pct, 0)}% below or ${n1(l.extended_pct, 0)}% above wanted`),
    row("stop_distance", "Reference stop not too far", `${n1(r.risk_pct)}% away, ${n1(r.risk_adr)} average daily ranges; ${n1(l.max_risk_adr)} or less wanted`),
    ...after,
  ];
}

export interface SetupFilters { status: SetupStatus | ""; universe: string; sector: string; caps: string[]; search: string }
export const NO_FILTERS: SetupFilters = { status: "", universe: "ALL", sector: "", caps: [], search: "" };
export function passes(r: SetupRow, f: SetupFilters, ignoreStatus = false): boolean {
  if (!ignoreStatus && f.status && r.status !== f.status) return false;
  if (f.universe !== "ALL" && !r.indexes.includes(f.universe)) return false;
  if (f.sector && r.sector !== f.sector) return false;
  if (f.caps.length && !f.caps.includes(r.cap ?? "")) return false;
  const q = f.search.trim().toLowerCase();
  return !q || r.symbol.toLowerCase().includes(q) || r.name.toLowerCase().includes(q);
}

/** The limits a person can change on the page, as typed. The rest stay at their standard value. */
export interface Editable { key: string; label: string; unit: string; main?: boolean; whole?: boolean }
export const EDITABLE: Record<SetupId, Editable[]> = { qullamaggie: [
  { key: "min_move_pct", label: "Rise before the rest at least", unit: "%", main: true },
  { key: "min_adr_pct", label: "Average daily range at least", unit: "%", main: true },
  { key: "min_value_cr", label: "Traded a day at least", unit: "₹ Cr", main: true },
  { key: "min_base", label: "Rest at least", unit: "sessions", whole: true },
  { key: "min_signs", label: "Tightness signs at least", unit: "of 3", whole: true },
  { key: "near_pct", label: "Ready within", unit: "% of the level" },
], minervini: [
  { key: "min_rs", label: "RS Rating at least", unit: "of 99", main: true, whole: true },
  { key: "max_last_pct", label: "Last pullback at most", unit: "%", main: true },
  { key: "min_value_cr", label: "Traded a day at least", unit: "₹ Cr", main: true },
  { key: "min_base", label: "Rest at least", unit: "sessions", whole: true },
  { key: "min_dips", label: "Pullbacks at least", unit: "number", whole: true },
  { key: "min_move_pct", label: "Rise before the rest at least", unit: "%" },
  { key: "min_price", label: "Price at least", unit: "₹" },
  { key: "near_pct", label: "Ready within", unit: "% of the level" },
] };
/** {changed limits} from the typed text, or the first thing wrong with it. Empty or unchanged text keeps the standard. */
export function readLimits(editable: Editable[], typed: Record<string, string>, defaults: Limits, bounds: Record<string, [number, number]>): { limits: Limits; error: string | null } {
  const limits: Limits = {};
  for (const e of editable) {
    const t = (typed[e.key] ?? "").trim();
    if (!t) continue;
    const v = Number(t), [lo, hi] = bounds[e.key] ?? [-Infinity, Infinity];
    if (!Number.isFinite(v) || (e.whole && !Number.isInteger(v))) return { limits: {}, error: `${e.label}: ${e.whole ? "a whole number" : "a number"} is needed` };
    if (v < lo || v > hi) return { limits: {}, error: `${e.label}: between ${lo} and ${hi}` };
    if (v !== defaults[e.key]) limits[e.key] = v;
  }
  return { limits, error: null };
}

export type SortKey = "symbol" | "score" | "status" | "close" | "to_level" | "move" | "rest" | "signs" | "checks" | "adr" | "value" | "risk" | "rs" | "dips";
const ORDER: Record<string, number> = { READY: 0, BREAKOUT: 1, BUILDING: 2, RISING: 3, EXTENDED: 4, FAILED: 5, NONE: 6 };
const VALUE: Record<SortKey, (r: SetupRow) => number | string> = {
  symbol: (r) => r.symbol, score: (r) => r.score ?? -1, status: (r) => ORDER[r.status], close: (r) => r.close, to_level: (r) => Math.abs(r.to_level_pct ?? 1e9), move: (r) => r.base.move_pct, rest: (r) => r.base.sessions,
  signs: (r) => r.signs ?? 0, rs: (r) => r.rs ?? 0, dips: (r) => r.dips?.[r.dips.length - 1]?.depth_pct ?? 1e9, checks: (r) => r.passed / Math.max(r.of, 1), adr: (r) => r.adr_pct, value: (r) => r.value_cr, risk: (r) => r.risk_pct,
};
export function sorted(rows: SetupRow[], key: SortKey, dir: 1 | -1): SetupRow[] {
  const v = VALUE[key];
  return [...rows].sort((a, b) => {
    const p = v(a), q = v(b), d = typeof p === "string" ? p.localeCompare(String(q)) : p - (q as number);
    return d * dir || (ORDER[a.status] - ORDER[b.status]) || (b.score ?? 0) - (a.score ?? 0) || a.symbol.localeCompare(b.symbol);
  });
}
