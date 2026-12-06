// Active time for the admin's usage report (backend app/auth/usage.py). Time counts only while
// this tab is visible and the person has moved, typed, clicked or scrolled in the last two
// minutes; it is sent about once a minute with the page they were on.
const IDLE_MS = 120_000;
const TICK_MS = 5_000;
const SEND_MS = 60_000;

let section = "explore";
let lastInput = Date.now();
let pending = 0;
let started = false;

export function setUsageSection(next: string) {
  if (next !== section) flush();
  section = next;
}

function flush(beacon = false) {
  const seconds = Math.round(pending / 1000);
  if (seconds < 1) return;
  pending = 0;
  const body = JSON.stringify({ seconds, section });
  if (beacon && navigator.sendBeacon) navigator.sendBeacon("/api/auth/activity", new Blob([body], { type: "application/json" }));
  else fetch("/api/auth/activity", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => undefined);
}

export function startUsage() {
  if (started) return;
  started = true;
  const touched = () => { lastInput = Date.now(); };
  for (const ev of ["mousemove", "mousedown", "keydown", "wheel", "scroll", "touchstart"]) window.addEventListener(ev, touched, { passive: true, capture: true });
  window.setInterval(() => {
    if (document.visibilityState === "visible" && Date.now() - lastInput < IDLE_MS) pending += TICK_MS;
  }, TICK_MS);
  window.setInterval(() => flush(), SEND_MS);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(true); });
}
