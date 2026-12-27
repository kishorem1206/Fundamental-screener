// What past setups did. Shown in full, because the score must not read as a promise.
import { useEffect, useState } from "react";
import { api } from "../../api";
import { Segmented } from "../../daylight/components";
import { TableScroll } from "../../daylight/TableScroll";

interface Group { status?: string; market?: string; vcp?: boolean; n: number; broke: number; bars: number | null; failed: number | null; mean: number; median: number; beat: number; best: number; worst: number }
export interface TrendlineEvidenceData { from: string | null; to: string | null; stocks: number; by_status: Group[]; by_market: Group[]; by_period: { status: string; later: boolean; n: number; mean: number; beat: number }[]; by_vcp: Group[];
  by_pressure: { band: number; low: number; high: number; n: number; mean: number; beat: number }[]; baseline: { market: string; readings: number; mean: number; median: number; beat: number }[] }

const NAMES: [string, string][] = [["PRE_BREAKOUT", "Pre-Breakout"], ["DEVELOPING", "Developing"], ["CONFIRMED", "Breakout Confirmed"]];
const signed = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(1)}`);

export default function TrendlineEvidence({ timeframe, nifty }: { timeframe: string; nifty: boolean }) {
  const [data, setData] = useState<TrendlineEvidenceData | null>(null);
  const [market, setMarket] = useState("ALL");
  const [error, setError] = useState("");
  useEffect(() => { let off = false; setData(null); api.trendlineEvidence(timeframe, nifty).then((d) => { if (!off) setData(d); }).catch((e: Error) => { if (!off) setError(e.message); }); return () => { off = true; }; }, [timeframe, nifty]);
  if (error) return <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>;
  if (!data) return <div className="dl-card dl-note">Loading…</div>;
  const row = (status: string) => (market === "ALL" ? data.by_status.find((g) => g.status === status) : data.by_market.find((g) => g.status === status && g.market === market));
  const base = market === "ALL" ? data.baseline : data.baseline.filter((b) => b.market === market);
  const readings = base.reduce((a, b) => a + b.readings, 0) || 1;
  const blend = (k: "mean" | "median" | "beat") => base.reduce((a, b) => a + b[k] * b.readings, 0) / readings;
  const period = (later: boolean) => data.by_period.find((p) => p.status === "PRE_BREAKOUT" && p.later === later);
  const yes = data.by_vcp.find((g) => g.vcp), no = data.by_vcp.find((g) => !g.vcp);
  const head = ["Cases", "Beat the Nifty 500", "Average vs index", "Median vs index", "Broke the line", "Then failed", "Average best move", "Average worst move"];
  const said = (g?: { beat: number; mean: number }) => <span>beat {g?.beat.toFixed(0) ?? "—"}% · {signed(g?.mean)}</span>;
  return (
    <section className="dl-tbl tl-test" aria-label="Does it work?">
      <div className="head">
        <div style={{ flex: "1 1 420px", minWidth: 0 }}><div className="dl-note">Does it work? · {timeframe === "1D" ? "daily" : "weekly"} lines, past setups</div><div className="ttl">What past setups went on to do</div>
          <p>{data.stocks.toLocaleString("en-IN")} stocks from {data.from} to {data.to}, each setup judged on what was known that day, then followed for about three months. So far, setups have not clearly beaten an ordinary stock, and a higher Pressure Score has not meant better returns. This is one market period, not a long record.</p></div>
        <Segmented label="Market" value={market} onChange={setMarket} options={[["ALL", "All markets"], ["RISING", "Rising market"], ["FALLING", "Falling market"]].map(([id, label]) => ({ id, label }))} />
      </div>
      <TableScroll label="What past setups did"><table>
        <thead><tr><th className="dl-id">Group</th>{head.map((h) => <th key={h} className="dl-r">{h}</th>)}</tr></thead>
        <tbody>
          <tr className="base"><td className="dl-id">An ordinary stock</td><td className="dl-r">{readings.toLocaleString("en-IN")}</td><td className="dl-r">{blend("beat").toFixed(0)}%</td><td className="dl-r">{signed(blend("mean"))}</td><td className="dl-r">{signed(blend("median"))}</td>{[0, 1, 2, 3].map((k) => <td key={k} className="dl-r">—</td>)}</tr>
          {NAMES.map(([key, name]) => {
            const g = row(key);
            return <tr key={key}><td className="dl-id"><b>{name}</b></td><td className="dl-r">{g?.n.toLocaleString("en-IN") ?? "—"}</td><td className="dl-r">{g ? `${g.beat.toFixed(0)}%` : "—"}</td><td className="dl-r">{signed(g?.mean)}</td><td className="dl-r">{signed(g?.median)}</td>
              <td className="dl-r">{g ? `${g.broke.toFixed(0)}%` : "—"}</td><td className="dl-r">{g?.failed != null ? `${g.failed.toFixed(0)}%` : "—"}</td><td className="dl-r">{signed(g?.best)}%</td><td className="dl-r">{signed(g?.worst)}%</td></tr>;
          })}
        </tbody>
      </table></TableScroll>
      <div className="splits">
        <div><b>By Pressure Score</b>{data.by_pressure.map((p) => <div key={p.band}><span>{p.low.toFixed(0)} to {p.high.toFixed(0)}</span>{said(p)}</div>)}</div>
        <div><b>Pre-Breakout, early and late</b><div><span>Before 2026</span>{said(period(false))}</div><div><span>2026</span>{said(period(true))}</div><p className="dl-note">The rules were not tuned on either period.</p></div>
        <div><b>Pre-Breakout with a VCP</b><div><span>With</span>{said(yes)}</div><div><span>Without</span>{said(no)}</div></div>
      </div>
      <div className="foot"><span>Points against the Nifty 500 over about 13 weeks. "Broke the line" runs high for any stock, because a falling line meets even a stock that only goes sideways. Delisted stocks are missing. Past results do not promise future ones.</span></div>
    </section>
  );
}
