// The Setups tab's helpers: wording against the level, checks with their numbers, limits as typed, filters and sorting; and the chart drawn.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { Limits, SetupBar, SetupRow } from "../../src/pages/technical/setupsApi";
import { checkList, EDITABLE, levelText, NO_FILTERS, passes, readLimits, signed, sorted, STATUS_INFO } from "../../src/pages/technical/setupsView";
import { SetupChart } from "../../src/pages/technical/components/SetupChart";

const LIMITS: Limits = { min_adr_pct: 3, min_value_cr: 5, min_move_pct: 30, min_base: 10, short_base: 5, max_base: 45, min_held: 0.5, tight_ratio: 0.85, dry_ratio: 0.8, min_signs: 2, near_pct: 4, extended_pct: 5, breakout_days: 5, max_risk_adr: 1.5 };
const BOUNDS: Record<string, [number, number]> = { min_move_pct: [10, 200], min_adr_pct: [0, 15], min_value_cr: [0, 500], min_base: [3, 20], min_signs: [0, 3], near_pct: [0.5, 15] };
const row = (o: Partial<SetupRow>): SetupRow => ({
  stock_id: "NSE:AAA", symbol: "AAA", name: "Aaa Ltd", sector: "Energy", industry: null, market_cap: 1, cap: "MID_CAP", indexes: ["nifty-500"], as_of: "2026-12-24", status: "READY", eligible: true,
  close: 98, level: 100, to_level_pct: 2, score: 78.5, points: { checks: 54.8, length: 3.8 }, checks: { prior_move: true, short_averages: true, above_50: true, rising_200: null, base_length: true, held_gain: true, higher_lows: true, tighter: false, quieter: true, near_level: true, stop_distance: false },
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

test("typed limits: empty keeps the standard, unchanged is not sent, wrong ones are named", () => {
  assert.deepEqual(readLimits({}, LIMITS, BOUNDS), { limits: {}, error: null });
  assert.deepEqual(readLimits({ min_move_pct: "25", min_adr_pct: "3" }, LIMITS, BOUNDS), { limits: { min_move_pct: 25 }, error: null });
  assert.match(readLimits({ min_move_pct: "5" }, LIMITS, BOUNDS).error!, /between 10 and 200/);
  assert.match(readLimits({ min_value_cr: "ten" }, LIMITS, BOUNDS).error!, /a number/);
  assert.match(readLimits({ min_base: "5.5" }, LIMITS, BOUNDS).error!, /whole number/);
  for (const e of EDITABLE) assert.ok(e.key in LIMITS && e.key in BOUNDS);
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
  const words = [...Object.values(STATUS_INFO).flatMap((s) => [s.label, s.hint]), ...checkList(row({}), LIMITS).flatMap((c) => [c.label, c.detail])].join(" ").toLowerCase();
  assert.ok(!/\b(buy|sell|target|recommend)\b/.test(words));
});

test("the chart draws the level and the stop, and says so when there is nothing to draw", () => {
  const bars: SetupBar[] = Array.from({ length: 40 }, (_, i) => ({ date: new Date(Date.UTC(2026, 10, 14 + i)).toISOString().slice(0, 10), open: 90 + i / 5, high: 92 + i / 5, low: 89 + i / 5, close: 91 + i / 5, volume: 1000, ema10: i > 9 ? 90 : null, ema20: null, sma50: null }));
  const full = renderToStaticMarkup(h(SetupChart, { bars, reading: row({}) }));
  assert.ok(full.includes("Level") && full.includes("Ref. stop") && !full.includes("NaN"));
  const mini = renderToStaticMarkup(h(SetupChart, { bars, reading: row({}), mini: true }));
  assert.ok(!mini.includes("Ref. stop") && !mini.includes("NaN"));
  assert.match(renderToStaticMarkup(h(SetupChart, { bars: bars.slice(0, 1), reading: null })), /Not enough sessions/);
});
