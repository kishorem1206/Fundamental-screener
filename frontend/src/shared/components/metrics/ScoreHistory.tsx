// R12: score history. How the app's reading of a stock changed month by month, using only what was known at the
// time: the replayed Quality (and its Fundamental and Business-quality parts), P/E and P/B against the stock's own
// prior three years, and the weekly Stage. Backend: app/fundamental/framework/trajectory.py. Display only.
import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { fixed } from "../../lib/display";

interface Row { month: string; quality: number | null; fundamental: number | null; business_quality: number | null; latest_year: string | null;
  pe_z: number | null; pb_z: number | null; stage: number | null; close: number | null }
interface Change { from: string; quality: number | null; pe_z: number | null; pb_z: number | null; price_pct: number | null }
interface Data { rows: Row[]; framework: string | null; live_quality: number | null; changes: { "1y": Change | null; "3y": Change | null }; status?: string }

const dim = "var(--text-dim)";
const STAGE: Record<number, [string, string]> = { 1: ["Basing", "var(--accent-gold)"], 2: ["Advancing", "var(--accent-green)"], 3: ["Topping", "#fb923c"], 4: ["Declining", "var(--accent-red)"] };
const RANGES = { "1Y": 13, "3Y": 37, All: 999 } as const;
const sign = (v: number | null | undefined, unit = "") => (v == null ? "—" : `${v > 0 ? "+" : ""}${v}${unit}`);
const tick = { fontSize: 10, fill: "var(--text-dim)" };
const tip = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", fontSize: 11 };

export function ScoreHistory({ stockId, height = 180 }: { stockId: string; height?: number }) {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [range, setRange] = useState<keyof typeof RANGES>("3Y");
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    req<Data>(`/technical/chart/screen/history?symbol=${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  const rows = useMemo(() => (d?.rows ?? []).slice(-RANGES[range]), [d, range]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!d) return <p className="text-xs" style={{ color: dim }}>Replaying the scores month by month…</p>;
  if (!d.rows?.length) return <p className="text-xs" style={{ color: dim }}>No history to replay for this stock.</p>;
  const last = d.rows[d.rows.length - 1];
  const ch = (k: "1y" | "3y") => d.changes[k];
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }} data-testid="score-history">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="flex items-center gap-1.5"><p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>Score history</p>
          <HonestyChip kind="notRated" label="Point in time" /></span>
        <span className="flex gap-1">{(Object.keys(RANGES) as (keyof typeof RANGES)[]).map((r) => <button key={r} className="stage-pill px-2" aria-pressed={range === r} onClick={() => setRange(r)}>{r}</button>)}</span>
      </div>
      <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>
        {(["1y", "3y"] as const).map((k) => ch(k) && <span key={k} className="mr-3">Over {k === "1y" ? "1 year" : "3 years"}: quality <b className="num">{sign(ch(k)!.quality)}</b> · P/E Z <b className="num">{sign(ch(k)!.pe_z)}</b> · price <b className="num">{sign(ch(k)!.price_pct, "%")}</b></span>)}
      </p>
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} syncId={`hist-${stockId}`} margin={{ top: 4, right: 8, bottom: 0, left: -14 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
            <XAxis dataKey="month" tick={tick} tickFormatter={(m: string) => m.slice(0, 7)} minTickGap={36} />
            <YAxis tick={tick} width={40} domain={[0, 100]} />
            <Tooltip contentStyle={tip} formatter={(v: number, n: string) => [v == null ? "—" : fixed(v, 1), ({ quality: "Quality", fundamental: "Fundamental", business_quality: "Business quality" } as Record<string, string>)[n] ?? n]} />
            <Line dataKey="quality" stroke="var(--accent-gold-bright)" dot={false} strokeWidth={1.8} isAnimationActive={false} />
            <Line dataKey="fundamental" stroke="var(--accent-sky)" dot={false} strokeWidth={1} isAnimationActive={false} />
            <Line dataKey="business_quality" stroke="var(--accent-green)" dot={false} strokeWidth={1} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-[10.5px] mb-1" style={{ color: dim }}><span style={{ color: "var(--accent-gold-bright)" }}>Quality</span> · <span style={{ color: "var(--accent-sky)" }}>Fundamental</span> · <span style={{ color: "var(--accent-green)" }}>Business quality</span> (0–100)</p>
      <div style={{ height: height * 0.6 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={rows} syncId={`hist-${stockId}`} margin={{ top: 4, right: 8, bottom: 0, left: -14 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
            <XAxis dataKey="month" tick={tick} tickFormatter={(m: string) => m.slice(0, 7)} minTickGap={36} />
            <YAxis tick={tick} width={40} domain={[-3, 3]} />
            <ReferenceLine y={0} stroke="var(--text-dim)" />
            <ReferenceLine y={-1} stroke="var(--accent-green)" strokeDasharray="4 4" />
            <ReferenceLine y={1} stroke="var(--accent-red)" strokeDasharray="4 4" />
            <Tooltip contentStyle={tip} formatter={(v: number, n: string) => [v == null ? "—" : fixed(v, 2), n === "pe_z" ? "P/E Z" : "P/B Z"]} />
            <Line dataKey="pe_z" stroke="var(--accent-gold-bright)" dot={false} strokeWidth={1.4} isAnimationActive={false} />
            <Line dataKey="pb_z" stroke="#a78bfa" dot={false} strokeWidth={1.1} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-[10.5px] mb-1" style={{ color: dim }}><span style={{ color: "var(--accent-gold-bright)" }}>P/E</span> · <span style={{ color: "#a78bfa" }}>P/B</span> against their own prior three years (Z; below −1 cheap, above +1 dear by their own history)</p>
      <div className="flex h-3 rounded overflow-hidden mt-1" aria-label="Stage by month">
        {rows.map((r) => <div key={r.month} className="flex-1" title={`${r.month.slice(0, 7)}: ${r.stage ? `Stage ${r.stage} (${STAGE[r.stage][0]})` : "no stage"}`}
                              style={{ background: r.stage ? STAGE[r.stage][1] : "var(--border-subtle)", opacity: r.stage ? 0.75 : 0.4 }} />)}
      </div>
      <p className="text-[10.5px] mt-1" style={{ color: dim }}>Weinstein stage at each month-end: {Object.entries(STAGE).map(([k, [l, c]]) => <span key={k} className="mr-2"><span style={{ color: c }}>■</span> {k} {l}</span>)}</p>
      <p className="metric-def mt-2">
        Each month replays the framework on what was known then: annual results from 60 days after the year end, quarterly results from 45 days after the quarter.
        The replay leaves out inputs with no history (Yahoo-only figures, pledge events, concall tracking), so its latest Quality ({fixed(last.quality, 1) ?? "—"}) can differ from today's live score
        ({fixed(d.live_quality, 1) ?? "—"}); the changes over time are like for like. Display only.
      </p>
    </div>
  );
}
