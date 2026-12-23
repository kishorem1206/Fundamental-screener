// Phase I0: the Sector tab's metrics and red-flag colours (HIGH red, MEDIUM amber, LOW neutral).
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import SectorSection from "../../src/pages/full-analysis/tabs/SectorSection";
import type { FullAnalysis } from "../../src/types";

const render = (sector_analysis: unknown) =>
  renderToStaticMarkup(h(SectorSection, { analysis: { sector_analysis } as unknown as FullAnalysis }));
const flag = (severity: string | undefined, triggered = true) =>
  render({ sector_matched: true, red_flags: [{ name: "A flag", triggered, severity, message: "why" }] });

test("a HIGH flag is red, MEDIUM amber, LOW and unknown neutral", () => {
  assert.match(flag("HIGH"), /color:var\(--accent-red\)/);
  assert.doesNotMatch(flag("HIGH"), /accent-yellow/);
  assert.match(flag("CRITICAL"), /color:var\(--accent-red\)/);
  assert.match(flag("MEDIUM"), /color:var\(--accent-yellow\)/);
  assert.doesNotMatch(flag("MEDIUM"), /accent-red/);
  for (const s of ["LOW", undefined]) assert.doesNotMatch(flag(s), /accent-(red|yellow)/);
});

test("a flag that is not triggered is not shown", () => {
  assert.doesNotMatch(flag("HIGH", false), /A flag/);
});

test("bank metrics show their value and status; a missing one shows a dash, not a rating", () => {
  const html = render({ sector_matched: true, key_metrics: [
    { name: "nim", value: 3.35, unit: "%", status: "GOOD" }, { name: "slippage_ratio", value: null, unit: "%", status: "N/A" }] });
  assert.match(html, /3\.35%/);
  assert.match(html, /Good/);
  assert.match(html, /slippage_ratio[\s\S]*N\/A[\s\S]*—/);
});
