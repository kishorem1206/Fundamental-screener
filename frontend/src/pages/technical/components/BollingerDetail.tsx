import type React from "react";
// One stock across all ten timeframes (brief §10): the matrix, the rule-based reasons behind each signal, and the
// chart for the chosen timeframe. Opens over the screener so the list stays where it was.
import { useEffect, useState } from "react";
import { BollingerChart } from "./BollingerChart";
import { arrow, getBollingerChart, getBollingerStock, PART_LABEL, SIGNAL_LOOK, STATUS_COLOR, TIMEFRAMES, type ChartData, type Confluence, type Refinement, type StockBands, type Timeframe } from "../bollingerApi";
import { openTechnicalChart } from "../chart/open";
import type { ChartTf } from "../chart/chartApi";
import { Beside, ExplainButton } from "../../../insights/Explain";
import { read } from "../../../insights/store";
import { useExplain } from "../../../insights/useExplain";

const BIAS_COLOR = { Bullish: "rgb(var(--tw-green-400))", Bearish: "rgb(var(--tw-red-400))", Mixed: "rgb(var(--tw-amber-400))" };
const EXT_COLOR = { Low: "rgb(var(--tw-green-400))", Moderate: "rgb(var(--tw-amber-400))", High: "rgb(var(--tw-orange-400))" };

function RefinementPanel({ r }: { r: Refinement }) {
  const row = (k: string, v: React.ReactNode) => (
    <div className="grid grid-cols-[150px_1fr] gap-2 py-1.5 border-b border-gray-900"><span className="text-gray-500">{k}</span><span className="text-gray-300">{v}</span></div>
  );
  return (
    <div className="tech-panel p-5 grid gap-4 lg:grid-cols-[1.4fr_1fr] text-xs">
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">Analysis summary</div>
        <p className="text-gray-300 leading-relaxed mb-3">{r.summary}</p>
        <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">Entry refinement</div>
        {row("Higher timeframe bias", <><b style={{ color: BIAS_COLOR[r.bias] }}>{r.bias}</b><div className="text-gray-500">{r.bias_reason}</div></>)}
        {row("Setup status", r.setup)}
        {row("Price location", <ul className="space-y-0.5">{r.location.map((x, i) => <li key={i}>{x}</li>)}</ul>)}
        {row("Trigger condition", r.trigger)}
        {row("Confirmation", r.confirmed ? <b className="text-green-400">Confirmed</b> : <span className="text-gray-400">Not confirmed yet</span>)}
        {row("Extension risk", <><b style={{ color: EXT_COLOR[r.extension] }}>{r.extension}</b> <span className="text-gray-500">{r.extension_reason}</span></>)}
        {row("Invalidated by", <ul className="space-y-0.5 list-disc pl-4">{r.invalidation.map((x, i) => <li key={i}>{x}</li>)}</ul>)}
      </div>
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">Technical reference levels</div>
        <table className="w-full tabular-nums">
          <tbody>{[...r.levels].sort((a, b) => b.value - a.value).map((l) => (
            <tr key={l.name} className="border-b border-gray-900"><td className="py-1 text-gray-400">{l.name}</td>
              <td className="py-1 text-right text-gray-200">₹{l.value.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 })}</td></tr>
          ))}</tbody>
        </table>
        <p className="text-gray-600 mt-2">{r.note}</p>
      </div>
    </div>
  );
}

function ConfluencePanel({ c }: { c: Confluence }) {
  const parts = (["htf", "setup", "momentum", "volume", "entry"] as const);
  return (
    <div className="tech-panel p-5 grid gap-4 lg:grid-cols-[220px_1fr_1fr] text-xs">
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500">Confluence score</div>
        <div className="text-4xl font-semibold text-gray-100 tabular-nums">{c.score.toFixed(0)}<span className="text-base text-gray-500">/100</span></div>
        <div className="mt-1 font-medium" style={{ color: STATUS_COLOR[c.status] }}>{c.status_label}</div>
        <div className="text-gray-500">Stage: {c.stage}</div>
        <ul className="mt-2 space-y-0.5 text-gray-400 list-disc pl-4">{c.status_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        {c.limited_history && <p className="mt-2 text-amber-400">Short history: monthly/weekly have too few candles, so the score rests on the daily chart.</p>}
        {!c.intraday && <p className="mt-2 text-gray-500">No intraday candles: scored on monthly, weekly and daily only.</p>}
      </div>
      <div className="space-y-2">
        {parts.map((k) => {
          const p = c.parts[k];
          return (
            <div key={k}>
              <div className="flex justify-between text-gray-400"><span>{PART_LABEL[k]}</span>
                <span className="tabular-nums text-gray-200">{p ? `${p.points.toFixed(1)} / ${p.max}` : "no data (left out)"}</span></div>
              <div className="h-1.5 rounded bg-gray-800 mt-1"><div className="h-1.5 rounded bg-blue-500" style={{ width: p ? `${(p.points / p.max) * 100}%` : 0 }} /></div>
            </div>
          );
        })}
        {c.penalties.map((p) => <div key={p.kind} className="text-orange-400">−{p.points} {p.why}</div>)}
        <p className="text-gray-600">Parts with no data are left out and the score is scaled to the parts that exist. A high score means technical alignment, not a forecast.</p>
      </div>
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">How the points were given</div>
        <ul className="space-y-0.5 text-gray-400 list-disc pl-4">{c.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
      </div>
    </div>
  );
}

const num = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);

// Daylight: grey pill for the bullish signals, plain for setups still forming, muted for bearish ones (no rainbow)
const CHIP_TONE: Record<string, string> = {
  BULLISH_BREAKOUT: "q4", UPPER_BAND_RIDE: "q4", SQUEEZE: "q2", SQUEEZE_BUILDING: "q2", MIDDLE_BAND_PULLBACK: "q2", LOWER_BAND_REVERSAL_WATCH: "q2",
  LOWER_BAND_PRESSURE: "q1", BEARISH_BREAKDOWN: "q1", NEUTRAL: "qx", INSUFFICIENT_DATA: "qx",
};
export function SignalChip({ signal, direction, detail, small }: { signal: string; direction?: string | null; detail?: string | null; small?: boolean }) {
  const look = SIGNAL_LOOK[signal] ?? SIGNAL_LOOK.NEUTRAL;
  const tone = CHIP_TONE[signal] ?? (direction === "bullish" ? "q4" : direction === "bearish" ? "q1" : "q2");
  return (
    <span title={`${look.label}${detail ? ` · ${detail}` : ""}`} className={`dl-hc ${tone}`} style={small ? { minWidth: 30, fontSize: 10.5, height: 22 } : { fontSize: 11.5 }}>
      {small ? look.short : look.label}{signal === "SQUEEZE_RELEASE" || signal === "BAND_EXPANSION" ? arrow(direction) : ""}
      {signal === "BULLISH_BREAKOUT" && detail?.startsWith("extended") ? "!" : ""}
    </span>
  );
}

export function BollingerDetail({ symbol, initialTf, onClose }: { symbol: string; initialTf: Timeframe; onClose: () => void }) {
  const [data, setData] = useState<StockBands | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tf, setTf] = useState<Timeframe>(initialTf);
  const [bars, setBars] = useState(150);
  const [chart, setChart] = useState<ChartData | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);

  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getBollingerStock(symbol).then((d) => { if (!off) setData(d); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol]);

  useEffect(() => {
    let off = false;
    setChart(null); setChartError(null);
    getBollingerChart(symbol, tf, bars).then((d) => { if (!off) setChart(d); }).catch((e: Error) => { if (!off) setChartError(e.message); });
    return () => { off = true; };
  }, [symbol, tf, bars]);

  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !read().open) onClose(); /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  const m = data?.timeframes[tf];
  useExplain("ta.bollinger", chart && data ? { symbol, tf, bars } : null);
  return (
    // full screen (user, 20 Nov 2026: the side panel hid values); the header stays pinned so × is always reachable
    <div className="fixed inset-0 z-50 overflow-y-auto" style={{ background: "var(--bg-base)" }}>
      <div className="w-full min-h-full px-6 pb-6 space-y-4">
        <div className="sticky top-0 z-10 -mx-6 px-6 py-3 flex items-start justify-between"
          style={{ background: "var(--bg-base)", borderBottom: "1px solid var(--border-subtle)" }}>
          <div>
            <div className="font-mono font-bold text-gray-100 text-lg">{symbol}</div>
            <div className="text-xs text-gray-500">{data?.company_name ?? ""}{data ? ` · computed ${when(data.as_of)} IST` : ""}</div>
          </div>
          <div className="flex items-center gap-3"><ExplainButton /><button onClick={() => openTechnicalChart(symbol, tf as ChartTf)} className="stage-pill text-xs" title="Open this stock in the chart workspace">Open in chart</button><button onClick={onClose} className="text-gray-500 hover:text-gray-200 text-2xl leading-none" aria-label="Close">×</button></div>
        </div>

        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {!data && !error && <div className="text-gray-500 text-sm py-8 text-center animate-pulse">Computing all ten timeframes…</div>}

        {data?.confluence && <ConfluencePanel c={data.confluence} />}
        {data?.refinement && <RefinementPanel r={data.refinement} />}

        {data && (
          <div className="tech-panel overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead className="text-gray-500 border-b border-gray-800">
                <tr>{["TF", "Signal", "Price", "Middle", "Upper", "Lower", "BW %", "BW pctl", "%B", "Middle band", "Rel vol", "Last completed", "Forming / source"]
                  .map((h) => <th key={h} className="px-2 py-2 text-left font-medium whitespace-nowrap">{h}</th>)}</tr>
              </thead>
              <tbody>
                {TIMEFRAMES.map((t) => {
                  const x = data.timeframes[t];
                  const ok = x.status === "OK";
                  return (
                    <tr key={t} onClick={() => setTf(t)} className={`border-b border-gray-900 cursor-pointer ${t === tf ? "bg-blue-600/10" : "hover:bg-gray-800/40"}`}>
                      <td className="px-2 py-1.5 font-semibold text-gray-300">{t}</td>
                      <td className="px-2 py-1.5"><SignalChip signal={x.signal.class} direction={x.signal.direction} detail={x.signal.detail} />
                        {x.signal.detail && <span className="text-gray-500 ml-1">{x.signal.detail}</span>}</td>
                      <td className="px-2 py-1.5 text-gray-200">{ok ? num(x.price) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.middle) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.upper) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.lower) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.bandwidth_pct) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.bandwidth_percentile, 0) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.percent_b) : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? `${x.middle_direction ?? "—"} (${num(x.middle_slope_pct)}%)` : "—"}</td>
                      <td className="px-2 py-1.5">{ok ? num(x.relative_volume) : "—"}</td>
                      <td className="px-2 py-1.5 whitespace-nowrap">{when(x.last_completed)}</td>
                      <td className="px-2 py-1.5 whitespace-nowrap text-gray-500">
                        {x.in_progress ? `${when(x.in_progress)} forming` : "none forming"}{ok && x.sources?.length ? ` · ${x.sources.join("+")}` : ""}
                        {ok && x.partial_candles ? ` · ${x.partial_candles} partial` : ""}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {m && (
          <div className="ex-gives grid gap-4 xl:grid-cols-[1fr_420px]">
            <Beside><div className="tech-panel p-4">
              <div className="flex items-center justify-between mb-2">
                <div className="flex gap-1">
                  {TIMEFRAMES.map((t) => (
                    <button key={t} onClick={() => setTf(t)}
                      className={`px-2 py-1 rounded text-[11px] ${t === tf ? "bg-blue-600/20 text-blue-300 border border-blue-700/50" : "text-gray-500 hover:text-gray-200 border border-transparent"}`}>{t}</button>
                  ))}
                </div>
                <select value={bars} onChange={(e) => setBars(Number(e.target.value))}
                  className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300">
                  {[60, 100, 150, 250, 400].map((n) => <option key={n} value={n}>{n} candles</option>)}
                </select>
              </div>
              {chart ? <BollingerChart candles={chart.candles} /> : chartError ? <div className="text-xs text-red-400 p-4">{chartError}</div>
                : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading chart…</div>}
            </div></Beside>
            <div className="tech-panel p-4 space-y-3 text-xs">
              <div>
                <div className="text-gray-500 uppercase tracking-widest text-[10px] mb-1">{tf} signal</div>
                <SignalChip signal={m.signal.class} direction={m.signal.direction} detail={m.signal.detail} />
                {m.signal.detail && <div className="text-gray-400 mt-1">{m.signal.detail}</div>}
                <ul className="mt-2 space-y-1 text-gray-400 list-disc pl-4">{m.signal.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
              </div>
              {m.status === "OK" && (
                <div className="space-y-1 text-gray-400">
                  <div className="text-gray-500 uppercase tracking-widest text-[10px]">Measurements</div>
                  <div>Bandwidth change: {num(m.bandwidth_change_5_pct, 1)}% over 5 · {num(m.bandwidth_change_10_pct, 1)}% over 10 ({m.bandwidth_status ?? "—"})</div>
                  <div>Squeeze intensity {num(m.squeeze_intensity, 0)} · percentile over {m.percentile_window} candles</div>
                  <div>Distance: middle {num(m.dist_middle_pct)}% · upper {num(m.dist_upper_pct)}% · lower {num(m.dist_lower_pct)}%</div>
                  <div>Momentum {num(m.momentum_5_pct)}% (5) · {num(m.momentum_10_pct)}% (10) · RSI(14) {num(m.rsi14, 1)}</div>
                  <div>Trend persistence {m.trend_persistence} (closes above minus below the middle band, last 10)</div>
                  <div>Volume {m.volume != null ? m.volume.toLocaleString("en-IN") : "—"} · relative {num(m.relative_volume)} ({m.volume_basis})</div>
                </div>
              )}
              {m.live && (
                <div className="rounded border border-gray-800 p-2 text-gray-400">
                  <div className="text-gray-500 uppercase tracking-widest text-[10px] mb-1">Forming candle</div>
                  Price {num(m.live.price)} · %B {num(m.live.percent_b_vs_last_bands)}{m.live.outside ? ` · outside the ${m.live.outside === "above" ? "upper" : "lower"} band` : ""}
                  <div className="text-gray-600 mt-1">{m.live.note}</div>
                </div>
              )}
              <p className="text-gray-600">A research reading from completed candles, not a buy or sell call. Intraday candles: NSE-recorded from the app's minute feed, with past candles from Yahoo.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
