// D7: the numbers behind the regression trend, the long/short position, the forecast and the bars pattern, kept pure so
// they can be tested. TradingView's defaults are from D0 (docs/development/D0_TRADINGVIEW_VERIFICATION.md V13, V16).
// The position figures are theoretical: worked out from the drawing alone, never from a broker or holdings, and never
// an order.
import type { ChartCandle } from "../chartApi";

export type Source = "close" | "open" | "high" | "low" | "hl2" | "hlc3" | "ohlc4";
export const SOURCES: Source[] = ["close", "open", "high", "low", "hl2", "hlc3", "ohlc4"];
export const sourceOf = (c: ChartCandle, s: Source = "close") =>
  s === "open" ? c.o : s === "high" ? c.h : s === "low" ? c.l : s === "hl2" ? (c.h + c.l) / 2 : s === "hlc3" ? (c.h + c.l + c.c) / 3 : s === "ohlc4" ? (c.o + c.h + c.l + c.c) / 4 : c.c;

export interface Regression { start: { t: number; p: number }; end: { t: number; p: number }; sd: number; slope: number; r: number; n: number }
/** Least-squares line through the source values of the candles between two times; standard deviation of the residuals
 *  (population) and Pearson's R between bar number and value. */
export function regressionOf(cands: ChartCandle[], t0: number, t1: number, source: Source = "close"): Regression | null {
  const pts = cands.filter((c) => c.t >= Math.min(t0, t1) && c.t <= Math.max(t0, t1));
  if (pts.length < 2) return null;
  const n = pts.length, ys = pts.map((c) => sourceOf(c, source));
  const mx = (n - 1) / 2, my = ys.reduce((a, b) => a + b) / n;
  let sxy = 0, sxx = 0, syy = 0;
  ys.forEach((y, i) => { sxy += (i - mx) * (y - my); sxx += (i - mx) ** 2; syy += (y - my) ** 2; });
  const slope = sxy / sxx, icpt = my - slope * mx;
  const sd = Math.sqrt(ys.reduce((s, y, i) => s + (y - (icpt + slope * i)) ** 2, 0) / n);
  return { start: { t: pts[0].t, p: icpt }, end: { t: pts[n - 1].t, p: icpt + slope * (n - 1) }, sd, slope, r: syy === 0 ? 0 : sxy / Math.sqrt(sxx * syy), n };
}

// ── positions ────────────────────────────────────────────────────────────────────────────────────────────────────
export const TICK = 0.05;                     // NSE's price step for equities
export interface PositionInputs { accountSize: number; lotSize: number; risk: number; riskMode: "%" | "amount" }
export const POSITION_DEFAULTS: PositionInputs = { accountSize: 1000, lotSize: 1, risk: 25, riskMode: "%" };
export interface PositionStats {
  riskAmount: number; qty: number;
  target: { price: number; pct: number; ticks: number; amount: number };
  stop: { price: number; pct: number; ticks: number; amount: number };
  rr: number | null;
  status: "open" | "target" | "stop" | "both";        // what the candles after the entry reached first
  pnl: number;                                        // closed P&L at the level reached, else open P&L at the last close
}
/** The theoretical position: quantity from the risk (whole lots, rounded down), amounts, and the P&L the candles give. */
export function positionStats(dir: 1 | -1, entry: { t: number; p: number }, target: number, stop: number, endT: number, cands: ChartCandle[], inp: Partial<PositionInputs> = {}): PositionStats {
  const i = { ...POSITION_DEFAULTS, ...inp };
  const riskAmount = i.riskMode === "%" ? (i.accountSize * i.risk) / 100 : i.risk;
  const perShare = Math.abs(entry.p - stop), lot = i.lotSize > 0 ? i.lotSize : 1;
  const qty = perShare > 0 ? Math.floor(riskAmount / perShare / lot + 1e-9) * lot : 0;
  const leg = (p: number) => ({ price: p, pct: ((p - entry.p) / entry.p) * 100, ticks: Math.round(Math.abs(p - entry.p) / TICK), amount: qty * Math.abs(p - entry.p) });
  const reward = (target - entry.p) * dir, risk = (entry.p - stop) * dir;
  let status: PositionStats["status"] = "open", last: number | null = null;
  for (const c of cands) {
    if (c.t <= entry.t || c.t > endT) continue;
    const hitT = dir > 0 ? c.h >= target : c.l <= target, hitS = dir > 0 ? c.l <= stop : c.h >= stop;
    if (hitT && hitS) { status = "both"; break; }
    if (hitT) { status = "target"; break; }
    if (hitS) { status = "stop"; break; }
    last = c.c;
  }
  const pnl = status === "target" ? qty * reward : status === "stop" || status === "both" ? -qty * risk : last === null ? 0 : qty * (last - entry.p) * dir;
  return { riskAmount, qty, target: leg(target), stop: leg(stop), rr: risk > 0 ? reward / risk : null, status, pnl };
}

// ── forecast ─────────────────────────────────────────────────────────────────────────────────────────────────────
/** TradingView's forecast: success once price reaches the target by the target time, failure once that time has passed
 *  without it, otherwise still running. */
export function forecastStatus(a: { t: number; p: number }, b: { t: number; p: number }, cands: ChartCandle[]): "success" | "failure" | "running" {
  const up = b.p >= a.p;
  for (const c of cands) {
    if (c.t <= a.t) continue;
    if (c.t > b.t) return "failure";
    if (up ? c.h >= b.p : c.l <= b.p) return "success";
  }
  return "running";
}

// ── bars pattern ─────────────────────────────────────────────────────────────────────────────────────────────────
export type BarsMode = "candles" | "hl_bars" | "oc_bars" | "line_close" | "line_open" | "line_high" | "line_low" | "line_hl2";
export const BARS_MODES: [BarsMode, string][] = [["candles", "Candles"], ["hl_bars", "HL bars"], ["oc_bars", "OC bars"], ["line_close", "Line – close"],
  ["line_open", "Line – open"], ["line_high", "Line – high"], ["line_low", "Line – low"], ["line_hl2", "Line – HL/2"]];
export interface OHLC { o: number; h: number; l: number; c: number }
/** The copied bars, moved so the first opens at `at`; mirrored turns them upside down around that open, flipped
 *  reverses their order. */
export function copyBars(src: OHLC[], at: number, mirrored = false, flipped = false): OHLC[] {
  if (!src.length) return [];
  const seq = flipped ? [...src].reverse().map((k) => ({ o: k.c, h: k.h, l: k.l, c: k.o })) : src;
  const base = seq[0].o, f = (p: number) => (mirrored ? at - (p - base) : at + (p - base));
  return seq.map((k) => { const o = f(k.o), c = f(k.c), h = f(k.h), l = f(k.l); return { o, c, h: Math.max(h, l), l: Math.min(h, l) }; });
}
