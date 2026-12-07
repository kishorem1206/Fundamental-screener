// U22 coordinates, U23 magnet, U24 drag rules, U25 what shows on a timeframe.
import assert from "node:assert/strict";
import { test } from "node:test";
import { distToSegment } from "../../src/pages/technical/chart/drawings/geometry";
import { dragPoints, inScope, onTimeframe, pickable, snapPoint, visibleDrawings } from "../../src/pages/technical/chart/drawings/interaction";
import { DAY, N, candles, drawingOf, mapper, tAt } from "./fixtures";

test("U22: candle time ↔ x round-trips exactly; between candles interpolates; beyond the data extrapolates", () => {
  for (const i of [0, 1, 150, N - 1]) { const x = mapper.toX(tAt(i))!; assert.equal(x, i * 10); assert.equal(mapper.fromX(x), tAt(i)); }
  assert.equal(mapper.fromX(-30), tAt(0) - 3 * DAY);
  // F1 (fixed 7 Dec 2026): a time between two candles lands between them, not at x = 0 (the library's answer for a
  // fractional index): a 1D drawing seen on 1W, a 5-minute one on 1H, a computed level
  assert.equal(mapper.toX(tAt(10) + DAY / 2), 105);
  assert.equal(mapper.toX(tAt(10) + DAY / 4), 102.5);
  assert.equal(mapper.toX(tAt(N - 1) + 2.5 * DAY), (N - 1 + 2.5) * 10);   // between future bars
  assert.equal(mapper.toX(tAt(0) - 1.5 * DAY), -15);                       // between bars before the first candle
  assert.equal(mapper.toX(tAt(N - 1) + 5 * DAY), (N - 1 + 5) * 10);     // future: one bar per day past the last candle
  assert.equal(mapper.toX(tAt(0) - 3 * DAY), -30);                       // before the first candle
  assert.equal(mapper.fromX(-30), tAt(0) - 3 * DAY);
  assert.equal(mapper.fromX(104), tAt(10));                                // a click near a candle is that candle
  assert.equal(mapper.fromX(106), tAt(11));                                // past half a bar: the next one
});

test("U22: price ↔ y round-trips", () => {
  for (const p of [0, 99.5, 250, 1234.25]) assert.equal(mapper.fromY(mapper.toY(p)!), p);
});

test("U22: snap goes to the nearest candle inside the data and leaves times beyond it alone", () => {
  assert.equal(mapper.snap(tAt(10) + 0.4 * DAY), tAt(10));
  assert.equal(mapper.snap(tAt(10) + 0.6 * DAY), tAt(11));
  assert.equal(mapper.snap(tAt(N - 1) + 2.3 * DAY), tAt(N - 1) + 2.3 * DAY);
});

test("U22: distance to a segment", () => {
  assert.equal(distToSegment(5, 3, 0, 0, 10, 0), 3);
  assert.equal(distToSegment(-4, 3, 0, 0, 10, 0), 5);       // past the end: distance to the end point
  assert.equal(distToSegment(3, 4, 0, 0, 0, 0), 5);         // a zero-length segment
});

// candle 100: open 200, high 202, low 198, close 200.5 → y = 600, 596, 604, 599
const X100 = 1000;
test("U23: magnet off keeps the raw price; the time still snaps to the candle", () => {
  assert.deepEqual(snapPoint(mapper, X100 + 3, 590, { magnet: "off", snapIndicators: false }, candles, () => []), { t: tAt(100), p: 205 });
});

test("U23: weak magnet snaps within 14 px only", () => {
  const weak = { magnet: "weak" as const, snapIndicators: false };
  assert.deepEqual(snapPoint(mapper, X100, 590, weak, candles, () => []), { t: tAt(100), p: 202 });     // 6 px from the high
  assert.deepEqual(snapPoint(mapper, X100, 560, weak, candles, () => []), { t: tAt(100), p: 220 });     // 36 px: stays
});

test("U23: strong magnet always takes the nearest of open, high, low, close", () => {
  assert.deepEqual(snapPoint(mapper, X100, 560, { magnet: "strong", snapIndicators: false }, candles, () => []), { t: tAt(100), p: 202 });
  assert.deepEqual(snapPoint(mapper, X100, 640, { magnet: "strong", snapIndicators: false }, candles, () => []), { t: tAt(100), p: 198 });
});

test("U23: snap to indicators adds indicator values to the candidates", () => {
  const lines = (t: number) => (t === tAt(100) ? [215] : []);
  assert.deepEqual(snapPoint(mapper, X100, 575, { magnet: "weak", snapIndicators: true }, candles, lines), { t: tAt(100), p: 215 });
  assert.deepEqual(snapPoint(mapper, X100, 575, { magnet: "weak", snapIndicators: false }, candles, lines), { t: tAt(100), p: 212.5 });
});

test("U23: no mapper, no point", () => {
  assert.equal(snapPoint(null, 0, 0, { magnet: "off", snapIndicators: false }, candles, () => []), null);
});

test("U24: moving a whole drawing shifts every point by the same time and price", () => {
  const orig = [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 140 }];
  assert.deepEqual(dragPoints(mapper, "trendline", orig, null, 20, -10, null), [{ t: tAt(12), p: 105 }, { t: tAt(32), p: 145 }]);
  assert.deepEqual(dragPoints(mapper, "hline", [{ t: tAt(10), p: 100 }], null, 20, -10, null), [{ t: tAt(10), p: 105 }]);   // keeps its time
  assert.deepEqual(dragPoints(mapper, "vline", [{ t: tAt(10), p: 100 }], null, 20, -10, null), [{ t: tAt(12), p: 100 }]);   // keeps its price
});

test("U24: dragging a handle moves that point only (horizontal line keeps its time, vertical line its price)", () => {
  const orig = [{ t: tAt(10), p: 100 }, { t: tAt(30), p: 140 }], to = { t: tAt(40), p: 160 };
  assert.deepEqual(dragPoints(mapper, "trendline", orig, 1, 0, 0, to), [orig[0], to]);
  assert.deepEqual(dragPoints(mapper, "hline", [{ t: tAt(10), p: 100 }], 0, 0, 0, to), [{ t: tAt(10), p: 160 }]);
  assert.deepEqual(dragPoints(mapper, "vline", [{ t: tAt(10), p: 100 }], 0, 0, 0, to), [{ t: tAt(40), p: 100 }]);
  assert.deepEqual(dragPoints(mapper, "horizontal_ray", [{ t: tAt(10), p: 100 }], 0, 0, 0, to), [to]);   // as today: the ray's start moves freely
});

test("U25: timeframe scope, replay cut-off, hidden and hide flags", () => {
  const all = drawingOf("trendline", undefined, { id: "all" });
  const day = drawingOf("trendline", undefined, { id: "1d", tf_scope: "1D" });
  const week = drawingOf("trendline", undefined, { id: "1w", tf_scope: "1W" });
  const old15 = drawingOf("trendline", undefined, { id: "15", tf_scope: "15M" });   // an old-style timeframe name
  const late = drawingOf("trendline", [{ t: tAt(250), p: 1 }, { t: tAt(260), p: 2 }], { id: "late" });
  const hidden = drawingOf("trendline", undefined, { id: "hidden", style: { color: "#000", hidden: true } });
  const pos = drawingOf("long_position", undefined, { id: "pos" });
  const ids = (ds: { id: string }[]) => ds.map((d) => d.id);
  assert.deepEqual(ids(inScope([all, day, week, late], "1D", null)), ["all", "1d", "late"]);
  assert.deepEqual(ids(inScope([all, day, week, late], "1W", null)), ["all", "1w", "late"]);
  assert.ok(onTimeframe(old15, "15m"));
  assert.deepEqual(ids(inScope([all, late], "1D", tAt(100))), ["all"]);          // replay hides drawings that start later
  assert.deepEqual(ids(pickable([all, hidden], "1D")), ["all"]);
  const flags = { hideAll: false, hideDrawings: false, hidePositions: false };
  assert.deepEqual(ids(visibleDrawings([all, pos], flags, ["long_position", "short_position"])), ["all", "pos"]);
  assert.deepEqual(ids(visibleDrawings([all, pos], { ...flags, hidePositions: true }, ["long_position", "short_position"])), ["all"]);
  assert.deepEqual(visibleDrawings([all, pos], { ...flags, hideDrawings: true }, []), []);
  assert.deepEqual(visibleDrawings([all, pos], { ...flags, hideAll: true }, []), []);
});
