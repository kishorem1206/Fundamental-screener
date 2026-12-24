// One stock across all ten timeframes for one indicator (RSI or MACD): the score and readiness with their reasons, the
// matrix, the chosen timeframe's reasons, and the chart. Full screen with a pinned header (as the Bollinger panel).
import { useEffect, useState } from "react";
import { MtfChart } from "./MtfChart";
import type { IndicatorConfig } from "../mtfConfigs";
import { getMtfChart, getMtfStock, MTF_PART_LABEL, MTF_STATUS_COLOR, TIMEFRAMES, type MtfChartData, type MtfConfluence, type MtfReading, type MtfStock, type Timeframe } from "../mtfApi";
import { openTechnicalChart } from "../chart/open";
import type { ChartTf } from "../chart/chartApi";
import { Beside, ExplainButton } from "../../../insights/Explain";
import { read } from "../../../insights/store";
import { useExplain } from "../../../insights/useExplain";

const num = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);

export function MtfChip({ cfg, signal, text, marker, small }: { cfg: IndicatorConfig; signal: string; text?: string; marker?: string | null; small?: boolean }) {
  const look = cfg.looks[signal] ?? cfg.looks.NEUTRAL;
  return (
    <span title={look.label} className={`inline-flex items-center justify-center rounded font-semibold tabular-nums ${small ? "px-1 py-0.5 text-[10px] min-w-[30px]" : "px-1.5 py-0.5 text-[11px]"}`}
      style={{ color: look.color, background: "rgba(var(--overlay-rgb),0.05)", border: `1px solid ${signal === "NEUTRAL" ? "transparent" : look.color}` }}>
      {small ? text ?? look.short : look.label}{marker ? <span className="ml-0.5">{marker}</span> : null}
    </span>
  );
}

function ScorePanel({ c }: { c: MtfConfluence }) {
  return (
    <div className="tech-panel p-5 grid gap-4 lg:grid-cols-[220px_1fr_1fr] text-xs">
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500">Confluence score</div>
        <div className="text-4xl font-semibold text-gray-100 tabular-nums">{c.score.toFixed(0)}<span className="text-base text-gray-500">/100</span></div>
        <div className="mt-1 font-medium" style={{ color: MTF_STATUS_COLOR[c.status] }}>{c.status_label}</div>
        <div className="text-gray-500">Stage: {c.stage}</div>
        <ul className="mt-2 space-y-0.5 text-gray-400 list-disc pl-4">{c.status_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        {c.limited_history && <p className="mt-2 text-amber-400">Short history: monthly/weekly have too few candles.</p>}
        {!c.intraday && <p className="mt-2 text-gray-500">No intraday candles: scored on monthly, weekly and daily only.</p>}
      </div>
      <div className="space-y-2">
        {(["htf", "setup", "intermediate", "entry", "risk"] as const).map((k) => {
          const p = c.parts[k];
          return (
            <div key={k}>
              <div className="flex justify-between text-gray-400"><span>{MTF_PART_LABEL[k]}</span><span className="tabular-nums text-gray-200">{p ? `${p.points.toFixed(1)} / ${p.max}` : "no data (left out)"}</span></div>
              <div className="h-1.5 rounded bg-gray-800 mt-1"><div className="h-1.5 rounded bg-blue-500" style={{ width: p ? `${(p.points / p.max) * 100}%` : 0 }} /></div>
            </div>
          );
        })}
        {c.penalties.map((p) => <div key={p.kind} className="text-orange-400">−{p.points} {p.why}</div>)}
        <p className="text-gray-600">Missing parts are left out and the score is scaled to the rest. A high score is alignment, not a forecast.</p>
      </div>
      <div>
        <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">How the points were given</div>
        <ul className="space-y-0.5 text-gray-400 list-disc pl-4">{c.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
      </div>
    </div>
  );
}

function rowCells(cfg: IndicatorConfig, x: MtfReading): [string, React.ReactNode][] {
  const ok = x.status === "OK";
  if (cfg.pane === "rsi") {
    return [["RSI", ok ? num(x.rsi, 1) : "—"], ["Change", ok ? num(x.rsi_change, 1) : "—"], ["Direction", ok ? x.direction : "—"], ["Zone", ok ? x.zone : "—"],
      ["Momentum", ok ? (x.momentum ?? "—").replace(/_/g, " ").toLowerCase() : "—"],
      ["20-candle range", ok ? `${num(x.rsi_min_20, 0)}–${num(x.rsi_max_20, 0)}` : "—"],
      ["Divergence", ok && x.divergences?.length ? x.divergences.map((d) => `${d.type.replace(/_/g, " ").toLowerCase()} (${d.status.toLowerCase().replace("_", " ")})`).join("; ") : "—"]];
  }
  return [["MACD", ok ? num(x.macd, 3) : "—"], ["Signal", ok ? num(x.signal_line, 3) : "—"], ["Histogram", ok ? num(x.histogram, 3) : "—"],
    ["Hist.", ok ? `${x.histogram_direction} (${x.histogram_rising_candles})` : "—"], ["vs zero", ok ? (x.above_zero ? "above" : "below") : "—"],
    ["Last cross", ok && x.last_cross ? `${x.last_cross.toLowerCase()}, ${x.last_cross_ago === 0 ? "last candle" : `${x.last_cross_ago} ago`}` : "—"],
    ["MACD % price", ok ? num(x.macd_pct_of_price, 2) : "—"]];
}

export function MtfDetail({ cfg, symbol, initialTf, onClose }: { cfg: IndicatorConfig; symbol: string; initialTf: Timeframe; onClose: () => void }) {
  const [data, setData] = useState<MtfStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tf, setTf] = useState<Timeframe>(initialTf);
  const [bars, setBars] = useState(150);
  const [chart, setChart] = useState<MtfChartData | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);

  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getMtfStock(cfg.id, symbol).then((d) => { if (!off) setData(d); }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [cfg.id, symbol]);
  useEffect(() => {
    let off = false;
    setChart(null); setChartError(null);
    getMtfChart(cfg.id, symbol, tf, bars).then((d) => { if (!off) setChart(d); }).catch((e: Error) => { if (!off) setChartError(e.message); });
    return () => { off = true; };
  }, [cfg.id, symbol, tf, bars]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !read().open) onClose(); /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  useExplain(cfg.id === "rsi" ? "ta.rsi" : "ta.macd", chart && data ? { symbol, tf, bars } : null);
  const m = data?.timeframes[tf];
  const heads = m ? rowCells(cfg, m).map(([h]) => h) : rowCells(cfg, { status: "INSUFFICIENT_DATA" } as MtfReading).map(([h]) => h);
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" style={{ background: "var(--bg-base)" }}>
      <div className="w-full min-h-full px-6 pb-6 space-y-4">
        <div className="sticky top-0 z-10 -mx-6 px-6 py-3 flex items-start justify-between" style={{ background: "var(--bg-base)", borderBottom: "1px solid var(--border-subtle)" }}>
          <div>
            <div className="font-mono font-bold text-gray-100 text-lg">{symbol} <span className="text-sm font-normal text-gray-500">· {cfg.title}</span></div>
            <div className="text-xs text-gray-500">{data?.company_name ?? ""}{data ? ` · computed ${when(data.as_of)} IST · ${cfg.settings}` : ""}</div>
          </div>
          <div className="flex items-center gap-3"><ExplainButton /><button onClick={() => openTechnicalChart(symbol, tf as ChartTf)} className="stage-pill text-xs" title="Open this stock in the chart workspace">Open in chart</button><button onClick={onClose} className="text-gray-500 hover:text-gray-200 text-2xl leading-none" aria-label="Close">×</button></div>
        </div>
        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {!data && !error && <div className="text-gray-500 text-sm py-8 text-center animate-pulse">Computing all ten timeframes…</div>}
        {data && <ScorePanel c={data.confluence} />}
        {data && (
          <div className="tech-panel overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead className="text-gray-500 border-b border-gray-800">
                <tr>{["TF", "Signal", "Price", ...heads, "Last completed", "Forming"].map((h, i) => <th key={`${i}-${h}`} className="px-2 py-2 text-left font-medium whitespace-nowrap">{h}</th>)}</tr>
              </thead>
              <tbody>
                {TIMEFRAMES.map((t) => {
                  const x = data.timeframes[t];
                  return (
                    <tr key={t} onClick={() => setTf(t)} className={`border-b border-gray-900 cursor-pointer ${t === tf ? "bg-blue-600/10" : "hover:bg-gray-800/40"}`}>
                      <td className="px-2 py-1.5 font-semibold text-gray-300">{t}</td>
                      <td className="px-2 py-1.5"><MtfChip cfg={cfg} signal={x.signal.class} />{x.signal.detail && <span className="text-gray-500 ml-1">{x.signal.detail}</span>}</td>
                      <td className="px-2 py-1.5 text-gray-200">{x.status === "OK" ? num(x.price) : "—"}</td>
                      {rowCells(cfg, x).map(([h, v], i) => <td key={`${i}-${h}`} className="px-2 py-1.5">{v}</td>)}
                      <td className="px-2 py-1.5 whitespace-nowrap">{when(x.last_completed)}</td>
                      <td className="px-2 py-1.5 whitespace-nowrap text-gray-500">{x.live ? `${when(x.in_progress)} · ${cfg.pane === "rsi" ? `RSI ${num(x.live.rsi, 1)}` : `hist ${num(x.live.histogram, 3)}`}` : "none"}</td>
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
                <div className="flex gap-1">{TIMEFRAMES.map((t) => (
                  <button key={t} onClick={() => setTf(t)} className={`px-2 py-1 rounded text-[11px] ${t === tf ? "bg-blue-600/20 text-blue-300 border border-blue-700/50" : "text-gray-500 hover:text-gray-200 border border-transparent"}`}>{t}</button>))}</div>
                <select value={bars} onChange={(e) => setBars(Number(e.target.value))} className="bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-300">
                  {[60, 100, 150, 250, 400].map((n) => <option key={n} value={n}>{n} candles</option>)}
                </select>
              </div>
              {chart ? <MtfChart candles={chart.candles} pane={cfg.pane} divergences={chart.divergences} />
                : chartError ? <div className="text-xs text-red-400 p-4">{chartError}</div> : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading chart…</div>}
            </div></Beside>
            <div className="tech-panel p-4 space-y-3 text-xs">
              <div>
                <div className="text-gray-500 uppercase tracking-widest text-[10px] mb-1">{tf} signal</div>
                <MtfChip cfg={cfg} signal={m.signal.class} />
                {m.signal.detail && <div className="text-gray-400 mt-1">{m.signal.detail}</div>}
                <ul className="mt-2 space-y-1 text-gray-400 list-disc pl-4">{m.signal.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
              </div>
              {cfg.pane === "rsi" && (m.divergences?.length ?? 0) > 0 && (
                <div>
                  <div className="text-gray-500 uppercase tracking-widest text-[10px] mb-1">Divergences on {tf}</div>
                  <table className="w-full tabular-nums"><tbody>{m.divergences!.map((d, i) => (
                    <tr key={i} className="border-b border-gray-900"><td className="py-1 text-gray-300">{d.type.replace(/_/g, " ").toLowerCase()}<div className="text-gray-500">{d.status.replace(/_/g, " ").toLowerCase()} · {d.age} candles ago · strength {d.strength}</div></td>
                      <td className="py-1 text-right text-gray-400">{when(d.p1.date)} → {when(d.p2.date)}<div>price {d.p1.price} → {d.p2.price} · RSI {d.p1.rsi} → {d.p2.rsi}</div></td></tr>))}</tbody></table>
                </div>
              )}
              {m.live && <div className="rounded border border-gray-800 p-2 text-gray-400"><div className="text-gray-500 uppercase tracking-widest text-[10px] mb-1">Forming candle</div>
                Price {num(m.live.price)} · {cfg.pane === "rsi" ? `RSI ${num(m.live.rsi, 1)}` : `MACD ${num(m.live.macd, 3)} · histogram ${num(m.live.histogram, 3)}`}<div className="text-gray-600 mt-1">{m.live.note}</div></div>}
              <p className="text-gray-600">A research reading from completed candles, not a buy or sell call.</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
