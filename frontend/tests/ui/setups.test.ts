// The Setups tab's helpers: wording against the level, checks with their numbers, limits as typed, filters and sorting; and the chart drawn.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { STATUSES, type Limits, type SetupBar, type SetupRow } from "../../src/pages/setups/setupsApi";
import { checkList, dipsText, EDITABLE, failureOf, hintOf, levelText, NO_FILTERS, passes, readLimits, readText, signed, sorted, STATUS_INFO, tradedText } from "../../src/pages/setups/setupsView";
import { SetupChart } from "../../src/pages/setups/SetupChart";

const LIMITS: Limits = { min_adr_pct: 3, min_value_cr: 5, min_move_pct: 30, min_base: 10, short_base: 5, max_base: 45, min_held: 0.5, tight_ratio: 0.85, dry_ratio: 0.8, min_signs: 2, near_pct: 4, extended_pct: 5, breakout_days: 5, volume_ratio: 1.5, max_risk_adr: 1.5 };
const BOUNDS: Record<string, [number, number]> = { min_move_pct: [10, 200], min_adr_pct: [0, 15], min_value_cr: [0, 500], min_base: [3, 20], min_signs: [0, 3], near_pct: [0.5, 15] };
const row = (o: Partial<SetupRow>): SetupRow => ({
  stock_id: "NSE:AAA", symbol: "AAA", name: "Aaa Ltd", sector: "Energy", industry: null, market_cap: 1, cap: "MID_CAP", indexes: ["nifty-500"], as_of: "2026-12-24", status: "READY", eligible: true,
  close: 98, level: 100, to_level_pct: 2, score: 78.5, points: { checks: 54.8, length: 3.8 }, checks: { prior_move: true, short_averages: true, above_50: true, rising_200: null, base_length: true, held_gain: true, higher_lows: true, tighter: false, quieter: true, near_level: true, stop_distance: false, breakout_volume: null, holds_level: null },
  passed: 8, of: 10, signs: 2, breakout: null, stop: 95, risk_pct: 5, risk_adr: 1.6, adr_pct: 3.1, value_cr: 12, return_3m_pct: 20, averages: { ema10: 97, ema20: 95, sma50: 90, sma200: null },
  base: { start: "2026-12-10", end: "2026-12-23", level: 100, sessions: 10, full: false, move_pct: 42, move_from: "2026-10-01", low: 92, depth_pct: 8, held: 0.73, higher_lows: true, range_ratio: 0.9, volume_ratio: 0.7, inside_day: false }, ...o });

test("the price against the level is said the right way round", () => {
  assert.equal(levelText({ to_level_pct: 2.04 }), "2.0% below the level");
  assert.equal(levelText({ to_level_pct: -3 }), "3.0% above the level");
  assert.equal(levelText({ to_level_pct: 0 }), "at the level");
  assert.equal(levelText({ to_level_pct: null }), "—");
  assert.equal(signed(-1.25), "−1.3%"); assert.equal(signed(0), "0.0%"); assert.equal(signed(null), "—");
});

test("every check the server makes is listed, with its number and its limit", () => {
  const r = row({}), list = checkList(r, LIMITS);
  assert.deepEqual(list.map((c) => c.key).sort(), Object.keys(r.checks).sort());
  assert.match(list.find((c) => c.key === "prior_move")!.detail, /Up 42%.*at least 30% wanted/);
  assert.equal(list.find((c) => c.key === "rising_200")!.ok, null);
  assert.match(list.find((c) => c.key === "rising_200")!.detail, /not counted/);
});

const VCP: Limits = { min_value_cr: 5, min_price: 50, min_rs: 70, below_high_pct: 25, above_low_pct: 30, min_move_pct: 30, min_base: 10, min_dips: 2, max_first_pct: 35, max_last_pct: 10, dry_ratio: 0.8, near_pct: 5, extended_pct: 5, breakout_days: 5, volume_ratio: 1.4, max_risk_pct: 8 };
const vcp = (o: Partial<SetupRow> = {}) => row({ signs: undefined, risk_adr: undefined, rs: 92, last_low: 95, from_year_high_pct: -4.2, from_year_low_pct: 88, averages: { sma50: 90, sma150: 80, sma200: 75 },
  dips: [{ high_day: "2026-11-20", high: 102, low_day: "2026-11-28", low: 87, depth_pct: 14.7 }, { high_day: "2026-12-08", high: 100, low_day: "2026-12-14", low: 95, depth_pct: 5 }],
  checks: Object.fromEntries(["averages_in_order", "averages_rising", "near_year_high", "above_year_low", "leader", "prior_move", "base_length", "pullbacks", "smaller_each_time", "higher_lows", "first_pullback", "last_pullback", "level_unbroken", "quieter", "near_level", "stop_distance", "breakout_volume", "holds_level"].map((k) => [k, true])), ...o });

test("the second method has its own checks, limits and words", () => {
  const r = vcp(), list = checkList(r, VCP);
  assert.deepEqual(list.map((c) => c.key).sort(), Object.keys(r.checks).sort());
  assert.ok(list.every((c) => c.ok === true && !/undefined|NaN/.test(c.detail)));
  assert.equal(dipsText(r), "15 → 5%"); assert.equal(dipsText({ dips: [] }), "none yet");
  const four = { dips: [12.9, 7.2, 6.8, 5].map((depth_pct) => ({ ...r.dips![0], depth_pct })) };
  assert.equal(dipsText(four), "12.9 → 7.2 → 6.8 → 5.0%"); assert.equal(dipsText({ dips: four.dips.slice(2) }), "7 → 5%"); assert.equal(dipsText(four, 2), "… 7 → 5%");
  assert.ok(checkList(vcp({ dips: [], last_low: undefined }), VCP).every((c) => !/undefined|NaN/.test(c.detail)));
  assert.notEqual(hintOf("minervini", "RISING"), hintOf("qullamaggie", "RISING")); assert.equal(hintOf("minervini", "FAILED"), STATUS_INFO.FAILED.hint);
  for (const e of EDITABLE.minervini) assert.ok(e.key in VCP);
  assert.deepEqual(sorted([vcp({ symbol: "WIDE", dips: r.dips!.slice(0, 1) }), vcp({ symbol: "TIGHT" })], "dips", 1).map((x) => x.symbol), ["TIGHT", "WIDE"]);
});

const broke = { date: "2026-12-23", age: 1, close: 637.95, above_pct: 0.89, volume_ratio: 0.83, strong_volume: false, fell_back: { date: "2026-12-24", sessions: 1, close: 623.9, volume_ratio: 0.36, lowest: 615.95 } };
const failed = (o: Partial<SetupRow> = {}) => vcp({ status: "FAILED", close: 623.9, level: 632.3, stop: 590, adr_pct: 4.6, breakout: broke, ...o });

test("a failed breakout says why, with its figures", () => {
  const f = failureOf(failed(), VCP, { nifty_pct: -0.96, past_fell_back_pct: 41.3 })!, of = (k: string) => f.reasons.find((x) => x.key === k)!;
  assert.match(f.lead, /above the level of ₹632\.30 on 23 Dec 2026, and closed back under it on 24 Dec 2026, 1 session later/);
  assert.ok(of("volume").weak && /0\.8 times the 50-day average; 1\.4 or more wanted/.test(of("volume").detail));
  assert.ok(of("margin").weak && /0\.9% above it.*4\.6% on an average day/.test(of("margin").detail));
  assert.match(of("back").detail, /₹623\.90, 1\.3% under the level, on 0\.4 times/); assert.match(of("market").detail, /−1\.0%/);
  assert.ok(!of("stop").weak && /not reached/.test(of("stop").detail)); assert.match(of("past").detail, /41% of past breakouts.*within 5 sessions/);
  const strong = failureOf(failed({ stop: 620, breakout: { ...broke, above_pct: 3, volume_ratio: 2, strong_volume: true } }), VCP, null)!;
  assert.deepEqual(strong.reasons.map((x) => [x.key, x.weak]), [["volume", false], ["margin", false], ["back", true], ["stop", true]]);
  assert.equal(failureOf(vcp(), VCP, null), null);
  const checks = checkList(failed(), VCP); assert.match(checks.find((c) => c.key === "holds_level")!.detail, /back under it on 24 Dec 2026/);
});

test("every stock is accounted for", () => {
  assert.equal(readText({ all: 2624, read: 2524, eligible: 2524, not_read: { new: 44, quiet: 43, break: 7, no_prices: 6 } }, false),
    "All 2,624 NSE stocks are considered. 100 stocks cannot be read: 44 listed too recently, 43 not traded in the last week, 7 with an unexplained price jump, 6 without prices.");
  assert.equal(readText({ all: 10, read: 9, eligible: 1, not_read: { new: 1 } }, true), "All 10 NSE stocks are considered. 1 stock cannot be read: 1 listed too recently. 1 stock pass your limits.".replace("1 stock pass", "1 stock passes"));
  assert.equal(readText({ all: 3, read: 3, eligible: 3, not_read: {} }, false), "All 3 NSE stocks are considered.");
});

test("small traded values are given in lakh", () => { assert.deepEqual([67.4, 6.25, 0.1, 0.09, 0.01, 0].map(tradedText), ["₹67 Cr", "₹6.3 Cr", "₹0.1 Cr", "₹9 lakh", "₹1 lakh", "under ₹1 lakh"]); });

test("a recent listing's missing figures are said, not shown as a dash", () => {
  const list = checkList(vcp({ rs: null, averages: { sma50: 90, sma150: null, sma200: null } }), VCP);
  assert.match(list.find((c) => c.key === "averages_in_order")!.detail, /50-day ₹90\.00; each above.*too recently for the 150- and 200-day ones/); assert.match(list.find((c) => c.key === "leader")!.detail, /not counted/);
});

test("typed limits: empty keeps the standard, unchanged is not sent, wrong ones are named", () => {
  assert.deepEqual(readLimits(EDITABLE.qullamaggie, {}, LIMITS, BOUNDS), { limits: {}, error: null });
  assert.deepEqual(readLimits(EDITABLE.qullamaggie, { min_move_pct: "25", min_adr_pct: "3" }, LIMITS, BOUNDS), { limits: { min_move_pct: 25 }, error: null });
  assert.match(readLimits(EDITABLE.qullamaggie, { min_move_pct: "5" }, LIMITS, BOUNDS).error!, /between 10 and 200/);
  assert.match(readLimits(EDITABLE.qullamaggie, { min_value_cr: "ten" }, LIMITS, BOUNDS).error!, /a number/);
  assert.match(readLimits(EDITABLE.qullamaggie, { min_base: "5.5" }, LIMITS, BOUNDS).error!, /whole number/);
  for (const e of EDITABLE.qullamaggie) assert.ok(e.key in LIMITS && e.key in BOUNDS);
});

test("filters and sorting", () => {
  const a = row({}), b = row({ symbol: "BBB", name: "Bbb", status: "BREAKOUT", to_level_pct: -1, passed: 9, indexes: [], cap: "SMALL_CAP", sector: "IT" });
  assert.ok(!passes(b, { ...NO_FILTERS, status: "READY" })); assert.ok(passes(b, { ...NO_FILTERS, status: "READY" }, true));
  assert.ok(!passes(b, { ...NO_FILTERS, universe: "nifty-500" })); assert.ok(!passes(b, { ...NO_FILTERS, caps: ["MID_CAP"] })); assert.ok(passes(b, { ...NO_FILTERS, search: "bb" }));
  assert.deepEqual(sorted([a, b], "checks", -1).map((r) => r.symbol), ["BBB", "AAA"]);
  assert.deepEqual(sorted([a, b], "to_level", 1).map((r) => r.symbol), ["BBB", "AAA"]);      // the nearer first, whichever side
  assert.deepEqual(sorted([b, a], "status", 1).map((r) => r.symbol), ["AAA", "BBB"]);
  const failed = row({ symbol: "CCC", status: "FAILED", passed: 10, score: 95 }), weak = row({ symbol: "ABB", passed: 5, score: 40 });
  assert.deepEqual(sorted([failed, weak, a, b], "status", 1).map((r) => r.symbol), ["AAA", "ABB", "BBB", "CCC"]);      // a failed one never leads the table
});

test("the wording never tells anyone to trade", () => {
  const words = [...Object.values(STATUS_INFO).flatMap((s) => [s.label, s.hint]), ...checkList(row({}), LIMITS).flatMap((c) => [c.label, c.detail]), ...checkList(vcp(), VCP).flatMap((c) => [c.label, c.detail]), ...STATUSES.map((x) => hintOf("minervini", x)), ...failureOf(failed(), VCP, { nifty_pct: -1, past_fell_back_pct: 40 })!.reasons.flatMap((x) => [x.label, x.detail])].join(" ").toLowerCase();
  assert.ok(!/\b(buy|sell|target|recommend)\b/.test(words));
});

test("the chart draws the level and the stop, and says so when there is nothing to draw", () => {
  const bars: SetupBar[] = Array.from({ length: 40 }, (_, i) => ({ date: new Date(Date.UTC(2026, 10, 14 + i)).toISOString().slice(0, 10), open: 90 + i / 5, high: 92 + i / 5, low: 89 + i / 5, close: 91 + i / 5, volume: 1000, ema10: i > 9 ? 90 : null, ema20: null, sma50: null }));
  const full = renderToStaticMarkup(h(SetupChart, { bars, reading: row({}) }));
  assert.ok(full.includes("Level") && full.includes("Ref. stop") && !full.includes("NaN"));
  const waves = renderToStaticMarkup(h(SetupChart, { bars, reading: vcp() }));
  assert.ok(waves.includes("15%") && waves.includes("5%") && waves.includes("150-day") && !waves.includes("NaN") && !full.includes("150-day"));
  const mini = renderToStaticMarkup(h(SetupChart, { bars, reading: row({}), mini: true }));
  assert.ok(!mini.includes("Ref. stop") && !mini.includes("NaN"));
  assert.match(renderToStaticMarkup(h(SetupChart, { bars: bars.slice(0, 1), reading: null })), /Not enough sessions/);
});
