// R0: the shared metric components show what they are given, without reformatting it. They add a definition line,
// peer context, honesty chips and a range marker.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { HonestyChip, MetricHead, MetricRow } from "../../src/shared/components/metrics/MetricRow";
import { RangeBar } from "../../src/shared/components/metrics/RangeBar";

const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();

test("a metric row shows the value as given, its definition, and the peer context", () => {
  const html = renderToStaticMarkup(h(MetricRow, {
    label: "EBITDA Margin", definition: "EBITDA ÷ revenue", value: "27.1%",
    peer: { median: "18.0%", p25: "8.0%", p75: "20.0%", n: 45 }, chips: ["reported"],
  }));
  const t = text(html);
  assert.ok(t.includes("EBITDA Margin") && t.includes("EBITDA ÷ revenue") && t.includes("27.1%"), t);
  assert.ok(t.includes("Median 18.0% · P25–P75 8.0%–20.0% · n 45"), t);
  assert.ok(t.includes("Reported"));
  assert.ok(html.includes('class="num'), "value in the number face");
});

test("a missing value stays a dash; no peer context means an empty cell", () => {
  const t = text(renderToStaticMarkup(h(MetricRow, { label: "PEG", value: "—" })));
  assert.equal(t, "PEG —");
});

test("only the median, with its own label (the P/E benchmark case)", () => {
  const t = text(renderToStaticMarkup(h(MetricRow, { label: "P/E", value: "17.8x", peer: { median: "24.0x (aggregate)", label: "Benchmark" } })));
  assert.ok(t.endsWith("Benchmark 24.0x (aggregate)"), t);
});

test("honesty chips say what kind of number it is", () => {
  const html = renderToStaticMarkup(h(HonestyChip, { kind: "theoretical" }));
  assert.ok(text(html) === "Theoretical" && html.includes("never an order"));
});

test("column heads line up with the rows", () => {
  const t = text(renderToStaticMarkup(h(MetricHead, { cols: ["Metric", "Company", "Peer median", "Percentile"] })));
  assert.equal(t, "Metric Company Peer median Percentile");
});

test("range bar: the marker sits in proportion, clamped to the ends; the band covers P25–P75", () => {
  const left = (html: string) => Number(/left:calc\(([\d.]+)%/.exec(html)?.[1]);
  assert.equal(left(renderToStaticMarkup(h(RangeBar, { lo: 1972, hi: 3204, value: 2664.6 }))).toFixed(1), "56.2");
  assert.equal(left(renderToStaticMarkup(h(RangeBar, { lo: 0, hi: 10, value: 15 }))), 100);
  const band = renderToStaticMarkup(h(RangeBar, { lo: 0, hi: 40, value: 27, bandLo: 8, bandHi: 20 }));
  assert.ok(band.includes("left:20%") && band.includes("width:30%"), band);
  assert.ok(!renderToStaticMarkup(h(RangeBar, { lo: 0, hi: 10, value: null })).includes("marker"));
});
