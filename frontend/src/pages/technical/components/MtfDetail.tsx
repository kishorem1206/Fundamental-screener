// One stock across all ten timeframes for one indicator (RSI or MACD): the score and readiness with their reasons, the
// matrix, the chosen timeframe's reasons, and the chart. Full screen with a pinned header (as the Bollinger panel).
import { useEffect, useState } from "react";
import { MtfChart } from "./MtfChart";
import type { IndicatorConfig } from "../mtfConfigs";
import { getMtfChart, getMtfStock, MTF_PART_LABEL, MTF_STATUS_COLOR, TIMEFRAMES, type MtfChartData, type MtfConfluence, type MtfReading, type MtfStock, type Timeframe } from "../mtfApi";
import { openTechnicalChart } from "../chart/open";
import type { ChartTf } from "../chart/chartApi";
import { Beside } from "../../../insights/Explain";
import { StockView } from "../../../daylight/StockView";
import { Candles, EveryTf, pickRow, ScoreBlock, TfPick } from "./StockParts";
import { useExplain } from "../../../insights/useExplain";

const num = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? t.slice(5, 16).replace("T", " ") : t);

export function MtfChip({ cfg, signal, text, marker, small }: { cfg: IndicatorConfig; signal: string; text?: string; marker?: string | null; small?: boolean }) {
  const look = cfg.looks[signal] ?? cfg.looks.NEUTRAL;
  return <span title={look.label} className="tr-chip"><i style={{ background: look.color }} aria-hidden />{small ? text ?? look.short : look.label}{marker ? <span>{marker}</span> : null}</span>;
}

const PARTS = ["htf", "setup", "intermediate", "entry", "risk"] as const;
const partsOf = (c: MtfConfluence) => PARTS.map((k) => { const p = c.parts[k]; return p ? { label: MTF_PART_LABEL[k], points: p.points, max: p.max } : { label: MTF_PART_LABEL[k], points: null }; });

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

  useExplain(cfg.id === "rsi" ? "ta.rsi" : "ta.macd", chart && data ? { symbol, tf, bars } : null);
  const m = data?.timeframes[tf];
  const heads = m ? rowCells(cfg, m).map(([h]) => h) : rowCells(cfg, { status: "INSUFFICIENT_DATA" } as MtfReading).map(([h]) => h);
  const reading = (x?: MtfReading) => (!x || x.status !== "OK" ? "—" : cfg.pane === "rsi" ? num(x.rsi, 1) : cfg.looks[x.signal.class]?.label ?? x.signal.class);
  return (
    <StockView symbol={symbol} of={cfg.title} onClose={onClose}
      sub={<>{data?.company_name ?? ""}{data ? ` · computed ${when(data.as_of)} IST · ${cfg.settings}` : ""}</>}
      actions={<button onClick={() => openTechnicalChart(symbol, tf as ChartTf)} className="dl-btn" title="Open this stock in the chart workspace">Open in chart</button>}>
      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
      {!data && !error && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Computing all ten timeframes…</div>}
      {data && <TfPick tfs={TIMEFRAMES} value={tf} onPick={setTf} read={(t) => { const x = data.timeframes[t]; return <><i style={{ background: cfg.looks[x?.signal.class ?? ""]?.color ?? "var(--neutral)" }} aria-hidden />{reading(x)}</>; }} />}
      {data && m && (
        <div className="ex-gives tr-cols">
          <div className="left"><Beside><section className="dl-card tr-chart" aria-label={`${symbol}, ${tf} chart`}>
            <div className="bar"><h2>{tf}{m.status === "OK" ? ` · ₹${num(m.price)} · ${cfg.pane === "rsi" ? `RSI ${num(m.rsi, 1)}` : `histogram ${num(m.histogram, 3)}`}` : ""}<small>last completed candle {when(m.last_completed)}</small></h2><Candles value={bars} onChange={setBars} /></div>
            {chart ? <MtfChart candles={chart.candles} pane={cfg.pane} divergences={chart.divergences} />
              : <div className="wait">{chartError ? <span className="dl-dn">{chartError}</span> : "Loading chart…"}</div>}
          </section></Beside>
            {data.confluence && <section className="dl-card tr-read" aria-label="How the points were given"><h2>How the points were given</h2><ul className="wide">{data.confluence.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul></section>}</div>
          <div className="side">
            <section className="dl-card tr-read" aria-label={`${tf} signal`}>
              <h2>{tf} signal</h2>
              <MtfChip cfg={cfg} signal={m.signal.class} />
              {m.signal.detail && <p>{m.signal.detail}</p>}
              <ul>{m.signal.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
              {cfg.pane === "rsi" && (m.divergences?.length ?? 0) > 0 && (<>
                <h3>Divergences on {tf}</h3>
                <table><tbody>{m.divergences!.map((d, i) => (
                  <tr key={i}><td>{d.type.replace(/_/g, " ").toLowerCase()}<div className="mut">{d.status.replace(/_/g, " ").toLowerCase()} · {d.age} candles ago · strength {d.strength}</div></td>
                    <td className="dl-r">{when(d.p1.date)} → {when(d.p2.date)}<div className="mut">price {d.p1.price} → {d.p2.price} · RSI {d.p1.rsi} → {d.p2.rsi}</div></td></tr>))}</tbody></table>
              </>)}
              {m.live && <div className="live"><h3>Forming candle</h3>
                Price {num(m.live.price)} · {cfg.pane === "rsi" ? `RSI ${num(m.live.rsi, 1)}` : `MACD ${num(m.live.macd, 3)} · histogram ${num(m.live.histogram, 3)}`}<p className="mut">{m.live.note}</p></div>}
              <p className="mut">A research reading from completed candles, not a buy or sell call.</p>
            </section>
            <ScoreBlock c={data.confluence} tone={MTF_STATUS_COLOR[data.confluence.status]} parts={partsOf(data.confluence)}
              foot="Missing parts are left out and the score is scaled to the rest. A high score is alignment, not a forecast."
              notes={<>{data.confluence.limited_history && <p className="mut">Short history: monthly/weekly have too few candles.</p>}{!data.confluence.intraday && <p className="mut">No intraday candles: scored on monthly, weekly and daily only.</p>}</>} />
          </div>
        </div>
      )}
      {data && (
        <EveryTf>
          <table>
            <thead><tr>{["TF", "Signal", "Price", ...heads, "Last completed", "Forming"].map((h, i) => <th key={`${i}-${h}`} className={i === 0 ? "dl-id" : ""}>{h}</th>)}</tr></thead>
            <tbody>
              {TIMEFRAMES.map((t) => {
                const x = data.timeframes[t];
                return (
                  <tr key={t} {...pickRow(t === tf, () => setTf(t))}>
                    <td className="dl-id"><b>{t}</b></td>
                    <td><MtfChip cfg={cfg} signal={x.signal.class} />{x.signal.detail && <span className="mut"> {x.signal.detail}</span>}</td>
                    <td>{x.status === "OK" ? num(x.price) : "—"}</td>
                    {rowCells(cfg, x).map(([h, v], i) => <td key={`${i}-${h}`}>{v}</td>)}
                    <td>{when(x.last_completed)}</td>
                    <td className="mut">{x.live ? `${when(x.in_progress)} · ${cfg.pane === "rsi" ? `RSI ${num(x.live.rsi, 1)}` : `hist ${num(x.live.histogram, 3)}`}` : "none"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </EveryTf>
      )}
    </StockView>
  );
}
