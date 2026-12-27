// Columns shared by every table of the Daily Market Intelligence page.
import { cr, pct, plain, qty, signTone, UP, DOWN, type Col } from "./MoverTable";
import type { DailyRow } from "./types";

// Daylight: no amber. A notable reading is bold text, not a colour.
const GOLD = "var(--text)";
const x = (v: number | null | undefined) => (v == null ? "—" : `${v.toFixed(2)}x`);

/** Which way price and volume moved together: price against the previous close, volume by its trend. */
export function priceVolume(r: DailyRow): { label: string; tone: string } | null {
  if (r.change_pct == null || r.vol_trend == null) return null;
  const up = r.change_pct > 0, rising = r.vol_trend >= 1;
  return { label: `${up ? "Price ↑" : "Price ↓"} · ${rising ? "volume ↑" : "volume ↓"}`, tone: up ? (rising ? UP : "var(--soft)") : (rising ? DOWN : "var(--soft)") };
}

/** The same column with a thin line before it: another kind of evidence starts here. */
export const start = (c: Col): Col => ({ ...c, start: true });

export const C: Record<string, Col> = {
  close: { key: "close", label: "LTP", title: "Official close of the session", fmt: (r) => plain(r.close) },
  change_pct: { key: "change_pct", label: "Chg %", title: "Close against NSE's previous close", fmt: (r) => pct(r.change_pct), tone: (r) => signTone(r.change_pct) },
  volume: { key: "volume", label: "Volume", fmt: (r) => qty(r.volume) },
  avg_vol20: { key: "avg_vol20", label: "Avg vol 20d", title: "Mean volume of the 20 sessions before, adjusted for splits and bonuses", fmt: (r) => qty(r.avg_vol20), tone: () => "var(--muted)" },
  avg_vol50: { key: "avg_vol50", label: "Avg vol 50d", title: "Mean volume of the 50 sessions before, adjusted for splits and bonuses", fmt: (r) => qty(r.avg_vol50) },
  rvol: { key: "rvol", label: "RVOL", title: "Volume ÷ 20-session average volume", fmt: (r) => <b style={{ fontWeight: r.rvol != null && r.rvol >= 2 ? 700 : 600 }}>{x(r.rvol)}</b>, tone: (r) => (r.rvol != null && r.rvol >= 2 ? GOLD : undefined) },
  vol_trend: { key: "vol_trend", label: "Vol trend", title: "Mean volume of the last 5 sessions ÷ the 20-session average. Above 1: participation rising",
    fmt: (r) => x(r.vol_trend), tone: (r) => (r.vol_trend == null ? undefined : r.vol_trend >= 1.2 ? UP : r.vol_trend < 0.8 ? DOWN : undefined) },
  pv: { key: "vol_trend", id: "pv", nosort: true, label: "Price · volume", title: "Price against the previous close, volume by its 5-day trend", fmt: (r) => priceVolume(r)?.label ?? "—", tone: (r) => priceVolume(r)?.tone,
    csv: (r) => priceVolume(r)?.label ?? "" },
  turnover_cr: { key: "turnover_cr", label: "Turnover ₹ cr", title: "Traded value, NSE", fmt: (r) => cr(r.turnover_cr) },
  avg_turnover20_cr: { key: "avg_turnover20_cr", label: "Avg turnover 20d", title: "Mean traded value of the 20 sessions before, ₹ cr", fmt: (r) => cr(r.avg_turnover20_cr) },
  rsi: { key: "rsi", label: "RSI 14", title: "Wilder's RSI on adjusted closes", fmt: (r) => plain(r.rsi, 1), tone: (r) => (r.rsi != null && (r.rsi >= 70 || r.rsi <= 30) ? GOLD : undefined) },
  deliv_pct: { key: "deliv_pct", label: "Delivery %", title: "Share of traded quantity taken for delivery, NSE", fmt: (r) => (r.deliv_pct == null ? "—" : `${r.deliv_pct.toFixed(1)}%`) },
  deliv_qty: { key: "deliv_qty", label: "Delivery qty", fmt: (r) => qty(r.deliv_qty) },
  deliv_change_pp: { key: "deliv_change_pp", label: "Δ delivery", title: "Delivery % minus the previous session's, percentage points",
    fmt: (r) => (r.deliv_change_pp == null ? "—" : `${r.deliv_change_pp > 0 ? "+" : ""}${r.deliv_change_pp.toFixed(1)} pp`), tone: (r) => signTone(r.deliv_change_pp) },
  volume_change_pct: { key: "volume_change_pct", label: "Vol chg", title: "Volume against the previous session", fmt: (r) => pct(r.volume_change_pct, 0), tone: (r) => signTone(r.volume_change_pct) },
  high: { key: "high", label: "High", fmt: (r) => plain(r.high) },
  low: { key: "low", label: "Low", fmt: (r) => plain(r.low) },
  clv: { key: "clv", label: "CLV", title: "Close location: +1 closed at the day's high, −1 at the low, blank when high = low",
    fmt: (r) => (r.clv == null ? "—" : `${r.clv > 0 ? "+" : ""}${r.clv.toFixed(2)}`), tone: (r) => (r.clv == null ? undefined : r.clv >= 0.6 ? UP : r.clv <= -0.6 ? DOWN : undefined) },
  from_high20_pct: { key: "from_high20_pct", label: "vs 20d high", title: "Close against the highest high of the 20 sessions before; above 0 is a breakout",
    fmt: (r) => pct(r.from_high20_pct), tone: (r) => (r.from_high20_pct != null && r.from_high20_pct > 0 ? UP : undefined) },
  range10_pct: { key: "range10_pct", label: "10d range", title: "(Highest high − lowest low of the last 10 sessions) ÷ close. Small means tight", fmt: (r) => (r.range10_pct == null ? "—" : `${r.range10_pct.toFixed(1)}%`) },
  // the close within the day's own range, drawn beside its number; a day without a range has neither
  clv_bar: { key: "clv", label: "CLV", title: "Close location: +1 closed at the day's high, −1 at the low, blank when high = low",
    fmt: (r) => (r.clv == null ? "—" : <span className="da-clv"><i aria-hidden><b style={{ left: `${((r.clv + 1) / 2) * 100}%` }} /></i>{r.clv > 0 ? "+" : ""}{r.clv.toFixed(2)}</span>), tone: (r) => (r.clv == null ? undefined : r.clv >= 0.6 ? UP : r.clv <= -0.6 ? DOWN : undefined) },
  mark52: { key: "new_high52", id: "mark52", nosort: true, page: true, left: true, label: "52-week mark", title: "Whether the session itself set a new 52-week high or low. Being near one is not the same as setting one",
    fmt: (r) => (r.new_high52 && r.new_low52 ? "New high and new low" : r.new_high52 ? "New high" : r.new_low52 ? "New low" : <span className="mut">No new mark</span>), tone: (r) => (r.new_high52 ? UP : r.new_low52 ? DOWN : undefined) },
  high52: { key: "high52", label: "52w high", fmt: (r) => plain(r.high52) },
  low52: { key: "low52", label: "52w low", fmt: (r) => plain(r.low52) },
  from_high52_pct: { key: "from_high52_pct", label: "From 52w high", fmt: (r) => pct(r.from_high52_pct), tone: (r) => (r.from_high52_pct != null && r.from_high52_pct >= -1 ? UP : undefined) },
  from_low52_pct: { key: "from_low52_pct", label: "Above 52w low", fmt: (r) => pct(r.from_low52_pct) },
  low52_sessions_ago: { key: "low52_sessions_ago", label: "Low set", title: "Sessions since the 52-week low", fmt: (r) => (r.low52_sessions_ago == null ? "—" : `${r.low52_sessions_ago}s ago`) },
  hist_high: { key: "hist_high", label: "Stored high", title: "Highest high in the app's price store (since the date shown). Not an all-time high", fmt: (r) => plain(r.hist_high) },
  from_hist_high_pct: { key: "from_hist_high_pct", label: "From stored high", fmt: (r) => pct(r.from_hist_high_pct), tone: (r) => (r.from_hist_high_pct != null && r.from_hist_high_pct >= -1 ? UP : undefined) },
  wk_change: { key: "wk_change", label: "5-session chg", fmt: (r) => pct(r.wk_change), tone: (r) => signTone(r.wk_change) },
  wk_rvol: { key: "wk_rvol", label: "5-session RVOL", title: "Volume of the last 5 sessions ÷ the mean of the 4 blocks of 5 before", fmt: (r) => x(r.wk_rvol), tone: (r) => (r.wk_rvol != null && r.wk_rvol >= 2 ? GOLD : undefined) },
  wk_clv: { key: "wk_clv", label: "5-session CLV", fmt: (r) => (r.wk_clv == null ? "—" : r.wk_clv.toFixed(2)) },
  mo_change: { key: "mo_change", label: "21-session chg", fmt: (r) => pct(r.mo_change), tone: (r) => signTone(r.mo_change) },
  mo_rvol: { key: "mo_rvol", label: "21-session RVOL", title: "Volume of the last 21 sessions ÷ the mean of the 3 blocks of 21 before", fmt: (r) => x(r.mo_rvol), tone: (r) => (r.mo_rvol != null && r.mo_rvol >= 2 ? GOLD : undefined) },
  mo_clv: { key: "mo_clv", label: "21-session CLV", fmt: (r) => (r.mo_clv == null ? "—" : r.mo_clv.toFixed(2)) },
  // phase 3
  acc_score: { key: "acc_score", label: "Accum. score", title: "How many accumulation signs a consolidating share shows, 0–100. Not a forecast; untested against later returns",
    fmt: (r) => plain(r.acc_score, 0), tone: (r) => (r.acc_score == null ? undefined : r.acc_score >= 70 ? UP : r.acc_score >= 50 ? GOLD : undefined) },
  signs: { key: "acc_score", id: "signs", nosort: true, label: "Signs", title: "Signs present of those with data. Click the row for the list",
    fmt: (r) => (r.acc_reasons ? `${r.acc_reasons.filter(([m]) => m).length} of ${r.acc_reasons.filter(([m]) => m !== null).length}` : "—"),
    csv: (r) => (r.acc_reasons ? r.acc_reasons.filter(([m]) => m).map(([, t]) => t).join("; ") : "") },
  range20_pct: { key: "range20_pct", label: "20d range", title: "(Highest high − lowest low of the last 20 sessions) ÷ close", fmt: (r) => (r.range20_pct == null ? "—" : `${r.range20_pct.toFixed(1)}%`) },
  ret5: { key: "ret5", label: "5d chg", fmt: (r) => pct(r.ret5), tone: (r) => signTone(r.ret5) },
  ret20: { key: "ret20", label: "20d chg", fmt: (r) => pct(r.ret20), tone: (r) => signTone(r.ret20) },
  updown_vol: { key: "updown_vol", label: "Up/down vol", title: "Volume on up days ÷ volume on down days, last 20 sessions", fmt: (r) => x(r.updown_vol),
    tone: (r) => (r.updown_vol == null ? undefined : r.updown_vol >= 1.3 ? UP : r.updown_vol < 0.8 ? DOWN : undefined) },
  obv_days: { key: "obv_days", label: "OBV 20d", title: "Change in On-Balance Volume over 20 sessions, in days of average volume",
    fmt: (r) => (r.obv_days == null ? "—" : `${r.obv_days > 0 ? "+" : ""}${r.obv_days.toFixed(1)}d`), tone: (r) => signTone(r.obv_days) },
  adl_days: { key: "adl_days", label: "A/D 20d", title: "Change in the accumulation/distribution line (Σ CLV × volume) over 20 sessions, in days of average volume",
    fmt: (r) => (r.adl_days == null ? "—" : `${r.adl_days > 0 ? "+" : ""}${r.adl_days.toFixed(1)}d`), tone: (r) => signTone(r.adl_days) },
  deliv_trend_pp: { key: "deliv_trend_pp", label: "Delivery trend", title: "Mean delivery % of the last 10 sessions − the 40 before, percentage points",
    fmt: (r) => (r.deliv_trend_pp == null ? "—" : `${r.deliv_trend_pp > 0 ? "+" : ""}${r.deliv_trend_pp.toFixed(1)} pp`), tone: (r) => signTone(r.deliv_trend_pp) },
  deliv_qty_ratio: { key: "deliv_qty_ratio", label: "Delivery qty trend", title: "Mean delivery quantity of the last 10 sessions ÷ the 40 before", fmt: (r) => x(r.deliv_qty_ratio),
    tone: (r) => (r.deliv_qty_ratio != null && r.deliv_qty_ratio >= 1.5 ? UP : undefined) },
  deliv_vs_usual_pp: { key: "deliv_vs_usual_pp", label: "Delivery vs usual", title: "Today's delivery % − its mean of the 60 sessions before (standard deviations in the tooltip)",
    fmt: (r) => (r.deliv_vs_usual_pp == null ? "—" : `${r.deliv_vs_usual_pp > 0 ? "+" : ""}${r.deliv_vs_usual_pp.toFixed(1)} pp${r.deliv_z != null ? ` (${r.deliv_z.toFixed(1)}σ)` : ""}`),
    tone: (r) => signTone(r.deliv_vs_usual_pp) },
  atr_ratio: { key: "atr_ratio", label: "ATR now/20d ago", title: "ATR 14 now ÷ ATR 14 twenty sessions ago. Below 1: daily swings narrowing", fmt: (r) => x(r.atr_ratio),
    tone: (r) => (r.atr_ratio != null && r.atr_ratio <= 0.8 ? UP : undefined) },
  dryup: { key: "dryup", label: "Vol 5d/50d", title: "Mean volume of the last 5 sessions ÷ the 50-session average. Low: volume drying up", fmt: (r) => x(r.dryup),
    tone: (r) => (r.dryup != null && r.dryup <= 0.6 ? GOLD : undefined) },
};
