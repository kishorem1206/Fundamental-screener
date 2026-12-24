// Daylight phase 13 (8 Dec 2026): the figures the chart's stock views show in their summary cards and visuals. Every
// one is worked out here from the data the view already loads, never typed in; scripts/test-chart-views.mjs checks them.
// No React in this file, so the tests can run it under plain Node.

// ── Technicals ────────────────────────────────────────────────────────────────────────────────────────────────────
export interface Counts { bullish: number; bearish: number; neutral: number }
/** Where the needle sits: (bullish − bearish) ÷ total, from −1 to +1. */
export const lean = (c: Counts) => { const t = c.bullish + c.bearish + c.neutral; return t ? (c.bullish - c.bearish) / t : 0; };
/** The band names, by direction only, on the Technical ratings indicator's thresholds (±0.1, ±0.5). Never buy or sell. */
export function band(x: number): { word: string; tone: "up" | "dn" | "" } {
  if (x > 0.5) return { word: "Strongly bullish", tone: "up" };
  if (x > 0.1) return { word: "Leaning bullish", tone: "up" };
  if (x >= -0.1) return { word: "Neutral", tone: "" };
  if (x >= -0.5) return { word: "Leaning bearish", tone: "dn" };
  return { word: "Strongly bearish", tone: "dn" };
}
/** The needle's angle on a half dial, in radians: π at fully bearish, 0 at fully bullish. */
export const needleAngle = (x: number) => Math.PI * (1 - (Math.max(-1, Math.min(1, x)) + 1) / 2);

export type Rail = "SMA" | "EMA" | "Other";
export const railOf = (name: string): Rail => (/^SMA\b/.test(name) ? "SMA" : /^EMA\b/.test(name) ? "EMA" : "Other");
/** A short label on the ladder: "SMA 50" → "50", "Ichimoku base 26" → "Ichimoku", "Hull MA 9" → "Hull 9". */
export const shortMa = (name: string) => (/^(SMA|EMA) (\d+)/.test(name) ? name.split(" ")[1] : name.replace(/ base \d+$/, "").replace(" MA ", " "));
/** close against the average, in %: positive when the close is above it (the average then counts bullish). */
export const vsAvg = (close: number, avg: number) => (close / avg - 1) * 100;
export function closest<T extends { name: string; value: number | null }>(mas: T[], close: number, n = 3) {
  return mas.filter((m) => m.value != null).map((m) => ({ ...m, pct: vsAvg(close, m.value!) })).sort((a, b) => Math.abs(a.pct) - Math.abs(b.pct)).slice(0, n);
}
/** Each oscillator's usual scale and its own extreme zones (the shaded ends of the mini scale). null = unbounded. */
export function oscScale(name: string): { min: number; max: number; zones: [number, number]; label: string } | null {
  if (/^RSI/.test(name) || /^Ultimate/.test(name)) return { min: 0, max: 100, zones: [30, 70], label: "30 · 70" };
  if (/^Stochastic/.test(name)) return { min: 0, max: 100, zones: [20, 80], label: "20 · 80" };
  if (/^Williams/.test(name)) return { min: -100, max: 0, zones: [-80, -20], label: "-80 · -20" };
  if (/^CCI/.test(name)) return { min: -200, max: 200, zones: [-100, 100], label: "-100 · 100" };
  if (/^ADX/.test(name)) return { min: 0, max: 60, zones: [25, 60], label: "25 · 60" };
  return null;
}

// ── Seasonals ─────────────────────────────────────────────────────────────────────────────────────────────────────
export interface SeasonYear { year: number; return: number; partial: boolean; months: (number | null)[]; path: [number, number][] }
export interface MonthStat { month: number; average: number | null; up: number; of: number; best: { year: number; v: number } | null; worst: { year: number; v: number } | null }
/** One month across the years shown: its average, how many years it rose, and its best and worst year. */
export function monthStat(years: SeasonYear[], m: number): MonthStat {
  const vals = years.map((y) => ({ year: y.year, v: y.months[m] })).filter((x): x is { year: number; v: number } => x.v != null);
  const avg = vals.length ? vals.reduce((s, x) => s + x.v, 0) / vals.length : null;
  const best = vals.reduce<{ year: number; v: number } | null>((b, x) => (!b || x.v > b.v ? x : b), null);
  const worst = vals.reduce<{ year: number; v: number } | null>((b, x) => (!b || x.v < b.v ? x : b), null);
  return { month: m, average: avg, up: vals.filter((x) => x.v > 0).length, of: vals.length, best, worst };
}
export const monthStats = (years: SeasonYear[]) => Array.from({ length: 12 }, (_, m) => monthStat(years, m));
export function strongestWeakest(stats: MonthStat[]) {
  const ok = stats.filter((s) => s.average != null);
  return { strongest: ok.reduce((b, s) => (s.average! > b.average! ? s : b), ok[0]), weakest: ok.reduce((b, s) => (s.average! < b.average! ? s : b), ok[0]) };
}
/** Full calendar years that ended up (the part year left out), with the best and worst full year. */
export function fullYears(years: SeasonYear[]) {
  const full = years.filter((y) => !y.partial);
  const best = full.reduce<SeasonYear | null>((b, y) => (!b || y.return > b.return ? y : b), null);
  const worst = full.reduce<SeasonYear | null>((b, y) => (!b || y.return < b.return ? y : b), null);
  return { up: full.filter((y) => y.return > 0).length, of: full.length, best, worst };
}

// ── News ──────────────────────────────────────────────────────────────────────────────────────────────────────────
export interface Story { published_at: string | null; source: string | null }
const dayMs = 86_400_000;
const dayOf = (iso: string) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`);
/** The busiest stretch: the most stories within `span` days (counting both ends), if it holds `min` or more. */
export function busiest<T extends Story>(items: T[], min = 4, span = 4): { from: string; to: string; n: number } | null {
  const ds = items.map((i) => i.published_at).filter((x): x is string => !!x).map(dayOf).sort((a, b) => a - b);
  let best: { a: number; b: number; n: number } | null = null;
  for (let i = 0, j = 0; i < ds.length; i++) {
    while (ds[i] - ds[j] > (span - 1) * dayMs) j++;
    const n = i - j + 1;
    if (!best || n > best.n) best = { a: ds[j], b: ds[i], n };
  }
  if (!best || best.n < min) return null;
  const iso = (t: number) => new Date(t).toISOString().slice(0, 10);
  return { from: iso(best.a), to: iso(best.b), n: best.n };
}
/** The fiscal quarter (April-start year) a results date reports on: the quarter that ended before it. "FY27 Q2". */
export function quarterBefore(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  let y = d.getUTCFullYear(), m = d.getUTCMonth();           // 0-based
  const qEndMonth = Math.floor(m / 3) * 3 - 1;               // last month of the previous calendar quarter
  if (qEndMonth < 0) { y -= 1; }
  const em = (qEndMonth + 12) % 12;                          // 2 (Mar), 5 (Jun), 8 (Sep), 11 (Dec)
  const fq = em === 2 ? 4 : em === 5 ? 1 : em === 8 ? 2 : 3;
  const fy = em === 2 ? y : y + 1;
  return `FY${String(fy % 100).padStart(2, "0")} Q${fq}`;
}
export const sourceSplit = <T extends Story>(items: T[]) => {
  const m = new Map<string, number>();
  items.forEach((i) => m.set(i.source ?? "Other", (m.get(i.source ?? "Other") ?? 0) + 1));
  return [...m.entries()].sort((a, b) => b[1] - a[1]);
};

// ── Filings ───────────────────────────────────────────────────────────────────────────────────────────────────────
export interface FilingLite { kind: string; category: string; date: string | null; period: string | null; title: string }
const periodKey = (p: string) => { const m = /^FY(\d+)(?: Q(\d))?$/.exec(p); return m ? Number(m[1]) * 10 + Number(m[2] ?? 5) : -1; };
/** The latest results filed: the newest quarterly period that has an interim report. */
export function latestResults<T extends FilingLite>(items: T[]): { period: string; date: string | null; items: T[] } | null {
  const qs = items.filter((x) => x.kind === "interim" && x.period && /Q\d$/.test(x.period));
  if (!qs.length) return null;
  const top = qs.reduce((b, x) => (periodKey(x.period!) > periodKey(b.period!) ? x : b), qs[0]).period!;
  const same = items.filter((x) => x.period === top);
  const dates = same.filter((x) => x.kind === "interim").map((x) => x.date).filter((d): d is string => !!d).sort();
  return { period: top, date: dates[0] ?? null, items: same };
}
/** A gap: news says results came out for a quarter the filings list does not have yet (null when there is none). */
export function resultsGap(items: FilingLite[], news: { headline: string; published_at: string | null }[]): { period: string; date: string } | null {
  const have = new Set(items.filter((x) => x.category === "earnings").map((x) => x.period));
  const last = latestResults(items);
  const hits = news.filter((n) => n.published_at && /\b(Q[1-4]|quarterly)\b[^|]*\bresults?\b|\bresults?\b[^|]*\bQ[1-4]\b/i.test(n.headline))
    .map((n) => n.published_at!.slice(0, 10)).sort();
  for (let i = hits.length - 1; i >= 0; i--) {
    const p = quarterBefore(hits[i]);
    if (!have.has(p) && (!last || periodKey(p) > periodKey(last.period))) return { period: p, date: hits.filter((h) => quarterBefore(h) === p)[0] };
  }
  return null;
}

// ── Financials ────────────────────────────────────────────────────────────────────────────────────────────────────
/** Compound annual growth over `years`, from a series newest first. null when either end is missing or not positive. */
export function cagr(newestFirst: (number | null)[], years: number): number | null {
  const a = newestFirst[0], b = newestFirst[years];
  if (a == null || b == null || a <= 0 || b <= 0) return null;
  return (Math.pow(a / b, 1 / years) - 1) * 100;
}
/** Year on year: % for money lines, points for % lines. */
export function yoy(newestFirst: (number | null)[], unit: string): { v: number; pts: boolean } | null {
  const a = newestFirst[0], b = newestFirst[1];
  if (a == null || b == null) return null;
  if (unit === "%") return { v: a - b, pts: true };
  if (b === 0) return null;
  return { v: ((a - b) / Math.abs(b)) * 100, pts: false };
}
/** Interest cover: (profit before tax + interest) ÷ interest. */
export const interestCover = (pbt: number | null, interest: number | null) => (pbt == null || !interest ? null : (pbt + interest) / interest);
export interface Step { label: string; value: number; kind: "total" | "up" | "down"; pctOfRevenue: number | null }
/** From operating profit to net profit for one year. Tax = PBT − net profit (worked out, not read). */
export function waterfall(v: { revenue: number | null; op: number; other: number; interest: number; dep: number; pbt: number; net: number }): Step[] {
  const pct = (x: number) => (v.revenue ? (Math.abs(x) / v.revenue) * 100 : null);
  const tax = v.pbt - v.net;
  return [
    { label: "Operating profit", value: v.op, kind: "total", pctOfRevenue: pct(v.op) },
    { label: "Other income", value: v.other, kind: v.other >= 0 ? "up" : "down", pctOfRevenue: pct(v.other) },
    { label: "Interest", value: -v.interest, kind: "down", pctOfRevenue: pct(v.interest) },
    { label: "Depreciation", value: -v.dep, kind: "down", pctOfRevenue: pct(v.dep) },
    { label: "Profit before tax", value: v.pbt, kind: "total", pctOfRevenue: pct(v.pbt) },
    { label: "Tax", value: -tax, kind: "down", pctOfRevenue: pct(tax) },
    { label: "Net profit", value: v.net, kind: "total", pctOfRevenue: pct(v.net) },
  ];
}
/** The steps should add up: operating profit + other income − interest − depreciation = PBT (Screener rounds, so allow 0.5%). */
export const waterfallGap = (s: Step[]) => s[0].value + s[1].value + s[2].value + s[3].value - s[4].value;

// ── Options ───────────────────────────────────────────────────────────────────────────────────────────────────────
const MON: Record<string, number> = { Jan: 0, Feb: 1, Mar: 2, Apr: 3, May: 4, Jun: 5, Jul: 6, Aug: 7, Sep: 8, Oct: 9, Nov: 10, Dec: 11 };
/** NSE's "29-Dec-2026" (and "08-Dec-2026 15:45:00") as a UTC date. */
export const nseDate = (s: string) => { const [d, m, y] = s.slice(0, 11).split("-"); return Date.UTC(Number(y), MON[m] ?? 0, Number(d)); };
export const daysLeft = (expiry: string, asOf: string) => Math.max(0, Math.round((nseDate(expiry) - nseDate(asOf)) / dayMs));
/** ±1 standard deviation to expiry from ATM IV: spot × IV × √(days ÷ 365). A convention, not a forecast. */
export const sigmaMove = (spot: number, ivPct: number, days: number) => spot * (ivPct / 100) * Math.sqrt(days / 365);
export interface ChainRow { strike: number; ce: { oi: number; chg_oi: number; volume: number; iv: number | null } | null; pe: { oi: number; chg_oi: number; volume: number; iv: number | null } | null }
export function largestOi(rows: ChainRow[], side: "ce" | "pe", n = 3) {
  return rows.filter((r) => r[side]).map((r) => ({ strike: r.strike, oi: r[side]!.oi })).sort((a, b) => b.oi - a.oi).slice(0, n);
}
export function biggestChange(rows: ChainRow[], n = 7) {
  return rows.flatMap((r) => (["ce", "pe"] as const).filter((s) => r[s]).map((s) => ({ strike: r.strike, side: s, chg: r[s]!.chg_oi })))
    .sort((a, b) => Math.abs(b.chg) - Math.abs(a.chg)).slice(0, n);
}
/** Strikes whose IV rests on very little trading (under 25 contracts): the smile flags them. */
export const thinStrikes = (rows: ChainRow[], below = 25) =>
  rows.flatMap((r) => (["ce", "pe"] as const).filter((s) => r[s] && r[s]!.iv && r[s]!.volume < below).map((s) => ({ strike: r.strike, side: s, volume: r[s]!.volume })));

// ── Research › History ────────────────────────────────────────────────────────────────────────────────────────────
/** Month-end stages folded into runs, newest first: {stage, from, to, months}. */
export function stageRuns(rows: { month: string; stage: number | null }[]) {
  const out: { stage: number | null; from: string; to: string; months: number }[] = [];
  for (const r of rows) {
    const last = out[out.length - 1];
    if (last && last.stage === r.stage) { last.to = r.month; last.months++; } else out.push({ stage: r.stage, from: r.month, to: r.month, months: 1 });
  }
  return out.reverse();
}
/** Percentile of the latest value inside a series (0–100). */
export const percentile = (xs: number[], v: number) => (xs.length ? (xs.filter((x) => x <= v).length / xs.length) * 100 : null);

// ── Volatility ────────────────────────────────────────────────────────────────────────────────────────────────────
/** Historical volatility over `n` days at each close: the standard deviation of daily log returns × √252, in % (252 trading
 *  days in a year, as the backend's volatility screen and the F&O pages have it). null until there are `n` returns. */
export function hvSeries(closes: number[], n = 20): (number | null)[] {
  const r = closes.map((c, i) => (i ? Math.log(c / closes[i - 1]) : NaN));
  return closes.map((_, i) => {
    if (i < n) return null;
    const w = r.slice(i - n + 1, i + 1), m = w.reduce((s, x) => s + x, 0) / n;
    return Math.sqrt(w.reduce((s, x) => s + (x - m) ** 2, 0) / n) * Math.sqrt(252) * 100;
  });
}
