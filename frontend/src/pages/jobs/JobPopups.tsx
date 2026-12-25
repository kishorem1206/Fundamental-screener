// Small windows at the bottom right of every page while a background job runs, and once it is finished (user, 25 Dec 2026).
// Jobs that run all day (live prices, screens during the day) are only on the Background jobs page. For the admin only.
import "./jobs.css";
import { useEffect, useState } from "react";
import { useJobsNow, type JobRun } from "./jobsApi";
import { count, current, duration, finish, result } from "./jobsView";

const SMALL = "jobs-small", CLOSED = "jobs-closed";
const STAYS_MS = 15000;                                     // a run that went well closes itself; one with a failed step stays
const keep = (store: Storage, key: string, value: string) => { try { store.setItem(key, value); } catch { /* private window */ } };
const read = (store: Storage, key: string) => { try { return store.getItem(key); } catch { return null; } };

export function Bar({ percent, label }: { percent: number | null; label: string }) {
  return <div className="jb-bar" role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent ?? undefined}><span style={{ width: `${percent ?? 0}%` }} /></div>;
}

export function JobPopups({ onOpen, hidden }: { onOpen: () => void; hidden: boolean }) {
  const { running, ended } = useJobsNow();
  const [small, setSmall] = useState(() => read(localStorage, SMALL) === "1");
  const [closed, setClosed] = useState<number[]>(() => JSON.parse(read(sessionStorage, CLOSED) ?? "[]") as number[]);
  const [done, setDone] = useState<JobRun[]>([]);
  const close = (id: number) => setClosed((c) => { const next = [...c, id].slice(-50); keep(sessionStorage, CLOSED, JSON.stringify(next)); return next; });
  const shrink = (v: boolean) => { setSmall(v); keep(localStorage, SMALL, v ? "1" : "0"); };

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
  if (hidden || (!busy.length && !over.length)) return null;
  return (
    <div className="jb-pops" role="status" aria-label="Background jobs">
      {over.map((r) => (
        <div key={r.id} className="jb-pop">
          <div className="hd"><b>{r.name}: {r.status === "ok" ? "finished" : result(r).toLowerCase()}</b><button className="x" aria-label="Close" onClick={() => close(r.id)}>✕</button></div>
          <div>{r.steps_done} steps in {duration(r.seconds)}{r.stocks ? `, ${r.stocks.toLocaleString("en-IN")} stocks` : ""}. <button className="go" onClick={() => { close(r.id); onOpen(); }}>See what it did</button></div>
        </div>
      ))}
      {busy.map((r) => {
        const s = current(r);
        if (small) return <button key={r.id} className="jb-mini" title="Show the details" onClick={() => shrink(false)}><span className="jb-dot" aria-hidden />{r.name} {r.percent ?? 0}%</button>;
        return (
          <div key={r.id} className="jb-pop">
            <div className="hd"><b>{r.name}</b><span className="mut">{r.percent ?? 0}%</span><button className="x" aria-label="Make smaller" title="Make smaller" onClick={() => shrink(true)}>–</button></div>
            <Bar percent={r.percent} label={r.name} />
            <div style={{ marginTop: 8 }}>Step {Math.min(r.steps_done + 1, r.steps_total)} of {r.steps_total}{s ? `: ${s.name}` : ""}</div>
            {count(s) && <div>{count(s)}</div>}
            <div className="mut">{duration(r.seconds)} so far. {finish(r)}.</div>
            <button className="go" onClick={onOpen}>All jobs</button>
          </div>
        );
      })}
    </div>
  );
}
