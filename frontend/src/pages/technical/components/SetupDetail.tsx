// One stock against a setup: the chart with the rest, the level and the reference stop, every check with its own number,
// and the figures behind it. A stock that cannot be read says why.
import { useEffect, useState } from "react";
import { Card, Note, Tag } from "../../../daylight/components";
import { Beside, ExplainButton } from "../../../insights/Explain";
import { read } from "../../../insights/store";
import { useExplain } from "../../../insights/useExplain";
import { openTechnicalChart } from "../chart/open";
import { getSetupStock, type Limits, type SetupId, type SetupStock } from "../setupsApi";
import { checkList, day, inr, levelText, n1, signed, STATUS_INFO } from "../setupsView";
import { StockGlance, type GlancePart } from "../../../shared/components/StockGlance";
import { SetupChart } from "./SetupChart";

const OWN: GlancePart[] = ["setups"];

const Line = ({ k, v, title }: { k: string; v: React.ReactNode; title?: string }) => (
  <div className="r" title={title} style={{ justifyContent: "space-between", gap: 12, padding: "7px 0", borderTop: "1px solid var(--line)", fontSize: 12.5 }}>
    <span className="mut">{k}</span><span style={{ fontWeight: 600, textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{v}</span></div>);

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
  const r = data?.reading ?? null, info = r && STATUS_INFO[r.status];
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" role="dialog" aria-modal="true" aria-label={`${symbol} setup`} style={{ background: "var(--page)" }}>
      <div className="r" style={{ position: "sticky", top: 0, zIndex: 5, background: "var(--page)", padding: "14px 20px", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div style={{ minWidth: 0 }}>
          <div className="r" style={{ gap: 10 }}><span style={{ fontSize: 18, fontWeight: 600 }}>{symbol}</span>{info && <Tag tone={info.tone} title={info.hint}>{info.label}</Tag>}</div>
          <div className="dl-note">{data?.name ?? ""}{r ? ` · at the close of ${day(r.as_of)}` : ""}</div>
        </div>
        <div className="r" style={{ gap: 8 }}>
          <ExplainButton />
          <button className="dl-btn" onClick={() => { onClose(); openTechnicalChart(symbol, "1D"); }}>Open in chart</button>
          <button className="dl-btn" onClick={onClose} aria-label="Close">Close</button>
        </div>
      </div>
      <div style={{ padding: "0 20px 24px", display: "grid", gap: 14 }}>
        {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
        {!data && !error && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Reading the prices…</div>}
        {data && !r && <Card title="Not read"><Note>{data.why_not}</Note></Card>}
        {data?.break && r && <Card title="Earlier prices are not used"><Note>{data.break.text}</Note></Card>}
        {data && !data.traded_last_day && <Card title="Did not trade on the last day"><Note>Its last session was {day(data.last_trade)}, so it is not in the list.</Note></Card>}
        {data && (
          <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 340px), 1fr))" }}>
            <div style={{ gridColumn: r ? "span 2" : undefined, minWidth: 0 }}><Beside><Card title="Daily prices" sub={r ? `Blue band: the rest. Blue line: its level. Dashed: the reference stop.${r.breakout ? " Green mark: the breakout day." : ""}` : undefined}>
              <SetupChart bars={data.bars} reading={r} /></Card></Beside></div>
            {r && info && (
              <Card title="Where it stands" sub={info.hint}>
                <Line k="Score" v={`${n1(r.score, 0)} of 100`} title="It orders the list and forecasts nothing" />
                {r.points && <Line k="Checks + length of rest" v={`${n1(r.points.checks, 0)} of 70 + ${n1(r.points.length, 0)} of 30`} title="More checks passed and a longer rest both add points" />}
                <Line k="Close" v={`₹${inr(r.close)}`} />
                <Line k="Level" v={`₹${inr(r.level)}`} title="The highest high of the rest" />
                <Line k="Price against the level" v={levelText(r)} />
                {r.breakout && <Line k="Broke out" v={`${day(r.breakout.date)}, volume ${n1(r.breakout.volume_ratio)}×`} title="Volume on that day against the 50-day average" />}
                <Line k="Reference stop" v={`₹${inr(r.stop)} · ${n1(r.risk_pct)}% away`} title={r.breakout ? "The breakout day's low" : "The low of the last three sessions"} />
                <Line k="Change over 3 months" v={signed(r.return_3m_pct)} />
                <Line k="Average daily range" v={`${n1(r.adr_pct)}%`} />
                <Line k="Traded a day (middle of 20)" v={`₹${n1(r.value_cr, r.value_cr < 10 ? 1 : 0)} Cr`} />
                {!r.eligible && <Note style={{ marginTop: 8 }}>Under your limits for daily range or traded value, so it is not in the list.</Note>}
              </Card>)}
          </div>)}
        {r && (
          <Card title={`Checks: ${r.passed} of ${r.of} pass`} sub="More checks passed and a longer rest rank a stock higher in the list. That does not make a breakout more likely to work: see How it works.">
            <div style={{ display: "grid", gap: "0 28px", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 380px), 1fr))" }}>
              {checkList(r, data!.limits).map((c) => (
                <div key={c.key} className="r" style={{ gap: 10, alignItems: "flex-start", padding: "9px 0", borderTop: "1px solid var(--line)" }}>
                  <span aria-label={c.ok == null ? "not counted" : c.ok ? "passes" : "does not pass"} style={{ width: 16, flex: "none", fontWeight: 700, color: c.ok == null ? "var(--muted)" : c.ok ? "var(--up-t)" : "var(--dn-t)" }}>{c.ok == null ? "–" : c.ok ? "✓" : "✗"}</span>
                  <span style={{ minWidth: 0 }}><span style={{ display: "block", fontWeight: 600, fontSize: 12.5 }}>{c.label}</span><span className="dl-note">{c.detail}</span></span>
                </div>))}
            </div>
          </Card>)}
        {data && <Card><StockGlance stockId={`NSE:${symbol}`} hide={OWN} /></Card>}
        {data && <Note>{data.disclaimer} The stop is a reference point on the chart, not a suggestion.</Note>}
      </div>
    </div>
  );
}
