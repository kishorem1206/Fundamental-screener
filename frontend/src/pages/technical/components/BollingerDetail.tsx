import type React from "react";
// One stock across all ten timeframes (brief §10): the matrix, the rule-based reasons behind each signal, and the
// chart for the chosen timeframe. Opens over the screener so the list stays where it was.
import { useEffect, useState } from "react";
import { BollingerChart } from "./BollingerChart";
import { arrow, getBollingerChart, getBollingerStock, PART_LABEL, SIGNAL_LOOK, STATUS_COLOR, TIMEFRAMES, type ChartData, type Confluence, type Refinement, type StockBands, type Timeframe } from "../bollingerApi";
import { openTechnicalChart } from "../chart/open";
import type { ChartTf } from "../chart/chartApi";
import { Beside } from "../../../insights/Explain";
import { StockView } from "../../../daylight/StockView";
import { Candles, EveryTf, pickRow, ScoreBlock, TfPick } from "./StockParts";
import { useExplain } from "../../../insights/useExplain";

const BIAS_COLOR = { Bullish: "rgb(var(--tw-green-400))", Bearish: "rgb(var(--tw-red-400))", Mixed: "rgb(var(--tw-amber-400))" };

function RefinementPanel({ r }: { r: Refinement }) {
  const row = (k: string, v: React.ReactNode) => <><dt>{k}</dt><dd>{v}</dd></>;
  return (
    <div className="tr-two">
      <section className="dl-card tr-read" aria-label="Entry refinement">
        <h2>Analysis summary</h2>
        <p>{r.summary}</p>
        <h3>Entry refinement</h3>
        <dl>
          {row("Higher timeframe bias", <><b className="r" style={{ gap: 7 }}><i className="dot" style={{ background: BIAS_COLOR[r.bias] }} aria-hidden />{r.bias}</b><span className="mut">{r.bias_reason}</span></>)}
          {row("Setup status", r.setup)}
          {row("Price location", r.location.map((x, i) => <div key={i}>{x}</div>))}
          {row("Trigger condition", r.trigger)}
          {row("Confirmation", r.confirmed ? <b className="dl-up">Confirmed</b> : "Not confirmed yet")}
          {row("Extension risk", <><b>{r.extension}</b> <span className="mut">{r.extension_reason}</span></>)}
          {row("Invalidated by", <ul>{r.invalidation.map((x, i) => <li key={i}>{x}</li>)}</ul>)}
        </dl>
      </section>
      <section className="dl-card tr-read" aria-label="Technical reference levels">
        <h2>Technical reference levels</h2>
        <table>
          <tbody>{[...r.levels].sort((a, b) => b.value - a.value).map((l) => (
            <tr key={l.name}><td>{l.name}</td><td className="dl-r">₹{l.value.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 })}</td></tr>))}</tbody>
        </table>
        <p className="mut">{r.note}</p>
      </section>
    </div>
  );
}

const PARTS = ["htf", "setup", "momentum", "volume", "entry"] as const;
const partsOf = (c: Confluence) => PARTS.map((k) => { const p = c.parts[k]; return p ? { label: PART_LABEL[k], points: p.points, max: p.max } : { label: PART_LABEL[k], points: null }; });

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
    <span title={`${look.label}${detail ? ` · ${detail}` : ""}`} className={`dl-hc ${tone}`} style={small ? { minWidth: 30, fontSize: 11, height: 22 } : { fontSize: 11.5 }}>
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

  const m = data?.timeframes[tf];
  useExplain("ta.bollinger", chart && data ? { symbol, tf, bars } : null);
  return (
    // full screen (user, 20 Nov 2026: the side panel hid values)
    <StockView symbol={symbol} of="Bollinger" onClose={onClose} sub={<>{data?.company_name ?? ""}{data ? ` · computed ${when(data.as_of)} IST` : ""}</>}
      actions={<button onClick={() => openTechnicalChart(symbol, tf as ChartTf)} className="dl-btn" title="Open this stock in the chart workspace">Open in chart</button>}>
      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
      {!data && !error && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Computing all ten timeframes…</div>}
      {data && <TfPick tfs={TIMEFRAMES} value={tf} onPick={setTf} read={(t) => { const x = data.timeframes[t]; return !x || x.status !== "OK" ? "—" : (SIGNAL_LOOK[x.signal.class] ?? SIGNAL_LOOK.NEUTRAL).label; }} />}
      {data && m && (
        <div className="ex-gives tr-cols">
          <div className="left"><Beside><section className="dl-card tr-chart" aria-label={`${symbol}, ${tf} chart`}>
            <div className="bar"><h2>{tf}{m.status === "OK" ? ` · ₹${num(m.price)}` : ""}<small>last completed candle {when(m.last_completed)}</small></h2><Candles value={bars} onChange={setBars} /></div>
            {m.status === "OK" && <div className="keys"><span>Upper <b>{num(m.upper)}</b></span><span>Middle <b>{num(m.middle)}</b></span><span>Lower <b>{num(m.lower)}</b></span></div>}
            {chart ? <BollingerChart candles={chart.candles} /> : <div className="wait">{chartError ? <span className="dl-dn">{chartError}</span> : "Loading chart…"}</div>}
          </section></Beside>
            {data.confluence && <section className="dl-card tr-read" aria-label="How the points were given"><h2>How the points were given</h2><ul className="wide">{data.confluence.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul></section>}</div>
          <div className="side">
            <section className="dl-card tr-read" aria-label={`${tf} signal`}>
              <h2>{tf} signal</h2>
              <SignalChip signal={m.signal.class} direction={m.signal.direction} detail={m.signal.detail} />
              {m.signal.detail && <p>{m.signal.detail}</p>}
              <ul>{m.signal.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
              {m.status === "OK" && (<>
                <h3>Measurements</h3>
                <p>Bandwidth change: {num(m.bandwidth_change_5_pct, 1)}% over 5 · {num(m.bandwidth_change_10_pct, 1)}% over 10 ({m.bandwidth_status ?? "—"})</p>
                <p>Squeeze intensity {num(m.squeeze_intensity, 0)} · percentile over {m.percentile_window} candles</p>
                <p>Distance: middle {num(m.dist_middle_pct)}% · upper {num(m.dist_upper_pct)}% · lower {num(m.dist_lower_pct)}%</p>
                <p>Momentum {num(m.momentum_5_pct)}% (5) · {num(m.momentum_10_pct)}% (10) · RSI(14) {num(m.rsi14, 1)}</p>
                <p>Trend persistence {m.trend_persistence} (closes above minus below the middle band, last 10)</p>
                <p>Volume {m.volume != null ? m.volume.toLocaleString("en-IN") : "—"} · relative {num(m.relative_volume)} ({m.volume_basis})</p>
              </>)}
              {m.live && (
                <div className="live"><h3>Forming candle</h3>
                  Price {num(m.live.price)} · %B {num(m.live.percent_b_vs_last_bands)}{m.live.outside ? ` · outside the ${m.live.outside === "above" ? "upper" : "lower"} band` : ""}
                  <p className="mut">{m.live.note}</p></div>)}
              <p className="mut">A research reading from completed candles, not a buy or sell call. Intraday candles: NSE-recorded from the app's minute feed, with past candles from Yahoo.</p>
            </section>
            {data.confluence && <ScoreBlock c={data.confluence} tone={STATUS_COLOR[data.confluence.status]} parts={partsOf(data.confluence)}
              foot="Parts with no data are left out and the score is scaled to the parts that exist. A high score means technical alignment, not a forecast."
              notes={<>{data.confluence.limited_history && <p className="mut">Short history: monthly/weekly have too few candles, so the score rests on the daily chart.</p>}{!data.confluence.intraday && <p className="mut">No intraday candles: scored on monthly, weekly and daily only.</p>}</>} />}
          </div>
        </div>
      )}
      {data?.refinement && <RefinementPanel r={data.refinement} />}
      {data && (
        <EveryTf>
          <table>
            <thead><tr>{["TF", "Signal", "Price", "Middle", "Upper", "Lower", "BW %", "BW pctl", "%B", "Middle band", "Rel vol", "Last completed", "Forming / source"].map((h, i) => <th key={h} className={i === 0 ? "dl-id" : ""}>{h}</th>)}</tr></thead>
            <tbody>
              {TIMEFRAMES.map((t) => {
                const x = data.timeframes[t];
                const ok = x.status === "OK";
                return (
                  <tr key={t} {...pickRow(t === tf, () => setTf(t))}>
                    <td className="dl-id"><b>{t}</b></td>
                    <td><SignalChip signal={x.signal.class} direction={x.signal.direction} detail={x.signal.detail} />{x.signal.detail && <span className="mut"> {x.signal.detail}</span>}</td>
                    <td>{ok ? num(x.price) : "—"}</td><td>{ok ? num(x.middle) : "—"}</td><td>{ok ? num(x.upper) : "—"}</td><td>{ok ? num(x.lower) : "—"}</td>
                    <td>{ok ? num(x.bandwidth_pct) : "—"}</td><td>{ok ? num(x.bandwidth_percentile, 0) : "—"}</td><td>{ok ? num(x.percent_b) : "—"}</td>
                    <td>{ok ? `${x.middle_direction ?? "—"} (${num(x.middle_slope_pct)}%)` : "—"}</td><td>{ok ? num(x.relative_volume) : "—"}</td>
                    <td>{when(x.last_completed)}</td>
                    <td className="mut">{x.in_progress ? `${when(x.in_progress)} forming` : "none forming"}{ok && x.sources?.length ? ` · ${x.sources.join("+")}` : ""}{ok && x.partial_candles ? ` · ${x.partial_candles} partial` : ""}</td>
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
