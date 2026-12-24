// The F&O lessons: each is complete, and its formulas give what the trades really pay. Prices are NIFTY's close of
// 23 Dec 2026 (25,526). The expected figures come from the server's payoff code, which test_analysis_payoff.py checks.
import assert from "node:assert/strict";
import { test } from "node:test";
import { atExpiry, holds, LESSONS, limits, netOf, type Trade } from "../../src/pages/fno/lessons";
import type { Chain } from "../../src/pages/fno/api";
import { fromPlan, PLANS } from "../../src/pages/fno/strategies";

const t = (right: Trade["right"], side: Trade["side"], strike: number, entry: number, lots = 1, expiry = "2026-12-29"): Trade => ({ right, side, strike, entry, lots, expiry, lot_size: 65 });
const CASES: Record<string, { legs: Trade[]; net: number; most: number | null; least: number | null; evens: number[] }> = {
  long_calls: { legs: [t("CE", "BUY", 25500, 133.8)], net: 8697, most: null, least: -8697, evens: [25633.8] },
  short_puts: { legs: [t("PE", "SELL", 25500, 130.7)], net: -8495.5, most: 8495.5, least: -1649004.5, evens: [25369.3] },
  long_call_spread: { legs: [t("CE", "BUY", 25500, 133.8), t("CE", "SELL", 25800, 32.1)], net: 6610.5, most: 12889.5, least: -6610.5, evens: [25601.7] },
  short_put_spread: { legs: [t("PE", "BUY", 25100, 24.15), t("PE", "SELL", 25300, 58.9)], net: -2258.75, most: 2258.75, least: -10741.25, evens: [25265.25] },
  call_back_spread: { legs: [t("CE", "SELL", 25500, 133.8), t("CE", "BUY", 25700, 54.1, 2)], net: -1664, most: null, least: -11336, evens: [25525.6, 25874.4] },
  bull_condor: { legs: [t("CE", "BUY", 25600, 87.8), t("CE", "SELL", 25800, 32.1), t("CE", "SELL", 26000, 11.05), t("CE", "BUY", 26200, 4.45)], net: 3191.5, most: 9808.5, least: -3191.5, evens: [25649.1, 26150.9] },
  bull_butterfly: { legs: [t("CE", "BUY", 25500, 133.8), t("CE", "SELL", 25700, 54.1, 2), t("CE", "BUY", 25900, 18.45)], net: 2863.25, most: 10136.75, least: -2863.25, evens: [25544.05, 25855.95] },
  range_forward: { legs: [t("PE", "SELL", 25300, 58.9), t("CE", "BUY", 25700, 54.1)], net: -312, most: null, least: -1644188, evens: [25295.2] },
  long_future: { legs: [t("FUT", "BUY", 0, 25502.2)], net: 0, most: null, least: -1657643, evens: [25502.2] },
  long_synthetic: { legs: [t("CE", "BUY", 25500, 133.8), t("PE", "SELL", 25500, 130.7)], net: 201.5, most: null, least: -1657701.5, evens: [25503.1] },
  long_puts: { legs: [t("PE", "BUY", 25500, 130.7)], net: 8495.5, most: 1649004.5, least: -8495.5, evens: [25369.3] },
  short_calls: { legs: [t("CE", "SELL", 25500, 133.8)], net: -8697, most: 8697, least: null, evens: [25633.8] },
  long_put_spread: { legs: [t("PE", "BUY", 25500, 130.7), t("PE", "SELL", 25200, 37.95)], net: 6028.75, most: 13471.25, least: -6028.75, evens: [25407.25] },
  short_call_spread: { legs: [t("CE", "SELL", 25700, 54.1), t("CE", "BUY", 25900, 18.45)], net: -2317.25, most: 2317.25, least: -10682.75, evens: [25735.65] },
  put_back_spread: { legs: [t("PE", "SELL", 25500, 130.7), t("PE", "BUY", 25300, 58.9, 2)], net: -838.5, most: 1632338.5, least: -12161.5, evens: [25112.9, 25487.1] },
  bear_condor: { legs: [t("PE", "BUY", 25400, 89.4), t("PE", "SELL", 25200, 37.95), t("PE", "SELL", 25000, 15.9), t("PE", "BUY", 24800, 7.05)], net: 2769, most: 10231, least: -2769, evens: [25357.4, 24842.6] },
  bear_butterfly: { legs: [t("PE", "BUY", 25500, 130.7), t("PE", "SELL", 25300, 58.9, 2), t("PE", "BUY", 25100, 24.15)], net: 2408.25, most: 10591.75, least: -2408.25, evens: [25462.95, 25137.05] },
  risk_reversal: { legs: [t("PE", "BUY", 25300, 58.9), t("CE", "SELL", 25700, 54.1)], net: 312, most: 1644188, least: null, evens: [25295.2] },
  short_future: { legs: [t("FUT", "SELL", 0, 25502.2)], net: 0, most: 1657643, least: null, evens: [25502.2] },
  short_synthetic: { legs: [t("PE", "BUY", 25500, 130.7), t("CE", "SELL", 25500, 133.8)], net: -201.5, most: 1657701.5, least: null, evens: [25503.1] },
  short_straddles: { legs: [t("PE", "SELL", 25500, 130.7), t("CE", "SELL", 25500, 133.8)], net: -17192.5, most: 17192.5, least: null, evens: [25235.5, 25764.5] },
  iron_butterfly: { legs: [t("PE", "BUY", 25100, 24.15), t("PE", "SELL", 25500, 130.7), t("CE", "SELL", 25500, 133.8), t("CE", "BUY", 25900, 18.45)], net: -14423.5, most: 14423.5, least: -11576.5, evens: [25278.1, 25721.9] },
  short_strangles: { legs: [t("PE", "SELL", 25100, 24.15), t("CE", "SELL", 25900, 18.45)], net: -2769, most: 2769, least: null, evens: [25057.4, 25942.6] },
  iron_condor: { legs: [t("PE", "BUY", 24900, 10.4), t("PE", "SELL", 25100, 24.15), t("CE", "SELL", 25900, 18.45), t("CE", "BUY", 26100, 6.5)], net: -1670.5, most: 1670.5, least: -11329.5, evens: [25074.3, 25925.7] },
  batman: { legs: [t("PE", "SELL", 25100, 24.15, 2), t("PE", "BUY", 25300, 58.9), t("CE", "BUY", 25700, 54.1), t("CE", "SELL", 25900, 18.45, 2)], net: 1807, most: 11193, least: null, evens: [24927.8, 25272.2, 25727.8, 26072.2] },
  double_plateau: { legs: [t("PE", "BUY", 24800, 7.05), t("PE", "SELL", 25000, 15.9), t("PE", "SELL", 25200, 37.95), t("PE", "BUY", 25400, 89.4), t("CE", "BUY", 25600, 87.8), t("CE", "SELL", 25800, 32.1), t("CE", "SELL", 26000, 11.05), t("CE", "BUY", 26200, 4.45)], net: 5960.5, most: 7039.5, least: -5960.5, evens: [24891.7, 25308.3, 25691.7, 26108.3] },
  jade_lizard: { legs: [t("PE", "SELL", 25300, 58.9), t("CE", "SELL", 25700, 54.1), t("CE", "BUY", 25900, 18.45)], net: -6145.75, most: 6145.75, least: -1638354.25, evens: [25205.45, 25794.55] },
  reverse_jade_lizard: { legs: [t("PE", "BUY", 25100, 24.15), t("PE", "SELL", 25300, 58.9), t("CE", "SELL", 25700, 54.1)], net: -5775.25, most: 5775.25, least: null, evens: [25211.15, 25788.85] },
  long_straddles: { legs: [t("CE", "BUY", 25500, 133.8), t("PE", "BUY", 25500, 130.7)], net: 17192.5, most: null, least: -17192.5, evens: [25235.5, 25764.5] },
  long_strangles: { legs: [t("PE", "BUY", 25300, 58.9), t("CE", "BUY", 25700, 54.1)], net: 7345, most: null, least: -7345, evens: [25187, 25813] },
  long_iron_butterfly: { legs: [t("PE", "SELL", 25100, 24.15), t("PE", "BUY", 25500, 130.7), t("CE", "BUY", 25500, 133.8), t("CE", "SELL", 25900, 18.45)], net: 14423.5, most: 11576.5, least: -14423.5, evens: [25278.1, 25721.9] },
  reverse_iron_condor: { legs: [t("PE", "SELL", 25100, 24.15), t("PE", "BUY", 25300, 58.9), t("CE", "BUY", 25700, 54.1), t("CE", "SELL", 25900, 18.45)], net: 4576, most: 8424, least: -4576, evens: [25229.6, 25770.4] },
  ce_ratio_spread: { legs: [t("CE", "BUY", 25500, 133.8), t("CE", "SELL", 25800, 32.1, 2)], net: 4524, most: 14976, least: null, evens: [25569.6, 26030.4] },
  pe_ratio_spread: { legs: [t("PE", "BUY", 25500, 130.7), t("PE", "SELL", 25200, 37.95, 2)], net: 3562, most: 15938, least: -1622062, evens: [24954.8, 25445.2] },
  strip: { legs: [t("CE", "BUY", 25500, 133.8), t("PE", "BUY", 25500, 130.7, 2)], net: 25688, most: null, least: -25688, evens: [25302.4, 25895.2] },
  strap: { legs: [t("CE", "BUY", 25500, 133.8, 2), t("PE", "BUY", 25500, 130.7)], net: 25889.5, most: null, least: -25889.5, evens: [25101.7, 25699.15] },
};
const near = (a: number, b: number, what: string) => assert.ok(Math.abs(a - b) < 0.01, `${what}: ${a} is not ${b}`);

test("every strategy of the builder has a complete lesson", () => {
  assert.deepEqual(Object.keys(LESSONS), Object.keys(PLANS));
  assert.deepEqual(Object.keys(LESSONS).filter(id => !(id in CASES)), ["calendar_ce", "calendar_pe"]); // the only ones without a formula
  for (const [id, l] of Object.entries(LESSONS)) {
    for (const [k, v] of Object.entries(l)) if (typeof v === "string") assert.ok(v.trim(), `${id} ${k}`);
    assert.ok(l.trade.length && l.good.length >= 2 && l.bad.length >= 2, id);
    assert.ok(Object.values(l.brief).every(Boolean), id);
  }
});
for (const [id, c] of Object.entries(CASES)) test(`${id}: the formulas give what the trades pay`, () => {
  const l = LESSONS[id], lot = 65;
  assert.ok(PLANS[id].legs.every((p, i) => p[0] === c.legs[i].right && p[1] === c.legs[i].side && (p[3] ?? 1) === c.legs[i].lots), "trades in the order of the plan");
  near(netOf(c.legs) * lot, c.net, "premium");
  assert.ok(holds(l, c.legs));
  const most = l.most!(c.legs).points, least = l.least!(c.legs).points;
  if (c.most == null) assert.equal(most, null); else near(most! * lot, c.most, "max profit");
  if (c.least == null) assert.equal(least, null); else near(-least! * lot, c.least, "max loss");
  const evens = l.evens!(c.legs).map(e => e.at);
  assert.equal(evens.length, c.evens.length);
  evens.forEach((e, i) => { near(e, c.evens[i], "break-even"); near(atExpiry(c.legs, e), 0, "profit at break-even"); });
});
test("a spread that costs money flips the back spread and range forward formulas", () => {
  const back = [t("CE", "SELL", 25500, 100), t("CE", "BUY", 25700, 54.1, 2)], range = [t("PE", "SELL", 25300, 50), t("CE", "BUY", 25700, 54.1)];
  assert.ok(holds(LESSONS.call_back_spread, back));
  assert.equal(LESSONS.call_back_spread.evens!(back).length, 1);
  assert.ok(holds(LESSONS.range_forward, range));
  near(LESSONS.range_forward.evens!(range)[0].at, 25704.1, "break-even");
});
test("the same for their bearish mirrors", () => {
  const back = [t("PE", "SELL", 25500, 100), t("PE", "BUY", 25300, 58.9, 2)], turn = [t("PE", "BUY", 25300, 50), t("CE", "SELL", 25700, 54.1)], pair = [t("PE", "BUY", 25500, 140), t("CE", "SELL", 25500, 133.8)];
  assert.ok(holds(LESSONS.put_back_spread, back));
  assert.deepEqual(LESSONS.put_back_spread.evens!(back).map(e => Math.round(e.at * 100) / 100), [25082.2]);
  assert.ok(holds(LESSONS.risk_reversal, turn));
  near(LESSONS.risk_reversal.evens!(turn)[0].at, 25704.1, "break-even");
  assert.ok(holds(LESSONS.short_synthetic, pair));
});
test("a batman that pays you has two break-evens, and a lizard with enough premium cannot lose on its covered side", () => {
  const paid = [t("PE", "SELL", 25100, 40, 2), t("PE", "BUY", 25300, 58.9), t("CE", "BUY", 25700, 54.1), t("CE", "SELL", 25900, 30, 2)];
  assert.ok(holds(LESSONS.batman, paid));
  assert.deepEqual(LESSONS.batman.evens!(paid).map(e => Math.round(e.at * 100) / 100), [24873, 26127]);
  const jade = [t("PE", "SELL", 25300, 158.9), t("CE", "SELL", 25700, 80), t("CE", "BUY", 25900, 18.45)], turned = [t("PE", "BUY", 25100, 24.15), t("PE", "SELL", 25300, 150), t("CE", "SELL", 25700, 90)];
  for (const [id, legs, side] of [["jade_lizard", jade, 40000], ["reverse_jade_lizard", turned, 10000]] as const) {
    assert.ok(holds(LESSONS[id], legs), id);
    assert.equal(LESSONS[id].evens!(legs).length, 1);
    assert.ok(atExpiry(legs, side) > 0, id);
  }
});
test("a ratio spread that pays you has one break-even, further out by what you received, and cannot lose on the other side", () => {
  const up = [t("CE", "BUY", 25500, 60), t("CE", "SELL", 25800, 40, 2)], down = [t("PE", "BUY", 25500, 60), t("PE", "SELL", 25200, 40, 2)];
  for (const [id, legs, even, safe] of [["ce_ratio_spread", up, 26120, 10000], ["pe_ratio_spread", down, 24880, 40000]] as const) {
    assert.ok(holds(LESSONS[id], legs), id);
    assert.deepEqual(LESSONS[id].evens!(legs).map(e => e.at), [even]);
    near(atExpiry(legs, safe), 20, id);
  }
});
test("uneven strikes are noticed, so a wrong formula is never shown", () => {
  const legs = [t("CE", "BUY", 25600, 87.8), t("CE", "SELL", 25800, 32.1), t("CE", "SELL", 26000, 11.05), t("CE", "BUY", 26500, 2.2)];
  assert.equal(holds(LESSONS.bull_condor, legs), false);
  assert.ok(limits(legs).least! < -netOf(legs));
});
test("a calendar has no formula", () => {
  const legs = [t("CE", "SELL", 25600, 87.8), t("CE", "BUY", 25600, 198.15, 1, "2027-01-05")];
  assert.equal(holds(LESSONS.calendar_ce, legs), false);
  assert.equal(holds(LESSONS.calendar_pe, legs.map(l => ({ ...l, right: "PE" }))), false);
});
test("a calendar takes one strike for both expiries, and none when the two have no price in common nearby", () => {
  const chain = (expiry: string, strikes: number[]) => ({ expiry, spot: 25526, atm_strike: 25500, expected_move: 332, atm_iv: 0.1, future: null, rows: [25400, 25450, 25500, 25550, 25600, 25650, 25700, 26500].map(strike => ({ strike, put: null, call: strikes.includes(strike) ? { price: 100, price_basis: "close", iv: 0.1, lot_size: 65 } : { price: null, lot_size: 65 } })) }) as unknown as Chain;
  const near = chain("2026-12-29", [25500, 25550, 25600, 25650, 25700]), plan = PLANS.calendar_ce.legs;
  assert.deepEqual(fromPlan(near, plan, chain("2027-01-05", [25600]))!.map(l => l.strike), [25600, 25600]);
  assert.deepEqual(fromPlan(near, plan, chain("2027-01-05", [25650, 26500]))!.map(l => l.strike), [25650, 25650]);
  assert.equal(fromPlan(near, plan, chain("2027-01-05", [26500])), null);
});
