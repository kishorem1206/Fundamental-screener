// The Setups tab's helpers: wording against the level, checks with their numbers, limits as typed, filters and sorting; and the chart drawn.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { SETUPS, STATUSES, type Limits, type Phase, type SetupBar, type SetupRow } from "../../src/pages/setups/setupsApi";
import { CycleMap, PHASE_INFO } from "../../src/pages/setups/CycleMap";
import { hintOf, METHODS, PHASE_NAME } from "../../src/pages/setups/methods";
import { CATEGORY_INFO, CATEGORY_KEYS, SETUP_LISTS } from "../../src/pages/opportunities/opportunitiesApi";
import { checkList, dipsText, failureOf, levelText, marketText, NO_FILTERS, passes, readLimits, readText, signed, sorted, STATUS_INFO, tradedText } from "../../src/pages/setups/setupsView";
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

const VCP: Limits = { min_value_cr: 5, min_price: 50, min_rs: 70, below_high_pct: 25, above_low_pct: 30, min_move_pct: 30, min_base: 10, max_base: 65, dip_ranges: 1.25, min_dip_pct: 3, min_dips: 2, max_first_pct: 35, max_last_pct: 10, dry_ratio: 0.8, near_pct: 5, extended_pct: 5, breakout_days: 5, volume_ratio: 1.4, max_risk_pct: 8 };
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
  for (const e of METHODS.minervini.editable) assert.ok(e.key in VCP);
  assert.deepEqual(sorted([vcp({ symbol: "WIDE", dips: r.dips!.slice(0, 1) }), vcp({ symbol: "TIGHT" })], METHODS.minervini.columns[0].sort, 1).map((x) => x.symbol), ["TIGHT", "WIDE"]);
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

test("a method that holds until its candle's low breaks says so", () => {
  const f = failureOf(harris({ status: "FAILED", close: 95, breakout: { ...broke, floor: 96, fell_back: { ...broke.fell_back, close: 95, lowest: 94 } } }), HARRIS, { nifty_pct: null, past_fell_back_pct: 22.6 })!;
  assert.match(f.lead, /above the level of ₹100\.00.*closed under ₹96\.00, the low of its candle/); assert.match(f.reasons.find((x) => x.key === "back")!.detail, /1\.0% under the candle's low/);
  assert.match(f.reasons.find((x) => x.key === "past")!.detail, /23% of past breakouts closed under their candle's low/);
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
  assert.deepEqual(readLimits(METHODS.qullamaggie.editable, {}, LIMITS, BOUNDS), { limits: {}, error: null });
  assert.deepEqual(readLimits(METHODS.qullamaggie.editable, { min_move_pct: "25", min_adr_pct: "3" }, LIMITS, BOUNDS), { limits: { min_move_pct: 25 }, error: null });
  assert.match(readLimits(METHODS.qullamaggie.editable, { min_move_pct: "5" }, LIMITS, BOUNDS).error!, /between 10 and 200/);
  assert.match(readLimits(METHODS.qullamaggie.editable, { min_value_cr: "ten" }, LIMITS, BOUNDS).error!, /a number/);
  assert.match(readLimits(METHODS.qullamaggie.editable, { min_base: "5.5" }, LIMITS, BOUNDS).error!, /whole number/);
  for (const e of METHODS.qullamaggie.editable) assert.ok(e.key in LIMITS && e.key in BOUNDS);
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

const LIVERMORE: Limits = { min_value_cr: 0, min_price: 0, min_group_pct: 50, move_sessions: 126, min_base: 10, max_base: 65, min_tight: 3, max_tight: 15, tight_ranges: 2, dry_ratio: 0.8, warning_days: 5, heavy_volume: 1.5, near_pct: 5, extended_pct: 5, breakout_days: 5, volume_ratio: 1.5, max_risk_pct: 10 };
const livermore = (o: Partial<SetupRow> = {}) => row({ signs: undefined, risk_adr: undefined, rs: 81, shape: "cup", area: { start: "2026-12-14", end: "2026-12-23", top: 100, low: 95, sessions: 8, width_pct: 5.3 }, group_pct: 62, low: 95,
  against: { own_3m: 12, market_3m: 3.2, own_1m: -2, market_1m: -1.5 }, averages: { ema10: 97, ema21: 96, sma50: 92, sma200: 80 }, ...o });
const ZANGER: Limits = { min_value_cr: 0, min_price: 0, min_growth_pct: 50, max_result_age: 200, min_rs: 90, move_sessions: 126, min_base: 10, short_base: 5, pole_pct: 25, max_base: 65, max_tight_pct: 15, upper_part: 0.67, dry_ratio: 0.8, near_pct: 5, extended_pct: 5, breakout_days: 5, volume_ratio: 2, max_risk_pct: 8 };
const zanger = (o: Partial<SetupRow> = {}) => row({ signs: undefined, risk_adr: undefined, rs: 95, growth: { quarter: "2026-09-30", public: "2026-11-14", profit_growth: 89.2, sales_growth: 146.5, turned: false, profit: true }, handle: { start: "2026-12-14", high: 100, low: 94, depth_pct: 6 }, flag: false, low: 94, averages: { sma50: 90, sma150: 80, sma200: 75 }, ...o });
const KELL: Limits = { min_value_cr: 0, min_price: 0, min_rs: 70, move_sessions: 126, pivot_sessions: 5, off_low: 3, away_ranges: 1, touch_ranges: 0.25, touch_days: 10, min_base: 10, max_base: 65, stretch_pct: 15, stretch_ranges: 3, drop_ranges: 2.25, max_result_age: 200, tight_sessions: 5, tight_ranges: 2, close_ranges: 1, near_pct: 5, extended_pct: 5, breakout_days: 5, volume_ratio: 1.5, max_risk_pct: 8 };
const kell = (o: Partial<SetupRow> = {}) => row({ signs: undefined, risk_adr: undefined, rs: 92, phase: "base", phase_since: "2026-12-14", phase_sessions: 9, kind: "base", from_average_pct: 0.9, week_ranges: 1.8, events: [{ date: "2026-12-01", phase: "pop" }, { date: "2026-12-14", phase: "base" }], low: 95, ...o });
const HARRIS: Limits = { min_value_cr: 0, min_price: 0, min_rs: 70, move_sessions: 126, max_base: 60, min_recovery: 0.5, min_pullback_pct: 3, deep_from: 12, deep_to: 20, near_support_pct: 3, dry_ratio: 0.8, close_top: 0.33, tail_body: 1.5, gap_pct: 0.5, gap_ranges: 0.3, tight_range: 0.67, tight_days: 10, trigger_days: 3, max_result_age: 200, min_reward: 2, extended_pct: 5, breakout_days: 5, volume_ratio: 1.5, max_risk_pct: 8 };
const harris = (o: Partial<SetupRow> = {}) => row({ signs: undefined, risk_adr: undefined, rs: 86, kind: "tail", candle: { date: "2026-12-23", high: 100, low: 96, width_pct: 4, volume_ratio: 1.3 }, held: { name: "21-day average", price: 97, gap_pct: -1 }, reward: 2.4, old_high: 110, low: 96, area: { start: "2026-12-23", end: "2026-12-23", top: 100, low: 96, sessions: 1, width_pct: 4 }, ...o });
const BLUEPRINT: Limits = { min_value_cr: 0, min_price: 0, min_rs: 70, early_sessions: 63, near_high_pct: 25, flat_pct: 1, move_sessions: 126, max_base: 66, min_base: 10, max_depth_pct: 35, fast_adr_pct: 4, near_ranges: 0.5, away_ranges: 1, trigger_days: 1, week: 5, tight_days: 10, max_risk_pct: 6, gap_window: 90, gap_volume: 2, max_gap_pct: 0.5, extended_pct: 5, breakout_days: 5, volume_ratio: 1.5 };
const blueprint = (o: Partial<SetupRow> = {}) => harris({ kind: "trigger", cycle: "2E", widest_pct: 3.1, twice: 108, gap_day: { date: "2026-11-14", open_pct: 4.2, volume_ratio: 3.1 }, reward: undefined, old_high: undefined, ...o });
const EACH: Record<string, { limits: Limits; rows: SetupRow[] }> = { qullamaggie: { limits: LIMITS, rows: [row({})] }, minervini: { limits: VCP, rows: [vcp(), vcp({ dips: [], rs: null })] },
  livermore: { limits: LIVERMORE, rows: [livermore(), livermore({ area: null, shape: null, group_pct: null, against: { own_3m: null, market_3m: null, own_1m: null, market_1m: null } })] },
  zanger: { limits: ZANGER, rows: [zanger(), zanger({ growth: null, handle: null, rs: null }), zanger({ growth: { quarter: "2026-09-30", public: "2026-11-14", profit_growth: null, sales_growth: 60, turned: true, profit: true } })] },
  kell: { limits: KELL, rows: [kell(), kell({ phase: "reversal", kind: "pop", rs: null, heavy_volume: 2.1, since_low: 4 }), kell({ phase: "crossback", kind: "crossback" })] },
  harris: { limits: HARRIS, rows: [harris(), harris({ kind: "inside", held: { name: "earlier high", price: 97, gap_pct: 0 }, reward: 0 }), harris({ kind: null, candle: null, held: null, reward: null, area: null, rs: null })] },
  blueprint: { limits: BLUEPRINT, rows: [blueprint(), blueprint({ kind: "shakeout", cycle: "1L" }), blueprint({ kind: null, candle: null, held: null, area: null, rs: null, cycle: null, twice: null, widest_pct: null, gap_day: null })] } };

test("every method is complete: its words, columns, limits and lists", () => {
  for (const id of SETUPS) {
    const m = METHODS[id], { limits, rows } = EACH[id];
    const words = [m.name, m.about, m.level, m.stop(limits), m.table, m.rise, m.idea, m.test, m.note, ...m.rules(limits).flat(), ...Object.values(m.hints), ...m.editable.map((e) => e.label),
      ...rows.flatMap((r) => [...m.card(r).flat(), ...m.lines(r, limits).flat(), ...m.columns.flatMap((c) => [c.label, c.title, c.cell(r), c.tip?.(r)])])].filter((x) => x !== undefined).join(" | ");
    assert.ok(!/undefined|NaN|null|Infinity/.test(words), `${id}: ${words.match(/.{40}(undefined|NaN|null|Infinity)/)?.[0]}`);
    assert.ok(!/\b(buy|sell|target|recommend)\b/i.test(words), id);
    for (const e of m.editable) assert.ok(e.key in limits, `${id} ${e.key}`);
    for (const c of m.columns) assert.equal(sorted(rows, c.sort, 1).length, rows.length);
    for (const k of SETUP_LISTS[id]) assert.ok(CATEGORY_KEYS.includes(k) && CATEGORY_INFO[k]);
  }
});

test("the points of the cycle are counted, named and marked on the chart", () => {
  const phases = Object.keys(PHASE_INFO) as Phase[];
  assert.deepEqual([...phases].sort(), Object.keys(PHASE_NAME).sort());
  const html = renderToStaticMarkup(h(CycleMap, { cycle: phases.map((phase, i) => ({ phase, name: PHASE_NAME[phase], stocks: 1000 + i, leaders: i })), picked: "pop", onPick: () => {} }));
  assert.equal(html.match(/<button/g)!.length, 10); assert.ok(html.includes("1,000") && html.includes("Wedge pop") && html.match(/aria-pressed="true"/g)!.length === 1 && !/NaN|undefined/.test(html));
  assert.ok(phases.every((p) => PHASE_INFO[p].at >= 0 && PHASE_INFO[p].at < 1 && !/\b(buy|sell)\b/i.test(PHASE_INFO[p].hint)));
  const bars: SetupBar[] = Array.from({ length: 40 }, (_, i) => ({ date: new Date(Date.UTC(2026, 10, 14 + i)).toISOString().slice(0, 10), open: 90, high: 92 + (i % 7), low: 89, close: 91, volume: 1000, ema10: 90, ema20: 90, sma50: null }));
  const chart = renderToStaticMarkup(h(SetupChart, { setup: "kell", bars, reading: kell() }));
  assert.ok(chart.includes(">Pop<") && chart.includes(">Base<") && !chart.includes("NaN"));
});

test("where the market stands is said in words", () => {
  const m = { index: "Nifty 500", as_of: "2026-12-24", close: 23664, average: 22878, name: "200-day average", above: true, rising: true };
  assert.equal(marketText(m), "The Nifty 500 is above its 200-day average, which is rising."); assert.equal(marketText(null), "");
  assert.equal(marketText({ ...m, above: false }), "The Nifty 500 is below its 200-day average. The method wants the market above it.");
});

test("the wording never tells anyone to trade", () => {
  const words = [...Object.values(STATUS_INFO).flatMap((s) => [s.label, s.hint]), ...checkList(row({}), LIMITS).flatMap((c) => [c.label, c.detail]), ...checkList(vcp(), VCP).flatMap((c) => [c.label, c.detail]), ...STATUSES.map((x) => hintOf("minervini", x)), ...failureOf(failed(), VCP, { nifty_pct: -1, past_fell_back_pct: 40 })!.reasons.flatMap((x) => [x.label, x.detail])].join(" ").toLowerCase();
  assert.ok(!/\b(buy|sell|target|recommend)\b/.test(words));
});

test("the chart draws the level and the stop, and says so when there is nothing to draw", () => {
  const bars: SetupBar[] = Array.from({ length: 40 }, (_, i) => ({ date: new Date(Date.UTC(2026, 10, 14 + i)).toISOString().slice(0, 10), open: 90 + i / 5, high: 92 + i / 5, low: 89 + i / 5, close: 91 + i / 5, volume: 1000, ema10: i > 9 ? 90 : null, ema20: null, sma50: null }));
  const full = renderToStaticMarkup(h(SetupChart, { setup: "qullamaggie", bars, reading: row({}) }));
  assert.ok(full.includes("Level") && full.includes("Ref. stop") && !full.includes("NaN"));
  const waves = renderToStaticMarkup(h(SetupChart, { setup: "minervini", bars, reading: vcp() }));
  assert.ok(waves.includes("15%") && waves.includes("5%") && waves.includes("150-day") && !waves.includes("NaN") && !full.includes("150-day"));
  const boxed = renderToStaticMarkup(h(SetupChart, { setup: "livermore", bars, reading: livermore() }));
  assert.ok(boxed.includes('fill="none" stroke="var(--accent)"') && boxed.includes("21-day") && !boxed.includes("NaN"));
  const mini = renderToStaticMarkup(h(SetupChart, { setup: "qullamaggie", bars, reading: row({}), mini: true }));
  assert.ok(!mini.includes("Ref. stop") && !mini.includes("NaN"));
  assert.match(renderToStaticMarkup(h(SetupChart, { setup: "qullamaggie", bars: bars.slice(0, 1), reading: null })), /Not enough sessions/);
});
