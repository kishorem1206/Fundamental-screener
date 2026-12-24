// Unit tests for the chart views' derived figures (Daylight phase 13): src/pages/technical/chart/screens/derive.ts.
// Compiles the file with esbuild (already installed with Vite) and checks it with Node's own test runner:
//   node scripts/test-chart-views.mjs
// The expected values are the 8 Dec 2026 RELIANCE readings the mockups were drawn from, worked out by hand.
import { build } from "esbuild";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import test from "node:test";
import assert from "node:assert/strict";

const here = dirname(fileURLToPath(import.meta.url));
const dir = mkdtempSync(join(tmpdir(), "chart-views-"));
const out = join(dir, "derive.mjs");
await build({ entryPoints: [join(here, "../src/pages/technical/chart/screens/derive.ts")], outfile: out, format: "esm", bundle: true, platform: "node", logLevel: "silent" });
const d = await import(pathToFileURL(out).href);
process.on("exit", () => rmSync(dir, { recursive: true, force: true }));
const near = (a, b, tol = 0.01) => assert.ok(Math.abs(a - b) <= tol, `${a} is not within ${tol} of ${b}`);

test("dial: (bullish − bearish) ÷ total and the direction bands", () => {
  near(d.lean({ bullish: 12, bearish: 6, neutral: 8 }), 6 / 26);                // Summary, 1D
  assert.equal(d.band(d.lean({ bullish: 12, bearish: 6, neutral: 8 })).word, "Leaning bullish");
  assert.equal(d.band(d.lean({ bullish: 2, bearish: 1, neutral: 8 })).word, "Neutral");             // 1/11 = 0.09
  assert.equal(d.band(d.lean({ bullish: 10, bearish: 5, neutral: 0 })).word, "Leaning bullish");    // 0.33
  assert.equal(d.band(0.51).word, "Strongly bullish");
  assert.equal(d.band(-0.1).word, "Neutral");
  assert.equal(d.band(-0.11).word, "Leaning bearish");
  assert.equal(d.band(-0.6).word, "Strongly bearish");
  assert.equal(d.lean({ bullish: 0, bearish: 0, neutral: 0 }), 0);
  near(d.needleAngle(0), Math.PI / 2); near(d.needleAngle(1), 0); near(d.needleAngle(-1), Math.PI);
  for (const w of ["buy", "sell"]) for (const x of [-1, -0.3, 0, 0.3, 1]) assert.ok(!d.band(x).word.toLowerCase().includes(w));
});

test("moving averages: rails, close vs average and the closest three", () => {
  assert.equal(d.railOf("SMA 10"), "SMA"); assert.equal(d.railOf("EMA 200"), "EMA"); assert.equal(d.railOf("Hull MA 9"), "Other");
  assert.equal(d.shortMa("SMA 50"), "50"); assert.equal(d.shortMa("Ichimoku base 26"), "Ichimoku"); assert.equal(d.shortMa("Hull MA 9"), "Hull 9");
  near(d.vsAvg(1327.1, 1359.77), -2.40); near(d.vsAvg(1327.1, 1324.92), 0.16);
  const c = d.closest([{ name: "SMA 30", value: 1322.62 }, { name: "EMA 30", value: 1324.92 }, { name: "Hull MA 9", value: 1324.84 }, { name: "SMA 10", value: 1359.77 }], 1327.1);
  assert.deepEqual(c.map((x) => x.name), ["EMA 30", "Hull MA 9", "SMA 30"]);
  assert.deepEqual(d.oscScale("RSI (14)").zones, [30, 70]); assert.deepEqual(d.oscScale("Williams %R (14)").zones, [-80, -20]);
  assert.deepEqual(d.oscScale("Stochastic RSI fast (3, 3, 14, 14)").zones, [20, 80]); assert.equal(d.oscScale("Momentum (10)"), null);
});

const Y = (year, months, ret, partial = false) => ({ year, months, return: ret, partial, path: [] });
const years = [
  Y(2024, [10.4, 2.4, 1.7, -1.3, -2.5, 9.4, -3.8, 0.3, -2.2, -9.8, -3.0, -5.9], -5.96),
  Y(2025, [4.1, -5.1, 6.3, 10.2, 1.1, 5.6, -7.4, -2.4, 0.5, 9.0, 5.5, 0.2], 29.2),
  Y(2026, [-11.1, -0.1, -3.6, 6.5, -7.7, -2.1, 1.1, -2.4, -7.0, -1.9, 18.8, -4.1], -15.49, true),
];
test("seasonals: month stats, strongest and weakest, full years up", () => {
  const dec = d.monthStat(years, 11);
  near(dec.average, (-5.9 + 0.2 - 4.1) / 3); assert.equal(dec.up, 1); assert.equal(dec.of, 3);
  assert.deepEqual(dec.best, { year: 2025, v: 0.2 }); assert.deepEqual(dec.worst, { year: 2024, v: -5.9 });
  const s = d.monthStats(years), sw = d.strongestWeakest(s);
  assert.equal(sw.strongest.month, 10);                                        // Nov: (−3.0 + 5.5 + 18.8) / 3 = 7.1
  assert.equal(sw.weakest.month, 6);                                           // Jul: (−3.8 − 7.4 + 1.1) / 3 = −3.37
  const f = d.fullYears(years);
  assert.equal(f.up, 1); assert.equal(f.of, 2); assert.equal(f.best.year, 2025); assert.equal(f.worst.year, 2024);
  assert.equal(d.monthStat([Y(2020, Array(12).fill(null), 0)], 0).average, null);
});

test("news: busiest stretch and the quarter a results day reports", () => {
  const at = (s) => ({ published_at: `${s}T06:00:00+00:00`, source: "Mint" });
  const items = ["2026-10-30", "2026-10-30", "2026-10-30", "2026-10-31", "2026-11-02", "2026-11-02", "2026-11-24", "2026-12-07"].map(at);
  assert.deepEqual(d.busiest(items), { from: "2026-10-30", to: "2026-11-02", n: 6 });
  assert.equal(d.busiest(items.slice(-3)), null);                              // fewer than 4 within 4 days
  assert.equal(d.quarterBefore("2026-10-30"), "FY27 Q2"); assert.equal(d.quarterBefore("2026-07-17"), "FY27 Q1");
  assert.equal(d.quarterBefore("2026-04-24"), "FY26 Q4"); assert.equal(d.quarterBefore("2026-01-16"), "FY26 Q3");
  assert.deepEqual(d.sourceSplit([{ source: "Mint" }, { source: "ET" }, { source: "ET" }]), [["ET", 2], ["Mint", 1]]);
});

test("filings: latest results and the gap card", () => {
  const f = [
    { kind: "interim", category: "earnings", date: "2026-07-17", period: "FY27 Q1", title: "x" },
    { kind: "transcript", category: "earnings", date: "2026-07-19", period: "FY27 Q1", title: "x" },
    { kind: "interim", category: "earnings", date: "2026-04-24", period: "FY26 Q4", title: "x" },
    { kind: "annual", category: "reports", date: "2026-05-28", period: "FY26", title: "x" },
  ];
  const l = d.latestResults(f); assert.equal(l.period, "FY27 Q1"); assert.equal(l.date, "2026-07-17"); assert.equal(l.items.length, 2);
  const news = [{ headline: "Reliance Industries Q2 results 2026: profit up", published_at: "2026-10-30T10:00:00Z" }];
  assert.deepEqual(d.resultsGap(f, news), { period: "FY27 Q2", date: "2026-10-30" });
  assert.equal(d.resultsGap([...f, { kind: "interim", category: "earnings", date: "2026-10-30", period: "FY27 Q2", title: "x" }], news), null);
  assert.equal(d.resultsGap(f, [{ headline: "Shares rally", published_at: "2026-11-02T00:00:00Z" }]), null);
});

test("financials: CAGR, YoY, interest cover and the waterfall", () => {
  const rev = [1055780, 962820, 899041, 876396, 694673, 466307, 596679, 568337, 390823, 303954, 272583, 374372];
  near(d.cagr(rev, 5), 17.8, 0.1); near(d.cagr(rev, 10), 14.5, 0.1);         // the mockup's 5-yr 17.8%, 10-yr 14.5%
  assert.equal(d.cagr([100, 50, null], 2), null); assert.equal(d.cagr([100, -5], 1), null);
  near(d.yoy(rev, "₹ Cr").v, 9.65, 0.01); assert.deepEqual(d.yoy([17, 17], "%"), { v: 0, pts: true });
  near(d.interestCover(123162, 27061), 5.55, 0.01); assert.equal(d.interestCover(10, 0), null);
  const w = d.waterfall({ revenue: 1055780, op: 179065, other: 28846, interest: 27061, dep: 57688, pbt: 123162, net: 95754 });
  assert.equal(w.length, 7); assert.equal(w[5].value, -(123162 - 95754));      // tax worked out as PBT − net profit
  near(w[0].pctOfRevenue, 16.96, 0.01); near(w[6].pctOfRevenue, 9.07, 0.01);
  near(d.waterfallGap(w), 0, 1);                                               // 179,065 + 28,846 − 27,061 − 57,688 = 123,162
  near(w[4].value + w[5].value, w[6].value);                                   // PBT − tax = net profit
});

test("options: days left, ±1σ, largest OI, biggest change, thin strikes", () => {
  assert.equal(d.daysLeft("29-Dec-2026", "08-Dec-2026 15:45:00"), 21);
  near(d.sigmaMove(1327.1, 24.0, 21), 76.4, 0.1);                              // the mockup's ±76
  const rows = [
    { strike: 1340, ce: { oi: 15829, chg_oi: 2886, volume: 16426, iv: 24.2 }, pe: { oi: 7529, chg_oi: 314, volume: 6500, iv: 23.9 } },
    { strike: 1350, ce: { oi: 29799, chg_oi: 3299, volume: 17032, iv: 24.3 }, pe: { oi: 10388, chg_oi: 432, volume: 4341, iv: 24.0 } },
    { strike: 1400, ce: { oi: 32311, chg_oi: 845, volume: 19249, iv: 25.4 }, pe: { oi: 8757, chg_oi: 85, volume: 938, iv: 24.5 } },
    { strike: 1450, ce: { oi: 7587, chg_oi: -67, volume: 5488, iv: 26.6 }, pe: { oi: 1245, chg_oi: 4, volume: 16, iv: 22.9 } },
  ];
  assert.deepEqual(d.largestOi(rows, "ce").map((x) => x.strike), [1400, 1350, 1340]);
  assert.deepEqual(d.largestOi(rows, "pe").map((x) => x.strike), [1350, 1400, 1340]);
  assert.deepEqual(d.biggestChange(rows, 3).map((x) => `${x.side}${x.strike}`), ["ce1350", "ce1340", "ce1400"]);
  assert.deepEqual(d.thinStrikes(rows), [{ strike: 1450, side: "pe", volume: 16 }]);
});

test("history: stage runs and percentile", () => {
  const runs = d.stageRuns([{ month: "2024-01", stage: 2 }, { month: "2024-02", stage: 2 }, { month: "2024-03", stage: 3 }, { month: "2024-04", stage: null }]);
  assert.deepEqual(runs.map((r) => [r.stage, r.months]), [[null, 1], [3, 1], [2, 2]]);
  assert.equal(runs[2].from, "2024-01"); assert.equal(runs[2].to, "2024-02");
  assert.equal(d.percentile([10, 20, 30, 40], 30), 75);
});

test("volatility: HV series and its percentile", () => {
  const flat = Array(30).fill(100);
  assert.equal(d.hvSeries(flat, 20)[19], null); assert.equal(d.hvSeries(flat, 20)[20], 0);
  const alt = Array.from({ length: 25 }, (_, i) => (i % 2 ? 101 : 100));      // ±1% every day
  const hv = d.hvSeries(alt, 20)[24];
  const lr = Math.log(101 / 100);                                              // returns alternate +lr, −lr: σ = lr
  near(hv, lr * Math.sqrt(252) * 100, 0.01);                                   // 252 trading days, as on the F&O pages
});
