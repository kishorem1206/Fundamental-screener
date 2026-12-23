// U1: the tool registry. 89 tools, unique kinds, every group known, and how many points each needs (pinned: a change
// here changes how a tool is placed, so it has to be made on purpose).
import assert from "node:assert/strict";
import { test } from "node:test";
import { GROUP_ORDER, TOOLS } from "../../src/pages/technical/chart/drawings/tools";

const NEED: Record<string, number> = {
  trendline: 2, ray: 2, info_line: 2, extended_line: 2, trend_angle: 2, hline: 1, horizontal_ray: 1, vline: 1, crossline: 1,
  channel: 3, regression: 2, flat_channel: 3, disjoint_channel: 3,
  price_range: 2, date_range: 2, measure: 2,
  arrow_marker: 2, arrow: 2, arrow_up: 1, arrow_down: 1,
  freehand: 0, highlighter: 0,
  rect: 2, rotated_rect: 3, path: -1, circle: 2, ellipse: 2, polyline: -1, triangle: 3, arc: 3, curve: 3, double_curve: 4,
  text: 1, note: 1, price_note: 2, pin: 1, table: 1, callout: 2, comment: 1, price_label: 1, signpost: 2, flag_mark: 1,
  image: 2, idea: 1, emoji: 1,
  fib_retracement: 2, fib_extension: 3, fib_channel: 3, fib_time_zone: 2, fib_speed_fan: 2, trend_fib_time: 3, fib_circles: 2,
  fib_spiral: 2, fib_speed_arcs: 2, fib_wedge: 3, pitchfan: 3,
  pitchfork: 3, schiff_pitchfork: 3, modified_schiff_pitchfork: 3, inside_pitchfork: 3,
  gann_box: 2, gann_square_fixed: 2, gann_square: 2, gann_fan: 2,
  xabcd: 5, cypher: 5, abcd: 4, triangle_pattern: 4, three_drives: 7, head_shoulders: 7,
  elliott_impulse: 6, elliott_correction: 4, elliott_triangle: 6, elliott_double_combo: 4, elliott_triple_combo: 6,
  cyclic_lines: 2, time_cycles: 2, sine_line: 2,
  long_position: 1, short_position: 1, position_forecast: 2, bars_pattern: 2, ghost_feed: -1, sector: 3,
  anchored_text: 1, anchored_note: 1,
  anchored_vwap: 1, fixed_range_vp: 2, anchored_vp: 1,
};

test("the registry holds 89 tools with unique kinds", () => {
  const kinds = Object.keys(TOOLS);
  assert.equal(kinds.length, 89);
  assert.equal(new Set(kinds).size, 89);
});

test("every tool's group is on the rail", () => {
  const groups = new Set(GROUP_ORDER.map((g) => g.id));
  for (const t of Object.values(TOOLS)) assert.ok(groups.has(t.group), `${t.kind} is in unknown group ${t.group}`);
});

test("points needed per tool are as pinned", () => {
  const got = Object.fromEntries(Object.values(TOOLS).map((t) => [t.kind, t.need]));
  assert.deepEqual(got, NEED);
});

test("every tool has a label, geometry and a renderer", () => {
  for (const t of Object.values(TOOLS)) {
    assert.ok(t.label, t.kind);
    assert.equal(typeof t.geom, "function", t.kind);
    assert.equal(typeof t.render, "function", t.kind);
  }
});
