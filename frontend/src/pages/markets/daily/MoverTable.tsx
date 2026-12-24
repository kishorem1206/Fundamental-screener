// One ranked table of the Daily Market Intelligence page: sortable on any number column, top 10 / 20 /
// 50 / 100, search, CSV export, watchlist star, and the stock name opens the "across the app" drawer.
import { ChartLink } from "../../../shared/components/ChartLink";
import { Fragment, useMemo, useState, type ReactNode } from "react";
import { Download, Star } from "lucide-react";
import { downloadCsv } from "../../../shared/lib/csv";
import { openGlance } from "../../../shared/components/StockGlance";
import type { DailyRow } from "./types";

export type Col = { key: keyof DailyRow; id?: string; nosort?: boolean; label: string; title?: string; fmt: (r: DailyRow) => ReactNode; tone?: (r: DailyRow) => string | undefined; csv?: (r: DailyRow) => unknown };

const INK = "var(--text)";
export const UP = "var(--up-t)", DOWN = "var(--dn-t)";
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
  const base = useMemo(() => rows.filter((r) => r[rank] != null && (!filter || filter(r))), [rows, rank, filter]);
  const ranked = useMemo(() => {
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
  }, [base, rank, desc, top, sort]);
  const click = (key: keyof DailyRow) => setSort((s) => (s.key === key ? { key, desc: !s.desc } : { key, desc: true }));
  const exportCsv = () => downloadCsv(`${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.csv`, ranked.map((r) => ({
    symbol: r.symbol, company: r.name, sector: r.sector ?? "", ...Object.fromEntries(cols.map((c) => [c.label, c.csv ? c.csv(r) : r[c.key]])) })));
  return (
    <section className="dl-tbl flat" aria-label={title}>
      <div className="head" style={{ paddingBottom: 8 }}>
        <div style={{ minWidth: 0, flex: "1 1 300px" }}><div className="ttl" style={{ fontSize: 13.5 }}>{title}{filter && <span className="mut" style={{ fontWeight: 400 }}> · {base.length.toLocaleString("en-IN")} {base.length === 1 ? "share" : "shares"}</span>}</div><div className="dl-note">{note}</div></div>
        <button onClick={exportCsv} disabled={!ranked.length} className="dl-btn panel" title="Download these rows as CSV (opens in Excel)"><Download size={14} /> CSV</button>
      </div>
      <div style={{ overflow: "auto", maxHeight: 620 }}>
        <table>
          <thead>
            <tr>
              <th style={{ width: 26 }} aria-label="Watchlist" />
              <th>#</th>
              <th style={{ cursor: "pointer" }} onClick={() => setSort({ key: "symbol", desc: false })}>Stock</th>
              {cols.map((c) => (
                <th key={c.id ?? c.label} title={c.title} onClick={c.nosort ? undefined : () => click(c.key)} className="dl-r"
                    style={{ cursor: c.nosort ? undefined : "pointer", userSelect: "none", color: !c.nosort && sort.key === c.key ? "var(--sel-fg)" : undefined }}
                    aria-sort={!c.nosort && sort.key === c.key ? (sort.desc ? "descending" : "ascending") : undefined}>
                  {c.label}{!c.nosort && sort.key === c.key ? (sort.desc ? " ↓" : " ↑") : ""}</th>))}
              <th>Sector</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((r, i) => (
              <Fragment key={r.symbol}>
              <tr style={{ cursor: detail ? "pointer" : undefined }} onClick={detail ? () => setOpen(open === r.symbol ? null : r.symbol) : undefined} aria-expanded={detail ? open === r.symbol : undefined}>
                <td>
                  {r.stock_id && <button onClick={(e) => { e.stopPropagation(); onWatch(r); }} title={r.watch ? "On your watchlist (click to remove)" : "Add to the watchlist"} aria-label="Watchlist" aria-pressed={r.watch}>
                    <Star size={14} fill={r.watch ? "var(--blue)" : "none"} color={r.watch ? "var(--blue)" : "var(--neutral)"} /></button>}
                </td>
                <td className="mut">{i + 1}</td>
                <td style={{ maxWidth: 240 }}>
                  <span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
                    <span style={{ minWidth: 0 }}>
                      <span className="r" style={{ gap: 4 }}>{r.stock_id
                        ? <><button onClick={(e) => { e.stopPropagation(); openGlance(r.stock_id!); }} className="dl-sym" title="See this stock on every page">{r.symbol}</button><ChartLink symbol={r.symbol} stockId={r.stock_id ?? undefined} /></>
                        : <span className="dl-sym">{r.symbol}</span>}</span>
                      <span className="dl-nm" style={{ display: "block" }} title={r.name}>{r.name}{r.series !== "EQ" ? ` · ${r.series}` : ""}</span>
                    </span></span>
                </td>
                {cols.map((c) => <td key={c.id ?? c.label} className="dl-r" style={{ whiteSpace: "nowrap", color: c.tone?.(r) ?? INK }}>{c.fmt(r)}</td>)}
                <td className="mut" style={{ maxWidth: 180, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={r.industry ?? undefined}>{r.sector ?? "—"}</td>
              </tr>
              {detail && open === r.symbol && (
                <tr><td colSpan={cols.length + 4} style={{ height: "auto", padding: 14, background: "var(--panel)", whiteSpace: "normal" }}>{detail(r)}</td></tr>)}
              </Fragment>
            ))}
            {!ranked.length && <tr><td colSpan={cols.length + 4} className="mut" style={{ textAlign: "center", height: 80 }}>No stocks match these filters.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="foot">
        <span>A daily discovery layer: it ranks and points, and feeds no score. Click a stock for its readings.</span>
        <span className="r" style={{ gap: 4, whiteSpace: "nowrap" }} role="group" aria-label="Rows shown">Show
          {[10, 20, 50, 100].map((n) => <button key={n} onClick={() => setTop(n)} aria-pressed={top === n} className="dl-menu-item" style={{ display: "inline", width: "auto", padding: "2px 7px" }}>{n}</button>)}</span>
      </div>
    </section>
  );
}
