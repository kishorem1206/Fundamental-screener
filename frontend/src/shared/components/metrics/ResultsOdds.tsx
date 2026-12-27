// R13: results-day odds. On past results days across the market, how often stocks in a similar position before the
// results beat the market that day, shown only against the base rate and always with the out-of-sample test table.
// Backend: app/fundamental/results/odds.py. Never a call on one company; feeds no score.
import { useEffect, useState } from "react";
import { scrollStop } from "../../../daylight/scrollStop";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { fixed } from "../../lib/display";

interface Fifth { fifth: number; train_events: number; train_beat: number | null; test_events: number; test_predicted: number | null; test_beat: number | null }
interface Odds {
  status?: "preparing";
  now: null | { as_of: string; facts: Record<string, number>; chance: number; fifth: number; fifth_row: Fifth; previous_results_day: string | null };
  next_results: string | null;
  train: { events: number; from: string; to: string; beat: number };
  test: { events: number; from: string; to: string; beat: number | null; auc: number | null; brier_model: number | null; brier_base: number | null };
  fifths: Fifth[]; coefficients: { feature: string; about: string; weight: number }[];
  events_total: number; stocks: number; built: string; about: Record<string, string>; source: string;
}

const dim = "var(--text-dim)";
const pct = (v: number | null | undefined, d = 0) => (v == null ? "—" : `${fixed(v * 100, d)}%`);
const FMT: Record<string, (v: number) => string> = {
  rsi14: (v) => fixed(v, 0), vol_ratio: (v) => `×${fixed(Math.exp(v), 2)}`,
};
const fact = (k: string, v: number) => (FMT[k] ? FMT[k](v) : `${v > 0 ? "+" : ""}${fixed(v * 100, 1)}%`);
const NAMES = ["lowest", "second", "middle", "fourth", "highest"];

export function ResultsOdds({ stockId }: { stockId: string }) {
  const [d, setD] = useState<Odds | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true, tries = 0, timer = 0;
    setD(null); setErr(null);
    const load = () => req<Odds>(`/technical/chart/screen/odds?symbol=${encodeURIComponent(stockId)}`).then((x) => {
      if (!live) return;
      setD(x);
      if (x.status === "preparing" && tries++ < 10) timer = window.setTimeout(load, 4000);
    }).catch((e: Error) => live && setErr(e.message));
    load();
    return () => { live = false; window.clearTimeout(timer); };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!d || d.status === "preparing") return <p className="text-xs" style={{ color: dim }}>Fitting today's results-day model across the market (about 10 seconds, once a day)…</p>;
  const n = d.now;
  const base = d.train.beat;
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }} data-testid="results-odds">
      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        <p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>Results-day odds</p>
        <HonestyChip kind="notRated" label="Crowd base rates, not a forecast" />
      </div>
      {n ? (
        <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>
          At the close of <b className="num">{n.as_of}</b>{d.next_results ? <> (next results <b className="num">{d.next_results}</b>)</> : null}, this stock's position falls in the{" "}
          <b style={{ color: "var(--text-primary)" }}>{NAMES[n.fifth - 1]} fifth</b> of the model's chance. In the test year, results days in that fifth beat the market{" "}
          <b className="num" style={{ color: "var(--text-primary)" }}>{pct(n.fifth_row.test_beat)}</b> of the time ({n.fifth_row.test_events} days), against{" "}
          <b className="num">{pct(d.test.beat)}</b> for all results days ({pct(base)} in the years it was fitted on).
        </p>
      ) : <p className="text-xs mb-2" style={{ color: dim }}>Not enough price history (200 sessions) to place this stock.</p>}
      {n && (
        <div className="flex flex-wrap gap-x-3 gap-y-0.5 mb-2 text-[11px]" aria-label="Facts before results">
          {Object.entries(n.facts).map(([k, v]) => <span key={k} title={d.about[k]} style={{ color: dim }}>{d.about[k]} <b className="num" style={{ color: "var(--text-secondary)" }}>{fact(k, v)}</b></span>)}
        </div>
      )}
      <div className="overflow-x-auto" ref={scrollStop}>
        <table className="w-full num text-xs" aria-label="Out-of-sample test">
          <thead><tr style={{ color: dim }}>
            <th className="text-left font-normal">Fifth of model chance</th><th className="pl-2 text-right font-normal">Fit years: days</th><th className="pl-2 text-right font-normal">beat</th>
            <th className="pl-2 text-right font-normal">Test year: days</th><th className="pl-2 text-right font-normal">expected</th><th className="pl-2 text-right font-normal">beat</th></tr></thead>
          <tbody>{d.fifths.map((f) => (
            <tr key={f.fifth} style={{ borderTop: "1px solid var(--border-subtle)", background: n?.fifth === f.fifth ? "var(--bg-card-hover)" : undefined }}>
              <td className="py-0.5" style={{ fontFamily: "var(--font-body)" }}>{f.fifth} · {NAMES[f.fifth - 1]}{n?.fifth === f.fifth ? " ◂ this stock" : ""}</td>
              <td className="pl-2 text-right" style={{ color: dim }}>{f.train_events}</td><td className="pl-2 text-right">{pct(f.train_beat, 1)}</td>
              <td className="pl-2 text-right" style={{ color: dim }}>{f.test_events}</td><td className="pl-2 text-right" style={{ color: dim }}>{pct(f.test_predicted, 1)}</td>
              <td className="pl-2 text-right font-semibold">{pct(f.test_beat, 1)}</td></tr>))}
            <tr style={{ borderTop: "1px solid var(--border-subtle)", color: dim }}><td className="py-0.5" style={{ fontFamily: "var(--font-body)" }}>All results days</td>
              <td className="pl-2 text-right">{d.train.events}</td><td className="pl-2 text-right">{pct(d.train.beat, 1)}</td><td className="pl-2 text-right">{d.test.events}</td><td /><td className="pl-2 text-right">{pct(d.test.beat, 1)}</td></tr>
          </tbody>
        </table>
      </div>
      <p className="metric-def mt-2">
        Test year {d.test.from} to {d.test.to}, never seen by the fit ({d.train.from} to {d.train.to}). Ranking skill AUC <span className="num">{fixed(d.test.auc, 3) ?? "—"}</span> (0.5 = none);
        Brier score <span className="num">{d.test.brier_model ?? "—"}</span> vs <span className="num">{d.test.brier_base ?? "—"}</span> for the base rate alone (lower is better). The edge is small: read it as a tilt across many
        results days, not about one company.
      </p>
      <details className="text-[11px] mt-1" style={{ color: dim }}>
        <summary className="cursor-pointer">How it is built</summary>
        <p className="mt-1">{d.events_total.toLocaleString("en-IN")} results days of {d.stocks.toLocaleString("en-IN")} NSE stocks since 2021: the earliest broadcast per quarter (NSE's results feeds). The reaction session
          follows the broadcast (at or after 15:30 IST: the next session). "Beat" = the stock's move that session above the equal-weight average move of every NSE stock. Eight facts read at the close
          before: {Object.values(d.about).join("; ")}. A logistic regression on these (standardised, a small ridge penalty) is fitted on the earlier years and tested on the last year.
          Weights: {d.coefficients.map((c) => `${c.feature} ${c.weight > 0 ? "+" : ""}${fixed(c.weight, 2)}`).join(", ")}. Built {d.built}; display only, feeds no score.</p>
      </details>
    </div>
  );
}
