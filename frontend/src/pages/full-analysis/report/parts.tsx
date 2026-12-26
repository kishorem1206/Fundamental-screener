/** The report's reusable parts: section opening, provenance label, metric, chart key, price chart. Words and figures come from the caller. */
import { Children, Fragment, cloneElement, isValidElement, type ReactNode } from "react";
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { dayIST } from "../../../shared/lib/when";
import { CHART, P, PROV_LABEL, type Provenance } from "./design";
import { fixed } from "../../../shared/lib/display";

export function SectionHead({ n, name, title, children }: { n: string; name: ReactNode; title: ReactNode; children?: ReactNode }) {
  return (
    <div className="er-section-head">
      <div className="er-num" aria-hidden="true">{n}</div>
      <div>
        <div className="er-eyebrow">{name}</div>
        <h2>{title}</h2>
        {children && <p>{children}</p>}
      </div>
    </div>
  );
}

export function Tag({ kind }: { kind: Provenance }) {
  return <span className={`er-prov er-prov-${kind}`}>{PROV_LABEL[kind]}</span>;
}

/** The same mark as one raised letter. Every table uses the letters and prints what they mean (`TableKey`); headings and single figures use `Tag`. */
export const LETTER: Partial<Record<Provenance, string>> = { reported: "R", calculated: "C", benchmark: "B" };
export function Mark({ kind }: { kind: Provenance }) {
  return <sup className={`er-mark-letter er-prov-${kind}`} title={PROV_LABEL[kind]}>{LETTER[kind]}</sup>;
}

export function TableKey({ kinds }: { kinds: Provenance[] }) {
  return <p className="er-legend">{kinds.map((k) => <span key={k}><b className={`er-prov-${k}`}>{LETTER[k]}</b> = {PROV_LABEL[k].toUpperCase()}</span>)}</p>;
}

/** The same text, with a sign, "₹" or "~" never left at a line's end without its figure, nor the figure without its unit; a date or a report's number stays on one line. */
const AMOUNT = /((?:[−-]\s?)?₹\s?[\d,.]*\d(?:\s?Cr\b)?|[~−]\s?[\d,.]*\d%?|\(?\b(?:FA-)?\d{4}-\d{2,6}(?:-\d{2})?\b[),.;]*)/;
export function Amounts({ text }: { text: string }) {
  const parts = text.split(AMOUNT);
  // a lone space between two amounts goes with the first
  const space = (i: number) => (i % 2 === 0 && i > 0 && i < parts.length - 1 && !!parts[i] && !parts[i].trim());
  return <>{parts.map((x, i) => (i % 2 ? <span key={i} className="er-whole">{space(i + 1) ? x + parts[i + 1] : x}</span> : space(i) ? null : x))}</>;
}

/** The same text, with "₹1,367–₹2,516" kept on one line. */
export const ranges = (text: string): ReactNode => text.split(/(₹[\d,.]*\d–₹[\d,.]*\d)/).map((x, i) => (i % 2 ? <span key={i} className="er-whole">{x}</span> : x));

/** `Amounts` for anything drawn: every text inside plain elements, however deep. */
export function keep(node: ReactNode): ReactNode {
  return Children.map(node, (x) => typeof x === "string" ? <Amounts text={x} />
    : isValidElement<{ children?: ReactNode }>(x) && (typeof x.type === "string" || x.type === Fragment) && x.props.children != null ? cloneElement(x, undefined, keep(x.props.children)) : x);
}

export function MetricCard({ label, value, foot, kind, down }: { label: string; value: string; foot?: string; kind: Provenance; down?: boolean }) {
  const cut = value.indexOf(" → ");      // "from → to": one size for every such pair, and an amount never parts from its unit
  return (
    <div className="er-metric">
      <div className="er-metric-label">{label}</div>
      <div className={`er-metric-value${cut > 0 || value.length > 20 ? " er-metric-long er-metric-pair" : value.length > 14 ? " er-metric-long" : ""}`}>{cut > 0 ? <><span className="er-whole">{value.slice(0, cut + 1)}</span><wbr /><span className="er-whole">{value.slice(cut + 1)}</span></> : value}</div>
      {foot && <div className={`er-metric-foot${down ? " er-down" : ""}`}>{foot}</div>}
      <Tag kind={kind} />
    </div>
  );
}

/** A mark that parts two things set on lines of their own: kept in the text for whoever copies or searches it, in the colour of the paper. */
export const Sep = ({ children }: { children: string }) => <span className="er-sep">{children}</span>;

/** How the report asks the shared charts for their paper look. */
export const PAPER_COMBO = { barEdge: CHART.barEdge, axis: P.lineStrong, dot: P.plate, zero: P.grey };
export const PAPER_BRIDGE = { total: CHART.total, up: CHART.up, upEdge: CHART.upEdge, down: CHART.down, downEdge: CHART.downEdge, line: P.grey };

/** Names each colour of a chart: paper has no hover. A square stands for bars, a stroke for a line, drawn as in the chart: solid with a round
 *  dot, or broken with a square one. */
export function ChartLegend({ items }: { items: { color: string; label: string; edge?: string; shape?: "square" | "circle" | "broken" }[] }) {
  return (
    <div className="er-key">
      {items.map((it) => (
        <span key={it.label}>
          <svg width={it.shape === "square" ? 11 : 26} height={11} aria-hidden="true">
            {it.shape === "square" ? <rect x={0.6} y={0.6} width={9.8} height={9.8} fill={it.color} stroke={it.edge ?? it.color} strokeWidth={1.2} />
              : it.shape === "broken" ? <><path d="M0 5.5H26" stroke={it.color} strokeWidth={2} strokeDasharray="6 3" /><rect x={10} y={2.5} width={6} height={6} fill={P.plate} stroke={it.color} strokeWidth={1.6} /></>
              : <><path d="M0 5.5H26" stroke={it.color} strokeWidth={2} /><circle cx={13} cy={5.5} r={3} fill={it.color} /></>}
          </svg>{it.label}</span>
      ))}
    </div>
  );
}

/** Daily closes, joined by straight lines: nothing between two days is drawn as if it were known. */
export function EditorialPriceChart({ points, height = 210 }: { points: { date: string; close: number }[]; height?: number }) {
  if (points.length < 2) return null;
  const rows = points.map((p) => ({ date: dayIST(p.date, { month: "short", day: "2-digit" }) ?? p.date, close: p.close }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={P.lineSoft} vertical={false} />
        <XAxis dataKey="date" tick={{ fill: P.grey, fontSize: 10 }} axisLine={{ stroke: P.lineStrong }} tickLine={false} minTickGap={34} />
        <YAxis tick={{ fill: P.grey, fontSize: 10 }} axisLine={false} tickLine={false} width={54} domain={["auto", "auto"]} tickFormatter={(v) => `₹${v}`} />
        <Tooltip formatter={(v: number) => [`₹${fixed(v, 2)}`, "Close"]} contentStyle={{ background: P.plate, border: `1px solid ${P.line}`, borderRadius: 6, fontSize: 12 }} />
        <Area type="linear" dataKey="close" stroke={P.green} strokeWidth={1.6} fill={P.green2} fillOpacity={0.07} isAnimationActive={false}
              dot={(p: { cx?: number; cy?: number; index?: number }) => p.index === rows.length - 1 ? <circle key="last" cx={p.cx} cy={p.cy} r={3.4} fill={P.green} stroke={P.plate} strokeWidth={1.4} /> : <g key={p.index} />} />
      </AreaChart>
    </ResponsiveContainer>
  );
}
