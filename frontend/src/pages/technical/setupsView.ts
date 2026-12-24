// The Setups tab's wording and pure helpers (tests/ui/setups.test.ts). It describes; it never says buy or sell.
import { inr } from "./elliottView";
import type { Limits, SetupId, SetupReading, SetupRow, SetupStatus } from "./setupsApi";

export { inr };
export const METHOD_NAME: Record<SetupId, string> = { qullamaggie: "Qullamaggie breakout" };

export const STATUS_INFO: Record<SetupStatus | "NONE", { label: string; tone?: "blue" | "up" | "dn"; hint: string }> = {
  READY: { label: "Ready", tone: "blue", hint: "The rest is tight and the price is just under the level" },
  BREAKOUT: { label: "Breaking out", tone: "up", hint: "Closed above the level in the last few sessions and is still above it" },
  BUILDING: { label: "Building", hint: "Resting after a strong rise, but not long or tight enough yet, or still too far under the level" },
  RISING: { label: "Rising", hint: "A strong rise with no rest yet" },
  EXTENDED: { label: "Well past", hint: "Broke out in the last few sessions and is already far above the level" },
  FAILED: { label: "Failed", tone: "dn", hint: "Closed above the level in the last few sessions and has fallen back under it" },
  NONE: { label: "No setup", hint: "No strong rise, too much of it given back, or the averages are lost" },
};
export const n1 = (v: number | null | undefined, d = 1) => (v == null || !Number.isFinite(v) ? "—" : v.toFixed(d));
export const signed = (v: number | null | undefined, d = 1) => (v == null || !Number.isFinite(v) ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}%`);
export const day = (d: string | null | undefined) => (d ? new Date(`${d.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");

/** Where the price stands against the level, in words. */
export function levelText(r: Pick<SetupReading, "to_level_pct">): string {
  const v = r.to_level_pct;
  if (v == null) return "—";
  return v > 0 ? `${v.toFixed(1)}% below the level` : v < 0 ? `${(-v).toFixed(1)}% above the level` : "at the level";
}

export interface Check { key: string; label: string; ok: boolean | null; detail: string }
/** Every check with its own number and the limit it was held against, in reading order. */
export function checkList(r: SetupReading, l: Limits): Check[] {
  const b = r.base, k = r.checks;
  const row = (key: string, label: string, detail: string): Check => ({ key, label, ok: k[key] ?? null, detail });
  return [
    row("prior_move", "Strong rise first", `Up ${n1(b.move_pct, 0)}% from the low of ${day(b.move_from)}; at least ${n1(l.min_move_pct, 0)}% wanted`),
    row("short_averages", "Above the 10- and 20-day averages", `₹${inr(r.averages.ema10)} and ₹${inr(r.averages.ema20)}`),
    row("above_50", "Above the 50-day average", `₹${inr(r.averages.sma50)}`),
    row("rising_200", "Above a rising 200-day average", r.averages.sma200 == null || k.rising_200 == null ? "Listed too recently to say; not counted" : `₹${inr(r.averages.sma200)}`),
    row("base_length", "Long enough rest", `${b.sessions}${b.full ? " or more" : ""} sessions since ${day(b.start)}; ${l.min_base} or more wanted${l.short_base < l.min_base ? `, or ${l.short_base} when all three tightness signs pass` : ""}`),
    row("held_gain", "Kept most of the rise", `${Math.max(0, Math.round(b.held * 100))}% kept at the low of the rest; at least ${Math.round(l.min_held * 100)}% wanted`),
    row("higher_lows", "Higher lows", "The later half of the rest against the earlier half"),
    row("tighter", "Smaller daily ranges", `Later ranges are ${Math.round(b.range_ratio * 100)}% of the earlier ones; ${Math.round(l.tight_ratio * 100)}% or less wanted`),
    row("quieter", "Quieter volume", `Later volume is ${Math.round(b.volume_ratio * 100)}% of the 50-day average at the start; ${Math.round(l.dry_ratio * 100)}% or less wanted`),
    row("near_level", "Close to the level", `${levelText(r)}; within ${n1(l.near_pct, 0)}% below or ${n1(l.extended_pct, 0)}% above wanted`),
    row("stop_distance", "Reference stop not too far", `${n1(r.risk_pct)}% away, ${n1(r.risk_adr)} average daily ranges; ${n1(l.max_risk_adr)} or less wanted`),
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
export const EDITABLE: { key: string; label: string; unit: string; main?: boolean; whole?: boolean }[] = [
  { key: "min_move_pct", label: "Rise before the rest at least", unit: "%", main: true },
  { key: "min_adr_pct", label: "Average daily range at least", unit: "%", main: true },
  { key: "min_value_cr", label: "Traded a day at least", unit: "₹ Cr", main: true },
  { key: "min_base", label: "Rest at least", unit: "sessions", whole: true },
  { key: "min_signs", label: "Tightness signs at least", unit: "of 3", whole: true },
  { key: "near_pct", label: "Ready within", unit: "% of the level" },
];
/** {changed limits} from the typed text, or the first thing wrong with it. Empty or unchanged text keeps the standard. */
export function readLimits(typed: Record<string, string>, defaults: Limits, bounds: Record<string, [number, number]>): { limits: Limits; error: string | null } {
  const limits: Limits = {};
  for (const e of EDITABLE) {
    const t = (typed[e.key] ?? "").trim();
    if (!t) continue;
    const v = Number(t), [lo, hi] = bounds[e.key] ?? [-Infinity, Infinity];
    if (!Number.isFinite(v) || (e.whole && !Number.isInteger(v))) return { limits: {}, error: `${e.label}: ${e.whole ? "a whole number" : "a number"} is needed` };
    if (v < lo || v > hi) return { limits: {}, error: `${e.label}: between ${lo} and ${hi}` };
    if (v !== defaults[e.key]) limits[e.key] = v;
  }
  return { limits, error: null };
}

export type SortKey = "symbol" | "score" | "status" | "close" | "to_level" | "move" | "rest" | "signs" | "checks" | "adr" | "value" | "risk";
const ORDER: Record<string, number> = { READY: 0, BREAKOUT: 1, BUILDING: 2, RISING: 3, EXTENDED: 4, FAILED: 5, NONE: 6 };
const VALUE: Record<SortKey, (r: SetupRow) => number | string> = {
  symbol: (r) => r.symbol, score: (r) => r.score ?? -1, status: (r) => ORDER[r.status], close: (r) => r.close, to_level: (r) => Math.abs(r.to_level_pct ?? 1e9), move: (r) => r.base.move_pct, rest: (r) => r.base.sessions,
  signs: (r) => r.signs, checks: (r) => r.passed / Math.max(r.of, 1), adr: (r) => r.adr_pct, value: (r) => r.value_cr, risk: (r) => r.risk_pct,
};
export function sorted(rows: SetupRow[], key: SortKey, dir: 1 | -1): SetupRow[] {
  const v = VALUE[key];
  return [...rows].sort((a, b) => {
    const p = v(a), q = v(b), d = typeof p === "string" ? p.localeCompare(String(q)) : p - (q as number);
    return d * dir || (ORDER[a.status] - ORDER[b.status]) || (b.score ?? 0) - (a.score ?? 0) || a.symbol.localeCompare(b.symbol);
  });
}
