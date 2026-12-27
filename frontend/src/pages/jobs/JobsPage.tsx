// Background jobs (user, 25 Dec 2026): what each job does, how far a running one is, when it should be finished, and what
// earlier runs did. It only shows; nothing is started from here. Data: backend app/jobs/status.py.
import "./jobs.css";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import { Card, DataTable, Kpis } from "../../daylight/components";
import { Slot } from "../../daylight/AppFrame";
import { TableScroll } from "../../daylight/TableScroll";
import { useSide } from "../../daylight/WorkspaceSwitch";
import { getJobs, getRuns, useJobsNow, type Job, type JobRun } from "./jobsApi";
import { at, count, current, duration, finish, nowIst, result, STEP, why } from "./jobsView";
import { Bar } from "./JobStatus";

const RUN_COLOR: Record<JobRun["status"], string> = { running: "var(--accent)", ok: "var(--up-t)", failed: "var(--dn-t)", cut: "var(--dn-t)" };

function Steps({ run }: { run: JobRun }) {
  return (
    <div style={{ overflowX: "auto" }}>
      <table className="jb-tbl">
        <thead><tr><th>Step</th><th>Status</th><th>Gone through</th><th>Work done</th><th>Time taken</th><th>Usual time</th></tr></thead>
        <tbody>
          {run.steps.map((s) => (
            <tr key={s.step}>
              <td><div className="nm">{s.name}</div><div className="does">{s.does}</div></td>
              <td className="nw" style={{ color: STEP[s.status].color, fontWeight: 500 }}>{STEP[s.status].label}</td>
              <td className="nw">{count(s) || "—"}</td>
              <td>{s.error ? <span className="jb-err">{s.error}</span> : s.work ?? "—"}</td>
              <td className="nw">{duration(s.seconds)}{s.status === "running" && s.left != null ? <span className="mut">, {duration(s.left)} left</span> : null}</td>
              <td className="nw mut">{s.usual == null ? "Not timed yet" : duration(s.usual)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Running({ run }: { run: JobRun }) {
  const s = current(run);
  return (
    <Card title={`${run.name} is running`} right={<b style={{ fontSize: 15 }}>{run.percent ?? 0}%</b>}
          sub={`Began at ${at(run.started, nowIst())}. ${why(run)}${run.session ? `, for the session of ${at(`${run.session}T00:00`, "").split(",")[0]}` : ""}.`}>
      <Bar percent={run.percent} label={run.name} />
      <div className="r" style={{ gap: 22, flexWrap: "wrap", margin: "12px 0 14px", fontSize: 13 }}>
        <span><b>Step {Math.min(run.steps_done + 1, run.steps_total)} of {run.steps_total}</b>{s ? `: ${s.name}` : ""}</span>
        {count(s) && <span>{count(s)}</span>}
        <span>{duration(run.seconds)} so far</span>
        <span>{finish(run)}</span>
      </div>
      <Steps run={run} />
    </Card>
  );
}

function History({ job }: { job: Job }) {
  const [runs, setRuns] = useState<JobRun[] | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  const newest = job.last?.id;
  useEffect(() => { let on = true; getRuns(job.key).then((r) => on && setRuns(r.runs.filter((x) => x.status !== "running"))).catch(() => on && setRuns([])); return () => { on = false; }; }, [job.key, newest]);
  if (!runs) return <p className="mut">Reading…</p>;
  if (!runs.length) return <p className="mut">No finished run has been recorded yet. Runs are recorded since 25 December 2026.</p>;
  return (
    <table className="jb-tbl">
      <thead><tr><th>Started</th><th>Result</th><th>Time taken</th><th>Steps done</th><th>Stocks</th><th>Why it ran</th></tr></thead>
      <tbody>
        {runs.map((r) => (
          <Fragment key={r.id}>
            <tr className="pick" onClick={() => setOpen(open === r.id ? null : r.id)}>
              <td className="nw"><button className="nm" aria-expanded={open === r.id}>{open === r.id ? "▾" : "▸"} {at(r.started, nowIst())}</button></td>
              <td style={{ color: RUN_COLOR[r.status], fontWeight: 500 }}>{result(r)}</td>
              <td className="nw">{duration(r.seconds)}</td><td>{r.steps_done} of {r.steps_total}</td><td>{r.stocks?.toLocaleString("en-IN") ?? "—"}</td>
              <td>{why(r)}</td>
            </tr>
            {open === r.id && <tr className="more"><td colSpan={6}><Steps run={r} /></td></tr>}
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}

function LastRun({ job, today }: { job: Job; today: string }) {
  if (job.live) {
    const l = job.live;
    return <>{!l.on ? "Switched off" : l.open ? `Updated ${at(l.updated_at, today)}` : l.updated_at ? `Last ${at(l.updated_at, today)}` : "The market is closed"}{l.stocks ? <div className="mut">{l.stocks.toLocaleString("en-IN")} stocks from {l.source}</div> : null}</>;
  }
  if (job.running) return <span style={{ color: "var(--accent)", fontWeight: 500 }}>Running, {job.running.percent ?? 0}%</span>;
  if (!job.last) return <span className="mut">None recorded</span>;
  return <>{at(job.last.started, today)}<div style={{ color: RUN_COLOR[job.last.status] }}>{result(job.last)}</div></>;
}

/** What the last recorded run says, in the job's own words; nothing is guessed where no run is recorded. */
function state(j: Job): { label: string; color: string; when: ReactNode; took: string } {
  const none = { took: "—" };
  if (j.live) {
    const l = j.live;
    return { ...none, label: !l.on ? "Switched off" : l.open ? "Updating" : "Waiting", color: l.on && l.open ? "var(--accent)" : "var(--muted)", when: null };
  }
  if (j.running) return { label: `Running, ${j.running.percent ?? 0}%`, color: "var(--accent)", when: null, took: `${duration(j.running.seconds)} so far` };
  if (!j.last) return { ...none, label: "None recorded", color: "var(--muted)", when: null };
  return { label: result(j.last), color: RUN_COLOR[j.last.status], when: null, took: duration(j.last.seconds) };
}

/** Trading: status first, then when, how long and what is next. */
function JobsTable({ jobs, today }: { jobs: Job[]; today: string }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="dl-tbl" aria-label="All jobs">
      <div className="head"><div><div className="ttl">All jobs</div><div className="dl-note">Choose one to see its steps and earlier runs</div></div></div>
      <TableScroll label="All jobs"><table className="jb-t">
        <thead><tr><th className="dl-id">Job</th><th>Status</th><th>Last run</th><th>Took</th><th>Next</th><th>Usual time</th><th>When it runs</th><th>Where</th><th><span className="sr-only">Run</span></th></tr></thead>
        <tbody>{jobs.map((j) => {
          const s = state(j), on = open === j.key, flip = () => setOpen(on ? null : j.key), l = j.live;
          return (
            <Fragment key={j.key}>
              <tr className="pick" onClick={flip} data-on={on || undefined}>
                <td className="dl-id"><span className="nm">{j.name}</span><span className="does">{j.does}</span></td>
                <td><span className="jb-st" style={{ color: s.color }}><i /><span style={{ whiteSpace: "normal" }}>{s.label}</span></span>{j.paused_until && <div className="mut">Paused until {at(`${j.paused_until}T20:30`, today)}</div>}</td>
                <td className="nw">{l ? <>{l.updated_at ? at(l.updated_at, today) : l.on ? "The market is closed" : "—"}{l.stocks ? <div className="mut">{l.stocks.toLocaleString("en-IN")} stocks from {l.source}</div> : null}</> : j.running ? `Began ${at(j.running.started, today)}` : j.last ? at(j.last.started, today) : "—"}</td>
                <td className="nw">{s.took}</td>
                <td className="nw">{j.paused_until ? "—" : j.next ? at(j.next, today) : "—"}</td>
                <td className="nw">{j.usual ? duration(j.usual) : "—"}{j.usual && j.not_timed ? <div className="mut">{j.not_timed} of {j.steps.length} steps not timed yet</div> : null}</td>
                <td style={{ minWidth: 170 }}>{j.when}</td><td className="nw">{j.where}</td>
                <td><button className="dl-btn panel" aria-expanded={on} aria-label={`${on ? "Close" : "Steps and runs of"} ${j.name}`} onClick={(e) => { e.stopPropagation(); flip(); }}>{on ? "Close" : j.live ? "Steps" : "Steps and runs"}</button></td>
              </tr>
              {on && <tr className="jb-open"><td colSpan={9}><div className="jb-more">
                {j.steps.length > 0 && <><h3>What it does, in order</h3>
                  <ol>{j.steps.map((x) => <li key={x.step}><b style={{ fontWeight: 600 }}>{x.name}.</b> {x.does}{x.usual ? <span className="mut"> Usually {duration(x.usual)}.</span> : null}</li>)}</ol></>}
                {!j.live && <><h3>Earlier runs</h3><History job={j} /></>}
                {!j.steps.length && j.live && <p className="mut">It has no separate steps.</p>}
              </div></td></tr>}
            </Fragment>);
        })}</tbody>
      </table></TableScroll>
    </section>
  );
}

export function JobsPage() {
  const trading = useSide().side === "trading";
  const now = useJobsNow();
  const [data, setData] = useState<{ now: string; jobs: Job[] } | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const changed = `${now.running.map((r) => r.id).join()}|${now.ended.map((r) => r.id).join()}`;
  useEffect(() => {
    let on = true;
    const load = () => getJobs().then((d) => { if (on) { setData(d); setError(""); } }).catch((e: Error) => on && setError(e.message));
    void load();
    const t = window.setInterval(() => { if (!document.hidden) void load(); }, 30000);
    return () => { on = false; window.clearInterval(t); };
  }, [changed]);

  const today = data?.now ?? nowIst();
  // the pop-ups' poll is the fresher one
  const jobs = data?.jobs.map((j) => ({ ...j, running: now.at ? now.running.find((r) => r.job === j.key) ?? null : j.running })) ?? [];
  const busy = jobs.flatMap((j) => (j.running ? [j.running] : []));
  const evening = jobs.find((j) => j.key === "evening"), weekly = jobs.find((j) => j.key === "weekly");
  const last = (j?: Job) => (j?.running ? `${j.running.percent ?? 0}%` : j?.last ? at(j.last.started, today) : "None yet");
  const lastSub = (j?: Job) => (j?.running ? "running now" : j?.last ? `${result(j.last)}, ${duration(j.last.seconds)}` : "recorded since 25 Dec 2026");
  return (
    <>
      <Slot name="info"><p>Everything the app does by itself: fetching prices, running the screens, reading filings. All of it runs at low priority, so the pages stay quick, and with free AI models only. Nothing here buys or sells.</p></Slot>
      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
      {!data && !error && <div className="dl-card mut" role="status">Reading the jobs…</div>}
      {data && <><Kpis items={[
        { id: "now", label: "Running now", value: String(busy.length), sub: busy.map((r) => r.name).join(", ") || "Nothing at the moment" },
        { id: "evening", label: "Evening update", value: last(evening), sub: lastSub(evening) },
        { id: "weekly", label: "Weekly job", value: last(weekly), sub: lastSub(weekly) },
        { id: "next", label: "Next weekly job", value: at(weekly?.next, today), sub: "or later, if the Mac is off then" },
      ]} />
      {busy.map((r) => <Running key={r.id} run={r} />)}
      {trading ? <JobsTable jobs={jobs} today={today} /> :
      <DataTable title="All jobs" sub="Choose one to see its steps and earlier runs">
        <table className="jb-tbl">
          <thead><tr><th>Job</th><th>When</th><th>Last run</th><th>Next</th><th>Usual time</th><th>Runs</th></tr></thead>
          <tbody>
            {jobs.map((j) => (
              <Fragment key={j.key}>
                <tr className="pick" onClick={() => setOpen(open === j.key ? null : j.key)}>
                  <td><button className="nm" aria-expanded={open === j.key}>{open === j.key ? "▾" : "▸"} {j.name}</button><div className="does">{j.does}</div></td>
                  <td>{j.when}</td>
                  <td><LastRun job={j} today={today} /></td>
                  <td>{j.paused_until ? <><span style={{ fontWeight: 500 }}>Paused</span><div className="mut">until {at(`${j.paused_until}T20:30`, today)}</div></> : j.next ? at(j.next, today) : "—"}</td>
                  <td className="nw">{j.usual ? duration(j.usual) : "—"}{j.usual && j.not_timed ? <div className="mut">{j.not_timed} of {j.steps.length} steps not timed yet</div> : null}</td>
                  <td className="nw">{j.where}</td>
                </tr>
                {open === j.key && (
                  <tr className="more"><td colSpan={6}>
                    {j.steps.length > 0 && <>
                      <div className="nm" style={{ margin: "4px 8px 8px" }}>What it does, in order</div>
                      <ol style={{ listStyle: "decimal", padding: "0 8px 0 30px", marginBottom: 14 }}>
                        {j.steps.map((s) => <li key={s.step} style={{ marginBottom: 5 }}><b style={{ fontWeight: 600 }}>{s.name}.</b> {s.does}{s.usual ? <span className="mut"> Usually {duration(s.usual)}.</span> : null}</li>)}
                      </ol>
                    </>}
                    {!j.live && <><div className="nm" style={{ margin: "4px 8px 8px" }}>Earlier runs</div><History job={j} /></>}
                  </td></tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </DataTable>}</>}
    </>
  );
}
