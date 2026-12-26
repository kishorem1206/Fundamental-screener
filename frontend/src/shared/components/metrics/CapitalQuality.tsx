// R5: moat evidence, the margin's position in its own history, return on incremental capital, capex ÷ depreciation
// and the earnings-quality gap. Backend: app/fundamental/calculations/capital_quality.py.
// Display only: nothing here feeds a score. Each page shows the parts that fit it:
//   - Overview and the panel's Business tab: "moat" and "margin";
//   - Cash Flow and the panel's Quality tab: "roiic", "capex" and "gap".
import { ordinal } from "../../ordinal";
import { useEffect, useState } from "react";
import { req } from "../../../api/client";
import { HonestyChip } from "./MetricRow";
import { RangeBar } from "./RangeBar";
import { fixed } from "../../lib/display";

type Part = "moat" | "margin" | "roiic" | "capex" | "gap";
interface Test { key: string; label: string; passed: boolean | null; evidence: string; points: number }
interface Data {
  lender: boolean; basis: string | null; industry_group?: string | null;
  margin_position: null | { ttm: number; median: number; low: number; high: number; years: number; percentile: number; direction: "up" | "down" | "mixed" | null; quarters: { quarter: string; opm: number }[] };
  moat?: { tests: Test[]; points: number; of: number; reading: string | null };
  roiic?: { from: string; to: string; roiic_pct: number | null; n_m: boolean; added_nopat: number; added_capital: number; roce_pct: number | null }[];
  capex?: { year: string; capex: number; depreciation: number | null; capex_to_dep: number | null; cwip_to_block: number | null }[];
  earnings_gap?: null | { years: number; from: string; to: string; gap: number; by_year: { year: string; profit: number; cfo: number }[] };
}

const dim = "var(--text-dim)";
const cr = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })} Cr`);
const cache = new Map<string, Promise<Data>>();

export function CapitalQuality({ stockId, parts, twoColumns = false }: { stockId: string; parts: Part[]; twoColumns?: boolean }) {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    if (!cache.has(stockId)) cache.set(stockId, req<Data>(`/technical/chart/screen/quality?symbol=${encodeURIComponent(stockId)}`));
    cache.get(stockId)!.then((x) => live && setD(x)).catch((e: Error) => { cache.delete(stockId); if (live) setErr(e.message); });
    return () => { live = false; };
  }, [stockId]);
  if (err) return <p className="text-xs" style={{ color: dim }}>{err}</p>;
  if (!d) return <p className="text-xs" style={{ color: dim }}>Reading the statements…</p>;
  if (d.lender) return <Card title="Moat, margins and capital"><p>Not built for a lender: ROCE, operating margin, capex and cash-conversion tests do not describe a bank's or NBFC's economics. The lender's own ROE work is on the ROE &amp; Valuation tab.</p></Card>;
  return (
    <div className={`grid gap-3 grid-cols-1 ${twoColumns ? "lg:grid-cols-2 items-start" : ""}`} data-testid={`capital-quality-${parts.join("-")}`}>
      {parts.includes("moat") && d.moat && <Moat m={d.moat} group={d.industry_group ?? null} />}
      {parts.includes("margin") && <Margin m={d.margin_position} />}
      {parts.includes("roiic") && d.roiic && <Roiic rows={d.roiic} />}
      {parts.includes("capex") && d.capex && <Capex rows={d.capex} />}
      {parts.includes("gap") && <Gap g={d.earnings_gap ?? null} />}
      <p className={`metric-def ${twoColumns ? "lg:col-span-2" : ""}`}>Screener figures, {d.basis ?? "—"} basis, one value per fiscal year. Display only: none of this feeds a score.</p>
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

function Moat({ m, group }: { m: NonNullable<Data["moat"]>; group: string | null }) {
  const color = m.reading === "wide moat evidence" ? "var(--accent-green)" : m.reading === "some moat evidence" ? "var(--accent-gold-bright)" : "var(--text-secondary)";
  return (
    <Card title="Moat, from ten years of numbers" chips={<><HonestyChip kind="notRated" label="Evidence, not a rating" /><span className="num text-[12px] font-semibold" style={{ color }}>{m.points}/{m.of}{m.reading ? ` · ${m.reading}` : ""}</span></>}
      note={<>Seven tests on Screener's last ten fiscal years (ROCE is Screener's); the first counts double. Industry comparisons use {group ?? "the industry group"}. A cyclical peak can pass the first test, so read the worst year beside it.</>}>
      <ul className="space-y-1 list-none p-0 m-0">
        {m.tests.map((t) => (
          <li key={t.key} className="flex gap-2">
            <span aria-label={t.passed === null ? "not testable" : t.passed ? "pass" : "fail"} style={{ color: t.passed === null ? dim : t.passed ? "var(--accent-green)" : "var(--accent-red)", width: 12 }}>{t.passed === null ? "–" : t.passed ? "✓" : "✗"}</span>
            <span><b style={{ color: "var(--text-primary)", fontWeight: 600 }}>{t.label}</b> · <span className="num">{t.evidence}</span></span>
          </li>))}
      </ul>
    </Card>
  );
}

function Margin({ m }: { m: Data["margin_position"] }) {
  if (!m) return <Card title="Operating margin in its own history">Too few years of margins on record.</Card>;
  const dir = m.direction === "down" ? "below a year earlier in both of the last two quarters: the margin trend has turned down"
    : m.direction === "up" ? "above a year earlier in both of the last two quarters" : m.direction === "mixed" ? "mixed against a year earlier in the last two quarters" : null;
  return (
    <Card title="Operating margin in its own history"
      note={<>Trailing 12 months against the {m.years} fiscal years on record (Screener OPM). {dir ? `Quarterly margin ${dir}.` : ""}</>}>
      <div className="flex items-center gap-3 flex-wrap">
        <span className="num text-[14px] font-semibold" style={{ color: "var(--text-primary)" }}>{fixed(m.ttm, 1)}%</span>
        <RangeBar lo={m.low} hi={m.high} value={m.ttm} width={220} loLabel={`${fixed(m.low, 0)}%`} hiLabel={`${fixed(m.high, 0)}%`} title={`Median ${fixed(m.median, 1)}%`} />
        <span className="num">{ordinal(m.percentile)} percentile · median {fixed(m.median, 1)}%</span>
      </div>
      <div className="flex gap-2 mt-2 num flex-wrap" style={{ color: dim }}>{m.quarters.map((q) => <span key={q.quarter} title={q.quarter}>{q.quarter.slice(2, 7)} {fixed(q.opm, 0)}%</span>)}</div>
    </Card>
  );
}

function Roiic({ rows }: { rows: NonNullable<Data["roiic"]> }) {
  return (
    <Card title="Return on incremental capital (rolling 3 years)" chips={<HonestyChip kind="notRated" />}
      note={<>Added NOPAT ÷ added capital (equity + borrowings) over each three-year window; NOPAT = (profit before tax + interest) × (1 − tax rate), so other income is in it. "n/m" where capital grew less than 5% or shrank: the ratio would be noise. Above ROCE: new capital earns more than the old.</>}>
      <table className="w-full num">
        <thead><tr style={{ color: dim }}><th className="text-left font-normal">Window</th><th className="text-right font-normal">ROIIC</th><th className="text-right font-normal">ROCE (end)</th><th className="text-right font-normal">Added NOPAT · capital</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.to} style={{ borderTop: "1px solid var(--border-subtle)" }}>
            <td className="py-0.5">FY{r.from.slice(2)}→FY{r.to.slice(2)}</td>
            <td className="text-right" style={{ color: r.roiic_pct == null ? dim : r.roce_pct != null && r.roiic_pct >= r.roce_pct ? "var(--accent-green)" : "var(--text-primary)" }}>{r.n_m ? "n/m" : `${fixed(r.roiic_pct!, 0)}%`}</td>
            <td className="text-right">{r.roce_pct == null ? "—" : `${fixed(r.roce_pct, 0)}%`}</td>
            <td className="text-right" style={{ color: dim }}>{cr(r.added_nopat)} · {cr(r.added_capital)}</td>
          </tr>))}</tbody>
      </table>
    </Card>
  );
}

function Capex({ rows }: { rows: NonNullable<Data["capex"]> }) {
  return (
    <Card title="Capex against depreciation"
      note={<>Capex = cash from operations − free cash flow (Screener's definition). Above 1× the asset base is growing; near 1× it is upkeep. CWIP ÷ net block shows capacity being built. Acquisitions are not capex; asset-light businesses read low by nature.</>}>
      <table className="w-full num">
        <thead><tr style={{ color: dim }}><th className="text-left font-normal">FY</th><th className="text-right font-normal">Capex</th><th className="text-right font-normal">Depreciation</th><th className="text-right font-normal">Capex ÷ dep.</th><th className="text-right font-normal">CWIP ÷ block</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.year} style={{ borderTop: "1px solid var(--border-subtle)" }}>
            <td className="py-0.5">FY{r.year.slice(2)}</td><td className="text-right">{cr(r.capex)}</td><td className="text-right">{cr(r.depreciation)}</td>
            <td className="text-right" style={{ color: "var(--text-primary)" }}>{r.capex_to_dep == null ? "—" : `${fixed(r.capex_to_dep, 2)}x`}</td>
            <td className="text-right">{r.cwip_to_block == null ? "—" : `${fixed(r.cwip_to_block * 100, 1)}%`}</td>
          </tr>))}</tbody>
      </table>
    </Card>
  );
}

function Gap({ g }: { g: Data["earnings_gap"] }) {
  if (!g) return <Card title="Profit against cash (5 years)">Too few years, or losses over the period.</Card>;
  const pct = g.gap * 100;
  return (
    <Card title="Profit against cash (5 years)"
      note={<>Σ(net profit − cash from operations) ÷ Σ net profit, FY{g.from.slice(2)}–FY{g.to.slice(2)}. Positive: profit ran ahead of cash (receivables, inventory or non-cash gains); negative: cash ran ahead of profit (often depreciation-heavy businesses). A growing business that builds working capital reads positive; compare within the industry. The framework's one-year Sloan accruals sit beside this on the Scores tab.</>}>
      <p className="num text-[14px] font-semibold" style={{ color: pct > 20 ? "var(--accent-red)" : "var(--text-primary)" }}>{pct > 0 ? "+" : ""}{fixed(pct, 1)}%</p>
      <div className="flex gap-3 mt-1 num flex-wrap" style={{ color: dim }}>{g.by_year.map((y) => <span key={y.year}>FY{y.year.slice(2)} {cr(y.profit)} · CFO {cr(y.cfo)}</span>)}</div>
    </Card>
  );
}
