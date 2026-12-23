// I4: what the business-model card says, and what it must not say.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { BusinessModelView, fmt, type RatioContext, type RatioRow } from "../../src/shared/components/metrics/BusinessModelCard";

const row = (o: Partial<RatioRow>): RatioRow => ({ id: "opm", label: "Operating margin", unit: "%", direction: "higher", formula: "f", source_class: "C",
  value: 20, reason: null, period: "2026-03-31", position: null, peers: { n: 12, median: 15.5, p25: 12, p75: 18, p10: null, p90: null }, ...o });
const ctx = (o: Partial<RatioContext>): RatioContext => ({
  classification: { status: "PROVISIONAL", basic_industry: "Cement", reason: "NSE basic industry: Cement", approved_at: null },
  framework: { id: "bm.cement", type: "business_model", name: "Cement manufacturing", economics: "e", misleading: [] }, secondary: null, candidates: [], turnover: [],
  basis: "CONSOLIDATED", basis_switched: false, fiscal_year: "2026-03-31", ranked: false, first_level: [row({})], supporting: [], valuation: [],
  peers: { count: 12, same_model: 32, approved: 0, names: [] }, rules: { median: 4, quartiles: 10, tails: 20 }, source: "s", ...o });
const html = (d: RatioContext) => renderToStaticMarkup(h(BusinessModelView, { d }));

test("figures carry their unit", () => {
  assert.equal(fmt(12.345, "%"), "12.3%"); assert.equal(fmt(0.8, "x"), "0.80x"); assert.equal(fmt(96.4, "days"), "96 days"); assert.equal(fmt(null, "%"), "—");
});
test("a provisional model says so and gives no position", () => {
  const s = html(ctx({}));
  assert.match(s, /Provisional/); assert.match(s, /nobody has confirmed it/); assert.doesNotMatch(s, /third|Position/);
});
test("an approved model shows the position without a good or bad colour", () => {
  const s = html(ctx({ classification: { status: "CURATED", basic_industry: "Cement", reason: "Approved by a person", approved_at: "2026-12-23" }, ranked: true, first_level: [row({ position: "lower" })] }));
  assert.match(s, /Lower third/); assert.doesNotMatch(s, /accent-red/);
});
test("too few peers and missing figures are said in words", () => {
  const s = html(ctx({ first_level: [row({ peers: { n: 3, median: null, p25: null, p75: null, p10: null, p90: null } }), row({ id: "x", value: null, reason: "No verified EBITDA is stored", peers: null })] }));
  assert.match(s, /Too few comparable peers \(3\)/); assert.match(s, /No verified EBITDA is stored/); assert.match(s, /1 ratio has no figure/);
});
test("bands are labelled as not regulatory", () => {
  const s = html(ctx({ classification: { status: "BAND", basic_industry: "Bank", reason: "r", approved_at: null },
    framework: { id: "band.banks", type: "industry_band", name: "Banks", economics: "e", misleading: [] },
    first_level: [row({ label: "Net NPA", value: 0.4, peers: null, band: "good", good: { op: "max", value: 0.7 }, fair: { op: "max", value: 1.5 } })] }));
  assert.match(s, /≤ 0\.7%/); assert.match(s, /Within the good band/); assert.match(s, /not regulatory limits/);
});
