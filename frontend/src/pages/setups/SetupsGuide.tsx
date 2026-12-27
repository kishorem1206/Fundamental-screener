// "How it works": the rules with the limits in use, what each status means, how past breakouts went (failures included)
// and which stocks are left out because of a price break.
import { Fragment, useEffect, useState } from "react";
import { GuideNav, type GuidePart } from "../../daylight/Guide";
import { TableScroll } from "../../daylight/TableScroll";
import { CycleSteps } from "./CycleMap";
import { Card, Kpis, Note, Select, Tag } from "../../daylight/components";
import { getPriceBreaks, STATUSES, type PastGroup, type PastResults, type PriceBreak, type SetupId, type SetupList } from "./setupsApi";
import { hintOf, METHODS } from "./methods";
import { day, n1, signed, STATUS_INFO } from "./setupsView";

const TITLES: Record<string, string> = {
  year: "By year", "score the evening before": "By score the evening before", "tightness signs": "By tightness signs", "volume on the day": "By volume on the breakout day", "traded a day": "By traded value a day", "stocks above their 200-day average": "By how many stocks were above their 200-day average",
  "average daily range": "By average daily range", "length of the rest": "By length of the rest", stop: "By distance to the stop", "the evening before": "By distance the evening before",
  "each pullback smaller": "By whether each pullback was smaller", "number of pullbacks": "By number of pullbacks", "size of the last pullback": "By size of the last pullback", "RS Rating the evening before": "By RS Rating the evening before", "volume before the breakout": "By volume before the breakout",
  "warning candle in the last five sessions": "By warning candle in the last five sessions", "resting shape": "By shape of the rest", "where the level lies": "By where the level lies", "quiet signs": "By quiet signs", "entry point": "By point of the cycle", "candle at the low": "By candle at the low", "entry candle": "By entry candle", "part of the cycle": "By part of the cycle, all leaders", "opening of the breakout day": "By opening of the breakout day", "average it came back to": "By average it came back to", "line against the market": "By line against the market", "a big gap up that held": "By big gap up that held", "depth of the rest": "By depth of the rest", "level it came back to": "By level it came back to", "depth of the pullback": "By depth of the pullback", "room back to the high": "By room back to the high", "volume of the candle": "By volume of the candle", "sessions since the high": "By sessions since the high", "leading the market": "By RS Rating the evening before, all stocks", "a tight week before": "By whether the week before was tight", "longer trend": "By longer trend", "profit and sales growth": "By profit and sales growth", "volume and growth together": "By volume and growth together", "its industry": "By how many stocks of its industry were rising",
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
          <div className="dl-note">{day(past.from)} to {day(past.to)}. Bought at the breakout day&apos;s close, {METHODS[setup].test} No rule was set from these figures.</div></div>
        <Select label="Split by" value={by} onChange={setBy} options={ids.map((k) => ({ id: k, label: TITLES[k] }))} style={{ width: 300 }} />
      </div>
      <TableScroll label="Past breakouts"><table>
        <thead><tr><th className="dl-id">Group</th>{["Breakouts", "Made money", "Average", "Middle", "Average win", "Average loss", "Without best 5%"].map((t) => <th key={t} className="dl-r">{t}</th>)}
          <th className="dl-r" title="Average change over the 20 sessions after the breakout, less the average of every other stock over the same days">Against others, 20 sessions</th></tr></thead>
        <tbody>{Object.entries(g[by] ?? {}).map(([name, x]) => (
          <tr key={name}><td className="dl-id" style={{ fontWeight: 600 }}>{name}</td><td className="dl-r">{x.n.toLocaleString("en-IN")}</td><td className="dl-r">{x.n ? `${n1(x.won_pct, 0)}%` : "—"}</td>
            {[x.average, x.middle, x.average_win, x.average_loss, x.without_best_5pct].map((v, i) => <td key={i} className="dl-r" style={{ color: i === 0 && v != null ? (v > 0 ? "var(--up-t)" : "var(--dn-t)") : undefined, fontWeight: i === 0 ? 600 : undefined }}>{signed(v)}</td>)}
            <td className="dl-r">{x.against_20 == null ? "—" : `${signed(x.against_20).replace("%", "")} pts`}</td></tr>))}</tbody>
      </table></TableScroll>
      <div className="foot"><span>Delisted stocks are missing, so results look somewhat better than they were. A stop is taken to fill at its price unless the day opens below it. Days locked at the lower limit are not modelled. {METHODS[setup].note}</span></div>
    </section>
  </>);
}

export function SetupsGuide({ setup, list, past }: { setup: SetupId; list: SetupList; past: PastResults | null }) {
  const w = METHODS[setup];
  const [breaks, setBreaks] = useState<PriceBreak[] | null>(null);
  useEffect(() => { getPriceBreaks().then((b) => setBreaks(b.breaks)).catch(() => setBreaks([])); }, []);
  const parts: GuidePart[] = [["su-idea", "The idea"], ...(list.cycle ? [["su-cycle", "The cycle"] as GuidePart] : []), ["su-rules", "The rules"], ["su-status", "Statuses"], ...(past ? [["su-past", "Past breakouts"] as GuidePart] : []), ["su-breaks", "Left out"]];
  return (<>
    <GuideNav parts={parts} label={`How ${w.name} works`} />
    <div id="su-idea"><Card title="The idea" sub={`Named after the ${w.course ? "course that teaches it" : "trader who made it known"}. The rules are ours, from published descriptions of the method.`}>
      <p className="su-idea">{w.idea} Most breakouts lose money and a few win a lot, so a list like this is a place to start reading, not a list of what to buy.</p>
    </Card></div>
    {list.cycle && <div id="su-cycle"><Card title="The cycle, point by point" sub="The order the points are read in. A stock can skip one, or turn back, so the next point is never certain."><CycleSteps cycle={list.cycle} /></Card></div>}
    <div className="tr-two su-guide">
      <div id="su-rules"><Card title="The rules" sub={list.changed.length ? "With the limits you set." : "With the standard limits."}>
        <ol className="su-rules">{w.rules(list.limits).map(([t, x], i) => (
          <Fragment key={t}>
            {w.ruleHeads?.[t] && <li className="h">{w.ruleHeads[t]}</li>}
            <li><span className="no" aria-hidden>{i + 1}</span><span><b>{t}</b><span className="dl-note">{x}</span></span></li>
          </Fragment>))}</ol>
      </Card></div>
      <div id="su-status"><Card title="What each status means">
        <dl className="su-status">{STATUSES.map((s) => <div key={s}><dt><Tag tone={STATUS_INFO[s].tone}>{STATUS_INFO[s].label}</Tag></dt><dd className="dl-note">{hintOf(setup, s)}.</dd></div>)}</dl>
        <Note style={{ marginTop: 10 }}>The reference stop: {w.stop(list.limits).replace(/^The/, "the")}. It marks a point on the chart; it is not a suggestion.</Note>
      </Card></div>
    </div>
    {past && <div id="su-past" className="su-past"><Results past={past} setup={setup} /></div>}
    <div id="su-breaks"><Card title="Stocks with a price break in the last year" sub={`Opened more than 25% away from the last close, which NSE's price limits do not allow on a normal day. So a split, bonus, demerger or special dividend is missing from the price history. Prices from before that day are not used, and the stock is left out until it has ${w.needed} sessions again.`}>
      {breaks == null ? <Note>Loading…</Note> : breaks.length === 0 ? <Note>None.</Note> : <div className="su-breaks">{breaks.map((b) => (
        <div key={b.stock_id}><b>{b.stock_id.replace("NSE:", "")}</b><div className="dl-note">{b.text}</div></div>))}</div>}
    </Card></div>
  </>);
}
