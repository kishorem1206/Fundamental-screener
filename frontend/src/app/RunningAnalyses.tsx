// Full analyses running on the server, in the status line at the foot of every page.
// The work happens on the server, so nothing here keeps a run alive: this only shows it,
// which is why it survives changing page, changing tab and refreshing.
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { StatusItem } from "./StatusLine";

interface Run { analysis_id: string; company_name: string; symbol: string; status: string; current_stage: string | null; overall_progress: number }
interface Finished { analysis_id: string; company_name: string; ok: boolean; error: string | null }

const POLL_MS = 4000;

export default function RunningAnalyses({ openId, onOpenRunning, onOpenFinished }: {
  openId: string | null; onOpenRunning: (id: string) => void; onOpenFinished: (id: string) => void;
}) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [finished, setFinished] = useState<Finished[]>([]);
  const seen = useRef<Map<string, Run>>(new Map());

  const poll = useCallback(async () => {
    try {
      const { analyses } = await api.activeAnalyses();
      setRuns(analyses);
      const active = new Set(analyses.map((a) => a.analysis_id));
      for (const [id, run] of seen.current) {
        if (active.has(id)) continue;
        seen.current.delete(id);
        const s = await api.getAnalysisStatus(id);
        setFinished((f) => [...f, { analysis_id: id, company_name: run.company_name, ok: s.status === "COMPLETED", error: s.error_message ?? null }]);
      }
      analyses.forEach((a) => seen.current.set(a.analysis_id, a));
    } catch { /* the next poll tries again */ }
  }, []);

  useEffect(() => {
    poll();
    const timer = setInterval(poll, POLL_MS);
    // browsers slow timers in a hidden tab, so catch up as soon as it is visible again
    const onShow = () => { if (document.visibilityState === "visible") poll(); };
    document.addEventListener("visibilitychange", onShow);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", onShow); };
  }, [poll]);

  const dismiss = (id: string) => setFinished((f) => f.filter((x) => x.analysis_id !== id));
  const shownRuns = runs.filter((r) => r.analysis_id !== openId);
  const shownDone = finished.filter((f) => f.analysis_id !== openId);
  if (shownRuns.length === 0 && shownDone.length === 0) return null;

  return (
    <>
      {shownRuns.map((r) => (
        <StatusItem key={r.analysis_id} name={r.company_name} percent={Math.min(100, Math.round(r.overall_progress))}
                    text={`Analysis ${Math.min(100, Math.round(r.overall_progress))}%`} more={r.current_stage?.replace(/_/g, " ")}>
          <button onClick={() => onOpenRunning(r.analysis_id)} aria-label={`View the analysis of ${r.company_name}`}>View</button>
        </StatusItem>
      ))}
      {shownDone.map((f) => (
        <StatusItem key={f.analysis_id} name={f.company_name} state={f.ok ? "ok" : "bad"} said text={f.ok ? "Analysis finished" : `Analysis failed${f.error ? `: ${f.error}` : ""}`}>
          {f.ok && <button onClick={() => { dismiss(f.analysis_id); onOpenFinished(f.analysis_id); }} aria-label={`Open the analysis of ${f.company_name}`}>Open</button>}
          <button className="quiet" onClick={() => dismiss(f.analysis_id)} aria-label={`Dismiss ${f.company_name}`}>Dismiss</button>
        </StatusItem>
      ))}
    </>
  );
}
