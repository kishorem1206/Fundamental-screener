// R4: three valuation views, shown in Full Analysis ▸ Scores and in the chart's Research ▸ Quality tab.
//   1. Valuation strip: every method's value per share on one scale, each with a ±10% band, and the price as a line.
//      The values are the ones the deep report and the fair-value card already show; nothing is recalculated here.
//   2. Reverse DCF: the growth today's price implies on the deep report's own DCF, beside the report's own path and
//      what the company delivered (app/fundamental/calculations/reverse_dcf.py).
//   3. Reported → normalized profit: other income above 1.5× its five-year median taken out, after tax
//      (app/fundamental/calculations/normalized_profit.py). It sits beside the reported P/E and replaces nothing.
import { useEffect, useState } from "react";
import { req } from "../../../api/client";
import { useResearch } from "../../../pages/full-analysis/research/ResearchCards";
import { HonestyChip } from "./MetricRow";
import { ValuationBands } from "./ValuationBands";
import { fixed } from "../../lib/display";

interface Valuation {
  price: number | null; price_date: string | null;
  reverse_dcf: null | { status: "preparing" } | { status?: undefined; implied_growth: number | null; model_growth: number | null; check_per_share: number; report_per_share: number | null; price: number;
    wacc: number; terminal_growth: number; roc: number; years: number; note: string | null; report_built?: string; report_price?: number };
  normalized: null | { other_income_ttm: number; other_income_median_5y: number; years: number; threshold: number; one_off: number; tax_rate_pct: number;
    reported_profit: number; one_off_after_tax: number; normalized_profit: number; normalized_pe: number | null; reported_pe: number | null; basis: string };
  delivered: { revenue_cagr_5y: number | null; revenue_cagr_10y: number | null; pat_cagr_5y: number | null; pat_cagr_10y: number | null };
}

const dim = "var(--text-dim)";
const rupee = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`);
const cr = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr`);
const pc = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${fixed(v * 100, d)}%`);
const pp = (v: number | null | undefined) => (v == null ? "—" : `${fixed(v, 0)}%`);

export function ValuationExtras({ stockId, narrow = false }: { stockId: string; narrow?: boolean }) {
  const [v, setV] = useState<Valuation | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const { ctx } = useResearch(stockId, true);
  useEffect(() => {
    let live = true, tries = 0, timer = 0;
    setV(null); setErr(null);
    const load = () => req<Valuation>(`/technical/chart/screen/valuation?symbol=${encodeURIComponent(stockId)}`).then((d) => {
      if (!live) return;
      setV(d);
      // the reverse DCF's inputs are read from the deep report once per build (about 20 s): look again until ready
      if (d.reverse_dcf && "status" in d.reverse_dcf && d.reverse_dcf.status === "preparing" && tries++ < 10) timer = window.setTimeout(load, 6000);
    }).catch((e: Error) => live && setErr(e.message));
    void load();
    return () => { live = false; window.clearTimeout(timer); };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!v) return <p className="text-xs" style={{ color: dim }}>Reading the valuation…</p>;

  const base = ctx?.deep?.valuation?.base;
  const methods: { label: string; value: number }[] = [];
  const add = (label: string, x: number | null | undefined) => { if (x != null && x > 0) methods.push({ label, value: x }); };
  add("DCF (deep report)", base?.dcf); add("Sum of the parts", base?.sotp); add("Peer P/E", base?.relative); add("Deep report blend", base?.average);
  (ctx?.fair_values?.methods ?? []).forEach((m) => add(m.method, m.value));
  return (
    <div className={`grid gap-4 ${narrow ? "grid-cols-1" : "grid-cols-1 lg:grid-cols-2"}`} data-testid="valuation-extras">
      <div className={narrow ? "" : "lg:col-span-2"}><Strip methods={methods} price={v.price} priceDate={v.price_date} /></div>
      <div className={narrow ? "" : "lg:col-span-2"}><ValuationBands stockId={stockId} height={narrow ? 180 : 240} /></div>
      <Reverse r={v.reverse_dcf} d={v.delivered} />
      <Bridge n={v.normalized} />
    </div>
  );
}

function Card({ title, chips, children, note }: { title: string; chips?: React.ReactNode; children: React.ReactNode; note?: React.ReactNode }) {
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }}>
      <div className="flex flex-wrap items-center gap-1.5 mb-2"><p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>{title}</p>{chips}</div>
      <div className="text-xs" style={{ color: "var(--text-secondary)" }}>{children}</div>
      {note && <p className="metric-def mt-2">{note}</p>}
    </div>
  );
}

function Strip({ methods, price, priceDate }: { methods: { label: string; value: number }[]; price: number | null; priceDate: string | null }) {
  if (!methods.length) return <Card title="Every method against the price">No method has a value per share yet: the deep report and fair-value methods fill this.</Card>;
  const all = [...methods.flatMap((m) => [m.value * 0.9, m.value * 1.1]), ...(price ? [price] : [])];
  const lo = Math.min(...all) * 0.95, hi = Math.max(...all) * 1.05, at = (x: number) => ((x - lo) / (hi - lo)) * 100;
  const values = methods.map((m) => m.value), spread = Math.max(...values) / Math.min(...values);
  return (
    <Card title="Every method against the price" chips={<HonestyChip kind="estimate" label="Model values" />}
      note={<>Each bar is a method's value per share with ±10% around it; the line is the last NSE close{priceDate ? ` (${priceDate})` : ""}. The values are the ones the deep report and the fair-value card show.
        {spread > 2 ? ` The methods disagree widely (the highest is ${fixed(spread, 1)}× the lowest), so no single fair value should be read from them.` : ""}</>}>
      <div className="relative" aria-label="Valuation range">
        {methods.map((m) => (
          <div key={m.label} className="grid items-center gap-2 py-1" style={{ gridTemplateColumns: "minmax(0, 11rem) 1fr 5.5rem" }}>
            <span className="truncate" title={m.label}>{m.label}</span>
            <div className="relative h-3">
              <div className="absolute top-1 h-1 w-full rounded" style={{ background: "var(--border-subtle)" }} />
              <div className="absolute top-0.5 h-2 rounded" style={{ left: `${at(m.value * 0.9)}%`, width: `${at(m.value * 1.1) - at(m.value * 0.9)}%`,
                background: price && m.value >= price ? "color-mix(in srgb, var(--accent-green) 55%, transparent)" : "color-mix(in srgb, var(--accent-red) 45%, transparent)" }} />
              {price && <div className="absolute -top-1 h-5" style={{ left: `${at(price)}%`, width: 2, background: "var(--text-primary)" }} title={`Price ${rupee(price)}`} />}
            </div>
            <span className="num text-right">{rupee(m.value)}</span>
          </div>
        ))}
        {price && <p className="num text-right mt-1" style={{ color: dim }}>price {rupee(price)}</p>}
      </div>
    </Card>
  );
}

function Reverse({ r: raw, d }: { r: Valuation["reverse_dcf"]; d: Valuation["delivered"] }) {
  if (raw && raw.status === "preparing") return <Card title="What the price implies (reverse DCF)">Reading the deep report's DCF (once per build, about 20 seconds)…</Card>;
  const r = raw as Exclude<Valuation["reverse_dcf"], { status: "preparing" }>;
  if (!r) return <Card title="What the price implies (reverse DCF)">Needs a deep report with a free-cash-flow DCF; lenders have none. Build the deep report from Full Analysis to see it.</Card>;
  return (
    <Card title="What the price implies (reverse DCF)" chips={<HonestyChip kind="estimate" label="On the deep report's DCF" />}
      note={<>Year 1 as the deep report forecasts it; free cash flow and NOPAT growing at one rate in years 2–{r.years}; the report's terminal value
        (growth {pc(r.terminal_growth)}, return on capital {pc(r.roc, 0)}) and cost of capital ({pc(r.wacc)}). The reconstruction gives {rupee(r.check_per_share)} a share at the
        report's own path{r.report_per_share != null ? `, the same as the report's DCF (${rupee(r.report_per_share)})` : ""}. Deep report built {r.report_built ?? "—"}.</>}>
      <table className="w-full num">
        <tbody>
          <tr><td className="py-0.5">Growth today's price needs, years 2–{r.years}</td><td className="text-right font-semibold" style={{ color: "var(--text-primary)" }}>{r.implied_growth == null ? r.note : `${pc(r.implied_growth)} a year`}</td></tr>
          <tr><td className="py-0.5">The deep report's own path (free cash flow)</td><td className="text-right">{r.model_growth == null ? "—" : `${pc(r.model_growth)} a year`}</td></tr>
          <tr><td className="py-0.5">The deep report's DCF value</td><td className="text-right">{rupee(r.report_per_share)} vs price {rupee(r.price)}</td></tr>
          <tr style={{ borderTop: "1px solid var(--border-subtle)" }}><td className="py-0.5">Delivered: revenue 5 y / 10 y</td><td className="text-right">{pp(d.revenue_cagr_5y)} / {pp(d.revenue_cagr_10y)}</td></tr>
          <tr><td className="py-0.5">Delivered: profit 5 y / 10 y</td><td className="text-right">{pp(d.pat_cagr_5y)} / {pp(d.pat_cagr_10y)}</td></tr>
        </tbody>
      </table>
    </Card>
  );
}

function Bridge({ n }: { n: Valuation["normalized"] }) {
  if (!n) return <Card title="Reported → normalized profit">Not built: a lender (other income is fee income there), or fewer than three years of other income on record.</Card>;
  return (
    <Card title="Reported → normalized profit" chips={<HonestyChip kind="notRated" />}
      note={<>Trailing 12 months, {n.basis}, Screener figures. Other income above 1.5× its own {n.years}-year median ({cr(n.other_income_median_5y)}) is taken out after tax at
        {` ${fixed(n.tax_rate_pct, 0)}%`}. That flags unusual size, not a proven one-off; other income rising with a growing cash pile can be flagged too. One-offs inside operating lines are not caught here.</>}>
      <table className="w-full num">
        <tbody>
          <tr><td className="py-0.5">Reported net profit</td><td className="text-right">{cr(n.reported_profit)}</td></tr>
          <tr><td className="py-0.5">Other income (TTM) · threshold</td><td className="text-right">{cr(n.other_income_ttm)} · {cr(n.threshold)}</td></tr>
          <tr><td className="py-0.5">Less: other income above the threshold, after tax</td><td className="text-right">{n.one_off_after_tax > 0 ? `−${cr(n.one_off_after_tax)}` : "none"}</td></tr>
          <tr style={{ borderTop: "1px solid var(--border-subtle)" }}><td className="py-0.5 font-semibold">Normalized net profit</td><td className="text-right font-semibold" style={{ color: "var(--text-primary)" }}>{cr(n.normalized_profit)}</td></tr>
          <tr><td className="py-0.5">P/E: reported · normalized</td><td className="text-right">{fixed(n.reported_pe, 1) ?? "—"}x · {fixed(n.normalized_pe, 1) ?? "—"}x</td></tr>
        </tbody>
      </table>
    </Card>
  );
}
