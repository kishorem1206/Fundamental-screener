// The parts every Trading list shares (Trading redesign, 27 Dec 2026): what is filtered with a way to lift each filter, a column name that
// sorts, the stock's cell, and the timeframe choice above a table.
import type { ReactNode } from "react";
import { QUADRANT } from "../shared/lib/marketStatus";

/** A filter that is set: what it says, and what lifts it. */
export type Set1 = { id: string; label: ReactNode; lift: () => void };
export function Applied({ items, onClear, scope }: { items: Set1[]; onClear: () => void; scope?: string }) {
  if (!items.length) return null;
  return (
    <div className="tr-applied" role="group" aria-label="Filters set">
      <span className="mut">{scope ?? "Filtered by"}</span>
      {items.map((x) => <button key={x.id} onClick={x.lift} title="Remove this filter"><span>{x.label}</span><span aria-hidden>✕</span></button>)}
      <button className="dl-link" onClick={onClear}>Clear all {items.length}</button>
    </div>
  );
}
/** The filters that differ from where the page starts. Each entry: id, whether it is set, its words, what lifts it. */
export const setOnes = (all: [string, unknown, ReactNode, () => void][]): Set1[] => all.filter(([, on]) => !!on).map(([id, , label, lift]) => ({ id, label, lift }));

export function SortTh<K extends string>({ k, sort, onSort, children, right, title, id, className }: {
  k: K; sort: { key: K; dir: 1 | -1 }; onSort: (k: K) => void; children: ReactNode; right?: boolean; title?: string; /** the stock's column */ id?: boolean; className?: string;
}) {
  const on = sort.key === k;
  return <th title={title} className={`${right ? "dl-r" : ""}${id ? " dl-id" : ""}${className ? ` ${className}` : ""}`} aria-sort={on ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
    <button onClick={() => onSort(k)}>{children}{on ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button></th>;
}

export function StockCell({ sym, name, more }: { sym: string; name: string; more?: string | null }) {
  return <td className="dl-id"><span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{sym.slice(0, 1)}</span>
    <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{sym}</span><span className="dl-nm" style={{ display: "block" }} title={`${name}${more ? ` · ${more}` : ""}`}>{name}{more ? ` · ${more}` : ""}</span></span></span></td>;
}

export function TfChoice<T extends string>({ tfs, value, onPick, label = "Timeframe for filters and setup" }: { tfs: readonly T[]; value: T; onPick: (t: T) => void; label?: string }) {
  return <div className="tr-tfrow"><span className="mut">{label}</span><div className="dl-tfseg" role="group" aria-label="Timeframe">{tfs.map((t) => <button key={t} aria-pressed={t === value} onClick={() => onPick(t)}>{t}</button>)}</div></div>;
}

/** A sector rotation class, said the same everywhere: a small square with its quarter filled (as it lies on the rotation chart) and its name. */
const QUARTER: Record<string, [number, number]> = { IMPROVING: [0, 0], LEADING: [6, 0], LAGGING: [0, 6], WEAKENING: [6, 6] };
export function Quad({ q, children }: { q: string | null | undefined; children?: ReactNode }) {
  const at = QUARTER[q ?? ""];
  if (!at) return <span className="mut">{children ?? "—"}</span>;
  return <span className="tr-quad" data-q={q}><svg width={12} height={12} viewBox="0 0 12 12" aria-hidden style={{ color: QUADRANT[q!].color }}><rect x={0.5} y={0.5} width={11} height={11} rx={2} fill="none" stroke="currentColor" opacity={0.45} /><rect x={at[0]} y={at[1]} width={6} height={6} rx={1.5} fill="currentColor" /></svg>
    {children ?? q!.charAt(0) + q!.slice(1).toLowerCase()}</span>;
}
/** One check of a stock: met, not met or not read, in words as well as by its mark. `met` and `not` are what the states are called. */
export function CheckLine({ ok, children, met = "Met", not = "Not met", none = "No reading" }: { ok: boolean | null; children: ReactNode; met?: string; not?: string; none?: string }) {
  return <div className={`su-point ${ok === null ? "na" : ok ? "yes" : "no"}`}><span className="m" aria-hidden>{ok === null ? "–" : ok ? "✓" : "✕"}</span><span className={ok ? "is" : "mut"}>{children}</span><span className="st">{ok === null ? none : ok ? met : not}</span></div>;
}
