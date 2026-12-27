// One stock from the opportunity dashboard: which lists it is on and why (the exact conditions with their values),
// what is still pending, what would invalidate it, setup quality apart from entry timing, every timeframe at a glance,
// and the Bollinger (with volume), RSI and MACD charts. Full screen with a pinned header, like the other stock panels.
import { Beside } from "../../insights/Explain";
import { StockView } from "../../daylight/StockView";
import { Segmented, Tag } from "../../daylight/components";
import { Candles, EveryTf, TfPick } from "../technical/components/StockParts";
import { useDetail, useKept } from "../../app/pageState";
import { useExplain } from "../../insights/useExplain";
import { useCallback, useEffect, useRef, useState } from "react";
import { BollingerChart } from "../technical/components/BollingerChart";
import { BollingerDetail, SignalChip } from "../technical/components/BollingerDetail";
import { MtfChart } from "../technical/components/MtfChart";
import { MtfDetail } from "../technical/components/MtfDetail";
import { SetupDetail } from "../setups/SetupDetail";
import { SETUPS, type SetupId } from "../setups/setupsApi";
import { METHOD_NAME } from "../setups/methods";
import { getBollingerChart, STATUS_COLOR, TIMEFRAMES, type ChartData, type Timeframe } from "../technical/bollingerApi";
import { getMtfChart, type MtfChartData } from "../technical/mtfApi";
import { MACD_CONFIG, RSI_CONFIG } from "../technical/mtfConfigs";
import { CATEGORY_INFO, CATEGORY_KEYS, getOpportunityStock, SETUP_LISTS, type CategoryKey, type OppSettings, type OppStock } from "./opportunitiesApi";
import TrendlineChart, { type TrendlineStock } from "../trendlines/TrendlineChart";
import { api } from "../../api";
import { openTechnicalChart } from "../technical/chart/open";
import type { ChartTf } from "../technical/chart/chartApi";

type ChartKind = "bb" | "rsi" | "macd" | "tl";

const PART_LABEL: Record<string, string> = {
  setup_checks: "Checks passed", rest_length: "Length of the rest",
  count_fit: "Count fit (structure)", fib_confluence: "Fibonacci confluence", ew_confirmation: "EWO, RSI, MACD, volume, lower timeframe", tf_agreement: "Higher timeframes agreeing",
  room: "Room to invalidation",
  freshness: "Freshness", breakout: "Close above vs touch", volume: "Relative volume", bandwidth: "Bandwidth expansion", higher_trend: "Higher timeframe trend",
  confluence: "Confluence score", near_level: "Close to the band", extension: "Extension (penalty)",
  proximity: "Closeness", reversal: "Reversal evidence", stabilising: "Stabilising", long_term_trend: "Long-term trend", rsi: "RSI",
  volatility: "Volatility context", risk: "Structural risk (penalty)",
  divergence: "Divergence strength", histogram: "Histogram improvement", alignment: "RSI/MACD alignment",
  setup: "Setup", intermediate: "4H/2H momentum", structure: "1H/30M structure", reward_risk: "Reward:risk",
  line_quality: "Line quality", touches: "Touches", higher_lows: "Higher lows", compression: "Compression", momentum: "Momentum",
  evidence: "Participation signs", up_down: "Up vs down volume", volume_trend: "Volume trend", delivery: "Delivery trend", contraction: "Range contraction",
  tightness: "Band tightness", duration: "Compression duration", price_range: "Price range", position: "Price position", direction: "Direction",
  excess_1w: "Excess 1W", excess_1m: "Excess 1M", excess_3m: "Excess 3M", excess_6m: "Excess 6M", rs_line: "RS line at its high", sector: "Beats its sector",
  consistency: "Consistency", strength: "Strength", atr_low: "Low ATR", range: "Narrow range", bands: "Tight bands", closing: "Closing strength",
  levels: "Levels broken", base: "Base", trend: "Trend", from_squeeze: "From a squeeze", depth: "Pullback depth", quiet_volume: "Quiet pullback volume",
  support: "At support", recovery: "Lower-timeframe recovery", which: "Which average", macd: "MACD", cross: "20/50 EMA cross", recovering: "Recovering",
  slope: "Slope", confidence: "Stage confidence", early: "Early in the stage", template: "Trend template", stage: "Cross stage", both_rising: "Both averages rising",
  price_above: "Price above both", close_to_ema: "Close to the 20 EMA", timeframe: "Timeframe", confirmed: "Confirmed", rsi_turning: "RSI turning up",
  earliness: "How early", improving: "Improving", not_extended: "Not extended", state: "State", rsi_turn: "RSI turning up", lower_band: "Lower band touch",
  candle: "Reversal candle", stretch: "Stretch below the 50 EMA", ratio: "Ratio", tight_risk: "Tight invalidation", closeness: "Closeness to the level", breakout_quality: "Breakout quality", quiet_retest: "Quiet retest volume", lower_timeframe: "Lower timeframes",
};
// each category's own maximum per part (backend app/technical/opportunities/categories.py); penalties are negative
const PART_MAX: Partial<Record<CategoryKey, Record<string, number>>> = {
  upper: { freshness: 25, breakout: 15, volume: 15, bandwidth: 10, higher_trend: 15, confluence: 10, near_level: 5, extension: 15 },
  monthly_lower: { proximity: 25, reversal: 25, stabilising: 20, long_term_trend: 15, rsi: 10, volatility: 5, risk: 20 },
  div_macd: { divergence: 25, freshness: 20, histogram: 15, volume: 10, higher_trend: 10, stabilising: 10, alignment: 10 },
  confluence: {},
  refined: { higher_trend: 25, setup: 20, intermediate: 15, structure: 10, volume: 10, reward_risk: 10, confluence: 10 },
  trendline: { proximity: 25, line_quality: 15, touches: 10, volume: 15, higher_lows: 10, compression: 10, momentum: 5, higher_trend: 10 },
  volume: { evidence: 30, up_down: 20, volume_trend: 15, delivery: 10, proximity: 15, contraction: 10 },
  squeeze: { tightness: 30, duration: 10, price_range: 15, higher_trend: 20, position: 10, volume: 10, direction: 5 },
  rs: { excess_1w: 10, excess_1m: 20, excess_3m: 25, excess_6m: 15, rs_line: 10, sector: 10, consistency: 10 },
  retest: { closeness: 20, breakout_quality: 20, quiet_retest: 15, stabilising: 15, higher_trend: 15, lower_timeframe: 15 },
  resistance: { closeness: 25, touches: 15, higher_lows: 15, volume: 15, contraction: 10, higher_trend: 20 },
  consolidation: { atr_low: 25, duration: 15, range: 15, bands: 10, volume: 10, structure: 15, higher_trend: 10 },
  breakouts: { freshness: 20, closing: 15, volume: 20, higher_trend: 20, levels: 10, extension: 15 },
  high52: { closeness: 15, strength: 25, volume: 15, base: 15, trend: 15, extension: 15 },
  expansion: { expansion: 25, volume: 20, higher_trend: 25, position: 10, from_squeeze: 10, extension: 15 },
  pullback: { trend: 30, depth: 15, quiet_volume: 20, support: 15, recovery: 10, structure: 10 },
  reclaim: { which: 25, freshness: 15, rsi: 10, macd: 10, volume: 10, cross: 10, higher_trend: 20 },
  middle: { recovering: 25, higher_trend: 30, volume: 15, slope: 15, position: 15 },
  stage2: { confidence: 25, early: 15, template: 25, strength: 20, volume: 15 },
  golden: { stage: 30, freshness: 15, both_rising: 20, price_above: 15, strength: 20 },
  trend: { slope: 25, strength: 25, structure: 15, close_to_ema: 20, volume: 15 },
  rsi_div: { strength: 35, timeframe: 20, confirmed: 15, freshness: 15, rsi_turning: 15 },
  macd_rev: { earliness: 25, improving: 15, freshness: 15, alignment: 20, higher_trend: 15, not_extended: 10 },
  oversold: { state: 30, rsi_turn: 15, macd: 15, lower_band: 10, candle: 10, volume: 10, stretch: 10 },
  rr: { ratio: 40, tight_risk: 25, higher_trend: 20, confluence: 15 },
};
PART_MAX.entry_trigger = PART_MAX.refined;
const EW_MAX = { count_fit: 30, fib_confluence: 25, ew_confirmation: 20, tf_agreement: 15, room: 10 };
PART_MAX.ew_wave2 = EW_MAX; PART_MAX.ew_wave4 = EW_MAX; PART_MAX.ew_wave3 = EW_MAX; PART_MAX.ew_abc = EW_MAX; PART_MAX.ew_fib = EW_MAX;
for (const k of Object.values(SETUP_LISTS).flat()) PART_MAX[k] = { setup_checks: 70, rest_length: 30 };
const STANDARD = {};   // the setup lists are made with the standard limits
PART_MAX.ltf = PART_MAX.refined;
const CHART_DEFAULT: Partial<Record<CategoryKey, ChartKind>> = { upper: "bb", monthly_lower: "bb", div_macd: "rsi", confluence: "bb", refined: "bb",
  trendline: "tl", volume: "bb", squeeze: "bb", retest: "bb", rs: "bb", rsi_div: "rsi", macd_rev: "macd", oversold: "rsi" };
const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? new Date(t).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : t);
const num = (v: number | null | undefined, d = 0) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));

function List({ title, items, tone, empty }: { title: string; items: string[]; tone?: string; empty: string }) {
  return <div><h3>{title}</h3>{items.length ? <ul style={tone ? { color: tone } : undefined}>{items.map((x, i) => <li key={i}>{x}</li>)}</ul> : <p className="mut">{empty}</p>}</div>;
}

export function OpportunityDetail({ symbol, category, settings, onClose }: { symbol: string; category: CategoryKey; settings: Partial<OppSettings>; onClose: () => void }) {
  const [data, setData] = useState<OppStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  // kept for this stock and list, so the way back from its chart shows the same view
  const [cat, setCat] = useKept<CategoryKey>(`opp:${symbol}:${category}:list`, category);
  const [tf, setTf] = useKept<Timeframe | null>(`opp:${symbol}:${category}:tf`, null);
  const [kind, setKind] = useKept<ChartKind>(`opp:${symbol}:${category}:chart`, CHART_DEFAULT[category] ?? "bb");
  const chosen = useRef(tf !== null);
  const [tlData, setTlData] = useState<TrendlineStock | null>(null);
  const [tlTick, setTlTick] = useState(0);
  const [bars, setBars] = useState(150);
  const [bbChart, setBbChart] = useState<ChartData | null>(null);
  const [mtfChart, setMtfChart] = useState<MtfChartData | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);
  const [deeper, setDeeper] = useDetail<"bb" | "rsi" | "macd" | SetupId>("opp.deeper", () => "");
  const shut = useCallback(() => setDeeper(null), [setDeeper]);

  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getOpportunityStock(symbol, settings).then((d) => {
      if (off) return;
      setData(d);
      const item = d.categories[category] ?? Object.values(d.categories)[0];
      if (!chosen.current) setTf((item?.timeframe as Timeframe | undefined) ?? "1D");
    }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol, category, settings]);
  useEffect(() => {
    if (!tf) return;                  // the list's own timeframe comes with the stock's reading
    let off = false;
    setChartError(null); setBbChart(null); setMtfChart(null); setTlData(null);
    // the trendline engine draws daily and weekly lines only
    const p = kind === "tl" ? api.trendlineStock(`NSE:${symbol}`, tf === "1W" ? "1W" : "1D").then((d) => { if (!off) setTlData(d); })
      : kind === "bb" ? getBollingerChart(symbol, tf, bars).then((d) => { if (!off) setBbChart(d); })
      : getMtfChart(kind, symbol, tf, bars).then((d) => { if (!off) setMtfChart(d); });
    p.catch((e: Error) => { if (!off) setChartError(e.message); });
    return () => { off = true; };
  }, [symbol, tf, kind, bars, tlTick]);
  useExplain(deeper ? null : "opp.stock", data ? { symbol, opened: cat, settings } : null);

  const listed = data ? CATEGORY_KEYS.filter((k) => data.categories[k]) : [];
  const item = data?.categories[cat];
  function pick(k: CategoryKey) {
    setCat(k);
    setKind(CHART_DEFAULT[k] ?? "bb");
    const t = data?.categories[k]?.timeframe;
    if (t) setTf(t as Timeframe);
  }
  const conf = data?.confluence, ref = data?.refine;

  const now: Timeframe = tf ?? "1D";
  const rr = (data?.structure?.rr ?? null) as { entry_ref: number | null; invalidation_ref: number | null; invalidation_basis: string | null; target_ref: number | null;
    target_basis: string | null; risk_pct: number | null; reward_pct: number | null; ratio: number | null } | null;
  return (
    <StockView symbol={symbol} of="Opportunities" onClose={onClose} covered={!!deeper}
      sub={data ? `${data.name}${data.sector ? ` · ${data.sector}` : ""} · daily candles to ${data.as_of ?? "—"} · lists built ${when(data.computed_at)}` : ""}
      actions={<>
        {SETUPS.filter((id) => SETUP_LISTS[id].some((k) => data?.categories[k])).map((id) => <button key={id} className="dl-btn" title={METHOD_NAME[id]} onClick={() => setDeeper(id)}>{METHOD_NAME[id].split(" ")[0]} setup</button>)}
        <button className="dl-btn" onClick={() => setDeeper("bb")}>Bollinger view</button>
        <button className="dl-btn" onClick={() => setDeeper("rsi")}>RSI view</button>
        <button className="dl-btn" onClick={() => setDeeper("macd")}>MACD view</button>
        <button className="dl-btn" onClick={() => openTechnicalChart(symbol, now as ChartTf)} title="Open this stock in the chart workspace">Open in chart</button></>}
      over={<>
        {deeper && deeper in SETUP_LISTS && <SetupDetail setup={deeper as SetupId} symbol={symbol} limits={STANDARD} onClose={shut} />}
        {deeper === "bb" && <BollingerDetail symbol={symbol} initialTf={now} onClose={shut} />}
        {deeper === "rsi" && <MtfDetail cfg={RSI_CONFIG} symbol={symbol} initialTf={now} onClose={shut} />}
        {deeper === "macd" && <MtfDetail cfg={MACD_CONFIG} symbol={symbol} initialTf={now} onClose={shut} />}</>}>
      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
      {!data && !error && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Reading the lists…</div>}

      {data && (<>
        <div className="tr-lists" role="group" aria-label="Lists this stock is in">
          <span className="mut">Listed in</span>
          {listed.length ? listed.map((k) => (
            <button key={k} className="dl-toggle" aria-pressed={cat === k} onClick={() => pick(k)}>
              {CATEGORY_INFO[k].short}{data.categories[k]?.rank ? ` · #${data.categories[k]!.rank}` : " · listed, not ranked"}</button>))
            : <span>none of today's lists with these rules</span>}
        </div>

        {item && (
          <section className="dl-card tr-read tr-sum" aria-label="Summary">
            <div className="lead">
              <span className="n">{item.rank ? `#${item.rank}` : "—"}<small>{cat === "refined" ? `setup quality ${num(item.quality)}` : cat === "confluence" ? `score ${num(item.cols.score as number)}` : `category score ${num(item.score, 1)}`}</small></span>
              <div><h2>Why it is on {CATEGORY_INFO[cat].short}{item.timeframe ? ` · ${item.timeframe}` : ""}</h2>
                <p className="r" style={{ gap: 8, flexWrap: "wrap" }}><Tag tone="blue">{item.label}</Tag>{item.reversal && <Tag>{item.reversal}</Tag>}{item.structure && <span>{item.structure}</span>}{item.setup_type && <span>{item.setup_type}</span>}
                  {item.cols.last_completed ? <span className="mut">candle {when(String(item.cols.last_completed))}</span> : null}</p>
                <p className="mut">{CATEGORY_INFO[cat].explain}</p></div>
            </div>
            <div className="three">
              <List title="Qualifying conditions" items={item.why} empty="—" />
              <List title="Still pending" items={item.pending} empty="Nothing pending in this category's rules." />
              <List title="Would invalidate it" items={item.invalidation} tone="var(--dn-t)" empty="No invalidation level for this category." />
            </div>
          </section>)}

        <div className="ex-gives tr-cols">
          <Beside off={!!deeper}><section className="dl-card tr-chart" aria-label={`${symbol}, ${now} chart`}>
            <div className="bar">
              <Segmented label="Chart" value={kind} onChange={setKind} options={[{ id: "bb", label: "Bollinger + volume" }, { id: "rsi", label: "RSI" }, { id: "macd", label: "MACD" }, { id: "tl", label: "Trendline" }]} />
              <Candles value={bars} onChange={setBars} />
            </div>
            <TfPick tfs={TIMEFRAMES} value={now} onPick={setTf} read={(t) => { const x = data.timeframes[t]; return x?.rsi != null ? `RSI ${x.rsi.toFixed(0)}` : "—"; }} />
            {kind === "tl" && now !== "1D" && now !== "1W" && <p className="dl-note">Trendlines are drawn on daily and weekly candles; showing daily.</p>}
            {chartError ? <div className="wait dl-dn">{chartError}</div>
              : kind === "tl" ? (tlData ? <TrendlineChart data={tlData} stockId={`NSE:${symbol}`} onChanged={() => setTlTick((n) => n + 1)} /> : <div className="wait">Loading trendlines…</div>)
              : kind === "bb" ? (bbChart ? <BollingerChart candles={bbChart.candles} /> : <div className="wait">Loading chart…</div>)
              : mtfChart ? <MtfChart candles={mtfChart.candles} pane={kind} divergences={mtfChart.divergences} /> : <div className="wait">Loading chart…</div>}
          </section></Beside>

          <div className="side"><section className="dl-card tr-read" aria-label="Quality, timing and levels">
            <h2>Setup quality</h2>
            {conf ? <>
              <p><b className="big">{num(conf.score)}</b><span className="mut"> /100 Bollinger confluence</span></p>
              <p>RSI score {num(data.rsi_score?.score)} · MACD score {num(data.macd_score?.score)}{conf.intraday ? "" : " · no intraday candles (scored on 1M/1W/1D)"}</p>
              {ref && <p>Higher timeframe bias <b>{ref.bias.toLowerCase()}</b>; setup {ref.setup}</p>}
            </> : <p className="mut">No confluence score.</p>}
            <h3>Entry timing</h3>
            {conf && <p><b className="r" style={{ gap: 7, display: "inline-flex" }}><i className="dot" style={{ background: STATUS_COLOR[conf.status] }} aria-hidden />{conf.status_label}</b> <span className="mut">· {conf.stage}</span></p>}
            {ref && <><p>{ref.confirmed ? "Trigger confirmed. " : ""}{ref.trigger}</p><p>Extension risk {ref.extension_reason.toLowerCase()}</p></>}
            <p className="mut">A high score is alignment; timing is whether the lower timeframes have triggered. One does not imply the other.</p>
            {rr && (<>
              <h3>Structural reward:risk</h3>
              <table><tbody>
                <tr><td>Entry reference (last close)</td><td className="dl-r">₹{num(rr.entry_ref, 2)}</td></tr>
                <tr><td>Invalidation ({rr.invalidation_basis ?? "none"})</td><td className="dl-r">{rr.invalidation_ref != null ? `₹${num(rr.invalidation_ref, 2)} · −${num(rr.risk_pct, 1)}%` : "—"}</td></tr>
                <tr><td>Target ({rr.target_basis ?? "nothing overhead"})</td><td className="dl-r">{rr.target_ref != null ? `₹${num(rr.target_ref, 2)} · +${num(rr.reward_pct, 1)}%` : "—"}</td></tr>
                <tr><td>Ratio</td><td className="dl-r"><b>{rr.ratio != null ? rr.ratio.toFixed(2) : "not measurable"}</b></td></tr>
              </tbody></table>
              <p className="mut">From swing points and resistance on the chart; no target is invented when nothing sits overhead. Not a recommendation.</p></>)}
            {ref && ref.levels.length > 0 && (<>
              <h3>Reference levels from the chart</h3>
              <table><tbody>{ref.levels.map((l) => <tr key={l.name}><td>{l.name}</td><td className="dl-r">₹{num(l.value, 2)}</td></tr>)}</tbody></table>
              <p className="mut">{ref.note}</p></>)}
          </section></div>
        </div>

        {(item?.parts || data.top) && <div className="tr-two">
          {item?.parts && (
            <section className="dl-card tr-score" aria-label="How the rank score was built">
              <h2>{cat === "refined" ? "Setup quality, part by part" : "How the rank score was built"}</h2>
              <div className="cols">{Object.entries(item.parts).map(([k, v]) => {
                const max = PART_MAX[cat]?.[k] ?? 10, neg = v < 0;
                return <div key={k} className="part"><span>{PART_LABEL[k] ?? k}</span><span>{v.toFixed(1)}{neg ? "" : ` / ${max}`}</span>
                  <span className="dl-bar"><b style={{ width: `${Math.min(100, (Math.abs(v) / max) * 100)}%`, background: neg ? "var(--dn)" : undefined }} /></span></div>;
              })}</div>
            </section>)}
          {data.top && (
            <section className="dl-card tr-read" aria-label="Today's top opportunities">
              <h2>Today's top opportunities</h2>
              <p><b className="big">#{data.top.rank}</b> <span className="mut">score {data.top.score.toFixed(0)} · {data.top.n_families} famil{data.top.n_families === 1 ? "y" : "ies"}</span></p>
              {data.top.families.map((f) => <p key={f.family}><Tag>{f.label}</Tag> {f.categories.map((c2) => `${CATEGORY_INFO[c2.key]?.short ?? c2.title} #${c2.rank} (${c2.label.toLowerCase()})`).join(" · ")}</p>)}
              {data.top.adjustments.length > 0 && <><h3>Adjustments</h3>{data.top.adjustments.map((a) => <p key={a.why}><b>{a.points > 0 ? "+" : ""}{a.points}</b> {a.why}</p>)}</>}
            </section>)}
        </div>}

        <EveryTf note="Press a signal to see that timeframe in the chart.">
          <table>
            <thead><tr><th className="dl-id">Timeframe</th>{TIMEFRAMES.map((t) => <th key={t} className="dl-tf" style={t === now ? { color: "var(--sel-fg)", fontWeight: 600 } : undefined}>{t}</th>)}</tr></thead>
            <tbody>
              <tr><td className="dl-id">Bollinger</td>{TIMEFRAMES.map((t) => {
                const x = data.timeframes[t];
                return <td key={t} className="dl-tf">{x ? <button onClick={() => setTf(t)} aria-label={`${t}: show it in the chart`}><SignalChip small signal={x.bb[0]} direction={x.bb[1]} detail={x.bb[2]} /></button> : <span className="mut">—</span>}</td>;
              })}</tr>
              <tr><td className="dl-id">RSI</td>{TIMEFRAMES.map((t) => {
                const x = data.timeframes[t];
                return <td key={t} className="dl-tf" title={x?.rsi_signal?.replace(/_/g, " ").toLowerCase() ?? ""}>{x?.rsi != null ? x.rsi.toFixed(0) : "—"}</td>;
              })}</tr>
              <tr><td className="dl-id">MACD</td>{TIMEFRAMES.map((t) => {
                const m = data.timeframes[t]?.macd_signal;
                return <td key={t} className="dl-tf" style={{ whiteSpace: "normal", minWidth: 74, fontSize: 12 }}>{m ? m.replace(/_/g, " ").toLowerCase() : "—"}</td>;
              })}</tr>
            </tbody>
          </table>
        </EveryTf>
        <p className="dl-note">Every condition above is read from completed candles; a forming candle is drawn hollow and never qualifies a stock. A research reading, not a buy or sell call.</p>
      </>)}
    </StockView>
  );
}
