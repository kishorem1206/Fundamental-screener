// Background jobs in the status line at the foot of every page: while one runs, and once it is finished (user, 25 and 27 Dec 2026).
// Jobs that run all day (live prices, screens during the day) are only on the Background jobs page. For the admin only.
import "./jobs.css";
import { useEffect, useState } from "react";
import { StatusItem } from "../../app/StatusLine";
import { useJobsNow, type JobRun } from "./jobsApi";
import { count, current, duration, finish, result } from "./jobsView";

const CLOSED = "jobs-closed";
const STAYS_MS = 15000;                                     // a run that went well closes itself; one with a failed step stays
const keep = (store: Storage, key: string, value: string) => { try { store.setItem(key, value); } catch { /* private window */ } };
const read = (store: Storage, key: string) => { try { return store.getItem(key); } catch { return null; } };

export function Bar({ percent, label }: { percent: number | null; label: string }) {
  return <div className="jb-bar" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent ?? undefined}><span style={{ width: `${percent ?? 0}%` }} /></div>;
}

export function JobStatus({ onOpen, hidden }: { onOpen: () => void; hidden: boolean }) {
  const { running, ended } = useJobsNow();
  const [closed, setClosed] = useState<number[]>(() => JSON.parse(read(sessionStorage, CLOSED) ?? "[]") as number[]);
  const [done, setDone] = useState<JobRun[]>([]);
  const close = (id: number) => setClosed((c) => { const next = [...c, id].slice(-50); keep(sessionStorage, CLOSED, JSON.stringify(next)); return next; });

  useEffect(() => {      // the server names a finished run for a minute; here it is kept until it is closed
    setDone((d) => [...d, ...ended.filter((r) => r.popup && !d.some((x) => x.id === r.id))]);
  }, [ended]);
  const over = done.filter((r) => !closed.includes(r.id));
  const good = over.filter((r) => r.status === "ok").map((r) => r.id).join();
  useEffect(() => {
    if (!good) return;
    const t = window.setTimeout(() => good.split(",").forEach((id) => close(+id)), STAYS_MS);
    return () => window.clearTimeout(t);
  }, [good]);

  const busy = running.filter((r) => r.popup);
  if (hidden) return null;
  return (
    <>
      {over.map((r) => (
        <StatusItem key={r.id} name={r.name} state={r.status === "ok" ? "ok" : "bad"} said text={`${r.status === "ok" ? "Finished" : result(r)}: ${r.steps_done} steps in ${duration(r.seconds)}`}
                    more={r.stocks ? `${r.stocks.toLocaleString("en-IN")} stocks` : undefined}>
          <button onClick={() => { close(r.id); onOpen(); }}>See what it did</button>
          <button className="quiet" aria-label={`Dismiss ${r.name}`} onClick={() => close(r.id)}>Dismiss</button>
        </StatusItem>
      ))}
      {busy.map((r) => {
        const s = current(r), n = count(s);
        return (
          <StatusItem key={r.id} name={r.name} percent={r.percent ?? 0} text={`${r.percent ?? 0}%, step ${Math.min(r.steps_done + 1, r.steps_total)} of ${r.steps_total}`}
                      more={`${s ? `${s.name}${n ? `, ${n}` : ""} · ` : ""}${finish(r)}`}>
            <button onClick={onOpen} aria-label={`Show ${r.name} on the jobs page`}>Details</button>
          </StatusItem>
        );
      })}
    </>
  );
}
