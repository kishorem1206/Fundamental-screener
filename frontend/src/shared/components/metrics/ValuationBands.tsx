// R6: weekly P/E and P/B against the stock's own prior three years, with ±1σ and ±2σ bands and a Z-score.
// Backend: app/fundamental/calculations/valuation_bands.py. Each week's bands use only the 156 weeks before it, so
// nothing looks ahead. Display only: the valuation score's own "P/E vs own history" is unchanged.
// Uses recharts, the library Full Analysis already uses.
import { useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { fixed } from "../../lib/display";

interface Row { week: string; value: number | null; mean: number | null; sd: number | null; z: number | null; fy: string | null }
interface Summary { week: string; value: number; mean: number; sd: number; z: number | null; weeks_in_window: number; fiscal_years: number; coarse: boolean }
interface Bands { window_weeks: number; min_prior_weeks: number; lag_days: number; pe: { summary: Summary | null; series: Row[] }; pb: { summary: Summary | null; series: Row[] } }

const dim = "var(--text-dim)";
const zWords = (z: number | null) => (z == null ? "—" : `${fixed(Math.abs(z), 2)} σ ${z < 0 ? "below" : "above"} its three-year average`);

export function ValuationBands({ stockId, height = 220 }: { stockId: string; height?: number }) {
  const [d, setD] = useState<Bands | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [which, setWhich] = useState<"pe" | "pb">("pe");
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    req<Bands>(`/technical/chart/screen/bands?symbol=${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!d) return <p className="text-xs" style={{ color: dim }}>Reading the weekly multiples…</p>;
  const cur = d[which], s = cur.summary;
  const data = cur.series.map((r) => ({
    week: r.week, value: r.value,
    mean: r.mean, p1: r.mean != null && r.sd != null ? r.mean + r.sd : null, m1: r.mean != null && r.sd != null ? r.mean - r.sd : null,
    p2: r.mean != null && r.sd != null ? r.mean + 2 * r.sd : null, m2: r.mean != null && r.sd != null ? r.mean - 2 * r.sd : null,
  }));
  const label = which === "pe" ? "P/E" : "P/B";
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }} data-testid="valuation-bands">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <span className="flex items-center gap-1.5"><p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>{label} against its own history</p>
          {s?.coarse && <HonestyChip kind="coarse" label={`Coarse · ${s.fiscal_years} fiscal years`} />}</span>
        <span className="flex gap-1">{(["pe", "pb"] as const).map((k) => <button key={k} className="stage-pill" aria-pressed={which === k} onClick={() => setWhich(k)}>{k === "pe" ? "P/E" : "P/B"}</button>)}</span>
      </div>
      {!s ? <p className="text-xs" style={{ color: dim }}>Too little history: the bands need {d.min_prior_weeks} prior weeks with a positive {which === "pe" ? "EPS" : "book value"}.</p> : <>
        <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>
          <b className="num" style={{ color: "var(--text-primary)" }}>{fixed(s.value, 2)}x</b> in the week to {s.week} · average <span className="num">{fixed(s.mean, 2)}x</span>, σ <span className="num">{fixed(s.sd, 2)}</span> over the prior {s.weeks_in_window} weeks ·{" "}
          <b className="num" style={{ color: s.z != null && s.z <= -1 ? "var(--accent-green)" : s.z != null && s.z >= 1 ? "var(--accent-red)" : "var(--text-primary)" }}>Z {fixed(s.z, 2) ?? "—"}</b> ({zWords(s.z)})
        </p>
        <div style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" vertical={false} />
              <XAxis dataKey="week" tick={{ fontSize: 10, fill: "var(--text-dim)" }} tickFormatter={(w: string) => w.slice(0, 4)} minTickGap={40} />
              <YAxis tick={{ fontSize: 10, fill: "var(--text-dim)" }} width={44} domain={["auto", "auto"]} />
              <Tooltip contentStyle={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", fontSize: 11 }}
                       formatter={(v: number, n: string) => [v == null ? "—" : `${fixed(v, 2)}x`, ({ value: label, mean: "Average", p1: "+1σ", m1: "−1σ", p2: "+2σ", m2: "−2σ" } as Record<string, string>)[n] ?? n]} />
              <Line dataKey="p2" stroke="var(--accent-red)" strokeDasharray="2 3" dot={false} strokeWidth={1} isAnimationActive={false} />
              <Line dataKey="p1" stroke="var(--accent-red)" strokeDasharray="5 4" dot={false} strokeWidth={1} isAnimationActive={false} />
              <Line dataKey="mean" stroke="var(--text-dim)" dot={false} strokeWidth={1} isAnimationActive={false} />
              <Line dataKey="m1" stroke="var(--accent-green)" strokeDasharray="5 4" dot={false} strokeWidth={1} isAnimationActive={false} />
              <Line dataKey="m2" stroke="var(--accent-green)" strokeDasharray="2 3" dot={false} strokeWidth={1} isAnimationActive={false} />
              <Line dataKey="value" stroke="var(--accent-gold-bright)" dot={false} strokeWidth={1.6} isAnimationActive={false} connectNulls={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </>}
      <p className="metric-def mt-2">
        Weekly NSE close ÷ the {which === "pe" ? "EPS" : "book value per share"} of the latest fiscal year out by then (a year counts from {d.lag_days} days after it ends), on today's share basis.
        Each week's average and σ use only the {d.window_weeks} weeks before it, so nothing looks ahead; the bands start once {d.min_prior_weeks} prior weeks exist.
        {s ? ` Behind the series: ${s.fiscal_years} fiscal years.` : ""} A business that has changed makes old bands misleading. Prices are adjusted for splits and bonuses, not dividends. Display only.
      </p>
    </div>
  );
}
