// Background jobs (backend app/jobs, /api/admin/jobs): one shared poll for the pop-ups on every page and the page itself.
import { useSyncExternalStore } from "react";

export type StepStatus = "waiting" | "running" | "ok" | "failed" | "stopped" | "cut" | "not run";
export type RunStep = {
  step: string; name: string; does: string; usual: number | null; status: StepStatus; seconds: number | null; left: number | null;
  done: number | null; total: number | null; unit: string; stocks: number | null; work: string | null; error: string | null; started: string | null; ended: string | null;
};
export type JobRun = {
  id: number; job: string; name: string; popup: boolean; trigger: string; session: string | null; status: "running" | "ok" | "failed" | "cut";
  started: string; ended: string | null; seconds: number; steps: RunStep[]; steps_done: number; steps_total: number; failed: number; stocks: number | null;
  left: number | null; expected_end: string | null; not_timed: number; percent: number | null;
};
export type Job = {
  key: string; name: string; when: string; does: string; where: string; popup: boolean; paused_until: string | null; next: string | null;
  steps: { step: string; name: string; does: string; usual: number | null }[]; usual: number | null; not_timed: number; running: JobRun | null; last: JobRun | null;
  live: { on: boolean; open: boolean; updated_at: string | null; stocks: number; source: string | null; error: string | null } | null;
};
export type Now = { running: JobRun[]; ended: JobRun[]; at: number };

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api/admin/jobs${path}`);
  if (!r.ok) throw new Error("The jobs could not be read");
  return r.json() as Promise<T>;
}
export const getJobs = () => get<{ now: string; jobs: Job[] }>("");
export const getRuns = (job: string) => get<{ runs: JobRun[] }>(`/${job}/runs`);

const BUSY_MS = 3000, IDLE_MS = 15000;
let state: Now = { running: [], ended: [], at: 0 };
let timer: number | undefined;
const listeners = new Set<() => void>();

async function poll() {
  window.clearTimeout(timer);
  if (!document.hidden) {
    try {
      state = { ...(await get<Omit<Now, "at">>("/running")), at: Date.now() };
      listeners.forEach((l) => l());
    } catch { /* the backend is restarting: the next poll tries again */ }
  }
  if (listeners.size) timer = window.setTimeout(poll, state.running.length ? BUSY_MS : IDLE_MS);
}
const onShow = () => { if (!document.hidden) void poll(); };      // a hidden tab asks nothing

function subscribe(l: () => void) {
  listeners.add(l);
  if (listeners.size === 1) { void poll(); document.addEventListener("visibilitychange", onShow); }
  return () => {
    listeners.delete(l);
    if (!listeners.size) { window.clearTimeout(timer); document.removeEventListener("visibilitychange", onShow); }
  };
}
export const useJobsNow = (): Now => useSyncExternalStore(subscribe, () => state);
