// The wording of the Background jobs page and its pop-ups.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { JobRun, RunStep } from "../../src/pages/jobs/jobsApi";
import { at, count, duration, finish, result } from "../../src/pages/jobs/jobsView";

const step = (s: Partial<RunStep>): RunStep => ({ step: "x", name: "X", does: "", usual: null, status: "running", seconds: 1, left: null, done: null, total: null, unit: "stocks", stocks: null, work: null, error: null, started: null, ended: null, ...s });
const run = (r: Partial<JobRun>): JobRun => ({ id: 1, job: "evening", name: "Evening update", popup: true, trigger: "", session: null, status: "running", started: "2026-12-25T19:00:00+05:30", ended: null, seconds: 1, steps: [], steps_done: 0, steps_total: 3, failed: 0, stocks: null, left: null, expected_end: null, not_timed: 0, percent: 0, ...r });

test("times are short", () => {
  assert.deepEqual([null, 0.2, 45, 89, 90, 360, 3600, 4830].map(duration), ["—", "under 1 s", "45 s", "89 s", "2 min", "6 min", "1 h", "1 h 21 min"]);
});
test("a clock time today, with its day otherwise", () => {
  assert.equal(at("2026-12-25T19:48:03+05:30", "2026-12-25T19:00:00"), "19:48");
  assert.equal(at("2026-12-27T09:00:00+05:30", "2026-12-25T19:00:00"), "Sun 27 Dec, 09:00");
  assert.equal(at(null, "2026-12-25"), "—");
});
test("how far a step is, and what it went through", () => {
  assert.equal(count(step({ done: 1200, total: 2624 })), "1,200 of 2,624 stocks");
  assert.equal(count(step({ status: "ok", done: 2624, total: 2624, stocks: 2616 })), "2,616 stocks");
  assert.equal(count(step({ status: "ok", done: 7, total: 7, unit: "methods" })), "7 methods");
  assert.equal(count(step({})), "");
});
test("no finish time is made up", () => {
  assert.equal(finish(run({ expected_end: "2026-12-25T19:48:00+05:30", left: 360 }), "2026-12-25T19:42:00"), "Done about 19:48, 6 min left");
  assert.equal(finish(run({ not_timed: 1 })), "Finish time not known yet: 1 step has never been timed");
});
test("a failed step is said", () => assert.equal(result(run({ status: "failed", failed: 2, steps_total: 14 })), "2 of 14 steps failed"));
