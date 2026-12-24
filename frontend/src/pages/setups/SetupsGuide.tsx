// "How it works": the rules with the limits in use, what each status means, how past breakouts went (failures included)
// and which stocks are left out because of a price break.
import { useEffect, useState } from "react";
import { Card, Kpis, Note, Select, Tag } from "../../daylight/components";
import { getPriceBreaks, STATUSES, type Limits, type PastGroup, type PastResults, type PriceBreak, type SetupId, type SetupList } from "./setupsApi";
import { day, hintOf, n1, signed, STATUS_INFO } from "./setupsView";

const everyStock = (own: (string | false)[]): [string, string] => { const o = own.filter(Boolean); return ["Every stock", o.length ? `Of all NSE stocks, those with ${o.join(" and ")}, as you set it.` : "All NSE stocks are considered, whatever they cost and however much they move or trade. A stock needs 81 sessions of prices to be read. You can narrow this under Limits."]; };
const SCORE: [string, string] = ["The score", "Up to 70 points for the checks passed and up to 30 for the length of the rest: the longer the wait, the more points. It decides the order of the list. The past results below show how it did."];
const QM_RULES = (l: Limits): [string, string][] => [
  everyStock([l.min_adr_pct > 0 && `an average daily range of ${n1(l.min_adr_pct)}% or more`, l.min_value_cr > 0 && `₹${n1(l.min_value_cr, 1)} crore or more traded on a middle day`]),
  ["A strong rise", `Up ${n1(l.min_move_pct, 0)}% or more from the lowest low of the three months before the rest.`],
  ["In a rising trend", "Above the 10- and 20-day exponential averages and the 50-day average, and above a rising 200-day one. A recent listing is judged on the shorter ones."],
  ["A rest of two weeks to two months", `${l.min_base} to ${l.max_base} sessions${l.short_base < l.min_base ? `, or ${l.short_base} to ${l.min_base - 1} when very tight (all three signs in rule 5)` : ""}, that keep at least ${Math.round(l.min_held * 100)}% of the rise. It begins when the price first comes within one average daily range of its top.`],
  ["The rest gets tighter", `At least ${l.min_signs} of three signs: higher lows, daily ranges at most ${Math.round(l.tight_ratio * 100)}% of the earlier ones, and volume at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average.`],
  ["The level", `The highest high of the rest, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
  SCORE,
];
const VCP_RULES = (l: Limits): [string, string][] => [
  everyStock([l.min_value_cr > 0 && `₹${n1(l.min_value_cr, 1)} crore or more traded on a middle day`, l.min_price > 0 && `a price of ₹${n1(l.min_price, 0)} or more`]),
  ["In a rising trend", `The price is above its 50-day average, that one above the 150-day and that one above the 200-day, all three rising. The price is within ${n1(l.below_high_pct, 0)}% of its high of a year and at least ${n1(l.above_low_pct, 0)}% above its low.`],
  ["A leader", `An RS Rating of ${l.min_rs} or more, the same figure as on the CANSLIM page: the price change over a year against every other stock, with the last three months counting double. A stock listed for under a year has none, and that check is left out.`],
  ["A strong rise", `Up ${n1(l.min_move_pct, 0)}% or more from the lowest low of the six months before the rest.`],
  [l.min_base === 10 ? "A rest of two weeks or more" : "A long enough rest", `${l.min_base} to ${l.max_base} sessions. The longer, the higher the score. It begins when the price first comes within one average daily range of its top.`],
  ["Pullbacks that shrink", `At least ${l.min_dips}, each smaller than the one before and each low higher than the last. The first is ${n1(l.max_first_pct, 0)}% or less, the last ${n1(l.max_last_pct, 0)}% or less. A fall counts from ${n1(l.dip_ranges, 2)} average daily ranges (at least ${n1(l.min_dip_pct, 0)}%), and it is over once half of it is won back.`],
  ["The level", `The high the last pullback began from, known the evening before. Within ${n1(l.near_pct, 0)}% below it a stock is Ready. The first close above it is the breakout, shown for ${l.breakout_days} sessions.`],
  ["Signs that are shown but not needed", `Volume since the last pullback at most ${Math.round(l.dry_ratio * 100)}% of its 50-day average, a last low within ${n1(l.max_risk_pct, 0)}% of the level, and volume on the breakout day of ${l.volume_ratio} times the average or more.`],
  SCORE,
];
const WORDS: Record<SetupId, { rules: (l: Limits) => [string, string][]; idea: string; stop: string; test: string; note: string; needed: number }> = {
  qullamaggie: {
    rules: QM_RULES, needed: 81,
    idea: "A stock rises fast, then rests in a narrow range while the averages catch up. The screen finds that rest, marks the top of it, and shows when the price closes above.",
    stop: "The reference stop is the breakout day's low, or the low of the last three sessions before one.",
    test: "out at that day's low or at the first close under the 20-day average.", note: "The tightness table also counts breakouts with too few signs, which the screen leaves out." },
  minervini: {
    rules: VCP_RULES, needed: 81,
    idea: "VCP stands for volatility contraction pattern. A leading stock rests, and each pullback is smaller than the one before; the method reads that as sellers running out. The screen measures the pullbacks, marks the top of the last one, and shows when the price closes above.",
    stop: "The reference stop is the low of the last pullback, or 8% down if that is nearer.",
    test: "out at the last pullback's low (8% down at most) or at the first close under the 50-day average. That last rule is ours: the sources name none.", note: "The split by whether each pullback was smaller also counts breakouts where they were not, which the screen leaves out." },
};
const TITLES: Record<string, string> = {
  year: "By year", "score the evening before": "By score the evening before", "tightness signs": "By tightness signs", "volume on the day": "By volume on the breakout day", "traded a day": "By traded value a day", "stocks above their 200-day average": "By how many stocks were above their 200-day average",
  "average daily range": "By average daily range", "length of the rest": "By length of the rest", stop: "By distance to the stop", "the evening before": "By distance the evening before",
  "each pullback smaller": "By whether each pullback was smaller", "number of pullbacks": "By number of pullbacks", "size of the last pullback": "By size of the last pullback", "RS Rating the evening before": "By RS Rating the evening before", "volume before the breakout": "By volume before the breakout",
};

function Results({ past, setup }: { past: PastResults; setup: SetupId }) {
  const [by, setBy] = useState("year");
  const g = past.groups ?? {}, all: PastGroup | undefined = g.all && Object.values(g.all)[0];
  if (!past.available || !all?.n) return <Card title="How past breakouts went"><Note>Not worked out yet. The weekly job fills this in.</Note></Card>;
  const ids = Object.keys(TITLES).filter((k) => g[k]);
  const size = Object.entries(g["traded a day"] ?? {}), [least, most] = [size[0]?.[1], size[size.length - 1]?.[1]];
  return (<>
    <Kpis items={[
      { id: "won", label: "Made money", value: `${n1(all.won_pct, 0)}%`, sub: `of ${all.n.toLocaleString("en-IN")} breakouts` },
      { id: "mid", label: "Middle result", value: signed(all.middle), sub: "half did worse than this" },
      { id: "avg", label: "Average result", value: signed(all.average), sub: `after ${n1(past.cost_pct)}% costs` },
      { id: "best", label: "Without the best 5%", value: signed(all.without_best_5pct), sub: "a few big winners carry it" },
      { id: "wl", label: "Average win and loss", value: `${signed(all.average_win, 0)} / ${signed(all.average_loss, 0)}`, sub: `held about ${n1(all.days, 0)} sessions` },
    ]} />
    {!!least?.n && !!most?.n && (least.average ?? 0) > (most.average ?? 0) && <Note>Read the average with care. Stocks trading {size[0][0].replace("under", "less than")} a day averaged {signed(least.average)}, and those trading {size[size.length - 1][0]} averaged {signed(most.average)}. In a thinly traded stock a real order would have moved the price, so much of the first figure could not have been had.</Note>}
    <section className="dl-tbl" aria-label="Past breakouts">
      <div className="head">
        <div style={{ minWidth: 0, flex: "1 1 300px" }}><div className="ttl">How past breakouts went, failures included</div>
          <div className="dl-note">{day(past.from)} to {day(past.to)}. Bought at the breakout day&apos;s close, {WORDS[setup].test} No rule was set from these figures.</div></div>
        <Select label="Split by" value={by} onChange={setBy} options={ids.map((k) => ({ id: k, label: TITLES[k] }))} style={{ width: 300 }} />
      </div>
      <div style={{ overflowX: "auto" }}><table>
        <thead><tr><th>Group</th>{["Breakouts", "Made money", "Average", "Middle", "Average win", "Average loss", "Without best 5%"].map((t) => <th key={t} className="dl-r">{t}</th>)}
          <th className="dl-r" title="Average change over the 20 sessions after the breakout, less the average of every other stock over the same days">Against others, 20 sessions</th></tr></thead>
        <tbody>{Object.entries(g[by] ?? {}).map(([name, x]) => (
          <tr key={name}><td style={{ fontWeight: 600 }}>{name}</td><td className="dl-r">{x.n.toLocaleString("en-IN")}</td><td className="dl-r">{x.n ? `${n1(x.won_pct, 0)}%` : "—"}</td>
            {[x.average, x.middle, x.average_win, x.average_loss, x.without_best_5pct].map((v, i) => <td key={i} className="dl-r" style={{ color: i === 0 && v != null ? (v > 0 ? "var(--up-t)" : "var(--dn-t)") : undefined, fontWeight: i === 0 ? 600 : undefined }}>{signed(v)}</td>)}
            <td className="dl-r">{x.against_20 == null ? "—" : `${signed(x.against_20).replace("%", "")} pts`}</td></tr>))}</tbody>
      </table></div>
      <div className="foot"><span>Delisted stocks are missing, so results look somewhat better than they were. A stop is taken to fill at its price unless the day opens below it. Days locked at the lower limit are not modelled. {WORDS[setup].note}</span></div>
    </section>
  </>);
}

export function SetupsGuide({ setup, list, past }: { setup: SetupId; list: SetupList; past: PastResults | null }) {
  const w = WORDS[setup];
  const [breaks, setBreaks] = useState<PriceBreak[] | null>(null);
  useEffect(() => { getPriceBreaks().then((b) => setBreaks(b.breaks)).catch(() => setBreaks([])); }, []);
  return (<>
    <Card title="The idea" sub="Named after the trader who made it known. The rules are ours, from published descriptions of the method.">
      <p style={{ fontSize: 13, lineHeight: 1.6, maxWidth: 820 }}>{w.idea} Most breakouts lose money and a few win a lot, so a list like this is a place to start reading, not a list of what to buy.</p>
    </Card>
    <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 360px), 1fr))" }}>
      <Card title="The rules" sub={list.changed.length ? "With the limits you set." : "With the standard limits."}>
        <ol style={{ margin: 0, padding: 0, listStyle: "none" }}>{w.rules(list.limits).map(([t, x], i) => (
          <li key={t} className="r" style={{ gap: 12, alignItems: "flex-start", padding: "9px 0", borderTop: i ? "1px solid var(--line)" : undefined }}>
            <span className="dl-av" aria-hidden>{i + 1}</span><span><b style={{ display: "block", fontSize: 12.5 }}>{t}</b><span className="dl-note">{x}</span></span></li>))}</ol>
      </Card>
      <Card title="What each status means">
        {STATUSES.map((s, i) => <div key={s} className="r" style={{ gap: 12, padding: "10px 0", borderTop: i ? "1px solid var(--line)" : undefined }}>
          <span style={{ width: 104, flex: "none" }}><Tag tone={STATUS_INFO[s].tone}>{STATUS_INFO[s].label}</Tag></span><span className="dl-note">{hintOf(setup, s)}.</span></div>)}
        <Note style={{ marginTop: 10 }}>{w.stop} It marks a point on the chart; it is not a suggestion.</Note>
      </Card>
    </div>
    {past && <Results past={past} setup={setup} />}
    <Card title="Stocks with a price break in the last year" sub={`Opened more than 25% away from the last close, which NSE's price limits do not allow on a normal day. So a split, bonus, demerger or special dividend is missing from the price history. Prices from before that day are not used, and the stock is left out until it has ${w.needed} sessions again.`}>
      {breaks == null ? <Note>Loading…</Note> : breaks.length === 0 ? <Note>None.</Note> : breaks.map((b) => (
        <div key={b.stock_id} style={{ padding: "9px 0", borderTop: "1px solid var(--line)" }}><b style={{ fontSize: 12.5 }}>{b.stock_id.replace("NSE:", "")}</b><div className="dl-note">{b.text}</div></div>))}
    </Card>
  </>);
}
