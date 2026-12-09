// D7: regression inputs and Pearson's R (against NumPy), the theoretical position (quantity, amounts, P&L), the
// forecast's success/failure, and the bars pattern's mirror, flip and modes.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChartCandle } from "../../src/pages/technical/chart/chartApi";
import { copyBars, forecastStatus, positionStats, regressionOf } from "../../src/pages/technical/chart/drawings/forecast";
import { sectionsFor } from "../../src/pages/technical/chart/drawings/settings";
import { TOOLS } from "../../src/pages/technical/chart/drawings/tools";
import { drawingOf, env, recordingCtx, tAt, xyOf } from "./fixtures";

const near = (a: number, b: number, tol = 1e-9) => assert.ok(Math.abs(a - b) <= tol, `${a} vs ${b}`);
const bar = (i: number, c: number, h = c + 1, l = c - 1, o = c): ChartCandle => ({ t: tAt(i), o, h, l, c, v: 1000 } as ChartCandle);

test("regression equals NumPy's polyfit, std and corrcoef", () => {
  const ys = [101.2, 103.5, 102.8, 105.1, 107.4, 106.9, 109.3, 111.0, 110.2, 113.6], cs = ys.map((y, i) => bar(i, y));
  const r = regressionOf(cs, tAt(0), tAt(9))!;
  // np.polyfit(x, y, 1), np.std(residuals), np.corrcoef(x, y)[0, 1]
  near(r.slope, 1.282424242424245, 1e-9); near(r.start.p, 101.32909090909085, 1e-9);
  near(r.sd, 0.8136040284754718, 1e-9); near(r.r, 0.976464015535942, 1e-9);
  const hl2 = regressionOf(cs.map((c) => ({ ...c, h: c.c + 3, l: c.c - 1 })), tAt(0), tAt(9), "hl2")!;
  near(hl2.start.p, 101.32909090909085 + 1, 1e-9);                       // hl2 = close + 1 here
});

test("regression drawing: deviations, one side off, extend right; old drawings unchanged", () => {
  const d0 = drawingOf("regression", [{ t: tAt(10), p: 100 }, { t: tAt(60), p: 100 }]);
  assert.equal(TOOLS.regression.geom(d0, env(), xyOf(d0)).segs.length, 3);
  const d = { ...d0, style: { ...d0.style, useUpper: false, extendRight: true } };
  const segs = TOOLS.regression.geom(d, env(), xyOf(d)).segs;
  assert.equal(segs.length, 2);
  assert.ok(segs.every((s) => Math.abs(s[2] - env().W) < 1e-6 || s[3] <= 1e-6 || Math.abs(s[3] - env().H) < 1e-6), "extended to the edge");
  const { ctx, texts } = recordingCtx(); TOOLS.regression.render(ctx, d0, env(), xyOf(d0));
  assert.ok(texts.some((t) => /^R -?\d\.\d{3}$/.test(t)), texts.join("|"));
  assert.ok(sectionsFor("regression").has("inputs") && sectionsFor("long_position").has("priceLabels"));
});

test("position: quantity from the risk in whole lots, amounts, ticks, risk/reward", () => {
  // account 1,000 at 25% risk = 250; entry 100, stop 98.5 → 1.5 a share → 166 shares
  const p = positionStats(1, { t: tAt(50), p: 100 }, 103, 98.5, tAt(70), []);
  assert.equal(p.riskAmount, 250); assert.equal(p.qty, 166);
  near(p.target.amount, 498); near(p.stop.amount, 249); assert.equal(p.target.ticks, 60); assert.equal(p.stop.ticks, 30);
  near(p.rr!, 2); assert.equal(p.status, "open"); assert.equal(p.pnl, 0);
  assert.equal(positionStats(1, { t: 0, p: 100 }, 103, 98.5, 1, [], { lotSize: 50 }).qty, 150);
  assert.equal(positionStats(1, { t: 0, p: 100 }, 103, 98.5, 1, [], { risk: 3000, riskMode: "amount" }).qty, 2000);
  const short = positionStats(-1, { t: 0, p: 100 }, 97, 101.5, 1, []);
  assert.equal(short.qty, 166); near(short.target.pct, -3);
});

test("position P&L: closed at the level reached first, else open at the last close", () => {
  const e = { t: tAt(0), p: 100 };
  const hitT = positionStats(1, e, 103, 98.5, tAt(5), [bar(1, 101), bar(2, 103.5, 104)]);
  assert.equal(hitT.status, "target"); near(hitT.pnl, 166 * 3);
  const hitS = positionStats(1, e, 103, 98.5, tAt(5), [bar(1, 99, 100, 98)]);
  assert.equal(hitS.status, "stop"); near(hitS.pnl, -166 * 1.5);
  const open = positionStats(1, e, 103, 98.5, tAt(5), [bar(1, 101, 101.5, 100.5), bar(2, 102, 102.5, 101.5)]);
  assert.equal(open.status, "open"); near(open.pnl, 166 * 2);
  const d = drawingOf("long_position", [e, { t: tAt(20), p: 103 }, { t: tAt(20), p: 98.5 }]), { ctx, texts } = recordingCtx();
  TOOLS.long_position.render(ctx, d, env(), xyOf(d));
  assert.ok(texts.some((t) => t === "Target: 103.00 (3.00%) 60, Amount: 498.00"), texts.join("|"));
  assert.ok(texts.includes("Theoretical · not an order"));
});

test("forecast: success, failure, running", () => {
  const a = { t: tAt(0), p: 100 }, b = { t: tAt(3), p: 105 };
  assert.equal(forecastStatus(a, b, [bar(1, 102), bar(2, 105, 106)]), "success");
  assert.equal(forecastStatus(a, b, [bar(1, 102), bar(2, 103), bar(3, 103), bar(4, 110, 111)]), "failure");
  assert.equal(forecastStatus(a, b, [bar(1, 102)]), "running");
});

test("bars pattern: moved to the new open, mirrored and flipped", () => {
  const src = [{ o: 100, h: 104, l: 99, c: 103 }, { o: 103, h: 106, l: 102, c: 105 }];
  assert.deepEqual(copyBars(src, 200), [{ o: 200, h: 204, l: 199, c: 203 }, { o: 203, h: 206, l: 202, c: 205 }]);
  assert.deepEqual(copyBars(src, 200, true), [{ o: 200, h: 201, l: 196, c: 197 }, { o: 197, h: 198, l: 194, c: 195 }]);
  assert.deepEqual(copyBars(src, 200, false, true), [{ o: 200, h: 201, l: 197, c: 198 }, { o: 198, h: 199, l: 194, c: 195 }]);
});
