// One stock against a setup: the chart with the rest, the level and the reference stop, every check with its own number,
// and the figures behind it. A stock that cannot be read says why.
import { Fragment, useEffect, useState } from "react";
import { Card, Note, Tag } from "../../daylight/components";
import { Beside } from "../../insights/Explain";
import { StockView } from "../../daylight/StockView";
import { useExplain } from "../../insights/useExplain";
import { getSetupStock, type Candle, type Check, type Limits, type SetupId, type SetupStock } from "./setupsApi";
import { CANDLE, hintOf, METHOD_NAME, METHODS, quarterOf } from "./methods";
import { checkList, day, failureOf, inr, levelText, n1, signed, STATUS_INFO, tradedText } from "./setupsView";
import { openOnPage, StockGlance, type GlancePart } from "../../shared/components/StockGlance";
import { SetupChart } from "./SetupChart";

const OWN: GlancePart[] = ["setups"];

const Line = ({ k, v, title }: { k: string; v: React.ReactNode; title?: string }) => (
  <div className="r" title={title} style={{ justifyContent: "space-between", gap: 12, padding: "7px 0", borderTop: "1px solid var(--line)", fontSize: 12.5 }}>
    <span className="mut">{k}</span><span style={{ fontWeight: 600, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{v}</span></div>);

/** One line of a list of reasons: a mark, what it is about, and its figures. */
const Point = ({ mark, said, colour, label, detail }: { mark: string; said: string; colour: string; label: string; detail: string }) => (
  <div className="su-point"><span role="img" aria-label={said} className="m" style={{ color: colour }}>{mark}</span><span><b>{label}</b><span className="dl-note">{detail}</span></span></div>);

const ONE_OF: Candle[] = ["trigger", "shakeout", "gap"];      // Blueprint: any one of the three is an entry candle
/** Every check: its state, its own number, then the rule it was held against. The breakout day stands apart: before one, its two are not counted. */
function Checks({ list, heads, found }: { list: Check[]; heads: Record<string, string>; found?: Candle | null }) {
  return (
    <div className="su-checks">
      {list.map((c, i) => {
        const cut = c.detail.lastIndexOf("; "), rule = cut > 0 && /wanted/.test(c.detail.slice(cut)) ? c.detail.slice(cut + 2) : null;
        const head = c.key === "breakout_volume" ? "The breakout day" : heads[c.key] ?? (i === 0 ? "The setup" : null);
        return (
          <Fragment key={c.key}>
            {head && <h3 aria-level={2}>{head}</h3>}
            <div className={`su-point ${c.ok == null ? "na" : c.ok ? "yes" : "no"}`}>
              <span className="m" aria-hidden>{c.ok == null ? "–" : c.ok ? "✓" : "✗"}</span>
              <span><b>{c.label}</b><span className="dl-note">{rule ? <><span className="is">{c.detail.slice(0, cut)};</span> {rule}</> : c.detail}</span>
                {c.key === "candle" && found !== undefined && (
                  <span className="su-oneof"><span className="mut">Any one of these is enough:</span>{ONE_OF.map((k) => <span key={k} className={k === found ? "on" : ""}>{k === found ? "✓ " : ""}{CANDLE[k]}</span>)}</span>)}</span>
              <span className="st">{c.ok == null ? "Not counted" : c.ok ? "Passes" : "Does not pass"}</span>
            </div>
          </Fragment>); })}
    </div>);
}

export function SetupDetail({ setup, symbol, limits, onClose }: { setup: SetupId; symbol: string; limits: Limits; onClose: () => void }) {
  const [data, setData] = useState<SetupStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getSetupStock(setup, symbol, limits).then((d) => { if (!off) setData(d); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [setup, symbol, limits]);
  useExplain("su.stock", data ? { setup, symbol, limits } : null);
  const m = METHODS[setup], r = data?.reading ?? null, info = r && STATUS_INFO[r.status], failed = r && failureOf(r, data!.limits, data!.failure);
  return (
    <StockView symbol={symbol} of={METHOD_NAME[setup]} tag={info && <Tag tone={info.tone} title={hintOf(setup, r.status)}>{info.label}</Tag>} onClose={onClose}
      sub={<>{data?.name ?? ""}{r ? ` · at the close of ${day(r.as_of)}` : ""}</>}
      actions={<button className="dl-btn" onClick={() => openOnPage({ section: "technical", stock_id: `NSE:${symbol}`, symbol, company_name: data?.name ?? symbol, sector: null })}>Open in chart</button>}>
        {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
        {!data && !error && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Reading the prices…</div>}
        {data && !r && <Card title="Not read"><Note>{data.why_not}</Note></Card>}
        {data?.break && r && <Card title="Earlier prices are not used"><Note>{data.break.text}</Note></Card>}
        {data && !data.traded_last_day && <Card title="Did not trade on the last day"><Note>Its last session was {day(data.last_trade)}{r ? ", and this reading is from then" : ""}. The list keeps a stock for five sessions after it last traded.</Note></Card>}
        {failed && (
          <Card title="Why it failed">
            <p style={{ fontSize: 13, lineHeight: 1.6, maxWidth: 900 }}>{failed.lead}</p>
            <div style={{ display: "grid", gap: "0 28px", marginTop: 8, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 380px), 1fr))" }}>
              {failed.reasons.map((x) => <Point key={x.key} mark={x.weak ? "✗" : "–"} said={x.weak ? "against it" : "not against it"} colour={x.weak ? "var(--dn-t)" : "var(--muted)"} label={x.label} detail={x.detail} />)}
            </div>
            <Note style={{ marginTop: 10 }}>This is what the prices show. The app does not know who sold or why. If price closes above {data?.reading?.breakout?.floor != null ? "that low" : "the level"} again, the status changes back.</Note>
          </Card>)}
        {data && (
          <div className={r ? "ex-gives tr-cols" : ""}>
            <div style={{ minWidth: 0 }}><Beside><Card title="Daily prices" sub={r ? `Blue band: ${m.fall ? "the pullback" : "the rest"}. Blue line: its level.${m.chart ? ` ${m.chart}` : ""} Dashed: the reference stop.${r.breakout ? " Green mark: the breakout day." : ""}` : undefined}>
              <SetupChart setup={setup} bars={data.bars} reading={r} /></Card></Beside></div>
            {r && info && (
              <Card className="su-now" title="Where it stands" sub={hintOf(setup, r.status)}>
                <h3 aria-level={2}>{METHOD_NAME[setup]}{setup === "zanger" && r.growth ? ` · ${quarterOf(r)}` : ""}</h3>
                {m.lines(r, data!.limits).map(([k, v, title]) => <Line key={k} k={k} v={v} title={title} />)}
                <Line k={m.fall ? "Since the high" : "Rest"} v={`${r.base.sessions}${r.base.full ? " or more" : ""} sessions`} title={m.fall ? "The longer the pullback, the higher the score" : "The longer the rest, the higher the score"} />
                <h3 aria-level={2}>Price and its level</h3>
                <Line k="Close" v={`₹${inr(r.close)}`} />
                <Line k="Level" v={`₹${inr(r.level)}`} title={m.level} />
                <Line k="Price against the level" v={levelText(r)} />
                {r.breakout && <Line k="Broke out" v={`${day(r.breakout.date)}, volume ${n1(r.breakout.volume_ratio)}×`} title="Volume on that day against the 50-day average" />}
                <Line k="Reference stop" v={`₹${inr(r.stop)} · ${r.risk_pct < 0 ? "already reached" : `${n1(r.risk_pct)}% away`}`} title={m.stop(data!.limits)} />
                <h3 aria-level={2}>Score and trading</h3>
                <Line k="Score" v={`${n1(r.score, 0)} of 100`} title="It orders the list and forecasts nothing" />
                {r.points && <Line k={`Checks + length of ${m.fall ? "pullback" : "rest"}`} v={`${n1(r.points.checks, 0)} of 70 + ${n1(r.points.length, 0)} of 30`} title="More checks passed and a longer rest both add points" />}
                <Line k="Change over 3 months" v={signed(r.return_3m_pct)} />
                <Line k="Average daily range" v={`${n1(r.adr_pct)}%`} />
                <Line k="Traded a day (middle of 20)" v={tradedText(r.value_cr)} />
                {!r.eligible && <Note style={{ marginTop: 8 }}>Under your limits for {m.ownLimits}, so it is not in the list.</Note>}
              </Card>)}
          </div>)}
        {r && (
          <Card title={`Checks: ${r.passed} of ${r.of} pass`} sub={`More checks passed and a longer ${m.fall ? "pullback" : "rest"} rank a stock higher in the list. That does not make a breakout more likely to work: see How it works.`}>
            <Checks list={data!.told ?? checkList(r, data!.limits)} heads={m.checkHeads ?? {}} found={setup === "blueprint" ? (r.candle ? (r.kind as Candle) : null) : undefined} />
          </Card>)}
        {data && <Card><StockGlance stockId={`NSE:${symbol}`} hide={OWN} /></Card>}
        {data && <Note>{data.disclaimer} The stop is a reference point on the chart, not a suggestion.</Note>}
    </StockView>
  );
}
