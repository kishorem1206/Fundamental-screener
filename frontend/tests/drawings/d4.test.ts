// D4: line stats, Shift constraints, axis labels.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DrawingsPrimitive } from "../../src/pages/technical/chart/drawings/DrawingsPrimitive";
import { constrain } from "../../src/pages/technical/chart/drawings/interaction";
import { decorate, statKeys, statLines } from "../../src/pages/technical/chart/drawings/settings";
import { candles, drawingOf, env, mapper, recordingCtx, tAt, xyOf } from "./fixtures";

const tl = (style: Record<string, unknown> = {}, id = "t1") => {
  const d = drawingOf("trendline", [{ t: tAt(10), p: 100 }, { t: tAt(20), p: 150 }], { id });
  return { ...d, style: { ...d.style, ...style } };
};

test("a trendline shows the stats chosen, only while selected unless 'always show'", () => {
  const on = { stats: { priceRange: true, pct: true, bars: true } };
  const draw = (style: Record<string, unknown>, selected: string | null) => { const { ctx, texts } = recordingCtx(); decorate(ctx, tl(style), xyOf(tl()), { ...env(), selected }, false); return texts; };
  assert.deepEqual(draw(on, null), []);
  assert.deepEqual(draw(on, "t1"), ["+50.00 (+50.00%)", "10 bars"]);
  assert.deepEqual(draw({ ...on, alwaysStats: true }, null), ["+50.00 (+50.00%)", "10 bars"]);
  assert.deepEqual(draw({}, "t1"), []);                                   // nothing chosen: nothing shown
});

test("trend angle offers TradingView's four stats", () => {
  assert.deepEqual(statKeys("trend_angle"), ["priceRange", "pct", "ticks", "bars"]);
  assert.equal(statKeys("trendline").length, 7);
});

test("stats on an intraday chart give times, and the duration in hours and minutes", () => {
  const five = candles.map((c, i) => ({ ...c, t: tAt(0) + i * 300 }));
  const d = { ...tl({ stats: { dateRange: true, distance: true } }), points: [{ t: five[10].t, p: 100 }, { t: five[22].t, p: 110 }] };
  const lines = statLines(d, [[0, 0], [10, 10]], { ...env(), candles: five });
  assert.deepEqual(lines, ["15 Nov 2023 00:50 → 15 Nov 2023 01:50", "1h 0m"]);
});

test("Shift: a line snaps to 45° steps; a rectangle and an ellipse become square on screen", () => {
  const a = { t: tAt(100), p: 150 };                                     // x 1000, y 700
  const near45 = constrain("trendline", mapper, a, { t: tAt(130), p: 160 });   // 300 px right, 20 px up: snaps level
  assert.ok(Math.abs(mapper.toY(near45.p)! - 700) < 1e-6);
  const diag = constrain("trendline", mapper, a, { t: tAt(130), p: 290 });     // 300 right, 280 up: 45°
  const dx = mapper.toX(diag.t)! - 1000, dy = 700 - mapper.toY(diag.p)!;
  assert.ok(Math.abs(dx - dy) < 1e-6, `${dx} vs ${dy}`);
  const sq = constrain("rect", mapper, a, { t: tAt(120), p: 250 });            // 200 right, 200 up already: stays square
  assert.ok(Math.abs((mapper.toX(sq.t)! - 1000) - (700 - mapper.toY(sq.p)!)) < 1e-6);
  const sq2 = constrain("ellipse", mapper, a, { t: tAt(150), p: 160 });        // 500 right, 20 up: becomes 500 × 500
  assert.ok(Math.abs(700 - mapper.toY(sq2.p)! - 500) < 1e-6);
  assert.deepEqual(constrain("hline", mapper, a, { t: tAt(120), p: 1 }), { t: tAt(120), p: 1 });   // others unchanged
});

test("vertical line and crossline put their date on the time axis; crossline its price on the price axis", () => {
  const prim = new DrawingsPrimitive();
  const v = drawingOf("vline", [{ t: tAt(100), p: 150 }]), c = drawingOf("crossline", [{ t: tAt(120), p: 180 }], { id: "x" });
  const off = { ...drawingOf("vline", [{ t: tAt(130), p: 150 }], { id: "off" }) };
  off.style = { ...off.style, timeLabel: false } as typeof off.style;
  prim.update({ drawings: [v, c, off], mapper, candles });
  const times = prim.timeAxisViews();
  assert.deepEqual(times.map((x) => x.coordinate()), [1000, 1200]);
  assert.equal(times[0].text(), "23 Feb 24");                               // 100 days after 15 Nov 2023 (a leap year)
  const prices = prim.priceAxisViews();
  assert.deepEqual(prices.map((x) => x.coordinate()), [1000 - 2 * 180]);
});
