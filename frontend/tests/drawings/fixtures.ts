// Shared fixtures for the drawing-engine tests: known candles, a deterministic mapper built by the real makeMapper,
// a recording canvas, and canonical points for every tool.
import type { ChartCandle } from "../../src/pages/technical/chart/chartApi";
import { makeMapper, type Mapper, type Pt } from "../../src/pages/technical/chart/drawings/geometry";
import { TOOLS, type Drawing, type Env, type XY } from "../../src/pages/technical/chart/drawings/tools";

export const DAY = 86400;
export const T0 = 1_700_006_400;                 // a UTC midnight
export const N = 300;
export const W = 3000, H = 1000;

/** Candle i: open 100 + i, high +2, low −2, close +0.5, volume 1000 + 10i, one per day. */
export const candles: ChartCandle[] = Array.from({ length: N }, (_, i) => ({
  t: T0 + i * DAY, o: 100 + i, h: 102 + i, l: 98 + i, c: 100.5 + i, v: 1000 + 10 * i, done: true, partial: false, src: "TEST",
}));
export const tAt = (i: number) => T0 + i * DAY;

/** x = 10 px per candle index; y = 1000 − 2 × price. Built through the app's own makeMapper. The time scale behaves
 *  as Lightweight Charts 5.3 does: logicalToCoordinate gives 0 for a non-whole index (`indexToCoordinate`:
 *  `if (!isInteger(index)) return 0`), and coordinateToLogical rounds up to a whole index (`Math.ceil`). */
const fakeChart = { timeScale: () => ({
  logicalToCoordinate: (l: number) => (Number.isInteger(l) ? l * 10 : 0),
  // the library's float index at a candle's centre is i − 0.5 (its coordinate carries a half-bar offset), then rounds up
  coordinateToLogical: (x: number) => Math.ceil(Math.round((x / 10 - 0.5) * 1e6) / 1e6),
}) };
const fakeSeries = { priceToCoordinate: (p: number) => 1000 - 2 * p, coordinateToPrice: (y: number) => (1000 - y) / 2 };
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const mapper: Mapper = makeMapper(fakeChart as any, fakeSeries as any, candles.map((c) => c.t));

export function env(): Env {
  return { m: mapper, W, H, candles, images: new Map(), redraw: () => {},
           xy: (p: Pt) => { const x = mapper.toX(p.t), y = mapper.toY(p.p); return x === null || y === null ? null : [x, y]; } };
}
export const xyOf = (d: Drawing): XY[] => d.points.map((p) => env().xy(p)).filter((q): q is XY => q !== null);

/** A canvas that records every call (and text drawn), so rendering is checked without a browser. */
export function recordingCtx() {
  const ops: { op: string; args: unknown[] }[] = [];
  const texts: string[] = [];
  const target: Record<string, unknown> = {
    measureText: (s: string) => ({ width: String(s).length * 6 }),
    createLinearGradient: () => ({ addColorStop: () => {} }),
    createRadialGradient: () => ({ addColorStop: () => {} }),
    fillText: (s: string, ...rest: unknown[]) => { texts.push(String(s)); ops.push({ op: "fillText", args: [s, ...rest] }); },
    drawImage: () => {},
  };
  const ctx = new Proxy(target, {
    get(t, k: string) {
      if (k in t) return t[k];
      return (...args: unknown[]) => { ops.push({ op: k, args }); };
    },
    set(t, k: string, v) { t[k] = v; return true; },
  });
  return { ctx: ctx as unknown as CanvasRenderingContext2D, ops, texts };
}

/** Straight segments drawn (moveTo → lineTo pairs). */
export function segmentsOf(ops: { op: string; args: unknown[] }[]): [number, number, number, number][] {
  const out: [number, number, number, number][] = [];
  let at: [number, number] | null = null;
  for (const o of ops) {
    if (o.op === "moveTo") at = [o.args[0] as number, o.args[1] as number];
    else if (o.op === "lineTo" && at) { const b: [number, number] = [o.args[0] as number, o.args[1] as number]; out.push([at[0], at[1], b[0], b[1]]); at = b; }
    else if (o.op === "beginPath") at = null;
  }
  return out;
}

/** Canonical (candle index, price) positions; a tool takes as many as it needs. */
const SPOTS: [number, number][] = [[40, 140], [70, 175], [100, 150], [130, 210], [160, 190], [190, 240], [220, 200]];
export function canonicalPoints(kind: string): Pt[] {
  const need = TOOLS[kind].need;
  const n = need === -1 ? 4 : need === 0 ? 6 : need;
  if (need === 0) return Array.from({ length: n }, (_, i) => ({ t: tAt(40 + 10 * i), p: 140 + 7 * i }));
  return SPOTS.slice(0, n).map(([i, p]) => ({ t: tAt(i), p }));
}

export function drawingOf(kind: string, points?: Pt[], extra: Partial<Drawing> = {}): Drawing {
  const tool = TOOLS[kind];
  let pts = points ?? canonicalPoints(kind);
  if (!points && tool.build) pts = tool.build(pts, { candles });
  return { id: `test-${kind}`, stock_id: "NSE:TEST", tf_scope: "all", kind, points: pts, style: { color: "#2962ff", width: 1.5 },
           text: tool.text ?? null, locked: false, version: 1, ...extra };
}

export const round = (x: number, d = 3) => Math.round(x * 10 ** d) / 10 ** d;
