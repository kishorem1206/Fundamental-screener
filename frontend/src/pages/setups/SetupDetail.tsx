// One stock against a setup: the chart with the rest, the level and the reference stop, every check with its own number,
// and the figures behind it. A stock that cannot be read says why.
import { useEffect, useState } from "react";
import { Card, Note, Tag } from "../../daylight/components";
import { Beside, ExplainButton } from "../../insights/Explain";
import { read } from "../../insights/store";
import { useExplain } from "../../insights/useExplain";
import { getSetupStock, type Limits, type SetupId, type SetupStock } from "./setupsApi";
import { checkList, day, dipsText, failureOf, hintOf, inr, levelText, METHOD_NAME, n1, signed, STATUS_INFO, tradedText } from "./setupsView";
import { openOnPage, StockGlance, type GlancePart } from "../../shared/components/StockGlance";
import { SetupChart } from "./SetupChart";

const OWN: GlancePart[] = ["setups"];

const Line = ({ k, v, title }: { k: string; v: React.ReactNode; title?: string }) => (
  <div className="r" title={title} style={{ justifyContent: "space-between", gap: 12, padding: "7px 0", borderTop: "1px solid var(--line)", fontSize: 12.5 }}>
    <span className="mut">{k}</span><span style={{ fontWeight: 600, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{v}</span></div>);

/** One line of a list of checks or reasons: a mark, what it is about, and its figures. */
const Point = ({ mark, said, colour, label, detail }: { mark: string; said: string; colour: string; label: string; detail: string }) => (
  <div className="r" style={{ gap: 10, alignItems: "flex-start", padding: "9px 0", borderTop: "1px solid var(--line)" }}>
    <span role="img" aria-label={said} style={{ width: 16, flex: "none", fontWeight: 700, color: colour }}>{mark}</span>
    <span style={{ minWidth: 0 }}><span style={{ display: "block", fontWeight: 600, fontSize: 12.5 }}>{label}</span><span className="dl-note">{detail}</span></span>
  </div>);

export function SetupDetail({ setup, symbol, limits, onClose }: { setup: SetupId; symbol: string; limits: Limits; onClose: () => void }) {
  const [data, setData] = useState<SetupStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getSetupStock(setup, symbol, limits).then((d) => { if (!off) setData(d); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [setup, symbol, limits]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !read().open) onClose(); /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  useExplain("su.stock", data ? { setup, symbol, limits } : null);
  const r = data?.reading ?? null, info = r && STATUS_INFO[r.status], failed = r && failureOf(r, data!.limits, data!.failure);
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" role="dialog" aria-modal="true" aria-label={`${symbol} setup`} style={{ background: "var(--page)" }}>
      <div className="r" style={{ position: "sticky", top: 0, zIndex: 5, background: "var(--page)", padding: "14px 20px", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div style={{ minWidth: 0 }}>
          <div className="r" style={{ gap: 10 }}><span style={{ fontSize: 18, fontWeight: 600 }}>{symbol}</span>{info && <Tag tone={info.tone} title={hintOf(setup, r.status)}>{info.label}</Tag>}</div>
          <div className="dl-note">{METHOD_NAME[setup]}{data ? ` · ${data.name}` : ""}{r ? ` · at the close of ${day(r.as_of)}` : ""}</div>
        </div>
        <div className="r" style={{ gap: 8 }}>
          <ExplainButton />
          <button className="dl-btn" onClick={() => { onClose(); openOnPage({ section: "technical", stock_id: `NSE:${symbol}`, symbol, company_name: data?.name ?? symbol, sector: null }); }}>Open in chart</button>
          <button className="dl-btn" onClick={onClose} aria-label="Close">Close</button>
        </div>
      </div>
      <div style={{ padding: "0 20px 24px", display: "grid", gap: 14 }}>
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
            <Note style={{ marginTop: 10 }}>This is what the prices show. The app does not know who sold or why. If price closes above the level again, the status changes back.</Note>
          </Card>)}
        {data && (
          <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 340px), 1fr))" }}>
            <div style={{ gridColumn: r ? "span 2" : undefined, minWidth: 0 }}><Beside><Card title="Daily prices" sub={r ? `Blue band: the rest. Blue line: its level.${r.dips?.length ? " Slanted lines: the pullbacks." : ""} Dashed: the reference stop.${r.breakout ? " Green mark: the breakout day." : ""}` : undefined}>
              <SetupChart bars={data.bars} reading={r} /></Card></Beside></div>
            {r && info && (
              <Card title="Where it stands" sub={hintOf(setup, r.status)}>
                <Line k="Score" v={`${n1(r.score, 0)} of 100`} title="It orders the list and forecasts nothing" />
                {r.points && <Line k="Checks + length of rest" v={`${n1(r.points.checks, 0)} of 70 + ${n1(r.points.length, 0)} of 30`} title="More checks passed and a longer rest both add points" />}
                {r.dips && <><Line k="Pullbacks" v={dipsText(r)} title="How deep each one was, first to last" /><Line k="RS Rating" v={r.rs ?? "—"} title="1 to 99: price change over a year against every other stock, the last three months counting double" /></>}
                <Line k="Close" v={`₹${inr(r.close)}`} />
                <Line k="Level" v={`₹${inr(r.level)}`} title={r.dips?.length ? "The high the last pullback began from" : "The highest high of the rest"} />
                <Line k="Price against the level" v={levelText(r)} />
                <Line k="Rest" v={`${r.base.sessions}${r.base.full ? " or more" : ""} sessions`} title="The longer the rest, the higher the score" />
                {r.breakout && <Line k="Broke out" v={`${day(r.breakout.date)}, volume ${n1(r.breakout.volume_ratio)}×`} title="Volume on that day against the 50-day average" />}
                <Line k="Reference stop" v={`₹${inr(r.stop)} · ${n1(r.risk_pct)}% away`} title={r.dips ? `The low of the last pullback, or ${n1(data!.limits.max_risk_pct, 0)}% down if that is nearer` : r.breakout ? "The breakout day's low" : "The low of the last three sessions"} />
                <Line k="Change over 3 months" v={signed(r.return_3m_pct)} />
                <Line k="Average daily range" v={`${n1(r.adr_pct)}%`} />
                <Line k="Traded a day (middle of 20)" v={tradedText(r.value_cr)} />
                {!r.eligible && <Note style={{ marginTop: 8 }}>Under your limits for {r.dips ? "price" : "daily range"} or traded value, so it is not in the list.</Note>}
              </Card>)}
          </div>)}
        {r && (
          <Card title={`Checks: ${r.passed} of ${r.of} pass`} sub={`More checks passed and a longer rest rank a stock higher in the list. That does not make a breakout more likely to work: see How it works.`}>
            <div style={{ display: "grid", gap: "0 28px", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 380px), 1fr))" }}>
              {checkList(r, data!.limits).map((c) => (
                <Point key={c.key} mark={c.ok == null ? "–" : c.ok ? "✓" : "✗"} said={c.ok == null ? "not counted" : c.ok ? "passes" : "does not pass"} colour={c.ok == null ? "var(--muted)" : c.ok ? "var(--up-t)" : "var(--dn-t)"} label={c.label} detail={c.detail} />))}
            </div>
          </Card>)}
        {data && <Card><StockGlance stockId={`NSE:${symbol}`} hide={OWN} /></Card>}
        {data && <Note>{data.disclaimer} The stop is a reference point on the chart, not a suggestion.</Note>}
      </div>
    </div>
  );
}
