// Pure helpers for the Elliott Wave tab and (E4) the chart panel: names, tones, decoded matrix cells, the views behind
// the stat cards, the filters and number formats. No React here, so tests/ui/elliott.test.ts can run them directly.
import type { EwMatrix, EwRawCell, EwRow, EwTf } from "./elliottApi";

export const DISCLAIMER = "One reading of the swings, not a fact: alternates are shown. Zones and projections are reference levels, not targets or stops.";

/** each setup: its name, a short chip code, and whether the wave is forming (a correction), developing or complete */
export const SETUP_INFO: Record<string, { label: string; short: string; phase: "forming" | "developing" | "complete" }> = {
  W2: { label: "Wave 2 forming", short: "W2", phase: "forming" },
  W3: { label: "Wave 3 developing", short: "W3", phase: "developing" },
  W4: { label: "Wave 4 forming", short: "W4", phase: "forming" },
  W5: { label: "Wave 5 developing", short: "W5", phase: "developing" },
  W5_DONE: { label: "Impulse complete", short: "5✓", phase: "complete" },
  B: { label: "Wave B forming", short: "B", phase: "forming" },
  C: { label: "Wave C developing", short: "C", phase: "developing" },
  ABC_DONE: { label: "ABC complete", short: "ABC✓", phase: "complete" },
  X: { label: "Wave X forming", short: "X", phase: "forming" },
  Y: { label: "Wave Y developing", short: "Y", phase: "developing" },
  WXY_DONE: { label: "Double three complete", short: "WXY✓", phase: "complete" },
  TRI_D: { label: "Triangle wave D forming", short: "△D", phase: "forming" },
  TRI_E: { label: "Triangle wave E forming", short: "△E", phase: "forming" },
  TRI_DONE: { label: "Triangle complete", short: "△✓", phase: "complete" },
};
export const SETUPS = Object.keys(SETUP_INFO);

/** statuses: greys do the work; only a broken count is red (the Daylight colour rule) */
export const STATE_INFO: Record<string, { label: string; hint: string; tone?: "dn" }> = {
  FORMING: { label: "Forming", hint: "the wave is under way; its zone is still more than 2 ATR and 3% away" },
  APPROACHING: { label: "Approaching zone", hint: "within 2 ATR or 3% of the zone, moving towards it" },
  TESTING: { label: "Testing zone", hint: "the last completed candle reached into the zone" },
  NEAR_PROJECTION: { label: "Near projection", hint: "a wave still developing has reached the zone where it could end" },
  TURNING: { label: "Turning", hint: "the wave's extreme was made in or near the zone and price has come back at least 1 ATR" },
  PAST_ZONE: { label: "Past zone", hint: "price went through the zone; the count holds until its invalidation level" },
  INVALIDATED: { label: "Invalidated", hint: "price crossed the stored count's invalidation; shown for 5 candles beside the new count", tone: "dn" },
};
export const STATES = Object.keys(STATE_INFO);
export const STATUS_LABEL: Record<string, string> = { OK: "Counted", INSUFFICIENT_DATA: "Too little history", NO_COUNT: "No count passes the rules" };

export const PART_INFO: { key: "structure" | "confluence" | "confirmation" | "agreement" | "room"; label: string; max: number; hint: string }[] = [
  { key: "structure", label: "Structure", max: 30, hint: "the count's guideline fit; −5 when a close alternate points the other way" },
  { key: "confluence", label: "Fibonacci confluence", max: 25, hint: "independent relationships in the zone (1 → 6, 2 → 14, 3 → 20, 4+ → 25), +3 with a higher-timeframe level, less for a zone wider than 2 ATR" },
  { key: "confirmation", label: "Confirmation", max: 20, hint: "EWO, RSI and MACD moving the implied way (10), volume (5), the lower timeframe's turn (5)" },
  { key: "agreement", label: "Timeframe agreement", max: 15, hint: "the share of the three timeframes above whose larger trend matches (0.5, 0.3, 0.2, nearest first)" },
  { key: "room", label: "Room to invalidation", max: 10, hint: "full from 0.5 to 3 ATR, less when tighter or wider" },
];

export const FIT_LABEL: Record<string, string> = {
  fib: "Fibonacci ratios", proportion: "Proportion and time", alternation: "Alternation (W2 vs W4)", extension: "Extension",
  momentum: "Momentum (EWO)", volume: "Volume", channel: "Channel", context: "Context and subdivision",
};
export const FIT_MAX: Record<string, number> = { fib: 40, proportion: 10, alternation: 10, extension: 10, momentum: 15, volume: 5, channel: 5, context: 5 };

export interface EwCell {
  status: string; setup?: string; direction?: "up" | "down"; pattern?: string; state?: string;
  zone_low?: number | null; zone_high?: number | null; zone_n?: number | null; invalidation?: number | null;
  inval_pct?: number | null; inval_atr?: number | null; zone_pct?: number | null; total?: number | null; close_call?: boolean;
  alt_setup?: string | null; alt_direction?: "up" | "down" | null; parts?: (number | null)[] | null;
}

/** a raw cell into named fields, by the matrix's own field list */
export function decodeCell(names: string[], raw: EwRawCell | undefined): EwCell | undefined {
  if (!raw) return undefined;
  const out: Record<string, unknown> = {};
  names.forEach((n, i) => { if (i < raw.length) out[n] = raw[i]; });
  return out as unknown as EwCell;
}

export interface EwItem { row: EwRow; cells: Partial<Record<EwTf, EwCell>> }
export function decodeMatrix(m: EwMatrix): EwItem[] {
  return m.rows.map((row) => ({ row, cells: Object.fromEntries(Object.entries(row.tf).map(([tf, raw]) => [tf, decodeCell(m.cell, raw)])) as Partial<Record<EwTf, EwCell>> }));
}

export const arrow = (d?: string | null) => (d === "up" ? "↑" : d === "down" ? "↓" : "");
export const setupLabel = (s?: string | null) => (s ? SETUP_INFO[s]?.label ?? s : "—");
export const setupShort = (s?: string | null) => (s ? SETUP_INFO[s]?.short ?? s : "—");
export const stateLabel = (s?: string | null) => (s ? STATE_INFO[s]?.label ?? s : "—");
export const patternLabel = (p?: string | null) =>
  (p === "triangle" ? "contracting triangle" : p ? p.replace("flat_", "").replace(/_/g, " ") + (p.startsWith("flat") ? " flat" : "") : "");
export const scenario = (c?: EwCell) => (c && c.status === "OK" ? `${setupShort(c.setup)} ${arrow(c.direction)}` : "—");

export const inr = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${v.toFixed(d)}%`);
export const atrs = (v: number | null | undefined) => (v == null ? "—" : `${v.toFixed(1)} ATR`);
export const zoneText = (c?: EwCell) => (c?.zone_low == null || c.zone_high == null ? "—" : `₹${inr(c.zone_low)}–${inr(c.zone_high)}`);

/** the views behind the stat cards and presets, on one timeframe */
export interface EwView { id: string; label: string; hint: string; test: (c: EwCell | undefined) => boolean }
const ok = (c?: EwCell): c is EwCell => !!c && c.status === "OK";
const at = (c: EwCell, ...s: string[]) => s.includes(c.state ?? "");
export const VIEWS: EwView[] = [
  { id: "all", label: "All counts", hint: "Every stock with a count on this timeframe", test: (c) => ok(c) },
  { id: "w2", label: "Wave 2 completion", hint: "Wave 2 testing or turning from its Fibonacci zone", test: (c) => ok(c) && c.setup === "W2" && at(c, "TESTING", "TURNING") },
  { id: "w3", label: "Wave 3 setups", hint: "Wave 3 developing", test: (c) => ok(c) && c.setup === "W3" },
  { id: "w4", label: "Wave 4 in zone", hint: "Wave 4 testing or turning from its Fibonacci zone", test: (c) => ok(c) && c.setup === "W4" && at(c, "TESTING", "TURNING") },
  { id: "w5", label: "Wave 5 completion", hint: "Wave 5 near its projection or turning, or an impulse just complete", test: (c) => ok(c) && ((c.setup === "W5" && at(c, "NEAR_PROJECTION", "TURNING")) || c.setup === "W5_DONE") },
  { id: "abc", label: "Correction completion", hint: "Wave C or Y near its projection or turning, a triangle's E testing or turning, or an ABC, double three or triangle just complete",
    test: (c) => ok(c) && ((["C", "Y"].includes(c.setup ?? "") && at(c, "NEAR_PROJECTION", "TURNING")) || (c.setup === "TRI_E" && at(c, "TESTING", "TURNING"))
      || ["ABC_DONE", "WXY_DONE", "TRI_DONE"].includes(c.setup ?? "")) },
  { id: "fib3", label: "Confluence 3+", hint: "Three or more independent Fibonacci relationships in a zone price is near or in", test: (c) => ok(c) && (c.zone_n ?? 0) >= 3 && at(c, "APPROACHING", "TESTING", "NEAR_PROJECTION") },
  { id: "inv", label: "Invalidated", hint: "A stored count that price broke, shown for 5 candles", test: (c) => !!c && c.state === "INVALIDATED" },
];

export interface EwFilters {
  universe: string; search: string; sector: string; mcaps: string[]; minValueCr: number | null; hideLimited: boolean;
  setups: string[]; includeAlternates: boolean; direction: "" | "up" | "down"; state: string;
  minRelations: number; maxInvalPct: number | null; minAgreement: number | null;
}
export const NO_FILTERS: EwFilters = { universe: "ALL", search: "", sector: "", mcaps: [], minValueCr: null, hideLimited: true,
  setups: [], includeAlternates: false, direction: "", state: "", minRelations: 0, maxInvalPct: null, minAgreement: null };

/** the agreement share (0–1) from a cell's parts (points out of 15) */
export const agreementShare = (c?: EwCell) => (c?.parts && c.parts[3] != null ? (c.parts[3] as number) / 15 : null);

export function passes(item: EwItem, tf: EwTf, f: EwFilters): boolean {
  const r = item.row, c = item.cells[tf];
  if (f.universe !== "ALL" && !r.idx.includes(f.universe)) return false;
  const q = f.search.trim().toUpperCase();
  if (q && !r.sym.includes(q) && !r.name.toUpperCase().includes(q)) return false;
  if (f.sector && r.sector !== f.sector) return false;
  if (f.mcaps.length && !f.mcaps.includes(r.mcap_cat ?? "")) return false;
  if (f.minValueCr != null && (r.traded ?? 0) / 1e7 < f.minValueCr) return false;
  if (f.hideLimited && r.limited) return false;
  if (!f.setups.length && !f.direction && !f.state && !f.minRelations && f.maxInvalPct == null && f.minAgreement == null) return true;
  if (!c || c.status !== "OK") return false;
  if (f.setups.length) {
    const mine = f.setups.includes(c.setup ?? "") && (!f.direction || c.direction === f.direction);
    const alt = f.includeAlternates && f.setups.includes(c.alt_setup ?? "") && (!f.direction || c.alt_direction === f.direction);
    if (!mine && !alt) return false;
  } else if (f.direction && c.direction !== f.direction) return false;
  if (f.state && c.state !== f.state) return false;
  if (f.minRelations && (c.zone_n ?? 0) < f.minRelations) return false;
  if (f.maxInvalPct != null && (c.inval_pct == null || c.inval_pct < 0 || c.inval_pct > f.maxInvalPct)) return false;
  if (f.minAgreement != null && (agreementShare(c) ?? -1) < f.minAgreement) return false;
  return true;
}

/** chip class on the timeframe strip: a count at its zone stands out (grey pill), other counts plain, broken red, none muted */
export function chipClass(c?: EwCell): string {
  if (!c || c.status !== "OK") return c?.state === "INVALIDATED" ? "q0" : "qx";
  if (c.state === "INVALIDATED") return "q0";
  return ["TESTING", "NEAR_PROJECTION", "TURNING"].includes(c.state ?? "") ? "q4" : "q2";
}

/** a short line for a cell's tooltip */
export function cellTitle(tf: string, c?: EwCell): string {
  if (!c) return `${tf}: not scanned (1H/4H cover the intraday universe only)`;
  if (c.status !== "OK") return `${tf}: ${STATUS_LABEL[c.status] ?? c.status}`;
  return `${tf}: ${setupLabel(c.setup)} ${arrow(c.direction)} · ${patternLabel(c.pattern)} · ${stateLabel(c.state)} · zone ${zoneText(c)} (${c.zone_n ?? 0}) · `
    + `fails ${c.invalidation != null ? `₹${inr(c.invalidation)}` : "—"} · ${c.total != null ? `${c.total.toFixed(0)} sum of parts` : ""}`;
}
