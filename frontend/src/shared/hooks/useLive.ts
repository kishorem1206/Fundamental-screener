// Today's live candle (backend app/prices/live.py): one shared poll for every page.
// `prices` moves with each price update (charts), `screens` when the screens finish recalculating (lists).
import { useSyncExternalStore } from "react";

export type LiveState = {
  running: boolean; market_open: boolean; day: string | null; updated_at: string | null; source: string | null;
  stocks: number; indices: number; mismatched: number; recalculated_at: string | null; recalculating: boolean; error: string | null;
};

const POLL_MS = 5000;   // a small status read; pages reload only when `updated_at` moves (about once a minute, as NSE refreshes)
let state: LiveState | null = null;
let timer: number | undefined;
const listeners = new Set<() => void>();

function poll() {
  if (document.hidden) return;
  fetch("/api/prices/live").then((r) => (r.ok ? r.json() : null)).then((s: LiveState | null) => {
    if (s && JSON.stringify(s) !== JSON.stringify(state)) {
      state = s;
      listeners.forEach((l) => l());
    }
  }).catch(() => undefined);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    poll();
    timer = window.setInterval(poll, POLL_MS);
  }
  return () => {
    listeners.delete(listener);
    if (!listeners.size) window.clearInterval(timer);
  };
}

export function useLive(): LiveState | null {
  return useSyncExternalStore(subscribe, () => state);
}

/** A value to add to an effect's dependencies so it reloads on new prices or recalculated screens. */
export function useLiveTick(kind: "prices" | "screens"): string {
  const s = useLive();
  return (kind === "prices" ? s?.updated_at : s?.recalculated_at) ?? "";
}

export const liveTime = (iso: string | null) => (iso ? iso.slice(11, 16) : "");
