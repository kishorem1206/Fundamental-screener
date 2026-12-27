// Fundamentals (W13), in the Daylight layout of phase 13 (8 Dec 2026; mockup 17): Financials and Forecast, plus the
// Details panel. Statements from the app's Screener ledger (consolidated first); estimates and analyst consensus with
// their sources. Third-party views are labelled as such; the app itself never forecasts or recommends.
// Every summary figure (YoY, CAGR, margins, interest cover, the waterfall) is worked out in ./derive.ts.
import { useMemo, useState } from "react";
import { useExplain } from "../../../../insights/useExplain";
import { cagr, interestCover, waterfall, waterfallGap, yoy } from "./derive";
import { Box, Empty, Foot, Loading, Sect, Seg, Spark, Stat, ViewHead, Wide, inr, signed, ticks, tone, useView, useWidth, useX } from "./kit";
import { useKept } from "../../../../app/pageState";
import { SidePanel } from "../panels/SidePanel";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const fmt = (v: number | null | undefined, d = 2) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d }));
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const ptone = (v: number | null | undefined) => (v === null || v === undefined ? undefined : v >= 0 ? "var(--up-t)" : "var(--dn-t)");
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-03-31" → FY26; any other period end → "Sep 26". */
const fy = (p: string) => (p.endsWith("-03-31") ? `FY${String(Number(p.slice(0, 4)) % 100).padStart(2, "0")}` : `${MON[Number(p.slice(5, 7)) - 1]} ${p.slice(2, 4)}`);

type Line = { key: string; label: string; unit: string; values: (number | null)[] };
type Stmt = { periods: string[]; rows: Line[]; statement: string[] };
type Fin = { statements?: Record<string, Stmt>; not_available?: string[]; source?: string; error?: string };

/** The period `n` years before the newest, by date (the balance sheet's half-year head means it is not always index n). */
const yearsBack = (periods: string[], n: number) => {
  const want = `${Number(periods[0].slice(0, 4)) - n}${periods[0].slice(4)}`;
  return periods.indexOf(want);
};
const atYears = (l: Line, periods: string[], n: number) => { const j = yearsBack(periods, n); return j < 0 ? null : cagr([l.values[0], ...Array(n - 1).fill(null), l.values[j]], n); };
const yoyOf = (l: Line, periods: string[]) => { const j = yearsBack(periods, 1); return j < 0 ? null : yoy([l.values[0], l.values[j]], l.unit); };
const money = (v: number | null | undefined, unit: string) => (v == null ? "—" : unit === "₹ Cr" ? `₹${fmt(v, 0)} Cr` : unit === "₹" ? `₹${fmt(v, 2)}` : unit === "%" ? `${fmt(v, 1)}%` : unit === "days" ? `${fmt(v, 0)} days` : fmt(v));
const yoyText = (y: { v: number; pts: boolean } | null) => (y == null ? "—" : y.pts ? `${signed(y.v, 1, "")} pts` : signed(y.v));
const range = (l: Line) => { const v = l.values.filter((x): x is number => x != null); return v.length ? [Math.min(...v), Math.max(...v)] as const : null; };
const SHORT: Record<string, string> = { "Income statement": "Income statement", "Income statement (quarterly)": "Quarterly", "Balance sheet": "Balance sheet", "Cash flow": "Cash flow", "Statistics": "Statistics" };
/** The four headline lines of each statement (the first in the dark card) and its two charts. */
const KPIS: Record<string, string[]> = {
  "Income statement": ["pnl_sales", "pnl_operating_profit", "pnl_net_profit", "pnl_eps"],
  "Income statement (quarterly)": ["qtr_sales", "qtr_operating_profit", "qtr_net_profit", "qtr_eps"],
  "Balance sheet": ["total_assets", "reserves", "borrowings", "fixed_assets"],
  "Cash flow": ["cf_operating_cash_flow", "cf_free_cash_flow", "cf_investing_cash_flow", "cf_financing_cash_flow"],
  "Statistics": ["bs_ratio_roce_percent", "bs_ratio_cash_conversion_cycle", "bs_ratio_debtor_days", "bs_ratio_working_capital_days"],
};
const CHARTS: Record<string, [string, string | null, string][]> = {
  "Income statement": [["pnl_sales", "pnl_opm", "Revenue and operating margin"], ["pnl_net_profit", "pnl_eps", "Net profit and EPS"]],
  "Income statement (quarterly)": [["qtr_sales", "qtr_opm", "Revenue and operating margin, by quarter"], ["qtr_net_profit", "qtr_eps", "Net profit and EPS, by quarter"]],
  "Balance sheet": [["total_assets", null, "Total assets"], ["borrowings", null, "Borrowings"]],
  "Cash flow": [["cf_operating_cash_flow", null, "Cash from operations"], ["cf_free_cash_flow", null, "Free cash flow"]],
  "Statistics": [["bs_ratio_roce_percent", null, "ROCE"], ["bs_ratio_cash_conversion_cycle", null, "Cash conversion cycle"]],
};

function Kpi({ l, periods, hero, quarterly }: { l: Line; periods: string[]; hero?: boolean; quarterly?: boolean }) {
  const y = yoyOf(l, periods), money_ = l.unit === "₹ Cr" || l.unit === "₹", r = range(l);
  const c5 = money_ && !quarterly ? atYears(l, periods, 5) : null, c10 = money_ && !quarterly ? atYears(l, periods, 10) : null;
  const up = y == null ? null : y.v;
  return (
    <section className={`cv-box cv-kpi${hero ? " cv-hero" : ""}`} aria-label={`${l.label}, ${fy(periods[0])}`}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <span className="mut" style={{ fontSize: 11.5 }}>{l.label} · {fy(periods[0])}</span>
        {y && <span className={`cv-tag ${up! > 0 ? "up" : up! < 0 ? "dn" : ""}`}>{yoyText(y)} YoY</span>}
      </div>
      <div className="row"><span className="v">{money(l.values[0], l.unit)}</span><span className="sp"><Spark values={[...l.values].reverse()} w={72} h={26} color="var(--blue)" last="var(--blue)" /></span></div>
      <div className="cg">{money_ && !quarterly
        ? <><span className="nw">5-yr CAGR <b>{c5 == null ? "—" : `${c5.toFixed(1)}%`}</b></span> <span className="nw">10-yr CAGR <b>{c10 == null ? "—" : `${c10.toFixed(1)}%`}</b></span></>
        : r ? <>range <b>{money(r[0], l.unit)}</b> to <b>{money(r[1], l.unit)}</b> over {l.values.filter((v) => v != null).length} {quarterly ? "periods" : "years"}</> : null}</div>
    </section>
  );
}

const lakh = (v: number) => (Math.abs(v) >= 1e5 ? `${(v / 1e5).toFixed(1)}L` : Math.abs(v) >= 1e3 ? `${(v / 1e3).toFixed(0)}k` : `${v}`);
/** Bars for one line with an optional second line on its own right-hand scale; the newest period at full strength. */
function Combo({ periods, bars, line }: { periods: string[]; bars: Line; line: Line | null }) {
  const [ref, w] = useWidth<HTMLDivElement>(460);
  const P = [...periods].reverse(), B = [...bars.values].reverse(), Lv = line ? [...line.values].reverse() : [];
  const bv = B.filter((v): v is number => v != null);
  if (!bv.length) return <div ref={ref}><Empty>No figures</Empty></div>;
  const bLo = Math.min(0, ...bv), bHi = Math.max(0, ...bv) * 1.08 || 1, lv = Lv.filter((v): v is number => v != null);
  const lLo = lv.length ? Math.min(0, ...lv) : 0, lHi = lv.length ? Math.max(...lv) * 1.15 || 1 : 1;
  const H = 230, L = 42, R = line ? 40 : 12, top = 14, bot = H - 44, cw = (w - L - R) / P.length;
  const by = (v: number) => bot - ((v - bLo) / (bHi - bLo)) * (bot - top), ly = (v: number) => bot - ((v - lLo) / (lHi - lLo)) * (bot - top);
  const lineUnit = line?.unit === "%" ? "%" : line?.unit === "₹" ? "₹" : "";
  return (
    <div ref={ref}>
      <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={`${bars.label}${line ? ` and ${line.label}` : ""} by period`}>
        {ticks(bLo, bHi, 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={by(t)} y2={by(t)} stroke="var(--grid)" /><text x={L - 6} y={by(t) + 3} fontSize="9.5" fill="var(--muted)" textAnchor="end">{bars.unit === "₹ Cr" ? lakh(t) : t}</text></g>)}
        {line && ticks(lLo, lHi, 4).map((t) => <text key={t} x={w - R + 6} y={ly(t) + 3} fontSize="9.5" fill="var(--muted)">{lineUnit === "₹" ? `₹${t}` : `${t}${lineUnit}`}</text>)}
        {B.map((v, i) => v == null ? null : <rect key={i} x={L + i * cw + cw * 0.18} y={Math.min(by(v), by(0))} width={cw * 0.64} height={Math.max(1, Math.abs(by(v) - by(0)))} rx={3}
                                                  fill={v < 0 ? "var(--dn-bar)" : line?.unit === "₹" || !line ? "var(--blue)" : "var(--neutral)"} opacity={i === B.length - 1 ? 1 : 0.5}><title>{`${fy(P[i])}: ${money(v, bars.unit)}`}</title></rect>)}
        {line && <polyline fill="none" stroke="var(--text)" strokeWidth={1.6} points={Lv.map((v, i) => (v == null ? "" : `${(L + i * cw + cw / 2).toFixed(1)},${ly(v).toFixed(1)}`)).filter(Boolean).join(" ")} />}
        {line && Lv.map((v, i) => v == null ? null : <circle key={i} cx={L + i * cw + cw / 2} cy={ly(v)} r={3} fill="var(--card)" stroke="var(--text)" strokeWidth={1.5}><title>{`${fy(P[i])}: ${money(v, line.unit)}`}</title></circle>)}
        {P.map((p, i) => <text key={p} x={L + i * cw + cw / 2} y={bot + 16} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{p.endsWith("-03-31") ? p.slice(2, 4) : fy(p).replace(" ", " ")}</text>)}
      </svg>
      <div style={{ display: "flex", gap: 18, justifyContent: "center", fontSize: 11, fontWeight: 400 }} className="mut cv-legend">
        <span><i style={{ display: "inline-block", width: 9, height: 9, borderRadius: 2, background: line?.unit === "₹" || !line ? "var(--blue)" : "var(--neutral)", marginRight: 6 }} />{bars.label} ({bars.unit}{bars.unit === "₹ Cr" ? ", lakh Cr on the axis" : ""}{line ? ", left" : ""})</span>
        {line && <span><i style={{ display: "inline-block", width: 9, height: 9, borderRadius: 9, border: "1.5px solid var(--text)", marginRight: 6 }} />{line.label} ({line.unit}, right)</span>}
      </div>
    </div>
  );
}

/** From operating profit to net profit for the newest year, with the revenue lead-in. Tax = PBT − net profit. */
function Waterfall({ get, period }: { get: (k: string) => number | null; period: string }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const v = { revenue: get("pnl_sales"), op: get("pnl_operating_profit"), other: get("pnl_other_income"), interest: get("pnl_interest"), dep: get("pnl_depreciation"), pbt: get("pnl_pbt"), net: get("pnl_net_profit") };
  if ([v.op, v.other, v.interest, v.dep, v.pbt, v.net].some((x) => x == null)) return null;
  const steps = waterfall(v as { revenue: number | null; op: number; other: number; interest: number; dep: number; pbt: number; net: number });
  const gap = waterfallGap(steps), exp = get("pnl_expenses");
  // running level for the floating bars
  let level = 0;
  const bars = steps.map((s) => { if (s.kind === "total") { level = s.value; return { ...s, a: 0, b: s.value }; } const a = level; level += s.value; return { ...s, a, b: level }; });
  const hi = Math.max(...bars.map((b) => Math.max(b.a, b.b))) * 1.12, tight = w / bars.length < 96, H = tight ? 270 : 250, top = 26, bot = H - (tight ? 62 : 50), cw = w / bars.length;
  const wrap = (t: string) => t.split(" ").reduce<string[]>((a, x) => (a.length && `${a[a.length - 1]} ${x}`.length <= 9 ? [...a.slice(0, -1), `${a[a.length - 1]} ${x}`] : [...a, x]), []);
  const y = (x: number) => bot - (x / hi) * (bot - top);
  return (
    <div className="cv-grid cv-wf" style={{ gridTemplateColumns: "230px 24px 1fr", alignItems: "center" }}>
      <div style={{ background: "var(--panel)", borderRadius: 16, padding: "16px 18px" }}>
        <div className="mut" style={{ fontSize: 11.5 }}>Revenue</div><div style={{ fontSize: 18, fontWeight: 600 }}>₹{fmt(v.revenue, 0)}</div>
        {exp != null && v.revenue && <><div className="mut" style={{ fontSize: 11.5, marginTop: 10 }}>less expenses ({((exp / v.revenue) * 100).toFixed(1)}%)</div><div className="dl-dn" style={{ fontSize: 18, fontWeight: 600 }}>−₹{fmt(exp, 0)}</div></>}
        <div style={{ borderTop: "1px solid var(--line)", marginTop: 12, paddingTop: 10 }} className="mut"><span style={{ fontSize: 11.5 }}>leaves operating profit</span>
          <div style={{ fontWeight: 600, color: "var(--text)" }}>₹{fmt(v.op, 0)}{steps[0].pctOfRevenue != null ? ` · ${steps[0].pctOfRevenue.toFixed(1)}%` : ""}</div></div>
      </div>
      <svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="var(--muted)" strokeWidth="1.8" aria-hidden><path d="M4 12h15M13 6l6 6-6 6" /></svg>
      <div ref={ref}>
        <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} style={{ overflow: "visible" }} role="img" aria-label={`From operating profit to net profit, ${fy(period)}`}>
          <line x1={0} x2={w} y1={bot} y2={bot} stroke="var(--grid)" />
          {bars.map((b, i) => { const x0 = i * cw + cw * 0.16, bw = cw * 0.68, yt = y(Math.max(b.a, b.b)), yb = y(Math.min(b.a, b.b));
            const fill = b.kind === "total" ? (i === bars.length - 1 ? "var(--blue)" : "var(--neutral)") : b.kind === "up" ? "var(--up)" : "var(--dn-bar)";
            return <g key={b.label}>
              <rect x={x0} y={yt} width={bw} height={Math.max(2, yb - yt)} rx={4} fill={fill}><title>{`${b.label}: ₹${fmt(b.value, 0)} Cr`}</title></rect>
              {i < bars.length - 1 && <line x1={x0 + bw} x2={(i + 1) * cw + cw * 0.16} y1={y(b.b)} y2={y(b.b)} stroke="var(--muted)" strokeDasharray="2 3" />}
              <text x={x0 + bw / 2} y={yt - 7} fontSize="11" fontWeight={600} fill="var(--text)" textAnchor="middle">{b.kind === "total" ? `₹${fmt(b.value, 0)}` : `${b.value > 0 ? "+" : "−"}${fmt(Math.abs(b.value), 0)}`}</text>
              {tight ? wrap(b.label).map((t, k) => <text key={k} x={x0 + bw / 2} y={bot + 15 + k * 12} fontSize="10" fill="var(--soft)" textAnchor="middle">{t}</text>)
                : <text x={x0 + bw / 2} y={bot + 17} fontSize="11.5" fill="var(--soft)" textAnchor="middle">{b.label}</text>}
              <text x={x0 + bw / 2} y={bot + (tight ? 54 : 32)} fontSize={tight ? "10" : "11"} fill="var(--muted)" textAnchor="middle">{b.pctOfRevenue == null ? "" : `${b.pctOfRevenue.toFixed(1)}%${tight ? "" : " of revenue"}`}</text>
            </g>; })}
        </svg>
        <div className="cv-key mut"><span><i style={{ background: "var(--neutral)" }} />a total</span><span><i style={{ background: "var(--up)" }} />adds</span><span><i style={{ background: "var(--dn-bar)" }} />takes away</span><span><i style={{ background: "var(--blue)" }} />net profit</span>{tight && <span>percentages are of revenue</span>}</div>
        {Math.abs(gap) > Math.abs(steps[4].value) * 0.005 && <p className="mut" style={{ fontSize: 11, margin: 0 }}>The steps differ from profit before tax by ₹{fmt(Math.abs(gap), 0)} Cr (exceptional items or rounding in Screener's figures).</p>}
      </div>
    </div>
  );
}

export function FinancialsScreen({ symbol, embedded = false }: { symbol: string; embedded?: boolean }) {
  const { short } = useView();
  const { data, err } = useX<Fin>("financials", symbol);
  useExplain(embedded ? null : "chart.financials", data?.statements ? { symbol } : null);
  const groups = Object.keys(data?.statements ?? {});
  const [g, setG] = useKept(`chart.financials.${symbol}${embedded ? ".panel" : ""}`, "Income statement");
  const key = data?.statements?.[g] ? g : groups[0];
  const cur = key ? data?.statements?.[key] : undefined;
  const by = useMemo(() => new Map((cur?.rows ?? []).map((r) => [r.key, r])), [cur]);
  const q = key === "Income statement (quarterly)";
  const kpis = (KPIS[key ?? ""] ?? cur?.rows.slice(0, 4).map((r) => r.key) ?? []).map((k) => by.get(k)).filter((x): x is Line => !!x);
  const P = cur?.periods ?? [];
  const get0 = (k: string) => by.get(k)?.values[0] ?? null;
  const yb = P.length ? yearsBack(P, 1) : -1;
  const opm = by.get("pnl_opm"), payout = by.get("pnl_dividend_payout");
  const netM = get0("pnl_sales") ? (get0("pnl_net_profit")! / get0("pnl_sales")!) * 100 : null;
  const netMPrev = yb > 0 && by.get("pnl_sales")?.values[yb] ? (by.get("pnl_net_profit")!.values[yb]! / by.get("pnl_sales")!.values[yb]!) * 100 : null;
  const cover = interestCover(get0("pnl_pbt"), get0("pnl_interest"));
  const basis = (cur?.statement ?? []).join(" / ").toLowerCase() || "—";
  return (
    <div aria-label="Financials screen">
      {embedded ? (groups.length > 0 && <div style={{ margin: "4px 0 12px" }}><Seg label="Statement" value={key ?? ""} onChange={setG} options={groups.map((x) => ({ id: x, label: SHORT[x] ?? x }))} /></div>)
        : <ViewHead title="Financials" sub={cur ? `${short} · ${P.length} ${q ? "quarters" : "years"} of ${basis} statements` : `${short} · statements from the app's ledger`}>
            {groups.length > 0 && <Seg label="Statement" value={key ?? ""} onChange={setG} options={groups.map((x) => ({ id: x, label: SHORT[x] ?? x }))} />}
          </ViewHead>}
      {(err || data?.error) && <Empty>{err ?? data?.error}</Empty>}
      {!data && !err && <Loading>Reading the statements…</Loading>}
      {cur && P.length > 0 && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
          {kpis.map((l, i) => <Kpi key={l.key} l={l} periods={P} hero={i === 0} quarterly={q || key === "Balance sheet"} />)}
        </div>
        {key === "Income statement" && <div className="cv-grid" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))", marginTop: 12 }}>
          {opm && <Stat k={`Operating margin, ${fy(P[0])}`} v={money(opm.values[0], "%")} s={`range ${range(opm)?.map((x) => fmt(x, 0)).join("–")}% over ${opm.values.filter((v) => v != null).length} years`} />}
          <Stat k={`Net margin, ${fy(P[0])}`} v={netM == null ? "—" : `${netM.toFixed(1)}%`} s={netMPrev == null ? "" : `${fy(P[yb])} ${netMPrev.toFixed(1)}%`} />
          <Stat k={`Interest cover, ${fy(P[0])}`} v={cover == null ? "—" : `${cover.toFixed(1)}x`} s="profit before interest and tax ÷ interest" />
          {payout && <Stat k={`Dividend payout, ${fy(P[0])}`} v={money(payout.values[0], "%")} s={`${range(payout)?.map((x) => fmt(x, 0)).join("–")}% over ${payout.values.filter((v) => v != null).length} years`} />}
        </div>}
        <div className="cv-grid" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 12 }}>
          {(CHARTS[key ?? ""] ?? []).map(([b, l, t]) => by.get(b) && <Box key={t} title={t} right={`${fy(P[P.length - 1])}–${fy(P[0])}, ${basis}`}><Combo periods={P} bars={by.get(b)!} line={l ? by.get(l) ?? null : null} /></Box>)}
        </div>
        {key === "Income statement" && <Box title={`From revenue to net profit, ${fy(P[0])}`} right="₹ Cr · tax worked out as profit before tax minus net profit" style={{ marginTop: 12 }}>
          <Waterfall get={get0} period={P[0]} /></Box>}
        <Sect title={SHORT[key ?? ""] ?? key ?? ""} sub={`${basis}, ₹ Cr unless marked · ${fy(P[0])} highlighted`} />
        <Box className="cv-flush">
          <Wide label={key ?? "Statement"} plain={embedded}><table className="cv-stmt" aria-label={key}>
            <thead><tr><th>Line</th><th>{P.length} {q ? "quarters" : "years"}</th><th className="n">YoY</th>{P.map((p, i) => <th key={p} className={`n${i === 0 ? " hl" : ""}`}>{fy(p)}</th>)}</tr></thead>
            <tbody>{cur.rows.map((r) => { const y = yoyOf(r, P), bold = kpis.some((k) => k.key === r.key); return (
              <tr key={r.key}><td style={{ fontWeight: bold ? 600 : 400 }}>{r.label} <span className="mut">{r.unit}</span></td>
                <td><Spark values={[...r.values].reverse()} w={72} h={20} color={bold ? "var(--blue)" : "var(--neutral)"} last={bold ? "var(--blue)" : "var(--neutral)"} /></td>
                <td className={`n ${tone(y?.v)}`} style={{ fontWeight: 600 }}>{yoyText(y)}</td>
                {r.values.map((v, i) => <td key={i} className={`n${i === 0 ? " hl" : ""}`}>{fmt(v, r.unit === "%" || r.unit === "₹" ? (r.unit === "₹" ? 2 : 1) : 0)}</td>)}</tr>); })}</tbody>
          </table></Wide>
        </Box>
      </>}
      {data && (data.not_available?.length || data.source) && (
        <Box style={{ marginTop: 14, background: "var(--panel)", border: "1px solid var(--line)" }} label="Notes">
          {!!data.not_available?.length && <p className="mut" style={{ fontSize: 11.5, margin: 0, lineHeight: 1.55, whiteSpace: "normal" }}>Not available: {data.not_available.join("; ")}.</p>}
          {data.source && <p className="mut" style={{ fontSize: 11.5, margin: "4px 0 0", lineHeight: 1.55, whiteSpace: "normal" }}>{data.source} Add any line to the chart from Indicators → Fundamentals.</p>}
        </Box>)}
    </div>
  );
}

// ═══ Forecast (no mockup: the nearest pattern) ═════════════════════════════════════════════════════════════════════
type Fc = { consensus: null | { analysts: number | null; buy_pct: number | null; hold_pct: number | null; sell_pct: number | null; target_mean: number | null; target_low: number | null; target_high: number | null; price_at_capture: number | null; source: string; as_of: string | null };
  estimates: { metric: string; period: string; avg: number | null; low: number | null; high: number | null; analysts: number | null; growth_pct: number | null; source: string; as_of: string | null }[];
  revisions: { date: string; period: string; eps_now: number | null; eps_30d_ago: number | null; eps_90d_ago: number | null; revision_30d_pct: number | null; revision_90d_pct: number | null; up_30d: number | null; down_30d: number | null; analysts: number | null }[];
  surprises: { date: string; quarter: string; estimate: number | null; actual: number | null; surprise_pct: number | null }[]; note: string };

function Surprises({ s }: { s: Fc["surprises"] }) {
  if (!s.length) return null;
  const vals = s.flatMap((x) => [x.estimate, x.actual]).filter((v): v is number => v !== null);
  const hi = Math.max(...vals, 0), lo = Math.min(...vals, 0), span = hi - lo || 1;
  const y = (v: number) => 110 - ((v - lo) / span) * 100;
  return (
    <svg viewBox={`0 0 ${s.length * 70 + 20} 135`} style={{ width: "100%", maxWidth: 560, height: 144 }} role="img" aria-label="EPS actual against estimate">
      {s.map((x, i) => (
        <g key={x.date}>
          {x.estimate !== null && <circle cx={i * 70 + 40} cy={y(x.estimate)} r="7" fill="none" stroke="var(--neutral)" strokeWidth="1.5" />}
          {x.actual !== null && <circle cx={i * 70 + 40} cy={y(x.actual)} r="5.5" fill={x.estimate !== null && x.actual >= x.estimate ? "var(--up)" : "var(--dn)"} />}
          <text x={i * 70 + 40} y="130" fontSize="9" textAnchor="middle" fill="var(--muted)">{x.quarter?.slice(0, 7) ?? x.date.slice(0, 7)}</text>
        </g>
      ))}
    </svg>
  );
}

export function ForecastScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<Fc>("forecast", symbol);
  useExplain("chart.forecast", data ? { symbol } : null);
  const c = data?.consensus;
  const rev = data?.revisions[data.revisions.length - 1], sur = data?.surprises[data.surprises.length - 1];
  return (
    <div aria-label="Forecast screen">
      <ViewHead title="Forecast" sub={`${short} · third-party estimates, each with its source and date`} />
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading the stored estimates…</Loading>}
      {data && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.4fr 1fr 1fr 1fr" }}>
          <Box hero label="Analyst price targets">
            <div className="mut" style={{ fontSize: 12 }}>Analyst price targets · third-party</div>
            {c ? <>
              <div style={{ fontSize: 26, fontWeight: 600, marginTop: 6 }}>₹{fmt(c.target_mean)} <span className="mut" style={{ fontSize: 12 }}>mean of {c.analysts ?? "?"}</span></div>
              <div className="mut" style={{ fontSize: 12, marginTop: 6 }}>low ₹{fmt(c.target_low)} · high ₹{fmt(c.target_high)} · {c.source}, {c.as_of}</div>
              {c.target_low !== null && c.target_high !== null && c.price_at_capture !== null && c.target_mean !== null && (() => {
                const lo = Math.min(c.target_low!, c.price_at_capture!), hi = Math.max(c.target_high!, c.price_at_capture!), x = (v: number) => 6 + ((v - lo) / (hi - lo || 1)) * 288;
                return <svg viewBox="0 0 300 34" style={{ width: "100%", maxWidth: 360, height: 34, marginTop: 10 }} role="img" aria-label="Target range against the price">
                  <line x1={x(c.target_low!)} x2={x(c.target_high!)} y1="17" y2="17" stroke="var(--hero-track)" strokeWidth="6" strokeLinecap="round" />
                  <circle cx={x(c.target_mean!)} cy="17" r="6" fill="var(--blue)" /><line x1={x(c.price_at_capture!)} x2={x(c.price_at_capture!)} y1="4" y2="30" stroke="var(--hero-text)" strokeWidth="2" /></svg>; })()}
              {c.buy_pct !== null && <p className="mut" style={{ fontSize: 11, margin: "6px 0 0", whiteSpace: "normal" }}>Distribution reported by {c.source}: {c.buy_pct}% / {c.hold_pct}% / {c.sell_pct}% (their categories, not the app's view).</p>}
            </> : <div className="mut" style={{ marginTop: 8 }}>No analyst consensus stored for this stock.</div>}
          </Box>
          <Stat k="EPS estimate, latest read" v={rev?.eps_now != null ? `₹${fmt(rev.eps_now)}` : "—"} s={rev ? `${rev.period} · read ${rev.date} · ${rev.analysts ?? "?"} analysts` : "no revisions stored"} />
          <Stat k="Revision over 30 days" v={signed(rev?.revision_30d_pct)} vClass={tone(rev?.revision_30d_pct)} s={rev ? `${rev.up_30d ?? "—"} raised · ${rev.down_30d ?? "—"} cut` : ""} />
          <Stat k="Last results against the estimate" v={signed(sur?.surprise_pct)} vClass={tone(sur?.surprise_pct)} s={sur ? `quarter to ${sur.quarter} · ₹${fmt(sur.actual)} against ₹${fmt(sur.estimate)}` : "none stored"} />
        </div>
        <div className="cv-grid" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 12 }}>
          <Box title="EPS: reported against the estimate" right="ring = estimate · dot = reported">
            {data.surprises.length ? <><Surprises s={data.surprises} />
              <table className="cv-small" aria-label="EPS reported against the estimate"><thead><tr><th>Quarter to</th><th className="n">Estimate</th><th className="n">Reported</th><th className="n">Difference</th></tr></thead>
                <tbody>{data.surprises.map((x) => <tr key={x.date}><td>{x.quarter}</td><td className="n">{x.estimate == null ? "—" : `₹${fmt(x.estimate)}`}</td><td className="n">{x.actual == null ? "—" : `₹${fmt(x.actual)}`}</td><td className={`n ${tone(x.surprise_pct)}`}>{signed(x.surprise_pct)}</td></tr>)}</tbody></table>
              <p className="mut" style={{ fontSize: 12, margin: "8px 0 0" }}>Green at or above the estimate, red below. Results calendar and Yahoo estimates.</p></> : <p className="mut">No estimates stored around past results.</p>}
          </Box>
          <Box title="EPS estimate revisions" right="EPS now against 30 and 90 days earlier">
            {data.revisions.length > 1 ? <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
              <Spark values={data.revisions.map((r) => r.eps_now)} w={240} h={90} color="var(--blue)" width={2} />
              <div className="mut" style={{ fontSize: 12 }}>{data.revisions.length} reads, {data.revisions[0].date} to {data.revisions[data.revisions.length - 1].date}</div></div>
              : <p className="mut">{data.revisions.length ? "One read so far." : "No revision history stored."}</p>}
          </Box>
        </div>
        <Sect title="Estimates" />
        <Box>{data.estimates.length ? (
          <Wide label="Estimates"><table><thead><tr>{["Metric", "Period", "Average", "Low", "High", "Analysts", "Growth", "Source"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{data.estimates.map((e, i) => <tr key={i}>{[e.metric, e.period, fmt(e.avg), fmt(e.low), fmt(e.high), e.analysts ?? "—", pct(e.growth_pct), `${e.source} ${e.as_of ?? ""}`].map((v, j) => <td key={j}>{String(v)}</td>)}</tr>)}</tbody></table></Wide>
        ) : <p className="mut" style={{ margin: 0 }}>No forward estimates stored.</p>}</Box>
        <Sect title="EPS estimate revisions" />
        <Box>{data.revisions.length ? (
          <Wide label="EPS estimate revisions"><table><thead><tr>{["Read on", "Period", "EPS now", "30 days ago", "90 days ago", "30-day change", "Raised / cut (30d)", "Analysts"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{data.revisions.map((r, i) => <tr key={i}>{[r.date, r.period, fmt(r.eps_now), fmt(r.eps_30d_ago), fmt(r.eps_90d_ago)].map((v, j) => <td key={j}>{v}</td>)}
              <td style={{ color: ptone(r.revision_30d_pct), fontWeight: 600 }}>{pct(r.revision_30d_pct)}</td><td>{r.up_30d ?? "—"} / {r.down_30d ?? "—"}</td><td>{r.analysts ?? "—"}</td></tr>)}</tbody></table></Wide>
        ) : <p className="mut" style={{ margin: 0 }}>No revision history stored.</p>}</Box>
        <Foot>{data.note}</Foot>
      </>}
    </div>
  );
}

// ═══ the Details panel (a side panel, unchanged in content) ════════════════════════════════════════════════════════
type Det = { name: string | null; last: number | null; chg: number | null; chg_pct: number | null; market: string; live_feed: boolean; volume: number | null; volume_vs_30d: number | null;
  news: { headline: string; url: string | null; published_at: string | null; source: string | null } | null;
  stats: { next_earnings?: string | null; market_cap_cr?: number | null; pe?: number | null; dividend_yield_pct?: number | null; book_value?: number | null; roe_pct?: number | null; roce_pct?: number | null; source?: string };
  surprises: Fc["surprises"]; performance: Record<string, number>; seasonal: { month: number; average: number | null }[]; income: Record<string, [string, number][]> };

function Bars({ pts, color }: { pts: [string, number][]; color: string }) {
  if (!pts.length) return null;
  const max = Math.max(...pts.map((p) => Math.abs(p[1])), 1);
  return (
    <svg viewBox={`0 0 ${pts.length * 22} 50`} className="w-full h-12" role="img" aria-label={pts.map(([p, v]) => `${p}: ${fmt(v, 0)}`).join(", ")}>
      {pts.map(([p, v], i) => <rect key={p} x={i * 22 + 3} y={v >= 0 ? 45 - (v / max) * 40 : 45} width="16" height={Math.max(1, (Math.abs(v) / max) * 40)} fill={v >= 0 ? color : "var(--dn)"} opacity="0.8"><title>{`${p}: ${fmt(v, 0)}`}</title></rect>)}
    </svg>
  );
}

export function DetailsPanel({ symbol, onOpen, onClose }: { symbol: string; onOpen: (screen: string) => void; onClose: () => void }) {
  const { data } = useX<Det>("details", symbol);
  const [q, setQ] = useState(false);
  const s = data?.stats ?? {};
  return (
    <SidePanel label="Details" title="Details" onClose={onClose}>
      {!data && <p style={{ color: "var(--text-dim)" }}>Reading the stored details…</p>}
      {data && (
        <>
          <p className="text-sm font-medium">{data.name ?? symbol}</p>
          <p className="text-lg tabular-nums">{fmt(data.last)} <span className="text-sm" style={{ color: ptone(data.chg) }}>{fmt(data.chg)} ({pct(data.chg_pct)})</span></p>
          <p style={{ color: "var(--text-dim)" }}>Market {data.market}{data.live_feed ? " · live feed on" : ""} · volume {fmt(data.volume, 0)}{data.volume_vs_30d ? ` (${data.volume_vs_30d}× the 30-day average)` : ""}</p>
          {data.news && <p className="mt-2" style={row}>{data.news.url ? <a href={data.news.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{data.news.headline}</a> : data.news.headline}
            <span style={{ color: "var(--text-dim)" }}> · {data.news.published_at?.slice(0, 10)}</span></p>}
          <p className="eyebrow mt-3 mb-1">Key stats</p>
          <table className="w-full"><tbody>{([["Next earnings", s.next_earnings ?? "not announced"], ["Market cap", s.market_cap_cr ? `₹${fmt(s.market_cap_cr, 0)} Cr` : "—"], ["P/E", fmt(s.pe)],
            ["Dividend yield", s.dividend_yield_pct !== undefined ? `${fmt(s.dividend_yield_pct)}%` : "—"], ["Book value", fmt(s.book_value)], ["ROE", s.roe_pct !== undefined ? `${fmt(s.roe_pct)}%` : "—"],
            ["ROCE (Screener)", s.roce_pct !== undefined ? `${fmt(s.roce_pct)}%` : "—"]] as [string, string][]).map(([k, v]) => <tr key={k} style={row}><td className="py-0.5">{k}</td><td className="text-right">{v}</td></tr>)}</tbody></table>
          {s.source && <p style={{ color: "var(--text-dim)" }}>{s.source}</p>}
          {!!data.surprises.length && <><p className="eyebrow mt-3 mb-1">EPS: reported vs estimate</p><Surprises s={data.surprises} /></>}
          <p className="eyebrow mt-3 mb-1">Performance</p>
          <div className="grid grid-cols-3 gap-1">{Object.entries(data.performance).map(([k, v]) => <div key={k} className="rounded px-1 py-0.5 text-center" style={{ background: "var(--bg-card)" }}><p style={{ color: "var(--text-dim)" }}>{k}</p><p style={{ color: ptone(v) }}>{pct(v)}</p></div>)}</div>
          <p className="eyebrow mt-3 mb-1">Seasonals (average month, 5 years)</p>
          <Bars pts={data.seasonal.filter((x) => x.average !== null).map((x) => [String(x.month), x.average!])} color="var(--up)" />
          <div className="flex items-center justify-between mt-3 mb-1"><p className="eyebrow">Income statement</p>
            <button className="text-xs" onClick={() => setQ(!q)}>{q ? "Quarterly" : "Annual"} ⇄</button></div>
          <p style={{ color: "var(--text-dim)" }}>Revenue</p><Bars pts={data.income[q ? "qtr_sales" : "pnl_sales"] ?? []} color="var(--blue)" />
          <p style={{ color: "var(--text-dim)" }}>Net profit</p><Bars pts={data.income[q ? "qtr_net_profit" : "pnl_net_profit"] ?? []} color="var(--neutral)" />
          <button className="stage-pill mt-3" onClick={() => onOpen("financials")}>More financials</button>
        </>
      )}
    </SidePanel>
  );
}
