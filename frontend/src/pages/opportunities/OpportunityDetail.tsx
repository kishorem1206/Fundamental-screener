// One stock from the opportunity dashboard: which lists it is on and why (the exact conditions with their values),
// what is still pending, what would invalidate it, setup quality apart from entry timing, every timeframe at a glance,
// and the Bollinger (with volume), RSI and MACD charts. Full screen with a pinned header, like the other stock panels.
import { Beside, ExplainButton } from "../../insights/Explain";
import { read } from "../../insights/store";
import { useExplain } from "../../insights/useExplain";
import { useEffect, useState } from "react";
import { BollingerChart } from "../technical/components/BollingerChart";
import { BollingerDetail, SignalChip } from "../technical/components/BollingerDetail";
import { MtfChart } from "../technical/components/MtfChart";
import { MtfDetail } from "../technical/components/MtfDetail";
import { SetupDetail } from "../setups/SetupDetail";
import { SETUPS, type SetupId } from "../setups/setupsApi";
import { METHOD_NAME } from "../setups/setupsView";
import { getBollingerChart, STATUS_COLOR, TIMEFRAMES, type ChartData, type Timeframe } from "../technical/bollingerApi";
import { getMtfChart, type MtfChartData } from "../technical/mtfApi";
import { MACD_CONFIG, RSI_CONFIG } from "../technical/mtfConfigs";
import { CATEGORY_INFO, CATEGORY_KEYS, FAMILY_COLOR, getOpportunityStock, LABEL_COLOR, TIMING_COLOR, type CategoryKey, type OppSettings, type OppStock } from "./opportunitiesApi";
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
PART_MAX.qm_ready = PART_MAX.qm_breakout = PART_MAX.vcp_ready = PART_MAX.vcp_breakout = { setup_checks: 70, rest_length: 30 };
const SETUP_LISTS: Record<SetupId, CategoryKey[]> = { qullamaggie: ["qm_ready", "qm_breakout"], minervini: ["vcp_ready", "vcp_breakout"] };
const STANDARD = {};   // the setup lists are made with the standard limits
PART_MAX.ltf = PART_MAX.refined;
const CHART_DEFAULT: Partial<Record<CategoryKey, ChartKind>> = { upper: "bb", monthly_lower: "bb", div_macd: "rsi", confluence: "bb", refined: "bb",
  trendline: "tl", volume: "bb", squeeze: "bb", retest: "bb", rs: "bb", rsi_div: "rsi", macd_rev: "macd", oversold: "rsi" };
const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? new Date(t).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : t);
const num = (v: number | null | undefined, d = 0) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));

function List({ title, items, tone, empty }: { title: string; items: string[]; tone?: string; empty: string }) {
  return (
    <div>
      <p className="eyebrow mb-1.5">{title}</p>
      {items.length ? <ul className="space-y-1 list-disc pl-4 text-gray-300" style={tone ? { color: tone } : undefined}>{items.map((x, i) => <li key={i}>{x}</li>)}</ul>
        : <p className="text-gray-600">{empty}</p>}
    </div>
  );
}

export function OpportunityDetail({ symbol, category, settings, onClose }: { symbol: string; category: CategoryKey; settings: Partial<OppSettings>; onClose: () => void }) {
  const [data, setData] = useState<OppStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cat, setCat] = useState<CategoryKey>(category);
  const [tf, setTf] = useState<Timeframe>("1D");
  const [kind, setKind] = useState<ChartKind>(CHART_DEFAULT[category] ?? "bb");
  const [tlData, setTlData] = useState<TrendlineStock | null>(null);
  const [tlTick, setTlTick] = useState(0);
  const [bars, setBars] = useState(150);
  const [bbChart, setBbChart] = useState<ChartData | null>(null);
  const [mtfChart, setMtfChart] = useState<MtfChartData | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);
  const [deeper, setDeeper] = useState<"bb" | "rsi" | "macd" | SetupId | null>(null);

  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getOpportunityStock(symbol, settings).then((d) => {
      if (off) return;
      setData(d);
      const item = d.categories[category] ?? Object.values(d.categories)[0];
      if (item?.timeframe) setTf(item.timeframe as Timeframe);
    }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol, category, settings]);
  useEffect(() => {
    let off = false;
    setChartError(null); setBbChart(null); setMtfChart(null); setTlData(null);
    // the trendline engine draws daily and weekly lines only
    const p = kind === "tl" ? api.trendlineStock(`NSE:${symbol}`, tf === "1W" ? "1W" : "1D").then((d) => { if (!off) setTlData(d); })
      : kind === "bb" ? getBollingerChart(symbol, tf, bars).then((d) => { if (!off) setBbChart(d); })
      : getMtfChart(kind, symbol, tf, bars).then((d) => { if (!off) setMtfChart(d); });
    p.catch((e: Error) => { if (!off) setChartError(e.message); });
    return () => { off = true; };
  }, [symbol, tf, kind, bars, tlTick]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !deeper && !e.defaultPrevented && !read().open) onClose(); /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose, deeper]);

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

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" style={{ background: "var(--bg-base)" }}>
      <div className="w-full min-h-full px-6 pb-6 space-y-4">
        <div className="sticky top-0 z-10 -mx-6 px-6 py-3 flex flex-wrap items-start justify-between gap-3" style={{ background: "var(--bg-base)", borderBottom: "1px solid var(--border-subtle)" }}>
          <div>
            <div className="font-mono font-bold text-gray-100 text-lg">{symbol} <span className="text-sm font-normal text-gray-500">· Opportunities</span></div>
            <div className="text-xs text-gray-500">{data ? `${data.name}${data.sector ? ` · ${data.sector}` : ""} · daily candles to ${data.as_of ?? "—"} · lists built ${when(data.computed_at)}` : ""}</div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {SETUPS.filter((id) => SETUP_LISTS[id].some((k) => data?.categories[k])).map((id) => <button key={id} className="stage-pill" title={METHOD_NAME[id]} onClick={() => setDeeper(id)}>{METHOD_NAME[id].split(" ")[0]} setup</button>)}
            <button className="stage-pill" onClick={() => setDeeper("bb")}>Bollinger view</button>
            <button className="stage-pill" onClick={() => setDeeper("rsi")}>RSI view</button>
            <button className="stage-pill" onClick={() => setDeeper("macd")}>MACD view</button>
            <ExplainButton />
            <div className="flex items-start"><button onClick={() => openTechnicalChart(symbol, tf as ChartTf)} className="stage-pill mr-3 text-xs" title="Open this stock in the chart workspace">Open in chart</button><button onClick={onClose} className="text-gray-500 hover:text-gray-200 text-2xl leading-none ml-2" aria-label="Close">×</button></div>
          </div>
        </div>
        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {!data && !error && <div className="text-gray-500 text-sm py-8 text-center animate-pulse">Reading the lists…</div>}

        {data && (<>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-gray-500 mr-1">Listed in</span>
            {listed.length ? listed.map((k) => (
              <button key={k} className="stage-pill" aria-pressed={cat === k} onClick={() => pick(k)}>
                {CATEGORY_INFO[k].short}{data.categories[k]?.rank ? ` · #${data.categories[k]!.rank}` : " · listed, not ranked"}</button>))
              : <span className="text-xs text-gray-400">none of today's lists with these rules</span>}
          </div>

          {data.top && (
            <div className="tech-panel p-4 text-xs flex flex-wrap items-start gap-x-6 gap-y-2">
              <div><p className="eyebrow mb-1">Today's top opportunities</p>
                <div className="text-2xl font-bold text-gray-100 tabular-nums">#{data.top.rank} <span className="text-sm font-normal text-gray-500">score {data.top.score.toFixed(0)} · {data.top.n_families} famil{data.top.n_families === 1 ? "y" : "ies"}</span></div></div>
              <div className="flex-1 min-w-[260px] space-y-1">
                {data.top.families.map((f) => (
                  <div key={f.family} className="flex flex-wrap items-center gap-2">
                    <span className="rounded px-1.5 py-0.5 text-[10px] font-semibold" style={{ color: FAMILY_COLOR[f.family], border: `1px solid ${FAMILY_COLOR[f.family]}` }}>{f.label}</span>
                    <span className="text-gray-400">{f.categories.map((c2) => `${CATEGORY_INFO[c2.key]?.short ?? c2.title} #${c2.rank} (${c2.label.toLowerCase()})`).join(" · ")}</span>
                  </div>))}
              </div>
              {data.top.adjustments.length > 0 && <div className="text-gray-400"><p className="eyebrow mb-1">Adjustments</p>
                {data.top.adjustments.map((a) => <div key={a.why}><span className={a.points >= 0 ? "text-green-300" : "text-orange-300"}>{a.points > 0 ? "+" : ""}{a.points}</span> {a.why}</div>)}</div>}
            </div>
          )}

          {item && (
            <div className="grid gap-4 xl:grid-cols-[1.5fr_1fr]">
              <div className="tech-panel p-5 space-y-4 text-xs">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="eyebrow mb-1">Why it is on {CATEGORY_INFO[cat].short}{item.timeframe ? ` · ${item.timeframe}` : ""}</p>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded px-2 py-0.5 text-[11px] font-semibold" style={{ color: TIMING_COLOR[item.timing ?? ""] ?? LABEL_COLOR[item.label] ?? "var(--text-primary)", border: "1px solid currentColor" }}>{item.label}</span>
                      {item.reversal && <span className="rounded px-2 py-0.5 text-[11px]" style={{ color: LABEL_COLOR[item.reversal], border: "1px solid currentColor" }}>{item.reversal}</span>}
                      {item.structure && <span className="text-gray-400">{item.structure}</span>}
                      {item.setup_type && <span className="text-gray-400">{item.setup_type}</span>}
                    </div>
                    <p className="text-gray-500 mt-1">{CATEGORY_INFO[cat].explain}</p>
                  </div>
                  <div className="text-right">
                    <div className="text-3xl font-bold text-gray-100 tabular-nums">{item.rank ? `#${item.rank}` : "—"}</div>
                    <div className="text-gray-500">{cat === "refined" ? `setup quality ${num(item.quality)}` : cat === "confluence" ? `score ${num(item.cols.score as number)}` : `category score ${num(item.score, 1)}`}</div>
                    {item.cols.last_completed ? <div className="text-gray-600">candle {when(String(item.cols.last_completed))}</div> : null}
                  </div>
                </div>
                <List title="Qualifying conditions" items={item.why} empty="—" />
                <div className="grid gap-4 md:grid-cols-2">
                  <List title="Still pending" items={item.pending} empty="Nothing pending in this category's rules." />
                  <List title="Would invalidate it" items={item.invalidation} tone="rgb(var(--tw-rose-300))" empty="No invalidation level for this category." />
                </div>
                {item.parts && (
                  <div>
                    <p className="eyebrow mb-1.5">{cat === "refined" ? "Setup quality, part by part" : "How the rank score was built"}</p>
                    <div className="grid gap-x-6 gap-y-1.5 md:grid-cols-2">
                      {Object.entries(item.parts).map(([k, v]) => {
                        const max = PART_MAX[cat]?.[k] ?? 10, neg = v < 0;
                        return (
                          <div key={k}>
                            <div className="flex justify-between text-gray-400"><span>{PART_LABEL[k] ?? k}</span><span className="tabular-nums text-gray-200">{v.toFixed(1)}{neg ? "" : ` / ${max}`}</span></div>
                            <div className="h-1.5 rounded bg-gray-800 mt-0.5"><div className="h-1.5 rounded" style={{ width: `${Math.min(100, (Math.abs(v) / max) * 100)}%`, background: neg ? "rgb(var(--tw-orange-400))" : "rgb(var(--tw-blue-500))" }} /></div>
                          </div>);
                      })}
                    </div>
                  </div>
                )}
              </div>

              <div className="tech-panel p-5 space-y-4 text-xs">
                <div>
                  <p className="eyebrow mb-1">Setup quality</p>
                  {conf ? <>
                    <div className="flex items-baseline gap-2"><span className="text-3xl font-bold text-gray-100 tabular-nums">{num(conf.score)}</span><span className="text-gray-500">/100 Bollinger confluence</span></div>
                    <div className="text-gray-400">RSI score {num(data.rsi_score?.score)} · MACD score {num(data.macd_score?.score)}{conf.intraday ? "" : " · no intraday candles (scored on 1M/1W/1D)"}</div>
                    {ref && <div className="text-gray-300 mt-1">Higher timeframe bias <b>{ref.bias.toLowerCase()}</b>; setup {ref.setup}</div>}
                  </> : <p className="text-gray-600">No confluence score.</p>}
                </div>
                <div>
                  <p className="eyebrow mb-1">Entry timing</p>
                  {conf && <div className="font-semibold" style={{ color: STATUS_COLOR[conf.status] }}>{conf.status_label} <span className="font-normal text-gray-500">· {conf.stage}</span></div>}
                  {ref && <>
                    <div className="text-gray-300 mt-1">{ref.confirmed ? "Trigger confirmed. " : ""}{ref.trigger}</div>
                    <div className="text-gray-400 mt-1">Extension risk {ref.extension_reason.toLowerCase()}</div>
                  </>}
                  <p className="text-gray-600 mt-1">A high score is alignment; timing is whether the lower timeframes have triggered. One does not imply the other.</p>
                </div>
                {(() => {
                  const rr = (data.structure?.rr ?? null) as { entry_ref: number | null; invalidation_ref: number | null; invalidation_basis: string | null; target_ref: number | null;
                    target_basis: string | null; risk_pct: number | null; reward_pct: number | null; ratio: number | null } | null;
                  return rr ? (
                    <div>
                      <p className="eyebrow mb-1">Structural reward:risk</p>
                      <table className="w-full tabular-nums"><tbody>
                        <tr className="border-b border-gray-900"><td className="py-1 text-gray-400">Entry reference (last close)</td><td className="py-1 text-right text-gray-200">₹{num(rr.entry_ref, 2)}</td></tr>
                        <tr className="border-b border-gray-900"><td className="py-1 text-gray-400">Invalidation ({rr.invalidation_basis ?? "none"})</td><td className="py-1 text-right text-gray-200">{rr.invalidation_ref != null ? `₹${num(rr.invalidation_ref, 2)} · −${num(rr.risk_pct, 1)}%` : "—"}</td></tr>
                        <tr className="border-b border-gray-900"><td className="py-1 text-gray-400">Target ({rr.target_basis ?? "nothing overhead"})</td><td className="py-1 text-right text-gray-200">{rr.target_ref != null ? `₹${num(rr.target_ref, 2)} · +${num(rr.reward_pct, 1)}%` : "—"}</td></tr>
                        <tr><td className="py-1 text-gray-400">Ratio</td><td className="py-1 text-right font-semibold text-gray-100">{rr.ratio != null ? rr.ratio.toFixed(2) : "not measurable"}</td></tr>
                      </tbody></table>
                      <p className="text-gray-600 mt-1">From swing points and resistance on the chart; no target is invented when nothing sits overhead. Not a recommendation.</p>
                    </div>) : null;
                })()}
                {ref && ref.levels.length > 0 && (
                  <div>
                    <p className="eyebrow mb-1">Reference levels from the chart</p>
                    <table className="w-full tabular-nums"><tbody>{ref.levels.map((l) => (
                      <tr key={l.name} className="border-b border-gray-900"><td className="py-1 text-gray-400">{l.name}</td><td className="py-1 text-right text-gray-200">₹{num(l.value, 2)}</td></tr>))}</tbody></table>
                    <p className="text-gray-600 mt-1">{ref.note}</p>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="tech-panel overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead className="text-gray-500 border-b border-gray-800">
                <tr><th className="px-2 py-2 text-left font-medium">Timeframe</th>{TIMEFRAMES.map((t) => <th key={t} className={`px-1 py-2 text-center font-medium ${t === tf ? "text-blue-300" : ""}`}>{t}</th>)}</tr>
              </thead>
              <tbody>
                <tr className="border-b border-gray-900"><td className="px-2 py-1.5 text-gray-400">Bollinger</td>{TIMEFRAMES.map((t) => {
                  const x = data.timeframes[t];
                  return <td key={t} className="px-1 py-1.5 text-center cursor-pointer" onClick={() => setTf(t)}>{x ? <SignalChip small signal={x.bb[0]} direction={x.bb[1]} detail={x.bb[2]} /> : <span className="text-gray-700">—</span>}</td>;
                })}</tr>
                <tr className="border-b border-gray-900"><td className="px-2 py-1.5 text-gray-400">RSI</td>{TIMEFRAMES.map((t) => {
                  const x = data.timeframes[t];
                  return <td key={t} className="px-1 py-1.5 text-center text-gray-300" title={x?.rsi_signal?.replace(/_/g, " ").toLowerCase() ?? ""}>{x?.rsi != null ? x.rsi.toFixed(0) : "—"}</td>;
                })}</tr>
                <tr><td className="px-2 py-1.5 text-gray-400">MACD</td>{TIMEFRAMES.map((t) => {
                  const s = data.timeframes[t]?.macd_signal;
                  return <td key={t} className="px-1 py-1.5 text-center text-[10px] text-gray-400">{s ? s.replace(/_/g, " ").toLowerCase() : "—"}</td>;
                })}</tr>
              </tbody>
            </table>
          </div>

          <Beside off={!!deeper}><div className="tech-panel p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="flex flex-wrap gap-1">
                {(["bb", "rsi", "macd", "tl"] as const).map((k) => <button key={k} className="stage-pill" style={{ padding: "3px 10px", fontSize: 11 }} aria-pressed={kind === k} onClick={() => setKind(k)}>{k === "bb" ? "Bollinger + volume" : k === "tl" ? "Trendline" : k.toUpperCase()}</button>)}
              </div>
              <div className="flex flex-wrap items-center gap-1">
                {TIMEFRAMES.map((t) => <button key={t} onClick={() => setTf(t)} className={`px-2 py-1 rounded text-[11px] ${t === tf ? "bg-blue-600/20 text-blue-300 border border-blue-700/50" : "text-gray-500 hover:text-gray-200 border border-transparent"}`}>{t}</button>)}
                <select value={bars} onChange={(e) => setBars(Number(e.target.value))} className="ml-2 bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300">
                  {[60, 100, 150, 250, 400].map((n) => <option key={n} value={n}>{n} candles</option>)}
                </select>
              </div>
            </div>
            {kind === "tl" && tf !== "1D" && tf !== "1W" && <p className="text-[11px] text-gray-500 mb-1">Trendlines are drawn on daily and weekly candles; showing daily.</p>}
            {chartError ? <div className="text-xs text-red-400 p-4">{chartError}</div>
              : kind === "tl" ? (tlData ? <TrendlineChart data={tlData} stockId={`NSE:${symbol}`} onChanged={() => setTlTick((n) => n + 1)} /> : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading trendlines…</div>)
              : kind === "bb" ? (bbChart ? <BollingerChart candles={bbChart.candles} /> : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading chart…</div>)
              : mtfChart ? <MtfChart candles={mtfChart.candles} pane={kind} divergences={mtfChart.divergences} /> : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading chart…</div>}
          </div></Beside>
          <p className="text-[10px] text-gray-600">Every condition above is read from completed candles; a forming candle is drawn hollow and never qualifies a stock. A research reading, not a buy or sell call.</p>
        </>)}
      </div>
      {(deeper === "qullamaggie" || deeper === "minervini") && <SetupDetail setup={deeper} symbol={symbol} limits={STANDARD} onClose={() => setDeeper(null)} />}
      {deeper === "bb" && <BollingerDetail symbol={symbol} initialTf={tf} onClose={() => setDeeper(null)} />}
      {deeper === "rsi" && <MtfDetail cfg={RSI_CONFIG} symbol={symbol} initialTf={tf} onClose={() => setDeeper(null)} />}
      {deeper === "macd" && <MtfDetail cfg={MACD_CONFIG} symbol={symbol} initialTf={tf} onClose={() => setDeeper(null)} />}
    </div>
  );
}
