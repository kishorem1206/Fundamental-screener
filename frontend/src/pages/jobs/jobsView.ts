// How a job's times and counts are written, for the page and the pop-ups.
import type { JobRun, RunStep } from "./jobsApi";

const n = (v: number) => v.toLocaleString("en-IN");

/** 45 s, 6 min, 1 h 20 min */
export function duration(seconds: number | null | undefined): string {
  if (seconds == null) return "—";
  if (seconds < 1) return "under 1 s";
  if (seconds < 90) return `${Math.round(seconds)} s`;
  const m = Math.round(seconds / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`;
}

/** 19:48, or "Sun 27 Dec, 09:00" on another day. Times come from the server in Indian time and are shown as they are. */
export function at(iso: string | null | undefined, today: string): string {
  if (!iso) return "—";
  const time = iso.slice(11, 16);
  if (iso.slice(0, 10) === today.slice(0, 10)) return time;
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short" }).replace(",", "");
  return `${d}, ${time}`;
}

export const nowIst = () => new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 19);

export const current = (r: JobRun): RunStep | undefined => r.steps.find((s) => s.status === "running");

/** "1,200 of 2,624 stocks" for a step under way, else the stocks it went through. */
export function count(s: RunStep | undefined): string {
  if (!s) return "";
  if (s.status === "running") return s.total ? `${n(s.done ?? 0)} of ${n(s.total)} ${s.unit}` : "";
  return s.stocks != null ? `${n(s.stocks)} stocks` : s.total ? `${n(s.done ?? s.total)} ${s.unit}` : "";
}

/** When it should be finished. No time is given while a step has never been timed. */
export function finish(r: JobRun, today = nowIst()): string {
  if (r.expected_end && r.left != null) return `Done about ${at(r.expected_end, today)}, ${duration(r.left)} left`;
  return `Finish time not known yet: ${r.not_timed} ${r.not_timed === 1 ? "step has" : "steps have"} never been timed`;
}

const RESULT: Record<JobRun["status"], string> = { running: "Running", ok: "Finished", failed: "Finished, with failed steps", cut: "Cut off" };
export const result = (r: JobRun) => (r.status === "failed" ? `${r.failed} of ${r.steps_total} steps failed` : RESULT[r.status]);
export const STEP: Record<RunStep["status"], { label: string; color: string }> = {
  waiting: { label: "Waiting", color: "var(--muted)" }, running: { label: "Running", color: "var(--accent)" }, ok: { label: "Done", color: "var(--up-t)" },
  failed: { label: "Failed", color: "var(--dn-t)" }, stopped: { label: "Took too long", color: "var(--dn-t)" }, cut: { label: "Cut off", color: "var(--dn-t)" }, "not run": { label: "Not run", color: "var(--muted)" },
};
const WHY: Record<string, string> = { "new prices": "New prices arrived", "missed steps": "Some steps were missed", missed: "Its last Sunday was missed", "weekly turn": "Its turn once a week", schedule: "At its set time", "by hand": "Started by hand" };
export const why = (r: JobRun) => WHY[r.trigger] ?? r.trigger;
