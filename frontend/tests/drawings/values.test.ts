// U4–U19: values every tool shows, against hand calculations on the fixture candles.
import assert from "node:assert/strict";
import { test } from "node:test";
import { measure } from "../../src/pages/technical/chart/drawings/measure";
import { decorate } from "../../src/pages/technical/chart/drawings/settings";
import { dragPoints } from "../../src/pages/technical/chart/drawings/interaction";
import { TOOLS, profileRows, regression } from "../../src/pages/technical/chart/drawings/tools";
import { DAY, candles, drawingOf, env, mapper, recordingCtx, round, segmentsOf, tAt, xyOf } from "./fixtures";

const near = (a: number, b: number, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} ≠ ${b}`);
/** Prices of the horizontal lines a tool drew (y → price through the mapper). */
function levelPrices(kind: string, pts: { t: number; p: number }[], text?: string | null): number[] {
  const d = drawingOf(kind, pts, text === undefined ? {} : { text }), { ctx, ops } = recordingCtx();
  TOOLS[kind].render(ctx, d, env(), xyOf(d));
  const ys = segmentsOf(ops).filter(([, y1, , y2]) => Math.abs(y1 - y2) < 1e-9).map(([, y]) => y);
  return [...new Set(ys.map((y) => round(mapper.fromY(y)!, 6)))].sort((a, b) => a - b);
}

test("U4: Fib retracement level prices between 100 and 200", () => {
  const got = levelPrices("fib_retracement", [{ t: tAt(10), p: 100 }, { t: tAt(20), p: 200 }]);
  assert.deepEqual(got, [100, 121.4, 138.2, 150, 161.8, 176.4, 200]);
});

test("U5: trend-based Fib extension from 100 → 200, corrected to 150", () => {
  const got = levelPrices("fib_extension", [{ t: tAt(10), p: 100 }, { t: tAt(20), p: 200 }, { t: tAt(30), p: 150 }]);
  for (const want of [150, 211.8, 250, 277.2, 311.8, 350, 411.8]) assert.ok(got.some((g) => Math.abs(g - want) < 1e-6), `missing ${want} in ${got}`);
});

test("U6: levels typed in the text box: numbers kept, junk ignored, empty means the defaults", () => {
  const zone = (text: string) => {
    const d = drawingOf("fib_time_zone", [{ t: tAt(10), p: 150 }, { t: tAt(12), p: 150 }], { text }), { ctx, ops } = recordingCtx();
    TOOLS.fib_time_zone.render(ctx, d, env(), xyOf(d));
    return { drawn: segmentsOf(ops).filter(([x1, , x2]) => x1 === x2).length, hit: TOOLS.fib_time_zone.geom(d, env(), xyOf(d)).segs.length };
  };
  assert.equal(zone("0, 0.5,x,1.618").drawn, 3);
  // a new drawing's text holds the default list: 0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89 (all within the view)
  assert.equal(zone(TOOLS.fib_time_zone.text!).drawn, 11);
  // F5 (fixed in D3): an emptied box (and the null the server then stores) means the defaults again
  assert.equal(zone("").drawn, 11);
  assert.equal(zone(null as unknown as string).drawn, 11);
  // F4 (fixed in D3): hit-testing follows the typed levels
  assert.equal(zone("0, 0.5,x,1.618").hit, 3);
});

test("U7: regression equals closed-form least squares on the closes", () => {
  const r = regression(candles, tAt(10), tAt(60))!;
  const ys = candles.slice(10, 61).map((c) => c.c), n = ys.length, xs = ys.map((_, i) => i);
  const mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
  const slope = xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0) / xs.reduce((s, x) => s + (x - mx) ** 2, 0);
  const icpt = my - slope * mx, sd = Math.sqrt(ys.reduce((s, y, i) => s + (y - (icpt + slope * xs[i])) ** 2, 0) / n);
  near(r.start.p, icpt, 1e-9); near(r.end.p, icpt + slope * (n - 1), 1e-9); near(r.sd, sd, 1e-9);
  assert.equal(r.start.t, tAt(10)); assert.equal(r.end.t, tAt(60));
  assert.equal(regression(candles, tAt(10), tAt(10)), null);
});

test("U8: info line shows every stat by default (D4: the shared line stats)", () => {
  const d = drawingOf("info_line", [{ t: tAt(10), p: 100 }, { t: tAt(20), p: 150 }]), { ctx, texts } = recordingCtx();
  TOOLS.info_line.render(ctx, d, env(), xyOf(d));
  decorate(ctx, d, xyOf(d), env(), false);
  for (const t of ["+50.00 (+50.00%)", "+1,000 ticks", "10 bars", "25 Nov 2023 → 5 Dec 2023", "10 days", "45.0°"]) assert.ok(texts.includes(t), `${t} in ${texts.join(" | ")}`);
});

test("U9: measure over candles 20–40", () => {
  const m = measure(candles, { t: tAt(20), p: 120 }, { t: tAt(40), p: 150 });
  near(m.priceChange, 30); near(m.pct, 25);
  near(m.closeChange!, 20); near(m.closePct!, (20 / 120.5) * 100);
  assert.equal(m.bars, 20); assert.equal(m.sessions, 21);
  near(m.high!, 142); near(m.low!, 118);
  near(m.drawdownPct!, (118 / 122 - 1) * 100); near(m.recoveryPct!, (142 / 118 - 1) * 100);
});

test("U10: parallel channel: the second line is the first shifted by the third point's offset", () => {
  const d = drawingOf("channel", [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 140 }, { t: tAt(20), p: 150 }]);
  const g = TOOLS.channel.geom(d, env(), xyOf(d));
  const [x1, y1, x2, y2] = g.segs[1], off = 150 - 120;             // the line is at 120 on candle 20
  assert.equal(x1, mapper.toX(tAt(10))); assert.equal(x2, mapper.toX(tAt(30)));
  near(mapper.fromY(y1)!, 100 + off); near(mapper.fromY(y2)!, 140 + off);
});

test("U11: pitchfork origins, as TradingView draws them (D0 V1, V2)", () => {
  const pts = [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 200 }, { t: tAt(50), p: 150 }];
  const origin = (k: string) => { const d = drawingOf(k, pts); const s = TOOLS[k].geom(d, env(), xyOf(d)).segs[0]; return [round(s[0]), round(mapper.fromY(s[1])!)]; };
  assert.deepEqual(origin("pitchfork"), [100, 100]);                    // A
  assert.deepEqual(origin("schiff_pitchfork"), [100, 150]);             // A's time, half A–B in price (matches TradingView)
  assert.deepEqual(origin("modified_schiff_pitchfork"), [200, 150]);    // mid(A, B) (matches TradingView)
  assert.deepEqual(origin("inside_pitchfork"), [400, 175]);             // the median starts at mid(B, C) (D3)
  // and runs parallel to mid(A, B) → C: here (200, 150) → (500, 150), so the median is level at 175
  const d = drawingOf("inside_pitchfork", pts), s = TOOLS.inside_pitchfork.geom(d, env(), xyOf(d)).segs[0];
  assert.ok(Math.abs(s[1] - s[3]) < 1e-9, "the inside median runs parallel to mid(A, B) → C");
});

test("U12: Gann fan: 1x1 runs through the second point; 2x1 and 1x2 double and halve its slope", () => {
  const d = drawingOf("gann_fan", [{ t: tAt(10), p: 100 }, { t: tAt(20), p: 150 }]), P = xyOf(d);
  const segs = TOOLS.gann_fan.geom(d, env(), P).segs, slope = (s: number[]) => (s[3] - s[1]) / (s[2] - s[0]);
  const base = (P[1][1] - P[0][1]) / (P[1][0] - P[0][0]);
  const slopes = segs.map(slope);
  assert.equal(segs.length, 9);
  for (const k of [1 / 8, 1 / 4, 1 / 3, 1 / 2, 1, 2, 3, 4, 8]) assert.ok(slopes.some((s) => Math.abs(s - base * k) < 1e-9), `no ray at ${k}×`);
});

test("U13: harmonic ratio labels as TradingView prints them (XABCD; Cypher fixed in D3)", () => {
  const pts = [100, 160, 130, 175, 135].map((p, i) => ({ t: tAt(10 + 10 * i), p }));
  const labels = (k: string) => { const d = drawingOf(k, pts), { ctx, texts } = recordingCtx(); TOOLS[k].render(ctx, d, env(), xyOf(d)); return texts; };
  const x = labels("xabcd");
  for (const v of ["0.500", "1.500", "0.889", "0.417"]) assert.ok(x.includes(v), `XABCD ${v} in ${x}`);   // AB/XA, BC/AB, CD/BC, AD/XA
  const c = labels("cypher");
  for (const v of ["0.500", "1.250", "0.889", "0.533"]) assert.ok(c.includes(v), `Cypher ${v} in ${c}`);   // AB/XA, XC/XA, CD/BC, CD/XC
});

test("U14: cyclic lines repeat at the first interval, starting at the first point", () => {
  const d = drawingOf("cyclic_lines", [{ t: tAt(10), p: 150 }, { t: tAt(25), p: 150 }]);
  const xs = TOOLS.cyclic_lines.geom(d, env(), xyOf(d)).segs.map((s) => s[0]);
  assert.equal(xs[0], mapper.toX(tAt(10)));
  for (let i = 1; i < xs.length; i++) near(xs[i] - xs[i - 1], 150);
});

test("a position's width handle moves the right edge; target and stop move in price only", () => {
  const orig = [{ t: tAt(50), p: 100 }, { t: tAt(60), p: 103 }, { t: tAt(60), p: 98 }, { t: tAt(60), p: 100 }];
  const w = dragPoints(mapper, "long_position", orig, 3, 0, 0, { t: tAt(80), p: 120 });
  assert.deepEqual(w.map((p) => p.t), [tAt(50), tAt(80), tAt(80), tAt(80)]); assert.equal(w[3].p, 100);
  const tg = dragPoints(mapper, "long_position", orig, 1, 0, 0, { t: tAt(90), p: 106 });
  assert.deepEqual(tg[1], { t: tAt(60), p: 106 });
  const en = dragPoints(mapper, "long_position", orig, 0, 0, 0, { t: tAt(45), p: 101 });
  assert.deepEqual([en[0], en[3]], [{ t: tAt(45), p: 101 }, { t: tAt(60), p: 101 }]);
});

test("U15: long and short positions place target and stop from the entry", () => {
  const long = TOOLS.long_position.build!([{ t: tAt(50), p: 100 }], { candles });
  assert.deepEqual(long.map((p) => [p.t, round(p.p, 6)]), [[tAt(50), 100], [tAt(60), 103], [tAt(60), 98], [tAt(60), 100]]);   // 1:1.5 (user default); width handle
  const short = TOOLS.short_position.build!([{ t: tAt(50), p: 100 }], { candles });
  assert.deepEqual(short.map((p) => [p.t, round(p.p, 6)]), [[tAt(50), 100], [tAt(60), 97], [tAt(60), 102], [tAt(60), 100]]);
  const sized = TOOLS.long_position.build!([{ t: tAt(50), p: 100 }], { candles, screen: { pricePerPx: 0.1, W: 1000, H: 500, barsPerPx: 0.1 } });
  assert.deepEqual(sized.map((p) => round(p.p, 6)), [100, 112, 92, 100]);                                    // stop 80 px (the minimum); target 1.5×
  assert.equal(sized[1].t, tAt(50 + 11));                                                                // 110 px of bars
  const d = drawingOf("long_position", long), { ctx, texts } = recordingCtx();
  TOOLS.long_position.render(ctx, d, env(), xyOf(d));
  assert.ok(texts.some((t) => t === "Risk/reward ratio: 1.5"), texts.join(" | "));
});

test("U16: anchored VWAP equals Σ(hlc3 × volume) ÷ Σvolume from the anchor", () => {
  const d = drawingOf("anchored_vwap", [{ t: tAt(50), p: 150 }]);
  const pts = TOOLS.anchored_vwap.geom(d, env(), xyOf(d)).segs;
  const lastY = pts[pts.length - 1][3];
  const from = candles.slice(50), pv = from.reduce((s, c) => s + ((c.h + c.l + c.c) / 3) * (c.v ?? 0), 0), vv = from.reduce((s, c) => s + (c.v ?? 0), 0);
  near(mapper.fromY(lastY)!, pv / vv, 1e-6);
});

test("U17: volume profile rows hold all the volume; POC is the largest row; value area ≥ 70%", () => {
  const pr = profileRows(env(), tAt(0), tAt(99))!;
  const total = candles.slice(0, 100).reduce((s, c) => s + (c.v ?? 0), 0);
  near(pr.vol.reduce((a, b) => a + b, 0), total, 1e-6);
  assert.equal(pr.vol.length, 24);
  assert.equal(pr.vol[pr.poc], Math.max(...pr.vol));
  const va = pr.vol.slice(pr.dn, pr.up + 1).reduce((a, b) => a + b, 0);
  assert.ok(va >= 0.7 * total);
});

test("U18: bars pattern copies one candle per source candle, the first opening at the third point", () => {
  const d = drawingOf("bars_pattern", [{ t: tAt(10), p: 0 }, { t: tAt(19), p: 0 }, { t: tAt(200), p: 500 }]), { ctx, ops } = recordingCtx();
  TOOLS.bars_pattern.render(ctx, d, env(), xyOf(d));
  const bodies = ops.filter((o) => o.op === "fillRect");
  assert.equal(bodies.length, 10);
  const first = bodies[0].args as number[];                  // x, y (top of body), w, h; the first candle opens at 500
  const top = mapper.fromY(first[1])!, bottom = mapper.fromY(first[1] + first[3])!;
  near(Math.min(top, bottom), 500, 1e-6);
  assert.equal(DAY, 86400);
});

test("U19: a polyline is closed only when finished on its first point (older ones, without the flag, stay closed)", () => {
  const legacy = drawingOf("polyline"), P = xyOf(legacy);
  const lastOf = (d: typeof legacy) => { const g = TOOLS.polyline.geom(d, env(), P).segs; return g[g.length - 1]; };
  assert.deepEqual([lastOf(legacy)[2], lastOf(legacy)[3]], P[0]);
  const open = { ...legacy, style: { ...legacy.style, closed: false } };
  assert.deepEqual([lastOf(open)[2], lastOf(open)[3]], P[P.length - 1]);
  assert.deepEqual([lastOf({ ...legacy, style: { ...legacy.style, closed: true } })[2], lastOf({ ...legacy, style: { ...legacy.style, closed: true } })[3]], P[0]);
});
