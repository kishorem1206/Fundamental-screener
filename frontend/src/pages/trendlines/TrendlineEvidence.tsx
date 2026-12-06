// What past setups did. Shown in full, because the score must not read as a promise.
import { useEffect, useState } from "react";
import { api } from "../../api";

interface Group { status?: string; market?: string; vcp?: boolean; n: number; broke: number; bars: number | null; failed: number | null; mean: number; median: number; beat: number; best: number; worst: number }
export interface TrendlineEvidenceData { from: string | null; to: string | null; stocks: number; by_status: Group[]; by_market: Group[]; by_period: { status: string; later: boolean; n: number; mean: number; beat: number }[]; by_vcp: Group[];
  by_pressure: { band: number; low: number; high: number; n: number; mean: number; beat: number }[]; baseline: { market: string; readings: number; mean: number; median: number; beat: number }[] }

const NAMES: [string, string][] = [["PRE_BREAKOUT", "Pre-Breakout"], ["DEVELOPING", "Developing"], ["CONFIRMED", "Breakout Confirmed"]];
const signed = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(1)}`);

export default function TrendlineEvidence({ timeframe, nifty }: { timeframe: string; nifty: boolean }) {
  const [data, setData] = useState<TrendlineEvidenceData | null>(null);
  const [market, setMarket] = useState("ALL");
  const [error, setError] = useState("");
  useEffect(() => { api.trendlineEvidence(timeframe, nifty).then(setData).catch((e: Error) => setError(e.message)); }, [timeframe, nifty]);
  if (error) return <div className="card-rich p-5 mb-6 text-sm" style={{ color: "var(--stage-4)" }}>{error}</div>;
  if (!data) return <div className="card-rich p-5 mb-6 text-xs" style={{ color: "var(--text-dim)" }}>Loading…</div>;
  const row = (status: string) => (market === "ALL" ? data.by_status.find((g) => g.status === status) : data.by_market.find((g) => g.status === status && g.market === market));
  const base = market === "ALL" ? data.baseline : data.baseline.filter((b) => b.market === market);
  const readings = base.reduce((a, b) => a + b.readings, 0) || 1;
  const blend = (k: "mean" | "median" | "beat") => base.reduce((a, b) => a + b[k] * b.readings, 0) / readings;
  const period = (later: boolean) => data.by_period.find((p) => p.status === "PRE_BREAKOUT" && p.later === later);
  const yes = data.by_vcp.find((g) => g.vcp), no = data.by_vcp.find((g) => !g.vcp);
  const cell = "py-1.5 px-2 text-right tabular-nums";
  return (
    <div className="card-rich p-6 mb-6">
      <p className="eyebrow mb-1">Does it work?</p>
      <h2 className="text-xl font-semibold mb-1">What past setups went on to do</h2>
      <p className="text-sm max-w-4xl mb-3" style={{ color: "var(--text-secondary)" }}>
        {data.stocks.toLocaleString("en-IN")} stocks from {data.from} to {data.to}, each setup judged on what was known that day, then followed for about three months. So far, setups have not clearly beaten an ordinary stock, and a higher Pressure Score has not meant better returns. This is one market period, not a long record.</p>
      <div className="flex gap-2 mb-2">
        {[["ALL", "All markets"], ["RISING", "Rising market"], ["FALLING", "Falling market"]].map(([k, name]) => <button key={k} className="stage-pill" aria-pressed={market === k} onClick={() => setMarket(k)}>{name}</button>)}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}>
            <th className="text-left py-2 pr-2 font-semibold">Group</th>
            {["Cases", "Beat the Nifty 500", "Average vs index", "Median vs index", "Broke the line", "Then failed", "Average best move", "Average worst move"].map((h) => <th key={h} className="text-right py-2 px-2 font-semibold whitespace-nowrap">{h}</th>)}
          </tr></thead>
          <tbody>
            <tr style={{ borderBottom: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}>
              <td className="py-1.5 pr-2">An ordinary stock</td><td className={cell}>{readings.toLocaleString("en-IN")}</td><td className={cell}>{blend("beat").toFixed(0)}%</td><td className={cell}>{signed(blend("mean"))}</td><td className={cell}>{signed(blend("median"))}</td><td className={cell}>—</td><td className={cell}>—</td><td className={cell}>—</td><td className={cell}>—</td>
            </tr>
            {NAMES.map(([key, name]) => {
              const g = row(key);
              return <tr key={key} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                <td className="py-1.5 pr-2 font-semibold">{name}</td><td className={cell}>{g?.n.toLocaleString("en-IN") ?? "—"}</td><td className={cell}>{g ? `${g.beat.toFixed(0)}%` : "—"}</td><td className={cell}>{signed(g?.mean)}</td><td className={cell}>{signed(g?.median)}</td>
                <td className={cell}>{g ? `${g.broke.toFixed(0)}%` : "—"}</td><td className={cell}>{g?.failed != null ? `${g.failed.toFixed(0)}%` : "—"}</td><td className={cell}>{signed(g?.best)}%</td><td className={cell}>{signed(g?.worst)}%</td></tr>;
            })}
          </tbody>
        </table>
      </div>
      <div className="grid md:grid-cols-3 gap-4 mt-4 text-[13px]" style={{ color: "var(--text-secondary)" }}>
        <div className="card-white p-4"><b style={{ color: "var(--text-primary)" }}>By Pressure Score</b>
          {data.by_pressure.map((p) => <div key={p.band} className="flex justify-between tabular-nums pt-1"><span>{p.low.toFixed(0)} to {p.high.toFixed(0)}</span><span>beat {p.beat.toFixed(0)}% · {signed(p.mean)}</span></div>)}</div>
        <div className="card-white p-4"><b style={{ color: "var(--text-primary)" }}>Pre-Breakout, early and late</b>
          <div className="flex justify-between tabular-nums pt-1"><span>Before 2026</span><span>beat {period(false)?.beat.toFixed(0) ?? "—"}% · {signed(period(false)?.mean)}</span></div>
          <div className="flex justify-between tabular-nums pt-1"><span>2026</span><span>beat {period(true)?.beat.toFixed(0) ?? "—"}% · {signed(period(true)?.mean)}</span></div>
          <p className="text-[11px] pt-2" style={{ color: "var(--text-dim)" }}>The rules were not tuned on either period.</p></div>
        <div className="card-white p-4"><b style={{ color: "var(--text-primary)" }}>Pre-Breakout with a VCP</b>
          <div className="flex justify-between tabular-nums pt-1"><span>With</span><span>beat {yes?.beat.toFixed(0) ?? "—"}% · {signed(yes?.mean)}</span></div>
          <div className="flex justify-between tabular-nums pt-1"><span>Without</span><span>beat {no?.beat.toFixed(0) ?? "—"}% · {signed(no?.mean)}</span></div></div>
      </div>
      <p className="text-[11px] mt-3" style={{ color: "var(--text-dim)" }}>Points against the Nifty 500 over about 13 weeks. "Broke the line" runs high for any stock, because a falling line meets even a stock that only goes sideways. Delisted stocks are missing. Past results do not promise future ones.</p>
    </div>
  );
}
