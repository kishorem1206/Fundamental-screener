// D2: the settings each tool has, and that the renderer honours them (line style, opacity, ends, extend, middle point,
// background, text). A drawing without the new keys draws exactly as before (the geometry snapshot guards that).
import assert from "node:assert/strict";
import { test } from "node:test";
import { LINE_FAMILY, bgOf, dashOf, decorate, fontOf, sectionsFor, strokeOf } from "../../src/pages/technical/chart/drawings/settings";
import { TOOLS } from "../../src/pages/technical/chart/drawings/tools";
import { H, W, drawingOf, env, recordingCtx, tAt, xyOf } from "./fixtures";

const withStyle = (kind: string, style: Record<string, unknown>, extra: Record<string, unknown> = {}) => {
  const d = drawingOf(kind, undefined, extra);
  return { ...d, style: { ...d.style, ...style } };
};

test("every tool has Coordinates and Visibility, and something to style", () => {
  for (const k of Object.keys(TOOLS)) {
    const s = sectionsFor(k);
    assert.ok(s.has("coordinates") && s.has("visibility"), k);
    assert.ok(["line", "color", "background", "textBox"].some((x) => s.has(x as never)), `${k} has nothing to style`);
  }
  for (const k of LINE_FAMILY) for (const x of ["ends", "extend", "middle", "priceLabels", "text"]) assert.ok(sectionsFor(k).has(x as never), `${k} ${x}`);
});

test("line style: solid, dashed, dotted; the old dash flag reads as dashed", () => {
  assert.deepEqual(dashOf(withStyle("trendline", {})), []);
  assert.deepEqual(dashOf(withStyle("trendline", { lineStyle: "dashed" })), [6, 4]);
  assert.deepEqual(dashOf(withStyle("trendline", { lineStyle: "dotted" })), [1.5, 3]);
  assert.deepEqual(dashOf(withStyle("trendline", { dash: true })), [6, 4]);
});

test("line opacity and a background separate from the line", () => {
  assert.equal(strokeOf(withStyle("trendline", { color: "#2962ff" })), "#2962ff");
  assert.equal(strokeOf(withStyle("trendline", { color: "#2962ff", opacity: 0.5 })), "rgba(41, 98, 255, 0.5)");
  assert.equal(bgOf(withStyle("rect", { color: "#2962ff" }), 0.12), "rgba(41, 98, 255, 0.12)");          // as before D2
  assert.equal(bgOf(withStyle("rect", { color: "#2962ff", bg: "#9c27b0", bgOpacity: 0.3 }), 0.12), "rgba(156, 39, 176, 0.3)");
  const { ctx, ops } = recordingCtx(), d = withStyle("rect", { bg: "#9c27b0", bgOpacity: 0.3 });
  TOOLS.rect.render(ctx, d, env(), xyOf(d));
  assert.ok(ops.some((o) => o.op === "fillRect"));
});

test("fonts: bold and italic", () => {
  assert.equal(fontOf(withStyle("text", {}), 13), "13px sans-serif");
  assert.equal(fontOf(withStyle("text", { bold: true, italic: true }), 16), "italic bold 16px sans-serif");
});

test("extend: a trendline reaches the pane's edges; an extended line can be cut back; a ray always runs right", () => {
  const seg = (k: string, style: Record<string, unknown>) => { const d = withStyle(k, style); return TOOLS[k].geom(d, env(), xyOf(d)).segs[0]; };
  const base = seg("trendline", {}), P = xyOf(drawingOf("trendline"));
  assert.deepEqual([base[0], base[1], base[2], base[3]], [P[0][0], P[0][1], P[1][0], P[1][1]]);    // unchanged by default
  const right = seg("trendline", { extendRight: true });
  assert.ok(Math.abs(right[2] - W) < 1e-6 || Math.abs(right[3]) < 1e-6 || Math.abs(right[3] - H) < 1e-6, `right end ${right}`);
  assert.deepEqual([right[0], right[1]], [P[0][0], P[0][1]]);
  const left = seg("trendline", { extendLeft: true });
  assert.ok(Math.abs(left[0]) < 1e-6 || Math.abs(left[1]) < 1e-6 || Math.abs(left[1] - H) < 1e-6, `left end ${left}`);
  const cut = seg("extended_line", { extendLeft: false, extendRight: false });
  assert.deepEqual([cut[0], cut[1], cut[2], cut[3]], [P[0][0], P[0][1], P[1][0], P[1][1]]);
  const ray = seg("ray", { extendRight: false });
  assert.notEqual(ray[2], P[1][0]);                                                                  // a ray is a ray
});

test("arrow ends, the middle point and text along the line are drawn on top", () => {
  const P = xyOf(drawingOf("trendline"));
  const count = (style: Record<string, unknown>, text: string | null = null) => {
    const { ctx, ops, texts } = recordingCtx();
    decorate(ctx, withStyle("trendline", style, { text }), P, env(), false);
    return { fills: ops.filter((o) => o.op === "fill").length, arcs: ops.filter((o) => o.op === "arc").length, texts };
  };
  assert.deepEqual(count({}), { fills: 0, arcs: 0, texts: [] });
  assert.equal(count({ leftEnd: "arrow", rightEnd: "arrow" }).fills, 2);
  assert.equal(count({ middlePoint: true }).arcs, 1);
  assert.deepEqual(count({}, "Breakout").texts, ["Breakout"]);
  const { ctx, texts } = recordingCtx();                                                             // a horizontal line's text
  const h = withStyle("hline", {}, { text: "Support", points: [{ t: tAt(50), p: 150 }] });
  decorate(ctx, h, xyOf(h), env(), false);
  assert.deepEqual(texts, ["Support"]);
});

test("text tool: background, border and wrapping", () => {
  const { ctx, ops, texts } = recordingCtx();
  const d = withStyle("text", { textBg: "#ffffff", textBorder: "#707070", wrap: true }, { text: "word ".repeat(60).trim() });
  TOOLS.text.render(ctx, d, env(), xyOf(d));
  assert.ok(ops.some((o) => o.op === "fillRect") && ops.some((o) => o.op === "strokeRect"));
  assert.ok(texts.length > 1, "long text wrapped onto several lines");
});
