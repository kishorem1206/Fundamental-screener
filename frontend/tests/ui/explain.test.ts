// The Explain panel's memory: when it asks, what it keeps, and when it says that a summary is old. The server is a stand-in.
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { amounts, ask, close, cover, isOld, leave, open, read, show, uncover, veil } from "../../src/insights/store";

const PAGE = "fno.oi.change" as const, settle = () => new Promise((r) => setTimeout(r, 0));
let sent: string[] = [], fingerprint = "a", down: { status: number; detail?: unknown } | null = null;
globalThis.fetch = (async (_: string, init: RequestInit) => {
  sent.push(init.body as string);
  if (down) return { ok: false, status: down.status, json: async () => ({ detail: down!.detail }) };
  return { ok: true, json: async () => ({ page: PAGE, fingerprint, made_at: String(sent.length), findings: [] }) };
}) as unknown as typeof fetch;
beforeEach(async () => { leave(PAGE); await settle(); sent = []; fingerprint = "a"; down = null; });

test("nothing is asked until the panel is opened, and changing a choice asks nothing", async () => {
  show(PAGE, { symbol: "NIFTY" }); await settle();
  assert.equal(sent.length, 0);
  open(); await settle();
  assert.deepEqual(sent, ['{"symbol":"NIFTY"}']);
  assert.equal(isOld(read()), false);
  show(PAGE, { symbol: "NIFTY", each: 5 }); await settle();
  assert.equal(sent.length, 1);
  assert.equal(isOld(read()), true);                    // the old text stays, and says so
  await ask();
  assert.equal(sent.length, 2);
  assert.equal(isOld(read()), false);
});

test("opening and closing again and again asks once", async () => {
  show(PAGE, { symbol: "NIFTY" });
  for (let i = 0; i < 4; i++) { open(); await settle(); close(); }
  assert.equal(sent.length, 1);
  show(PAGE, { symbol: "NIFTY", each: 5 }); open();
  assert.equal(read().summary, null);                    // never the text of other choices
  await settle();
  assert.equal(sent.length, 2);
});

test("newer figures make a summary old only when a finding changes", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); await settle();
  await ask(true);
  assert.equal(isOld(read()), false);
  fingerprint = "b"; const before = read().summary;
  await ask(true);
  assert.equal(isOld(read()), true);
  assert.equal(read().summary, before);                  // the text on screen is not swapped by itself
});

test("the panel stays when the page is drawn again, waits for its figures, and closes when the page is left", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); await settle();
  leave(PAGE); show(PAGE, null); await settle();
  assert.equal(read().open, true);
  assert.equal(isOld(read()), false);
  show(PAGE, { symbol: "BANKNIFTY" });
  assert.equal(isOld(read()), true);
  leave(PAGE); await settle();
  assert.deepEqual([read().open, read().page, read().summary], [false, null, null]);
});

test("a failure is said in words, keeps the old summary and can be tried again", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); await settle();
  down = { status: 503, detail: "The open interest is still being read." };
  await ask();
  assert.equal(read().error, "The open interest is still being read.");
  assert.ok(read().summary);
  down = { status: 500 }; await ask();
  assert.match(read().error, /could not be made \(500\)/);
  down = null; await ask();
  assert.equal(read().error, "");
});

test("an answer that comes after the panel was closed is dropped", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); close(); await settle();
  assert.deepEqual([read().open, read().loading, read().summary], [false, false, null]);
});

test("the stock drawer takes the button over, and the page's own panel comes back after it", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); await settle();
  const own = read().summary;
  cover("gl.stock", null);
  assert.deepEqual([read().page, read().open, read().summary, read().over], ["gl.stock", false, null, true]);
  cover("gl.stock", { symbol: "ACME" }); open(); await settle();
  assert.equal(sent.at(-1), '{"symbol":"ACME"}');
  show(PAGE, { symbol: "NIFTY" });                       // the page under it is drawn again
  assert.equal(read().page, "gl.stock");
  uncover();
  assert.deepEqual([read().page, read().open, read().summary, read().over], [PAGE, true, own, false]);
  assert.equal(isOld(read()), false);
  assert.equal(sent.length, 2);
});

test("a page left while the drawer is open leaves nothing behind", async () => {
  show(PAGE, { symbol: "NIFTY" }); open(); await settle();
  cover("gl.stock", { symbol: "ACME" }); leave(PAGE); await settle();
  assert.equal(read().page, "gl.stock");
  uncover();
  assert.deepEqual([read().page, read().open, read().summary], [null, false, null]);
});

test("hidden amounts stay hidden, also after the page changes, and shares in % stay", async () => {
  assert.equal(amounts("Still open: a loss of ₹75,873, 8.2% of its cost. Also −₹1.23L, ₹4.50Cr and ₹0.", true), "Still open: a loss of ••••••, 8.2% of its cost. Also ••••••, •••••• and ••••••.");
  assert.equal(amounts("a loss of ₹75,873", false), "a loss of ₹75,873");
  veil(true);
  show("pf.overview", {}); open(); await settle();
  leave("pf.overview"); show("pf.holdings", {}); await settle();
  assert.equal(read().veiled, true);
  leave("pf.holdings"); await settle();
  assert.equal(read().veiled, true);
  veil(false);
});
