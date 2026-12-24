// "How it works": the rules with the limits in use, what each status means, how past breakouts went (failures included)
// and which stocks are left out because of a price break.
import { useEffect, useState } from "react";
import { Card, Kpis, Note, Select, Tag } from "../../../daylight/components";
import { getPriceBreaks, STATUSES, type Limits, type PastGroup, type PastResults, type PriceBreak, type SetupList } from "../setupsApi";
import { day, n1, signed, STATUS_INFO } from "../setupsView";

const rules = (l: Limits): [string, string][] => [
  ["Moves enough, trades enough", `The average daily range is ${n1(l.min_adr_pct)}% or more and about ₹${n1(l.min_value_cr, 0)} crore or more changes hands on a middle day. Both over 20 sessions.`],
  ["A strong rise", `Up ${n1(l.min_move_pct, 0)}% or more from the lowest low of the three months before the rest.`],
  ["In a rising trend", "Above the 10- and 20-day exponential averages and the 50-day average, and above a rising 200-day one. A recent listing is judged on the shorter ones."],
  ["A rest of two weeks to two months", `${l.min_base} to ${l.max_base} sessions${l.short_base < l.min_base ? `, or ${l.short_base} to ${l.min_base - 1} when very tight (all three signs in rule 5)` : ""}, that keep at least ${Math.round(l.min_held * 100)}% of the rise. It begins when the price first comes within one average daily range of its top.`],
  ["The rest gets tighter", `At least ${l.min_signs} of three signs: higher lows, daily ranges at most ${Math.round(l.tight_ratio * 100)}% of the earlier ones, and volume at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average.`],
  ["The level", `The highest high of the rest, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
  ["The score", "Up to 70 points for the checks passed and up to 30 for the length of the rest: the longer the wait, the more points. It decides the order of the list. The past results below show how it did."],
];
const TITLES: Record<string, string> = {
  year: "By year", "score the evening before": "By score the evening before", "tightness signs": "By tightness signs", "volume on the day": "By volume on the breakout day", "stocks above their 200-day average": "By how many stocks were above their 200-day average",
  "average daily range": "By average daily range", "length of the rest": "By length of the rest", stop: "By distance to the stop", "the evening before": "By distance the evening before",
};

function Results({ past }: { past: PastResults }) {
  const [by, setBy] = useState("year");
  const g = past.groups ?? {}, all: PastGroup | undefined = g.all && Object.values(g.all)[0];
  if (!past.available || !all?.n) return <Card title="How past breakouts went"><Note>Not worked out yet. The weekly job fills this in.</Note></Card>;
  const ids = Object.keys(TITLES).filter((k) => g[k]);
  return (<>
    <Kpis items={[
      { id: "won", label: "Made money", value: `${n1(all.won_pct, 0)}%`, sub: `of ${all.n.toLocaleString("en-IN")} breakouts` },
      { id: "mid", label: "Middle result", value: signed(all.middle), sub: "half did worse than this" },
      { id: "avg", label: "Average result", value: signed(all.average), sub: `after ${n1(past.cost_pct)}% costs` },
      { id: "best", label: "Without the best 5%", value: signed(all.without_best_5pct), sub: "a few big winners carry it" },
      { id: "wl", label: "Average win and loss", value: `${signed(all.average_win, 0)} / ${signed(all.average_loss, 0)}`, sub: `held about ${n1(all.days, 0)} sessions` },
    ]} />
    <section className="dl-tbl" aria-label="Past breakouts">
      <div className="head">
        <div style={{ minWidth: 0, flex: "1 1 300px" }}><div className="ttl">How past breakouts went, failures included</div>
          <div className="dl-note">{day(past.from)} to {day(past.to)}. Bought at the breakout day&apos;s close, out at that day&apos;s low or at the first close under the 20-day average. No rule was set from these figures.</div></div>
        <Select label="Split by" value={by} onChange={setBy} options={ids.map((k) => ({ id: k, label: TITLES[k] }))} style={{ width: 300 }} />
      </div>
      <div style={{ overflowX: "auto" }}><table>
        <thead><tr><th>Group</th>{["Breakouts", "Made money", "Average", "Middle", "Average win", "Average loss", "Without best 5%"].map((t) => <th key={t} className="dl-r">{t}</th>)}
          <th className="dl-r" title="Average change over the 20 sessions after the breakout, less the average of every liquid stock over the same days">Against others, 20 sessions</th></tr></thead>
        <tbody>{Object.entries(g[by] ?? {}).map(([name, x]) => (
          <tr key={name}><td style={{ fontWeight: 600 }}>{name}</td><td className="dl-r">{x.n.toLocaleString("en-IN")}</td><td className="dl-r">{x.n ? `${n1(x.won_pct, 0)}%` : "—"}</td>
            {[x.average, x.middle, x.average_win, x.average_loss, x.without_best_5pct].map((v, i) => <td key={i} className="dl-r" style={{ color: i === 0 && v != null ? (v > 0 ? "var(--up-t)" : "var(--dn-t)") : undefined, fontWeight: i === 0 ? 600 : undefined }}>{signed(v)}</td>)}
            <td className="dl-r">{x.against_20 == null ? "—" : `${signed(x.against_20).replace("%", "")} pts`}</td></tr>))}</tbody>
      </table></div>
      <div className="foot"><span>Delisted stocks are missing, so results look somewhat better than they were. A stop is taken to fill at its price unless the day opens below it. Days locked at the lower limit are not modelled. The tightness table also counts breakouts with too few signs, which the screen leaves out.</span></div>
    </section>
  </>);
}

export function SetupsGuide({ list, past }: { list: SetupList; past: PastResults | null }) {
  const [breaks, setBreaks] = useState<PriceBreak[] | null>(null);
  useEffect(() => { getPriceBreaks().then((b) => setBreaks(b.breaks)).catch(() => setBreaks([])); }, []);
  return (<>
    <Card title="The idea" sub="Named after the trader who made it known. The rules are ours, from published descriptions of the method.">
      <p style={{ fontSize: 13, lineHeight: 1.6, maxWidth: 820 }}>A stock rises fast, then rests in a narrow range while the averages catch up. The screen finds that rest, marks the top of it, and shows when the price closes above.
        Most breakouts lose a little and a few win a lot, so a list like this is a place to start reading, not a list of what to buy.</p>
    </Card>
    <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 360px), 1fr))" }}>
      <Card title="The rules" sub={list.changed.length ? "With the limits you set." : "With the standard limits."}>
        <ol style={{ margin: 0, padding: 0, listStyle: "none" }}>{rules(list.limits).map(([t, x], i) => (
          <li key={t} className="r" style={{ gap: 12, alignItems: "flex-start", padding: "9px 0", borderTop: i ? "1px solid var(--line)" : undefined }}>
            <span className="dl-av" aria-hidden>{i + 1}</span><span><b style={{ display: "block", fontSize: 12.5 }}>{t}</b><span className="dl-note">{x}</span></span></li>))}</ol>
      </Card>
      <Card title="What each status means">
        {STATUSES.map((s, i) => <div key={s} className="r" style={{ gap: 12, padding: "10px 0", borderTop: i ? "1px solid var(--line)" : undefined }}>
          <span style={{ width: 104, flex: "none" }}><Tag tone={STATUS_INFO[s].tone}>{STATUS_INFO[s].label}</Tag></span><span className="dl-note">{STATUS_INFO[s].hint}.</span></div>)}
        <Note style={{ marginTop: 10 }}>The reference stop is the breakout day&apos;s low, or the low of the last three sessions before one. It marks a point on the chart; it is not a suggestion.</Note>
      </Card>
    </div>
    {past && <Results past={past} />}
    <Card title="Stocks with a price break in the last year" sub="Opened more than 25% away from the last close, which NSE's price limits do not allow on a normal day. So a split, bonus, demerger or special dividend is missing from the price history. Prices from before that day are not used, and the stock is left out until it has 81 sessions again.">
      {breaks == null ? <Note>Loading…</Note> : breaks.length === 0 ? <Note>None.</Note> : breaks.map((b) => (
        <div key={b.stock_id} style={{ padding: "9px 0", borderTop: "1px solid var(--line)" }}><b style={{ fontSize: 12.5 }}>{b.stock_id.replace("NSE:", "")}</b><div className="dl-note">{b.text}</div></div>))}
    </Card>
  </>);
}
