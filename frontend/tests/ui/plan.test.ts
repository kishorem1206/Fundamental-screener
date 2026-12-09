// R9: the Plan panel's arithmetic and checks against hand-worked cases.
import assert from "node:assert/strict";
import { test } from "node:test";
import { planChecks, planNumbers, type PlanInput } from "../../src/pages/technical/chart/panels/plan";

const base: PlanInput = { dir: 1, capital: 100000, riskPct: 1, lot: 1, entry: 2546, stop: 2396, target: 2771 };

test("quantity, worth, at risk, share of capital and reward/risk", () => {
  const n = planNumbers(base);           // risk ₹1,000 ÷ ₹150 a share = 6.67 → 6 shares
  assert.equal(n.riskAmount, 1000);
  assert.equal(n.qty, 6);
  assert.equal(n.value, 15276);
  assert.equal(n.atRisk, 900);
  assert.ok(Math.abs(n.share! - 0.15276) < 1e-12);
  assert.equal(n.rr, 1.5);
  assert.ok(Math.abs(n.stopPct! - 150 / 2546 * 100) < 1e-12);
});

test("whole lots, rounded down", () => {
  assert.equal(planNumbers({ ...base, lot: 5 }).qty, 5);
  assert.equal(planNumbers({ ...base, lot: 7 }).qty, 0);
});

test("a short: stop above the entry; the wrong side is caught", () => {
  const s = planNumbers({ ...base, dir: -1, stop: 2696, target: 2321 });
  assert.equal(s.qty, 6) ; assert.equal(s.rr, 1.5);
  const wrong = planNumbers({ ...base, dir: -1 });          // stop below the entry for a short
  assert.equal(wrong.wrongSide, true); assert.equal(wrong.qty, 0);
  assert.equal(planChecks({ ...base, dir: -1 }, wrong, null)[0].state, "fail");
});

test("checks: risk not set, too small to fit, larger than capital, wide stop", () => {
  const none = { ...base, capital: null };
  assert.ok(planChecks(none, planNumbers(none), null).some((c) => c.key === "risk" && c.state === "fail"));
  const tiny = { ...base, capital: 10000 };                  // ₹100 of risk, ₹150 a share
  assert.ok(planChecks(tiny, planNumbers(tiny), null).some((c) => c.key === "fits" && c.state === "fail"));
  const big = { ...base, capital: 100000, riskPct: 5, stop: 2540 };   // ₹5,000 ÷ ₹6 = 833 shares ≈ ₹21 lakh
  assert.ok(planChecks(big, planNumbers(big), null).some((c) => c.key === "share" && c.state === "fail"));
  const wide = { ...base, stop: 2100 };
  assert.ok(planChecks(wide, planNumbers(wide), null).some((c) => c.key === "stop" && c.state === "warn"));
});

test("the chart's Stage and a results date within three weeks", () => {
  const n = planNumbers(base);
  const against = planChecks(base, n, { stage: { stage: 4 }, next_results: { date: "2026-12-20", days: 13 } });
  assert.ok(against.some((c) => c.key === "stage" && c.state === "warn"));
  assert.ok(against.some((c) => c.key === "results" && c.state === "warn" && c.text.includes("2026-12-20")));
  const fine = planChecks(base, n, { stage: { stage: 2 }, next_results: { date: "2027-02-01", days: 56 } });
  assert.ok(fine.some((c) => c.key === "stage" && c.state === "info" && c.text.includes("agrees")));
  assert.ok(fine.some((c) => c.key === "results" && c.state === "ok"));
});

test("no order wording in any check", () => {
  const all = planChecks(base, planNumbers(base), { stage: { stage: 1 }, next_results: null }).map((c) => c.text).join(" ");
  assert.ok(!/\b(buy|sell|order)\b/i.test(all), all);
});
