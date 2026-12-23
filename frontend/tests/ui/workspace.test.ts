// The three sides of the app: which side a page is on, and that a shared page keeps the side it was opened from.
import assert from "node:assert/strict";
import { test } from "node:test";
import { SIDES, sideOf } from "../../src/daylight/WorkspaceSwitch";

test("each page has its side", () => {
  assert.equal(sideOf("explore", "trading"), "investing");
  assert.equal(sideOf("macro", "trading"), "investing");
  assert.equal(sideOf("technical", "investing"), "trading");
  assert.equal(sideOf("daily", "investing"), "trading");
  assert.equal(sideOf("fno", "investing"), "fno");
});
test("Portfolio, AI and Assumptions stay on the side already open", () => {
  for (const p of ["portfolio", "assistant", "assumptions"] as const) {
    assert.equal(sideOf(p, "investing"), "investing");
    assert.equal(sideOf(p, "trading"), "trading");
    assert.equal(sideOf(p, "fno"), "investing");      // F&O has none of them
  }
});
test("each side opens on one of its own pages the first time", () => {
  for (const s of SIDES) assert.equal(sideOf(s.first, "investing"), s.id);
});
