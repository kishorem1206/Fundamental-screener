// One ranked table of the Daily Market Intelligence page: sortable on any number column, top 10 / 20 /
// 50 / 100, search, CSV export, watchlist star, and the stock name opens the "across the app" drawer.
import { ChartLink } from "../../../shared/components/ChartLink";
import { Fragment, useMemo, useState, type ReactNode } from "react";
import { Download, Star } from "lucide-react";
import { downloadCsv } from "../../../shared/lib/csv";
import { openGlance } from "../../../shared/components/StockGlance";
import type { DailyRow } from "./types";

export type Col = { key: keyof DailyRow; id?: string; nosort?: boolean; label: string; title?: string; fmt: (r: DailyRow) => ReactNode; tone?: (r: DailyRow) => string | undefined; csv?: (r: DailyRow) => unknown };

const DIM = "var(--text-dim)", INK = "var(--text-secondary)", TEXT = "var(--text-primary)";
export const UP = "var(--accent-green)", DOWN = "var(--accent-red)";
export const signTone = (v: number | null | undefined) => (v == null || v === 0 ? INK : v > 0 ? UP : DOWN);

const crore = 1e7, lakh = 1e5;
export const qty = (v: number | null | undefined) => v == null ? "—" : v >= crore ? `${(v / crore).toFixed(2)} Cr` : v >= lakh ? `${(v / lakh).toFixed(2)} L` : v >= 1e3 ? `${(v / 1e3).toFixed(1)} K` : `${Math.round(v)}`;
export const pct = (v: number | null | undefined, d = 2) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
export const plain = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const cr = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: v >= 100 ? 0 : 2 })}`);

export default function MoverTable({ title, note, rows, cols, rank, filter, desc = true, onWatch, detail }: {
  title: string; note: string; rows: DailyRow[]; cols: Col[]; rank: keyof DailyRow; filter?: (r: DailyRow) => boolean; desc?: boolean;
  onWatch: (r: DailyRow) => void; detail?: (r: DailyRow) => ReactNode;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const [sort, setSort] = useState<{ key: keyof DailyRow; desc: boolean }>({ key: rank, desc });
  const [top, setTop] = useState(20);
  const ranked = useMemo(() => {
    const base = rows.filter((r) => r[rank] != null && (!filter || filter(r)));
    const byRank = [...base].sort((a, b) => ((b[rank] as number) - (a[rank] as number)) * (desc ? 1 : -1)).slice(0, top);
    if (sort.key === rank && sort.desc === desc) return byRank;
    const v = (r: DailyRow) => r[sort.key];
    return [...byRank].sort((a, b) => {
      const x = v(a), y = v(b);
      if (x == null) return 1;
      if (y == null) return -1;
      const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
      return sort.desc ? -c : c;
    });
  }, [rows, rank, filter, desc, top, sort]);
  const click = (key: keyof DailyRow) => setSort((s) => (s.key === key ? { key, desc: !s.desc } : { key, desc: true }));
  const exportCsv = () => downloadCsv(`${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.csv`, ranked.map((r) => ({
    symbol: r.symbol, company: r.name, sector: r.sector ?? "", ...Object.fromEntries(cols.map((c) => [c.label, c.csv ? c.csv(r) : r[c.key]])) })));
  return (
    <div className="card-rich p-4">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-1">
        <div className="text-sm font-semibold" style={{ color: TEXT }}>{title}</div>
        <div className="flex items-center gap-2 text-xs">
          <span style={{ color: DIM }}>Show</span>
          {[10, 20, 50, 100].map((n) => (
            <button key={n} onClick={() => setTop(n)} className="stage-pill" aria-pressed={top === n} style={{ padding: "1px 8px" }}>{n}</button>))}
          <button onClick={exportCsv} disabled={!ranked.length} className="stage-pill flex items-center gap-1" style={{ padding: "1px 8px" }} title="Download these rows as CSV (opens in Excel)">
            <Download size={12} /> CSV</button>
        </div>
      </div>
      <div className="text-[11px] mb-3" style={{ color: DIM }}>{note}</div>
      <div className="overflow-auto max-h-[560px]" style={{ borderTop: "1px solid var(--border-subtle)" }}>
        <table className="w-full text-xs tabular-nums">
          <thead className="sticky top-0 z-10" style={{ background: "var(--bg-card)" }}>
            <tr style={{ color: DIM }}>
              <th className="w-6" />
              <th className="text-left py-2 pr-3 font-semibold">#</th>
              <th className="text-left py-2 pr-3 font-semibold cursor-pointer" onClick={() => setSort({ key: "symbol", desc: false })}>Stock</th>
              {cols.map((c) => (
                <th key={c.id ?? c.label} title={c.title} onClick={c.nosort ? undefined : () => click(c.key)}
                    className={`text-right py-2 px-2 font-semibold select-none whitespace-nowrap ${c.nosort ? "" : "cursor-pointer"}`}
                    style={{ color: !c.nosort && sort.key === c.key ? "var(--accent-gold-bright)" : DIM }}>
                  {c.label}{!c.nosort && sort.key === c.key ? (sort.desc ? " ↓" : " ↑") : ""}</th>))}
              <th className="text-left py-2 pl-3 font-semibold">Sector</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((r, i) => (
              <Fragment key={r.symbol}>
              <tr style={{ borderTop: "1px solid var(--border-subtle)", cursor: detail ? "pointer" : undefined }}
                  onClick={detail ? () => setOpen(open === r.symbol ? null : r.symbol) : undefined} aria-expanded={detail ? open === r.symbol : undefined}>
                <td className="py-1.5">
                  {r.stock_id && <button onClick={(e) => { e.stopPropagation(); onWatch(r); }} title={r.watch ? "On your watchlist (click to remove)" : "Add to the watchlist"} aria-label="Watchlist">
                    <Star size={12} fill={r.watch ? "var(--accent-gold)" : "none"} color={r.watch ? "var(--accent-gold)" : "var(--text-dim)"} /></button>}
                </td>
                <td className="py-1.5 pr-3" style={{ color: DIM }}>{i + 1}</td>
                <td className="py-1.5 pr-3 max-w-[220px]">
                  {r.stock_id
                    ? <><button onClick={(e) => { e.stopPropagation(); openGlance(r.stock_id!); }} className="text-left hover:underline" title="See this stock on every page"><span className="font-semibold" style={{ color: TEXT }}>{r.symbol}</span></button><ChartLink symbol={r.symbol} stockId={r.stock_id ?? undefined} /></>
                    : <span className="font-semibold" style={{ color: TEXT }}>{r.symbol}</span>}
                  <div className="truncate text-[10px]" style={{ color: DIM }} title={r.name}>{r.name}{r.series !== "EQ" ? ` · ${r.series}` : ""}</div>
                </td>
                {cols.map((c) => <td key={c.id ?? c.label} className="text-right py-1.5 px-2 whitespace-nowrap" style={{ color: c.tone?.(r) ?? INK }}>{c.fmt(r)}</td>)}
                <td className="py-1.5 pl-3 max-w-[180px] truncate text-[11px]" style={{ color: DIM }} title={r.industry ?? undefined}>{r.sector ?? "—"}</td>
              </tr>
              {detail && open === r.symbol && (
                <tr><td colSpan={cols.length + 4} className="px-4 py-3" style={{ background: "var(--glass)" }}>{detail(r)}</td></tr>)}
              </Fragment>
            ))}
            {!ranked.length && <tr><td colSpan={cols.length + 4} className="py-6 text-center" style={{ color: DIM }}>No stocks match these filters.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
