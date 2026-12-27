// One ranked table of the Daily Market Intelligence page: sortable on any number column, top 10 / 20 /
// 50 / 100, search, CSV export, watchlist star, and the stock name opens the "across the app" drawer.
import { ChartLink } from "../../../shared/components/ChartLink";
import { createContext, Fragment, useContext, useMemo, useState, type ReactNode } from "react";
import { Download, Star } from "lucide-react";
import { downloadCsv } from "../../../shared/lib/csv";
import { openGlance } from "../../../shared/components/StockGlance";
import { rowProps, useKept } from "../../../app/pageState";
import { SortTh } from "../../../daylight/ListParts";
import { TableScroll } from "../../../daylight/TableScroll";
import { Segmented } from "../../../daylight/components";
import type { DailyRow } from "./types";

export type Col = { key: keyof DailyRow; id?: string; nosort?: boolean; label: string; title?: string; fmt: (r: DailyRow) => ReactNode; tone?: (r: DailyRow) => string | undefined; csv?: (r: DailyRow) => unknown;
  /** the first of a kind of evidence: a thin line stands before it */ start?: boolean; /** words that need room and wrap */ wide?: boolean; /** on the page only, not in the CSV */ page?: boolean; left?: boolean };

const INK = "var(--text)";
export const UP = "var(--up-t)", DOWN = "var(--dn-t)";
export const signTone = (v: number | null | undefined) => (v == null || v === 0 ? INK : v > 0 ? UP : DOWN);

const crore = 1e7, lakh = 1e5;
export const qty = (v: number | null | undefined) => v == null ? "—" : v >= crore ? `${(v / crore).toFixed(2)} Cr` : v >= lakh ? `${(v / lakh).toFixed(2)} L` : v >= 1e3 ? `${(v / 1e3).toFixed(1)} K` : `${Math.round(v)}`;
export const pct = (v: number | null | undefined, d = 2) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(d)}%`);
export const plain = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const cr = (v: number | null | undefined) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: v >= 100 ? 0 : 2 })}`);

/** The session the page shows, so a stock opened from it carries that day's close and change. */
export const SessionDay = createContext<string | null>(null);
export const seenOn = (r: DailyRow, date: string | null) => ({ close: r.close, chg_pct: r.change_pct, date });

type Sort = { key: keyof DailyRow; desc: boolean };
const TOPS = ["10", "20", "50", "100"] as const;

/** A list's rules in full. On a phone two lines of it, and the rest when asked for. */
export function LongNote({ children }: { children: string }) {
  const [all, setAll] = useState(false);
  return <><div className={`dl-note da-long${all ? " all" : ""}`}>{children}</div>{children.length > 110 && <button className="dl-link da-all" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show less" : "Read the rule"}</button>}</>;
}

export default function MoverTable({ title, note, rows, cols, csvCols, rank, rankName, filter, desc = true, onWatch, detail, onClear }: {
  title: string; note: string; rows: DailyRow[]; cols: Col[]; /** the CSV keeps its own columns where the page shows them in another order */ csvCols?: Col[]; rank: keyof DailyRow; rankName?: string;
  filter?: (r: DailyRow) => boolean; desc?: boolean; onWatch: (r: DailyRow) => void; detail?: (r: DailyRow) => ReactNode; /** lifts the page's filters, when some are set */ onClear?: () => void;
}) {
  const day = useContext(SessionDay);
  const [open, setOpen] = useKept<string | null>(`da:open:${title}`, null);
  const [sort, setSort] = useKept<Sort>(`da:sort:${title}`, { key: rank, desc });
  const [topSaid, setTop] = useKept<string>("da:top", "20");
  const top = Number(topSaid);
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
  const click = (key: keyof DailyRow) => setSort((s) => (key === "symbol" ? { key, desc: s.key === key ? !s.desc : false } : s.key === key ? { key, desc: !s.desc } : { key, desc: true }));
  const exportCsv = () => downloadCsv(`${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.csv`, ranked.map((r) => ({
    symbol: r.symbol, company: r.name, sector: r.sector ?? "", ...Object.fromEntries((csvCols ?? cols).filter((c) => !c.page).map((c) => [c.label, c.csv ? c.csv(r) : r[c.key]])) })));
  const nameOf = (k: keyof DailyRow) => (k === "symbol" ? "symbol" : cols.find((c) => c.key === k && !c.nosort)?.label ?? String(k));
  const by = rankName ?? nameOf(rank), order = desc ? "highest" : "lowest", other = sort.key !== rank || sort.desc !== desc;
  const s = { key: sort.key, dir: (sort.desc ? -1 : 1) as 1 | -1 };
  const cell = (c: Col) => `${c.left ? "" : "dl-r"}${c.start ? " da-start" : ""}${c.wide ? " da-wide" : ""}${c.key === rank && !c.nosort ? " da-rank" : ""}`.trim();
  return (
    <section className="dl-tbl flat" aria-label={title}>
      <div className="head">
        <div style={{ minWidth: 0, flex: "1 1 300px" }}>
          <div className="ttl">{title} <span className="mut" style={{ fontWeight: 400 }}>· {base.length.toLocaleString("en-IN")} {base.length === 1 ? "share" : "shares"}</span></div>
          <LongNote>{note}</LongNote>
          {base.length > 0 && <div className="da-by">{base.length > top ? <>The {top} with the {order} <b>{by}</b></> : <>Every one, {order} <b>{by}</b> first</>}{other && <>, now in order of <b>{nameOf(sort.key)}</b> · <button className="dl-link" onClick={() => setSort({ key: rank, desc })}>Back to its own order</button></>}</div>}
        </div>
        <button onClick={exportCsv} disabled={!ranked.length} className="dl-btn panel" title="Download these rows as CSV (opens in Excel)"><Download size={14} /> CSV</button>
      </div>
      <TableScroll label={title}>
        <table>
          <thead>
            <tr>
              <SortTh k="symbol" id sort={s} onSort={click}>Stock</SortTh>
              <th className="dl-r">#</th>
              {cols.map((c) => (c.nosort ? <th key={c.id ?? c.label} title={c.title} className={cell(c)}>{c.label}</th>
                : <SortTh key={c.id ?? c.label} k={c.key} title={c.title} className={cell(c)} sort={s} onSort={click}>{c.label}</SortTh>))}
              <th>Sector</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map((r, i) => {
              const act = detail ? () => setOpen(open === r.symbol ? null : r.symbol) : r.stock_id ? () => openGlance(r.stock_id!, seenOn(r, day)) : null;
              return (
              <Fragment key={r.symbol}>
              <tr {...(act ? rowProps(r.symbol, act) : {})} style={{ cursor: act ? "pointer" : undefined }} data-open={detail && open === r.symbol ? "" : undefined}>
                <td className="dl-id">
                  <span className="r" style={{ gap: 8 }}>
                    {r.stock_id ? <button className="st-star" onClick={(e) => { e.stopPropagation(); onWatch(r); }} title={r.watch ? "On your watchlist (click to remove)" : "Add to the watchlist"} aria-label={r.watch ? `Remove ${r.symbol} from the watchlist` : `Add ${r.symbol} to the watchlist`} aria-pressed={r.watch}>
                      <Star size={15} fill={r.watch ? "var(--blue)" : "none"} color={r.watch ? "var(--blue)" : "var(--neutral)"} /></button> : <span className="st-star" aria-hidden />}
                    <span style={{ minWidth: 0 }}>
                      <span className="r" style={{ gap: 4 }}>{r.stock_id
                        ? <><button onClick={(e) => { e.stopPropagation(); openGlance(r.stock_id!, seenOn(r, day)); }} className="dl-sym" title="See this stock on every page">{r.symbol}</button><ChartLink symbol={r.symbol} stockId={r.stock_id ?? undefined} /></>
                        : <span className="dl-sym" title="In NSE's file, not among the companies the app follows">{r.symbol}</span>}</span>
                      <span className="dl-nm" style={{ display: "block" }} title={r.name}>{r.name}{r.series !== "EQ" ? ` · ${r.series}` : ""}</span>
                    </span></span>
                </td>
                <td className="dl-r mut">{i + 1}</td>
                {cols.map((c) => { const v = c.fmt(r); return <td key={c.id ?? c.label} className={cell(c)} style={{ color: c.tone?.(r) }} title={v === "—" ? "No figure for this session" : undefined}>{v}</td>; })}
                <td className="mut da-sector" title={r.industry ?? undefined}>{r.sector ?? "—"}</td>
              </tr>
              {detail && open === r.symbol && (
                <tr className="da-open"><td colSpan={cols.length + 3}><div>{detail(r)}</div></td></tr>)}
              </Fragment>);
            })}
            {!ranked.length && <tr><td colSpan={cols.length + 3} className="mut"><div className="tr-none"><b>No stocks match these filters.</b>{onClear && <button className="dl-link" onClick={onClear}>Clear the filters</button>}</div></td></tr>}
          </tbody>
        </table>
      </TableScroll>
      <div className="foot">
        <span>A daily discovery layer: it ranks and points, and feeds no score. Click a stock for its readings.</span>
        <span className="r" style={{ gap: 8, whiteSpace: "nowrap" }}><span className="mut">Show</span><Segmented blue label="Rows shown" value={topSaid} onChange={setTop} options={TOPS.map((n) => ({ id: n, label: n }))} /></span>
      </div>
    </section>
  );
}
