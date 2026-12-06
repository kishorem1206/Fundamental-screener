// Phase 2 of the Daily Market Intelligence page: unusual volume, price and volume expansion, new
// highs and lows, and closing strength. Each is a set of conditions over the session table, ranked by
// MoverTable; every threshold is shown on screen.
import { useMemo, useState, type ReactNode } from "react";
import MoverTable, { type Col } from "./MoverTable";
import { C, priceVolume } from "./columns";
import type { DailyRow, Research, SectorIndex } from "./types";

const DIM = "var(--text-dim)";
const field = { background: "var(--bg-input, var(--glass))", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" };
type Props = { rows: DailyRow[]; onWatch: (r: DailyRow) => void };

function Chips<T extends string | number>({ value, options, onChange }: { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return <>{options.map(([v, label]) => <button key={String(v)} className="stage-pill" aria-pressed={value === v} onClick={() => onChange(v)}>{label}</button>)}</>;
}
function Num({ label, value, onChange, step = "0.1", title }: { label: string; value: number; onChange: (v: number) => void; step?: string; title?: string }) {
  return (
    <label className="flex items-center gap-1.5" style={{ color: DIM }} title={title}>{label}
      <input type="number" step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className="rounded-md px-2 py-1 w-16" style={field} /></label>
  );
}
const Bar = ({ children }: { children: ReactNode }) => <div className="flex flex-wrap items-center gap-2 text-xs">{children}</div>;

// ── 5. Unusual volume ───────────────────────────────────────────────────────
const PV: [string, string][] = [["any", "Any"], ["up-up", "Price ↑ · volume ↑"], ["down-up", "Price ↓ · volume ↑"], ["up-down", "Price ↑ · volume ↓"], ["down-down", "Price ↓ · volume ↓"]];

export function UnusualVolume({ rows, onWatch }: Props) {
  const [min, setMin] = useState(2);
  const [pv, setPv] = useState("any");
  const [tight, setTight] = useState(false);
  const [nearHigh, setNearHigh] = useState(false);
  const filter = (r: DailyRow) => (min === 0 || (r.rvol ?? 0) > min)
    && (pv === "any" || (() => { const q = priceVolume(r); return !!q && `${(r.change_pct ?? 0) > 0 ? "up" : "down"}-${(r.vol_trend ?? 0) >= 1 ? "up" : "down"}` === pv; })())
    && (!tight || (r.range10_pct != null && r.range10_pct <= 8)) && (!nearHigh || (r.from_high20_pct != null && r.from_high20_pct >= -3 && r.from_high20_pct <= 0));
  return (
    <div className="space-y-3">
      <Bar>
        <span style={{ color: DIM }}>RVOL above</span>
        <Chips value={min} options={[[0, "Any"], [1.5, "1.5x"], [2, "2x"], [3, "3x"], [5, "5x"]]} onChange={setMin} />
        <span className="ml-3" style={{ color: DIM }}>Price · volume</span>
        <Chips value={pv} options={PV} onChange={setPv} />
      </Bar>
      <Bar>
        <button className="stage-pill" aria-pressed={tight} onClick={() => setTight(!tight)} title="Highest high to lowest low of the last 10 sessions within 8% of the close">Price consolidating (10-day range ≤ 8%)</button>
        <button className="stage-pill" aria-pressed={nearHigh} onClick={() => setNearHigh(!nearHigh)} title="Close within 3% below the highest high of the 20 sessions before">Near resistance (within 3% of the 20-day high)</button>
      </Bar>
      <MoverTable key={`uv-${min}-${pv}-${tight}-${nearHigh}`} title="Unusual volume" rank="rvol" filter={filter} onWatch={onWatch}
        note="RVOL = today's volume ÷ the mean of the 20 sessions before (split-adjusted). Volume ↑ / ↓ is the 5-session mean against that average. A high-volume stock is not accumulation by itself: check the close, delivery and where the price sits."
        cols={[C.close, C.change_pct, C.volume, C.avg_vol20, C.avg_vol50, C.rvol, C.vol_trend, C.pv, C.turnover_cr, C.rsi, C.deliv_pct]} rows={rows} />
    </div>
  );
}

// ── 6. Price and volume expansion ───────────────────────────────────────────
type Frame = "1D" | "1W" | "1M";
const FRAME: Record<Frame, { change: keyof DailyRow; rvol: keyof DailyRow; clv: keyof DailyRow; label: string }> = {
  "1D": { change: "change_pct", rvol: "rvol", clv: "clv", label: "the session" },
  "1W": { change: "wk_change", rvol: "wk_rvol", clv: "wk_clv", label: "the last 5 sessions" },
  "1M": { change: "mo_change", rvol: "mo_rvol", clv: "mo_clv", label: "the last 21 sessions" },
};

export function Expansion({ rows, onWatch }: Props) {
  const [frame, setFrame] = useState<Frame>("1D");
  const [minChange, setMinChange] = useState(3);
  const [minRvol, setMinRvol] = useState(1.5);
  const [minClv, setMinClv] = useState(0.5);
  const [rsi, setRsi] = useState(false);
  const [breakout, setBreakout] = useState(false);
  const f = FRAME[frame];
  const v = (r: DailyRow, k: keyof DailyRow) => r[k] as number | null;
  const filter = (r: DailyRow) => (v(r, f.change) ?? -Infinity) >= minChange && (v(r, f.rvol) ?? 0) >= Math.max(minRvol, 1.0001)
    && (v(r, f.clv) ?? -Infinity) >= minClv && (!rsi || (r.rsi != null && r.rsi >= 50 && r.rsi <= 80)) && (!breakout || r.breakout20 === true);
  const cols = frame === "1D" ? [C.close, C.change_pct, C.rvol, C.clv, C.volume, C.avg_vol20, C.from_high20_pct, C.rsi, C.turnover_cr, C.deliv_pct]
    : frame === "1W" ? [C.close, C.wk_change, C.wk_rvol, C.wk_clv, C.change_pct, C.rvol, C.from_high20_pct, C.rsi, C.deliv_pct]
      : [C.close, C.mo_change, C.mo_rvol, C.mo_clv, C.wk_change, C.from_high20_pct, C.rsi, C.deliv_pct];
  return (
    <div className="space-y-3">
      <Bar>
        <Chips value={frame} options={[["1D", "Daily"], ["1W", "Weekly (5 sessions)"], ["1M", "Monthly (21 sessions)"]]} onChange={setFrame} />
        <Num label="Change ≥ %" value={minChange} onChange={setMinChange} step="0.5" />
        <Num label="RVOL ≥" value={minRvol} onChange={setMinRvol} title="Always above 1: volume higher than its average" />
        <Num label="CLV ≥" value={minClv} onChange={setMinClv} title="Closing strength: 0.5 is the upper quarter of the range" />
        <button className="stage-pill" aria-pressed={rsi} onClick={() => setRsi(!rsi)} title="RSI 14 between 50 and 80: momentum without being stretched">RSI 50–80</button>
        <button className="stage-pill" aria-pressed={breakout} onClick={() => setBreakout(!breakout)} title="Close above the highest high of the 20 sessions before">Above 20-day high</button>
      </Bar>
      <MoverTable key={`ex-${frame}`} title={`Price and volume expansion · ${frame === "1D" ? "daily" : frame === "1W" ? "weekly" : "monthly"}`} rank={f.change} filter={filter} onWatch={onWatch}
        note={`Over ${f.label}: price up at least ${minChange}%, volume above its average (RVOL ≥ ${Math.max(minRvol, 1)}), closing in the upper part of the range (CLV ≥ ${minClv})${rsi ? ", RSI 50–80" : ""}${breakout ? ", closing above the 20-day high" : ""}. Weekly and monthly use rolling blocks of completed sessions.`}
        cols={cols} rows={rows} />
    </div>
  );
}

// ── 8. New highs and lows ───────────────────────────────────────────────────
const HL: { id: string; label: string; rank: keyof DailyRow; desc: boolean; filter: (r: DailyRow) => boolean; note: string }[] = [
  { id: "nh", label: "New 52-week highs", rank: "change_pct", desc: true, filter: (r) => r.new_high52 === true, note: "The session's high above the highest of the 251 sessions before (at least 200 traded), Market Structure's rule." },
  { id: "nl", label: "New 52-week lows", rank: "change_pct", desc: false, filter: (r) => r.new_low52 === true, note: "The session's low below the lowest of the 251 sessions before (at least 200 traded)." },
  { id: "w1", label: "Within 1% of 52w high", rank: "from_high52_pct", desc: true, filter: (r) => r.from_high52_pct != null && r.from_high52_pct >= -1, note: "Close within 1% of the 52-week high (the session's own high included)." },
  { id: "w3", label: "Within 3%", rank: "from_high52_pct", desc: true, filter: (r) => r.from_high52_pct != null && r.from_high52_pct >= -3, note: "Close within 3% of the 52-week high." },
  { id: "w5", label: "Within 5%", rank: "from_high52_pct", desc: true, filter: (r) => r.from_high52_pct != null && r.from_high52_pct >= -5, note: "Close within 5% of the 52-week high." },
  { id: "rec", label: "Recovering from 52w lows", rank: "from_low52_pct", desc: true,
    filter: (r) => r.low52_sessions_ago != null && r.low52_sessions_ago <= 60 && r.low52_sessions_ago >= 3 && (r.from_low52_pct ?? 0) >= 15,
    note: "52-week low set 3 to 60 sessions ago, and the close now at least 15% above it." },
  { id: "hist", label: "Near stored-history high", rank: "from_hist_high_pct", desc: true, filter: (r) => r.from_hist_high_pct != null && r.from_hist_high_pct >= -5,
    note: "Within 5% of the highest high in the app's price store, which starts in Sep 2023. Not an all-time high: older prices are not stored." },
];

export function HighsLows({ rows, onWatch }: Props) {
  const [id, setId] = useState("nh");
  const t = HL.find((h) => h.id === id)!;
  return (
    <div className="space-y-3">
      <Bar><Chips value={id} options={HL.map((h) => [h.id, h.label] as [string, string])} onChange={setId} /></Bar>
      <MoverTable key={id} title={t.label} rank={t.rank} desc={t.desc} filter={t.filter} note={t.note} onWatch={onWatch} rows={rows}
        cols={id === "hist" ? [C.close, C.change_pct, C.hist_high, C.from_hist_high_pct, C.high52, C.from_high52_pct, C.rvol, C.rsi]
          : [C.close, C.change_pct, C.high52, C.from_high52_pct, C.low52, C.from_low52_pct, C.low52_sessions_ago, C.rvol, C.rsi, C.deliv_pct]} />
    </div>
  );
}

// ── 9. Strong and weak closes ───────────────────────────────────────────────
const CL: { id: string; label: string; rank: keyof DailyRow; desc: boolean; filter: (r: DailyRow) => boolean; note: string }[] = [
  { id: "high", label: "Closing near the high", rank: "clv", desc: true, filter: (r) => (r.clv ?? -2) >= 0.8, note: "CLV 0.8 or more: closed in the top tenth of the day's range." },
  { id: "low", label: "Closing near the low", rank: "clv", desc: false, filter: (r) => r.clv != null && r.clv <= -0.8, note: "CLV −0.8 or less: closed in the bottom tenth of the day's range." },
  { id: "vs", label: "High volume · strong close", rank: "rvol", desc: true, filter: (r) => (r.rvol ?? 0) >= 1.5 && (r.clv ?? -2) >= 0.6, note: "RVOL 1.5x or more and CLV 0.6 or more: heavy trading that ended near the high." },
  { id: "vw", label: "High volume · weak close", rank: "rvol", desc: true, filter: (r) => (r.rvol ?? 0) >= 1.5 && r.clv != null && r.clv <= -0.6, note: "RVOL 1.5x or more and CLV −0.6 or less: heavy trading that ended near the low." },
];

export function Closing({ rows, onWatch }: Props) {
  const [id, setId] = useState("vs");
  const t = CL.find((c) => c.id === id)!;
  return (
    <div className="space-y-3">
      <Bar><Chips value={id} options={CL.map((c) => [c.id, c.label] as [string, string])} onChange={setId} /></Bar>
      <MoverTable key={id} title={t.label} rank={t.rank} desc={t.desc} filter={t.filter} onWatch={onWatch} rows={rows}
        note={`${t.note} CLV = ((close − low) − (high − close)) ÷ (high − low); a session with no range (high = low) has none and is left out.`}
        cols={[C.close, C.change_pct, C.high, C.low, C.clv, C.rvol, C.volume, C.turnover_cr, C.deliv_pct]} />
    </div>
  );
}

// ── 11. Accumulation ────────────────────────────────────────────────────────
function Signs({ r }: { r: DailyRow }) {
  if (!r.acc_reasons) return <div className="text-xs" style={{ color: DIM }}>Not consolidating (a 20-session range above 15%, a one-way move of more than 60% of the range, or a 20-session move outside −8% to +15%), so no accumulation reading.</div>;
  return (
    <div className="text-xs space-y-1">
      <div style={{ color: "var(--text-secondary)" }}>Score <b style={{ color: "var(--text-primary)" }}>{r.acc_score?.toFixed(0)}</b> from the signs below. It counts signs present; it is not a forecast.</div>
      {r.acc_reasons.map(([met, text], i) => (
        <div key={i} className="flex gap-2"><span style={{ color: met === null ? DIM : met ? "var(--accent-green)" : "var(--accent-red)" }}>{met === null ? "·" : met ? "✓" : "✗"}</span>
          <span style={{ color: met ? "var(--text-primary)" : DIM }}>{text}</span></div>))}
    </div>
  );
}

const ACC: { id: string; label: string; rank: keyof DailyRow; desc: boolean; filter: (r: DailyRow, min: number) => boolean; note: string }[] = [
  { id: "score", label: "Early accumulation", rank: "acc_score", desc: true, filter: (r, min) => (r.acc_score ?? -1) >= min,
    note: "Consolidating shares (20-session range ≤ 15%, the net move no more than 60% of that range, 20-session move between −8% and +15%) ranked by how many accumulation signs they show: up-day volume over down-day, OBV and A/D rising, up-day volume rising and down-day falling, delivery rising, holding support, swings narrowing. Click a row for the list. ETFs are left out." },
  { id: "obv", label: "OBV rising · price flat", rank: "obv_days", desc: true, filter: (r) => (r.obv_days ?? 0) >= 3 && r.ret20 != null && Math.abs(r.ret20) <= 5 && !r.etf,
    note: "On-Balance Volume up by at least 3 days of average volume over 20 sessions while the price moved less than 5%: volume is leaning to the up days." },
  { id: "adl", label: "A/D rising", rank: "adl_days", desc: true, filter: (r) => (r.adl_days ?? 0) >= 2 && r.consolidating === true && !r.etf,
    note: "Accumulation/distribution (Σ CLV × volume) up by at least 2 days of average volume over 20 sessions, in a consolidating share: closes have been sitting in the upper part of the day's range on volume." },
  { id: "dry", label: "Volume dry-up", rank: "dryup", desc: false, filter: (r) => r.dryup != null && r.dryup <= 0.6 && (r.range20_pct ?? 99) <= 12 && r.above_sma50 === true && !r.etf,
    note: "Volume of the last 5 sessions at 60% or less of the 50-session average, in a tight range (≤ 12%) above the 50-session average: sellers quiet in a base." },
  { id: "contract", label: "Range contraction", rank: "atr_ratio", desc: false, filter: (r) => r.atr_ratio != null && r.atr_ratio <= 0.75 && (r.range20_pct ?? 99) <= 15 && !r.etf,
    note: "ATR 14 at 75% or less of its level 20 sessions ago, with a 20-session range of 15% or less: daily swings narrowing. For the detailed pattern, use the Trendline Pressure page's VCP reading." },
];

export function Accumulation({ rows, onWatch }: Props) {
  const [id, setId] = useState("score");
  const [min, setMin] = useState(60);
  const t = ACC.find((a) => a.id === id)!;
  return (
    <div className="space-y-3">
      <Bar>
        <Chips value={id} options={ACC.map((a) => [a.id, a.label] as [string, string])} onChange={setId} />
        {id === "score" && <><span className="ml-3" style={{ color: DIM }}>Score at least</span><Chips value={min} options={[[0, "Any"], [50, "50"], [60, "60"], [70, "70"], [80, "80"]]} onChange={setMin} /></>}
      </Bar>
      <MoverTable key={`${id}-${min}`} title={t.label} rank={t.rank} desc={t.desc} filter={(r) => t.filter(r, min)} note={t.note} onWatch={onWatch} rows={rows} detail={(r) => <Signs r={r} />}
        cols={[C.close, C.change_pct, C.acc_score, C.signs, C.range20_pct, C.ret20, C.updown_vol, C.obv_days, C.adl_days, C.deliv_trend_pp, C.atr_ratio, C.dryup]} />
    </div>
  );
}

// ── 7. Delivery activity ────────────────────────────────────────────────────
const DEL: { id: string; label: string; rank: keyof DailyRow; filter: (r: DailyRow) => boolean; note: string }[] = [
  { id: "pct", label: "Delivery % rising", rank: "deliv_trend_pp", filter: (r) => (r.deliv_trend_pp ?? 0) >= 5, note: "Mean delivery % of the last 10 sessions at least 5 points above the 40 before." },
  { id: "qty", label: "Delivery qty rising", rank: "deliv_qty_ratio", filter: (r) => (r.deliv_qty_ratio ?? 0) >= 1.5, note: "Mean delivery quantity of the last 10 sessions at least 1.5x the 40 before (split-adjusted)." },
  { id: "up", label: "Price ↑ · delivery ↑", rank: "deliv_trend_pp", filter: (r) => (r.ret5 ?? 0) > 0 && (r.deliv_trend_pp ?? 0) >= 3, note: "Up over the last 5 sessions with delivery % up at least 3 points." },
  { id: "flat", label: "Consolidating · delivery ↑", rank: "deliv_trend_pp", filter: (r) => (r.range10_pct ?? 99) <= 8 && (r.deliv_trend_pp ?? 0) >= 3, note: "10-session range of 8% or less with delivery % up at least 3 points." },
  { id: "down", label: "Price ↓ · delivery ↑", rank: "deliv_trend_pp", filter: (r) => (r.ret5 ?? 0) < 0 && (r.deliv_trend_pp ?? 0) >= 3, note: "Down over the last 5 sessions with delivery % up at least 3 points: shares changing hands for delivery into weakness." },
  { id: "unusual", label: "Unusually high delivery today", rank: "deliv_vs_usual_pp", filter: (r) => (r.deliv_vs_usual_pp ?? 0) >= 10 && (r.deliv_z ?? 0) >= 2,
    note: "Today's delivery % at least 10 points and 2 standard deviations above its mean of the 60 sessions before." },
];

export function Delivery({ rows, onWatch }: Props) {
  const [id, setId] = useState("pct");
  const t = DEL.find((d) => d.id === id)!;
  return (
    <div className="space-y-3">
      <Bar><Chips value={id} options={DEL.map((d) => [d.id, d.label] as [string, string])} onChange={setId} /></Bar>
      <MoverTable key={id} title={t.label} rank={t.rank} filter={(r) => !r.etf && t.filter(r)} onWatch={onWatch} rows={rows}
        note={`${t.note} From NSE's delivery figures. Delivery is not evidence of institutional buying: NSE does not say who took the shares. ETFs are left out.`}
        cols={[C.close, C.change_pct, C.ret5, C.deliv_pct, C.deliv_trend_pp, C.deliv_qty_ratio, C.deliv_vs_usual_pp, C.deliv_qty, C.range10_pct, C.volume]} />
    </div>
  );
}

// ── Phase 4. Research shortlist: daily discoveries checked against the other engines ──
// Each check reads one engine's own stored number; nothing is blended into a score.
const TL_NEAR = new Set(["PRE_BREAKOUT", "DEVELOPING"]);
const words = (s: string | null | undefined) => (s ? s.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) : "—");
// Trendline Pressure's distance: positive = the line is above the price (price below it), negative = price above it
const lineGap = (d: number | null | undefined) => (d == null ? "" : d >= 0 ? `, ${d.toFixed(1)}% below the line` : `, ${(-d).toFixed(1)}% above the line`);
type Check = { id: string; label: string; source: string; test: (r: DailyRow) => boolean | null; say: (r: DailyRow) => string };
export const CHECKS: Check[] = [
  { id: "fund", label: "Strong fundamentals", source: "Combined Score", test: (r) => (r.quality == null ? null : r.quality >= 70),
    say: (r) => `Quality ${r.quality ?? "—"} (70 or more)${r.fw_class ? ` · ${r.fw_class}` : ""}` },
  { id: "sector", label: "Sector leading or improving", source: "Market Structure", test: (r) => (r.sector_quadrant == null ? null : r.sector_quadrant === "LEADING" || r.sector_quadrant === "IMPROVING"),
    say: (r) => `${r.sector_index ?? "No sector index"}: ${words(r.sector_quadrant)}${r.sector_rank ? `, rank ${r.sector_rank}` : ""}` },
  { id: "rs", label: "Beats Nifty 500", source: "this page", test: (r) => (r.rs20 == null ? null : r.rs20 > 0),
    say: (r) => `20-session return ${r.rs20 == null ? "—" : `${r.rs20 > 0 ? "+" : ""}${r.rs20.toFixed(1)} points`} against Nifty 500` },
  { id: "accum", label: "Accumulation", source: "this page", test: (r) => (r.acc_score == null ? (r.consolidating === false ? false : null) : r.acc_score >= 60),
    say: (r) => (r.acc_score == null ? "Not consolidating, so no accumulation reading" : `Accumulation score ${r.acc_score.toFixed(0)} (60 or more)`) },
  { id: "tight", label: "Tightening near resistance", source: "this page", test: (r) => (r.range20_pct == null || r.from_high20_pct == null ? null : r.range20_pct <= 12 && r.from_high20_pct >= -5 && r.from_high20_pct <= 0),
    say: (r) => `20-session range ${r.range20_pct?.toFixed(1) ?? "—"}% (12% or less); close ${r.from_high20_pct == null ? "—"
      : r.from_high20_pct > 0 ? `${r.from_high20_pct.toFixed(1)}% above the 20-day high (already through it)` : `${(-r.from_high20_pct).toFixed(1)}% below the 20-day high`} (needs 0–5% below)` },
  { id: "trend", label: "Approaching trendline breakout", source: "Trendline Pressure",
    test: (r) => (r.tl_d_status == null && r.tl_w_status == null ? null
      : [["d", r.tl_d_status, r.tl_d_distance], ["w", r.tl_w_status, r.tl_w_distance]].some(([, st, d]) => TL_NEAR.has(String(st)) && d != null && (d as number) >= 0 && (d as number) <= 3)),
    say: (r) => `Daily ${words(r.tl_d_status)}${lineGap(r.tl_d_distance)} · weekly ${words(r.tl_w_status)}${lineGap(r.tl_w_distance)} (needs pre-breakout or developing with the price 0–3% below the line)` },
  { id: "stage", label: "Stage 1 near breakout or early Stage 2", source: "Stage Screener",
    test: (r) => (r.stage == null ? null : (r.stage === 1 && r.stage_near_breakout === true) || r.sub_stage === "Early Stage 2" || r.sub_stage === "Established Stage 2"),
    say: (r) => (r.stage == null ? "No stage" : `${r.sub_stage || `Stage ${r.stage}`}${r.stage_weeks != null ? `, ${r.stage_weeks} weeks` : ""}${r.stage_near_breakout ? ", near breakout" : ""}`) },
];

const QUAD_TONE: Record<string, string> = { LEADING: "var(--accent-green)", IMPROVING: "var(--accent-gold-bright)", WEAKENING: "var(--accent-gold)", LAGGING: "var(--accent-red)" };
const RC: Record<string, Col> = {
  met: { key: "met", label: "Checks met", title: "Of the seven checks, how many this stock meets (of those with a reading). Click the row for each one",
    fmt: (r) => `${r.met ?? 0} of ${r.checks?.filter(([, ok]) => ok !== null).length ?? 0}` },
  quality: { key: "quality", label: "Quality", title: "Combined Score page's quality", fmt: (r) => (r.quality == null ? "—" : r.quality.toFixed(0)),
    tone: (r) => (r.quality == null ? undefined : r.quality >= 70 ? "var(--accent-green)" : undefined) },
  sector: { key: "sector_rank", id: "sq", label: "Sector rotation", nosort: true, title: "Sector index's quadrant on Market Structure", fmt: (r) => words(r.sector_quadrant),
    tone: (r) => QUAD_TONE[r.sector_quadrant ?? ""] },
  trend: { key: "tl_d_distance", id: "tl", label: "Trendline (D / W)", nosort: true, title: "Trendline Pressure status, daily and weekly",
    fmt: (r) => `${words(r.tl_d_status)} / ${words(r.tl_w_status)}` },
  stage: { key: "stage", label: "Stage", fmt: (r) => (r.stage == null ? "—" : r.sub_stage || `Stage ${r.stage}`) },
  rs20: { key: "rs20", label: "RS 20d", title: "20-session return minus Nifty 500's", fmt: (r) => (r.rs20 == null ? "—" : `${r.rs20 > 0 ? "+" : ""}${r.rs20.toFixed(1)}`),
    tone: (r) => (r.rs20 == null ? undefined : r.rs20 > 0 ? "var(--accent-green)" : "var(--accent-red)") },
};

function ChecksList({ r }: { r: DailyRow }) {
  return (
    <div className="text-xs space-y-1">
      <div style={{ color: "var(--text-secondary)" }}>Each check reads one engine's own stored number; nothing here is blended into a score.</div>
      {(r.checks ?? []).map(([label, ok, text]) => (
        <div key={label} className="flex gap-2">
          <span style={{ color: ok === null ? DIM : ok ? "var(--accent-green)" : "var(--accent-red)" }}>{ok === null ? "·" : ok ? "✓" : "✗"}</span>
          <span style={{ color: ok ? "var(--text-primary)" : DIM }}><b>{label}</b> · {text}</span>
        </div>))}
    </div>
  );
}

export function ResearchShortlist({ rows, research, onWatch, onOpen }: Props & { research: Research | null; onOpen?: (r: DailyRow) => void }) {
  const [need, setNeed] = useState<string[]>([]);
  const [min, setMin] = useState(4);
  const merged = useMemo(() => rows.filter((r) => r.stock_id && !r.etf).map((r) => {
    const x: DailyRow = { ...r, ...(research?.stocks[r.stock_id!] ?? {}) };
    const checks = CHECKS.map((c) => [c.label, c.test(x), c.say(x)] as [string, boolean | null, string]);
    return { ...x, checks, met: checks.filter(([, ok]) => ok).length };
  }).sort((a, b) => (b.acc_score ?? -1) - (a.acc_score ?? -1)), [rows, research]);   // ties in checks met: higher accumulation first
  if (!research) return <div className="card-rich h-40 animate-pulse" aria-busy="true" />;
  const filter = (r: DailyRow) => (r.met ?? 0) >= min && need.every((id) => CHECKS.find((c) => c.id === id)!.test(r) === true);
  return (
    <div className="space-y-3">
      <Bar>
        <span style={{ color: DIM }}>Meets at least</span>
        <Chips value={min} options={[[3, "3"], [4, "4"], [5, "5"], [6, "6"], [7, "all 7"]]} onChange={setMin} />
        <span className="ml-3" style={{ color: DIM }}>and must have</span>
        {CHECKS.map((c) => (
          <button key={c.id} className="stage-pill" aria-pressed={need.includes(c.id)} title={`From ${c.source}`}
                  onClick={() => setNeed(need.includes(c.id) ? need.filter((n) => n !== c.id) : [...need, c.id])}>{c.label}</button>))}
      </Bar>
      <MoverTable key={`rs-${min}-${need.join(",")}`} title="Research shortlist" rank="met" filter={filter} onWatch={onWatch} rows={merged} detail={(r) => (
        <div className="space-y-2"><ChecksList r={r} />
          {onOpen && <button onClick={() => onOpen(r)} className="text-xs underline" style={{ color: "var(--accent-gold-bright)" }}>Open this stock on every page</button>}</div>)}
        note={`Today's discoveries checked against the research engines: fundamentals (Combined Score), sector rotation (Market Structure), relative strength, accumulation and tightening (this page), trendline (Trendline Pressure) and stage (Stage Screener). Each engine keeps its own method; a stock is listed by how many checks it meets, then by the order shown. Engine readings as of ${new Date(research.computed_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}.`}
        cols={[C.close, C.change_pct, RC.met, RC.quality, RC.sector, RC.rs20, C.acc_score, C.range20_pct, C.from_high20_pct, RC.trend, RC.stage, C.rvol]} />
    </div>
  );
}

// ── 10. Sector rotation: the session's stocks by sector, with Market Structure's rotation class ──
type SectorRow = { sector: string; n: number; adv: number; dec: number; avg: number | null; ret5: number | null; ret20: number | null; rs: number | null;
  above20: number | null; above50: number | null; index: string | null; quadrant: string | null; rank: number | null };
const mean = (xs: (number | null | undefined)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
const share = (xs: (boolean | null | undefined)[]) => { const v = xs.filter((x) => x != null); return v.length ? (v.filter(Boolean).length / v.length) * 100 : null; };

export function SectorRotation({ rows, indices, research, onPick }: { rows: DailyRow[]; indices: Record<string, SectorIndex>; research: Research | null; onPick: (sector: string) => void }) {
  const [sort, setSort] = useState<{ key: keyof SectorRow; desc: boolean }>({ key: "rs", desc: true });
  const sectors = useMemo(() => {
    const by = new Map<string, DailyRow[]>();
    rows.forEach((r) => { if (r.sector && !r.etf) by.set(r.sector, [...(by.get(r.sector) ?? []), r]); });
    return [...by.entries()].map(([sector, list]): SectorRow => {
      // the sector's NSE index and its rotation class, as Market Structure reads it (most of its stocks map to one index)
      const idx = new Map<string, { n: number; q: string | null; rank: number | null }>();
      list.forEach((r) => { const x = r.stock_id ? research?.stocks[r.stock_id] : undefined; if (x?.sector_index) { const e = idx.get(x.sector_index) ?? { n: 0, q: x.sector_quadrant ?? null, rank: x.sector_rank ?? null }; e.n += 1; idx.set(x.sector_index, e); } });
      const top = [...idx.entries()].sort((a, b) => b[1].n - a[1].n)[0];
      // returns are the sector's official NSE index (benchmarks.NSE_SECTOR_INDEX), never an average of its stocks
      const ix = indices[sector];
      return { sector, n: list.length, adv: list.filter((r) => (r.change_pct ?? 0) > 0).length, dec: list.filter((r) => (r.change_pct ?? 0) < 0).length,
        avg: ix?.change_pct ?? null, ret5: ix?.ret5 ?? null, ret20: ix?.ret20 ?? null, rs: ix?.rs20 ?? null,
        above20: share(list.map((r) => r.above20)), above50: share(list.map((r) => r.above50)), index: ix?.index ?? top?.[0] ?? null,
        quadrant: top?.[1].q ?? null, rank: top?.[1].rank ?? null };
    });
  }, [rows, research, indices]);
  const sorted = [...sectors].sort((a, b) => {
    const x = a[sort.key], y = b[sort.key];
    if (x == null) return 1;
    if (y == null) return -1;
    const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
    return sort.desc ? -c : c;
  });
  const head = (key: keyof SectorRow, label: string, title?: string, left = false) => (
    <th title={title} onClick={() => setSort((s) => ({ key, desc: s.key === key ? !s.desc : true }))}
        className={`${left ? "text-left" : "text-right"} py-2 px-2 font-semibold cursor-pointer select-none whitespace-nowrap`}
        style={{ color: sort.key === key ? "var(--accent-gold-bright)" : DIM }}>{label}{sort.key === key ? (sort.desc ? " ↓" : " ↑") : ""}</th>);
  const p = (v: number | null, d = 2) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
  const tone = (v: number | null) => (v == null || v === 0 ? undefined : v > 0 ? "var(--accent-green)" : "var(--accent-red)");
  return (
    <div className="card-rich p-4">
      <div className="text-sm font-semibold mb-1" style={{ color: "var(--text-primary)" }}>Sector rotation</div>
      <div className="text-[11px] mb-3" style={{ color: DIM }}>
        Each sector's official NSE index: change, 5- and 20-session returns and relative strength against Nifty 500 (20-session return minus Nifty 500's); sectors with no
        NSE index show none. Advances, declines and the share above their 20- and 50-session averages count the sector's stocks (the filters above applied). The rotation class is Market Structure's reading of the sector's NSE index (its RS-ratio and momentum
        against Nifty 500), not recomputed here. Click a sector to filter the other sections.</div>
      {!research && <div className="text-[11px] mb-2" style={{ color: DIM }}>Loading Market Structure's rotation…</div>}
      <div className="overflow-auto max-h-[620px]" style={{ borderTop: "1px solid var(--border-subtle)" }}>
        <table className="w-full text-xs tabular-nums">
          <thead className="sticky top-0 z-10" style={{ background: "var(--bg-card)" }}>
            <tr>{head("sector", "Sector", undefined, true)}{head("n", "Stocks")}{head("adv", "Up")}{head("dec", "Down")}{head("avg", "Index today")}{head("ret5", "Index 5d")}
              {head("ret20", "Index 20d")}{head("rs", "RS vs Nifty 500", "The sector index's 20-session return minus Nifty 500's")}{head("above20", "Above 20d avg")}{head("above50", "Above 50d avg")}
              {head("rank", "Rotation (Market Structure)", "Quadrant and rank of the sector's NSE index", true)}</tr>
          </thead>
          <tbody>{sorted.map((s) => (
            <tr key={s.sector} className="cursor-pointer" onClick={() => onPick(s.sector)} style={{ borderTop: "1px solid var(--border-subtle)" }}>
              <td className="py-1.5 px-2 font-semibold" style={{ color: "var(--text-primary)" }}>{s.sector}</td>
              <td className="text-right px-2">{s.n}</td><td className="text-right px-2" style={{ color: "var(--accent-green)" }}>{s.adv}</td>
              <td className="text-right px-2" style={{ color: "var(--accent-red)" }}>{s.dec}</td>
              <td className="text-right px-2" style={{ color: tone(s.avg) }}>{p(s.avg)}</td><td className="text-right px-2" style={{ color: tone(s.ret5) }}>{p(s.ret5)}</td>
              <td className="text-right px-2" style={{ color: tone(s.ret20) }}>{p(s.ret20)}</td><td className="text-right px-2" style={{ color: tone(s.rs) }}>{s.rs == null ? "—" : `${s.rs > 0 ? "+" : ""}${s.rs.toFixed(1)} pts`}</td>
              <td className="text-right px-2">{s.above20 == null ? "—" : `${s.above20.toFixed(0)}%`}</td><td className="text-right px-2">{s.above50 == null ? "—" : `${s.above50.toFixed(0)}%`}</td>
              <td className="px-2" style={{ color: QUAD_TONE[s.quadrant ?? ""] ?? DIM }}>{s.quadrant ? `${words(s.quadrant)}${s.rank ? ` · #${s.rank}` : ""}` : "no NSE index"}
                {s.index && <span style={{ color: DIM }}> · {s.index}</span>}</td>
            </tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
