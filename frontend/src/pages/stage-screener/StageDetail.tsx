// One stock's stage: chart, history, the conditions for and against, what comes next.
import { openChart } from "../../shared/components/ChartLink";
import { StockGlance } from "../../shared/components/StockGlance";
import { Button, Card } from "../../daylight/components";
import { StockView } from "../../daylight/StockView";
import { useEffect, useState } from "react";
import { Check, Minus, Star, X } from "lucide-react";
import { api } from "../../api";
import StageChart, { type StageWeek } from "./StageChart";
import { StageChip, STAGE_COLOR, type StageRow } from "./StageScreener";
import { useLiveTick } from "../../shared/hooks/useLive";
import { Beside } from "../../insights/Explain";
import { useExplain } from "../../insights/useExplain";

interface Condition { key: string; label: string; met: boolean | null; weight: number; value: string }
interface Spell { stage: number; start: string; end: string; weeks: number; first: number; last: number }
interface Signal { from: number; to: number; met: number; of: number; watch: boolean; checks: { label: string; met: boolean | null }[] }
export interface StageStock extends StageRow { as_of: string; week_end: string; explanation: string; supporting: Condition[]; contradicting: Condition[]; not_read: Condition[]; spells: Spell[]; weeks: StageWeek[];
  detail: { scores?: Record<string, number | null>; signal?: Signal | null; pending?: number | null; macd?: number | null; macd_signal?: number | null; updown?: number | null; range_pct?: number | null;
    higher_highs?: boolean | null; higher_lows?: boolean | null; failed_highs?: number | null; last_breakout?: string | null } }

const num = (v: number | null | undefined, digits = 2) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: digits }));
const STRUCTURE: Record<string, string> = { "true,true": "Higher highs, higher lows", "false,false": "Lower highs, lower lows", "true,false": "Higher highs, lower lows", "false,true": "Lower highs, higher lows" };

function Conditions({ title, rows, kind }: { title: string; rows: Condition[]; kind: "for" | "against" }) {
  return (
    <Card title={title} className="st-conds">
      {rows.length === 0 && <p className="dl-note">None.</p>}
      {rows.map((c) => (
        <div key={c.key} className="su-line"><span className="m" style={{ color: kind === "for" ? "var(--up-t)" : "var(--dn-t)" }}>{kind === "for" ? <Check size={14} /> : <X size={14} />}</span><span>{c.label}</span>{c.value && <b>{c.value}</b>}</div>))}
    </Card>);
}

export default function StageDetail({ stockId, onBack, onAnalyse }: { stockId: string; onBack: () => void; onAnalyse?: (stockId: string) => void }) {
  const [data, setData] = useState<StageStock | null>(null);
  const [error, setError] = useState("");
  const prices = useLiveTick("prices");
  useEffect(() => { api.stageStock(stockId).then(setData).catch((e: Error) => setError(e.message)); }, [stockId, prices]);
  useExplain("st.stock", data && { stock_id: stockId });
  const toggle = async () => {
    if (!data) return;
    const r = await api.stageWatch(stockId, !data.watched);
    setData({ ...data, watched: r.watched });
  };
  if (!data) return <StockView symbol={stockId.replace("NSE:", "")} of="Stage" sub="" onClose={onBack}><p className="dl-card dl-note" role={error ? "alert" : undefined} style={{ color: error ? "var(--dn-t)" : undefined }}>{error || "Loading…"}</p></StockView>;

  const d = data.detail, signal = d.signal;
  const stats: [string, string][] = [
    ["CMP", num(data.close)], ["30-week SMA", num(data.sma30)], ["10-week SMA", num(data.sma10)], ["SMA slope, 4 weeks", data.sma_slope_pct === null ? "—" : `${data.sma_slope_pct.toFixed(1)}%`],
    ["Resistance", num(data.resistance)], ["Support", num(data.support)], ["52-week high", num(data.high_52w)], ["52-week low", num(data.low_52w)],
    ["Weekly RSI", num(data.rsi, 1)], ["Weekly MACD", d.macd === null || d.macd === undefined ? "—" : `${num(d.macd)} (signal ${num(d.macd_signal)})`], ["Volume ratio", data.volume_ratio === null ? "—" : `${data.volume_ratio.toFixed(2)}x`],
    ["Up ÷ down week volume", d.updown === null || d.updown === undefined ? "—" : `${d.updown.toFixed(2)}x`], ["Weeks above 30-week SMA", String(data.weeks_above_sma ?? "—")],
    ["12-week range", d.range_pct === null || d.range_pct === undefined ? "—" : `${d.range_pct.toFixed(1)}%`], ["Swing structure", STRUCTURE[`${d.higher_highs},${d.higher_lows}`] ?? "—"], ["Last breakout", d.last_breakout ?? "None in 8 weeks"],
  ];

  return (
    <StockView symbol={data.symbol} of={data.company_name} onClose={onBack} sub={<>{data.basic_industry ? `${data.basic_industry} · ` : ""}prices to {data.as_of}{data.provisional ? " · Week still open" : ""}</>}
      actions={<>
        <button className="dl-btn" onClick={() => openChart(data.symbol, data.stock_id)}>Open in chart</button>
        <Button onClick={toggle} pressed={data.watched}><Star size={13} fill={data.watched ? "var(--blue)" : "none"} color={data.watched ? "var(--blue)" : "currentColor"} /> {data.watched ? "On watchlist" : "Add to watchlist"}</Button>
        {onAnalyse && <Button onClick={() => onAnalyse(data.stock_id)}>Run full analysis</Button>}</>}>
      <Card className="st-now">
        <div className="is"><StageChip stage={data.stage} sub={data.sub_stage} />{data.confidence !== null && <span className="mut">Confidence <b>{data.confidence.toFixed(0)}</b></span>}</div>
        <p>{data.explanation}{d.pending ? ` A move to Stage ${d.pending} is waiting for a second week to confirm.` : ""}</p>
      </Card>
      <div className="tr-cols">
        <Beside><Card title="Weekly prices"><StageChart weeks={data.weeks} resistance={data.resistance} support={data.support} /></Card></Beside>
        <div className="side">
          {data.stage !== null && <><Conditions title="Supports this stage" rows={data.supporting} kind="for" /><Conditions title="Contradicts this stage" rows={data.contradicting} kind="against" /></>}
          <Card title="What to watch next">
            {signal ? <>
              <h3 aria-level={2} style={{ marginTop: 0 }}>Stage {signal.from} → Stage {signal.to}: {signal.met} of {signal.of} checks</h3>
              {signal.checks.map((c) => (
                <div key={c.label} className="su-line"><span className="m" role="img" aria-label={c.met === null ? "not read" : c.met ? "met" : "not met"} style={{ color: c.met ? "var(--up-t)" : "var(--muted)" }}>{c.met === null ? <Minus size={14} /> : c.met ? <Check size={14} /> : <X size={14} />}</span>
                  <span className={c.met ? "" : "mut"}>{c.label}</span></div>))}
            </> : <p className="dl-note">No stage, so no next stage to read.</p>}
          </Card>
        </div>
      </div>
      <div className="tr-two st-two">
        <Card title="The numbers"><dl className="st-nums">{stats.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></Card>
        <section className="dl-tbl" aria-label="Stage history"><div className="head"><div className="ttl">Stage history</div></div>
          <table>
            <thead><tr><th>Stage</th><th>From</th><th className="dl-r">Weeks</th><th className="dl-r">Price</th></tr></thead>
            <tbody>
              {[...data.spells].reverse().map((s) => (
                <tr key={s.start}><td><i className="st-dot" style={{ background: STAGE_COLOR[s.stage] }} />Stage {s.stage}</td><td className="mut">{s.start}</td><td className="dl-r">{s.weeks}</td>
                  <td className="dl-r">{s.last >= s.first ? "+" : ""}{((s.last / s.first - 1) * 100).toFixed(1)}%</td></tr>))}
              {data.spells.length === 0 && <tr><td colSpan={4} className="dl-note">Not enough weeks of prices yet.</td></tr>}
            </tbody>
          </table></section>
      </div>
      <Card><StockGlance stockId={data.stock_id} hide={["stages"]} /></Card>
    </StockView>
  );
}
