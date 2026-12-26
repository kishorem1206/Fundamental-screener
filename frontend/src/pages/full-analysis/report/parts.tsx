/** The report's reusable parts: section opening, provenance label, metric, chart key, price chart. Words and figures come from the caller. */
import type { ReactNode } from "react";
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { P, PROV_LABEL, type Provenance } from "./design";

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

export function MetricCard({ label, value, foot, kind, down }: { label: string; value: string; foot?: string; kind: Provenance; down?: boolean }) {
  return (
    <div className="er-metric">
      <div className="er-metric-label">{label}</div>
      <div className={`er-metric-value${value.length > 20 ? " er-metric-long er-metric-pair" : value.length > 14 ? " er-metric-long" : ""}`}>{value}</div>
      {foot && <div className={`er-metric-foot${down ? " er-down" : ""}`}>{foot}</div>}
      <Tag kind={kind} />
    </div>
  );
}

/** Names each colour of a chart: paper has no hover. A square stands for bars, a short stroke for a line. */
export function ChartLegend({ items }: { items: { color: string; label: string; shape?: "square" | "circle" }[] }) {
  return (
    <div className="er-key">
      {items.map((it) => (
        <span key={it.label}><i className={it.shape === "circle" ? "er-key-line" : "er-key-bar"} style={{ background: it.color }} />{it.label}</span>
      ))}
    </div>
  );
}

/** Daily closes, joined by straight lines: nothing between two days is drawn as if it were known. */
export function EditorialPriceChart({ points, height = 210 }: { points: { date: string; close: number }[]; height?: number }) {
  if (points.length < 2) return null;
  const rows = points.map((p) => ({ date: new Date(p.date).toLocaleDateString("en-IN", { month: "short", day: "2-digit" }), close: p.close }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="er-price-grad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={P.green2} stopOpacity={0.16} />
            <stop offset="100%" stopColor={P.green2} stopOpacity={0.01} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={P.lineSoft} vertical={false} />
        <XAxis dataKey="date" tick={{ fill: P.grey, fontSize: 10 }} axisLine={{ stroke: P.line }} tickLine={false} minTickGap={26} />
        <YAxis tick={{ fill: P.grey, fontSize: 10 }} axisLine={false} tickLine={false} width={54} domain={["auto", "auto"]} tickFormatter={(v) => `₹${v}`} />
        <Tooltip formatter={(v: number) => [`₹${v.toFixed(2)}`, "Close"]} contentStyle={{ background: P.plate, border: `1px solid ${P.line}`, borderRadius: 6, fontSize: 12 }} />
        <Area type="linear" dataKey="close" stroke={P.green} strokeWidth={1.8} fill="url(#er-price-grad)" isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}
