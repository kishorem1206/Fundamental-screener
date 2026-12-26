// E3: the Elliott Wave tab's helpers (cells, views, filters, chips, wording) and the count drawn on the SVG chart.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { EwCandle, EwCount, EwMatrix } from "../../src/pages/technical/elliottApi";
import {
  cellTitle, chipClass, decodeCell, decodeMatrix, NO_FILTERS, passes, PART_INFO, scenario, SETUP_INFO, STATE_INFO, VIEWS,
} from "../../src/pages/technical/elliottView";
import { ElliottChart, pointIndex } from "../../src/pages/technical/components/ElliottChart";

const CELL = ["status", "setup", "direction", "pattern", "state", "zone_low", "zone_high", "zone_n", "invalidation",
  "inval_pct", "inval_atr", "zone_pct", "total", "close_call", "alt_setup", "alt_direction", "parts"];
const cell = (o: Record<string, unknown>) => CELL.map((k) => (k in o ? o[k] : null)) as (string | number | boolean | null | number[])[];
const MATRIX: EwMatrix = {
  timeframes: ["1M", "1W", "1D", "4H", "1H"], cell: CELL, parts: ["structure", "confluence", "confirmation", "agreement", "room"],
  scanned_at: "2026-12-11T01:00:00+05:30", disclaimer: "x",
  rows: [
    { id: "NSE:AAA", sym: "AAA", name: "Aaa Ltd", sector: "Energy", mcap: 1, mcap_cat: "LARGE_CAP", idx: ["nifty-50", "nifty-500"], price: 100, chg: 1,
      traded: 5e8, best: "1D", total: 70, intraday: true, limited: false,
      tf: { "1D": cell({ status: "OK", setup: "W2", direction: "up", pattern: "impulse", state: "TESTING", zone_low: 95, zone_high: 98, zone_n: 3,
                         invalidation: 90, inval_pct: 10, inval_atr: 2.5, zone_pct: -1, total: 70, close_call: false, alt_setup: "B", alt_direction: "up",
                         parts: [24, 20, 12, 7.5, 6.5] }),
            "1W": ["INSUFFICIENT_DATA"] } },
    { id: "NSE:BBB", sym: "BBB", name: "Bbb Ltd", sector: "IT", mcap: 1, mcap_cat: "SMALL_CAP", idx: [], price: 50, chg: -1,
      traded: 2e6, best: "1D", total: 40, intraday: false, limited: true,
      tf: { "1D": cell({ status: "OK", setup: "C", direction: "down", pattern: "zigzag", state: "NEAR_PROJECTION", zone_low: 40, zone_high: 42, zone_n: 2,
                         invalidation: 60, inval_pct: 20, inval_atr: 6, zone_pct: 0, total: 40, close_call: true, alt_setup: "W3", alt_direction: "down",
                         parts: [20, 14, 4, 0, 2] }),
            "1M": ["NO_COUNT", null, null, null, "INVALIDATED"] } },
  ],
};

test("cells decode by the matrix's own field list; a timeframe without a count is its status", () => {
  const items = decodeMatrix(MATRIX);
  const c = items[0].cells["1D"]!;
  assert.equal(c.setup, "W2"); assert.equal(c.zone_n, 3); assert.deepEqual(c.parts, [24, 20, 12, 7.5, 6.5]);
  assert.deepEqual(items[0].cells["1W"], { status: "INSUFFICIENT_DATA" });
  assert.equal(items[1].cells["1M"]!.state, "INVALIDATED");
  assert.equal(decodeCell(CELL, undefined), undefined);
  assert.equal(scenario(c), "W2 ↑");
});

test("strict views exclude legacy setups, conflicts and invalidations even with high scores", () => {
  const pick = (id: string) => VIEWS.find((v) => v.id === id)!;
  const c = { status: "OK", setup: "W5_DONE", total: 100 };
  assert.ok(pick("all").test(c) && pick("w5").test(c) && !pick("abc").test(c));
  assert.ok(pick("abc").test({ ...c, setup: "ABC_DONE" }));
  assert.ok(!pick("all").test({ ...c, setup: "W3" }));
  assert.ok(!pick("all").test({ ...c, state: "INVALIDATED" }));
  assert.ok(!pick("all").test({ ...c, close_call: true }));
  assert.ok(pick("watch").test({ status: "DEVELOPING" }));
  assert.ok(pick("review").test({ status: "REVIEW" }));
  assert.equal(decodeMatrix(MATRIX).filter(x => pick("all").test(x.cells["1D"])).length, 0);
});

test("filters: universe, value, short history, count with or without alternates, direction, relationships, room, agreement", () => {
  const [a, b] = decodeMatrix(MATRIX);
  const f = { ...NO_FILTERS, hideLimited: false };
  assert.ok(passes(a, "1D", f) && passes(b, "1D", f));
  assert.ok(!passes(b, "1D", NO_FILTERS));                                   // short history hidden by default
  assert.ok(passes(a, "1D", { ...f, universe: "nifty-50" }) && !passes(b, "1D", { ...f, universe: "nifty-50" }));
  assert.ok(!passes(b, "1D", { ...f, minValueCr: 1 }));                      // ₹0.2 Cr traded
  assert.ok(!passes(b, "1D", { ...f, setups: ["W3"] }) && passes(b, "1D", { ...f, setups: ["W3"], includeAlternates: true }));
  assert.ok(!passes(a, "1D", { ...f, direction: "down" }));
  assert.ok(passes(a, "1D", { ...f, minRelations: 3 }) && !passes(b, "1D", { ...f, minRelations: 3 }));
  assert.ok(passes(a, "1D", { ...f, maxInvalPct: 12 }) && !passes(b, "1D", { ...f, maxInvalPct: 12 }));
  assert.ok(passes(a, "1D", { ...f, minAgreement: 0.5 }) && !passes(b, "1D", { ...f, minAgreement: 0.5 }));
  assert.ok(!passes(a, "1W", { ...f, setups: ["W2"] }));                     // no count on 1W
});

test("chips: grey pill at the zone, plain elsewhere, red when broken, muted with no count", () => {
  const [a, b] = decodeMatrix(MATRIX);
  assert.equal(chipClass(a.cells["1D"]), "q4");
  assert.equal(chipClass(a.cells["1W"]), "qx");
  assert.equal(chipClass(b.cells["1M"]), "q0");
  assert.equal(chipClass({ status: "OK", state: "FORMING" }), "q2");
  assert.ok(cellTitle("1H").includes("not scanned"));
});

test("the wording never says buy, sell, entry, stop-loss or target", () => {
  const words = [...Object.values(SETUP_INFO).map((x) => x.label), ...Object.values(STATE_INFO).flatMap((x) => [x.label, x.hint]),
    ...VIEWS.flatMap((v) => [v.label, v.hint]), ...PART_INFO.flatMap((p) => [p.label, p.hint])].join(" ").toLowerCase();
  assert.ok(!/\b(buy|sell|entry|stop[- ]loss|target)\b/.test(words), words);
});

const day = (i: number) => new Date(Date.UTC(2026, 0, 1 + i)).toISOString().slice(0, 10);
const CANDLES: EwCandle[] = Array.from({ length: 40 }, (_, i) => {
  const c = 100 + 10 * Math.sin(i / 4);
  return { t: 1767225600 + i * 86400, date: day(i), o: c - 0.5, h: c + 1, l: c - 1, c, v: 1000, done: i < 39, partial: false, ewo: i > 34 ? c - 100 : null };
});
const COUNT = {
  setup: "W3", name: "Wave 3 developing", family: "impulse", pattern: "impulse", pattern_name: "impulse", direction: "up", degree: "minor",
  rare: false, early: false, rules: [], ratios: [], fit: {}, validity: 70, levels: [], structure_ref: null, state: "FORMING",
  distance: { zone_pct: 3, zone_atr: 1, inval_pct: 5, inval_atr: 2 }, implication: "up", context: "up", completed_in_zone: true, why: [],
  points: [{ i: 6, date: day(6), price: 91, label: "0" }, { i: 12, date: day(12), price: 110, label: "1" }, { i: 20, date: day(20), price: 99, label: "2" },
           { i: 30, date: day(30), price: 108, label: "3", confirmed: false }, { i: 99, date: "2030-01-01", price: 1, label: "x" }],
  zone: { low: 112, high: 115, n: 2, strength: 2, single: false, members: [] },
  projection: { price: 113.5, label: "161.8% of W1 from W2's end" },
  invalidation: { price: 99, side: "below", rule: "a move back beyond W2's end means W2 is still running" },
} as unknown as EwCount;

test("points map to candles by date; one outside the candles is left out", () => {
  assert.deepEqual(pointIndex(CANDLES, COUNT.points), [6, 12, 20, 30, -1]);
});

test("the chart draws the wave labels, the zone, the projection and the invalidation line", () => {
  const html = renderToStaticMarkup(h(ElliottChart, { candles: CANDLES, count: COUNT, alternates: [], showProjection: true }));
  const t = html.replace(/<[^>]+>/g, " ").replace(/&#x27;/g, "'").replace(/&amp;/g, "&").replace(/\s+/g, " ");
  for (const s of [" 0 ", " 1 ", " 2 ", " 3? ", "zone ₹112.00–115.00 · 2 independent relationships", "161.8% of W1 from W2's end · ₹113.50", "count invalid below ₹99.00"])
    assert.ok(t.includes(s), s);
  assert.ok(!/(?<!&)#[0-9a-f]{3,8}\b/i.test(html), "theme tokens only, no hex colours");
  const off = renderToStaticMarkup(h(ElliottChart, { candles: CANDLES, count: COUNT, showZone: false, showProjection: false }));
  assert.ok(!off.includes('aria-label="Fibonacci zone"') && !off.includes("161.8% of W1") && off.includes('aria-label="Invalidation"'));
});
