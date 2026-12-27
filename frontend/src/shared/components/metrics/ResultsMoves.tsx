// R7: how the stock has moved on its past results days, against the Nifty 50. Backend:
// app/fundamental/results/reaction.py. NSE's results list (with broadcast times) is read on demand and cached.
// Describes past reactions only; it says nothing about the next one.
import { useEffect, useState } from "react";
import { scrollStop } from "../../../daylight/scrollStop";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { fixed } from "../../lib/display";

interface Ev { quarter: string; broadcast: string; before: string; on: string; move: number; nifty: number | null; relative: number | null }
interface Data { events: Ev[]; all_events?: number; note?: string;
  summary: null | { events: number; typical_relative: number; typical_move: number; beat: number; lagged: number; largest_up: number; largest_down: number };
  next_results: { date: string; purpose: string } | null; source?: string }

const dim = "var(--text-dim)";
const pc = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fixed(v * 100, 1)}%`);
const tone = (v: number | null | undefined) => (v == null ? dim : v > 0 ? "var(--accent-green)" : v < 0 ? "var(--accent-red)" : "var(--text-secondary)");
const qLabel = (q: string) => { const d = new Date(`${q}T00:00:00Z`); return `${d.toLocaleString("en-GB", { month: "short", timeZone: "UTC" })} ${String(d.getUTCFullYear()).slice(2)}`; };

export function ResultsMoves({ stockId }: { stockId: string }) {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    req<Data>(`/technical/chart/screen/results?symbol=${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!d) return <p className="text-xs" style={{ color: dim }}>Reading the results dates from NSE…</p>;
  const s = d.summary;
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }} data-testid="results-moves">
      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        <p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>Moves on results days</p>
        <HonestyChip kind="notRated" label="Past reactions, not a forecast" />
      </div>
      {d.note && <p className="text-xs" style={{ color: dim }}>{d.note}</p>}
      {s ? (
        <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>
          Typical move against the Nifty: <b className="num" style={{ color: "var(--text-primary)" }}>±{fixed(s.typical_relative * 100, 1)}%</b> (median size over the last {s.events} results; the stock alone ±{fixed(s.typical_move * 100, 1)}%) ·
          beat the Nifty <b className="num">{s.beat}</b>, lagged <b className="num">{s.lagged}</b> · range <span className="num" style={{ color: tone(s.largest_down) }}>{pc(s.largest_down)}</span> to <span className="num" style={{ color: tone(s.largest_up) }}>{pc(s.largest_up)}</span>
          {d.next_results ? <> · next results <b className="num">{d.next_results.date}</b></> : null}
        </p>
      ) : !d.note && <p className="text-xs mb-2" style={{ color: dim }}>Fewer than four results with Nifty history to compare against.</p>}
      {!!d.events.length && (
        <div className="overflow-x-auto" ref={scrollStop}>
          <table className="w-full num text-xs">
            <thead><tr style={{ color: dim }}><th className="text-left font-normal">Quarter</th><th className="text-left font-normal">Broadcast (IST)</th><th className="text-left font-normal">Session</th>
              <th className="text-right font-normal">Stock</th><th className="text-right font-normal">Nifty</th><th className="text-right font-normal">Relative</th></tr></thead>
            <tbody>{d.events.map((e) => (
              <tr key={e.quarter} style={{ borderTop: "1px solid var(--border-subtle)" }}>
                <td className="py-0.5">{qLabel(e.quarter)}</td>
                <td style={{ color: dim }}>{e.broadcast.replace("T", " ")}</td>
                <td style={{ color: dim }} title={`${e.before} close → ${e.on} close`}>{e.on}</td>
                <td className="text-right" style={{ color: tone(e.move) }}>{pc(e.move)}</td>
                <td className="text-right" style={{ color: dim }}>{pc(e.nifty)}</td>
                <td className="text-right font-semibold" style={{ color: tone(e.relative) }}>{pc(e.relative)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
      <p className="metric-def mt-2">
        Each quarter's earliest NSE broadcast. At or after 15:30 IST the reaction is the next session's close against that day's; otherwise that day's close against the day before.
        Relative = the stock's move minus the Nifty 50's over the same two closes (index history from Sep 2023). A results day carries everything known that day, so this describes past reactions only.
        {d.all_events ? ` NSE lists ${d.all_events} quarters; the last ${Math.min(12, d.all_events)} are shown.` : ""}
      </p>
    </div>
  );
}
