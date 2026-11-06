// Trade journal: every sale matched to the position it closed (weighted average cost), the open
// positions, and a weekly summary against Nifty 50.
import { useMemo, useState } from "react";
import { CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Download, Clock } from "lucide-react";
import { BORDER, CARD_BG, GREEN, LoadingDot, PageHeader, RED, SymbolBadge, ThemedPage, clr, downloadCsv, fmtCurrency, fmtPct, rangeQuery, useDateRange, usePf, usePrivacy, useSymbolFilter } from "../shared";
import type { DailyData, HoldingsResponse, Journal as JournalData } from "../types";

type Row = { key: string; symbol: string; open: boolean; buy_date: string | null; sell_date: string | null; quantity: number; buy_price: number; sell_price: number | null;
  invested_value: number; exit_value: number | null; profit: number; return_pct: number; holding_days: number; charges: number | null };
type SortKey = "profit" | "return_pct" | "buy_date" | "sell_date" | "holding_days" | "invested_value";
const PAGE = 20;

function monday(iso: string): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
  return d.toISOString().slice(0, 10);
}
const weekLabel = (mon: string) => {
  const a = new Date(`${mon}T00:00:00`), b = new Date(a);
  b.setDate(a.getDate() + 6);
  const f = (x: Date) => x.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
  return `${f(a)} – ${f(b)}`;
};

function Stat({ label, value, color }: { label: string; value: string; color?: string }) {
  return <div className="pf-card p-4"><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">{label}</div><div className="text-xl font-mono font-semibold" style={{ color: color ?? "var(--pf-text)" }}>{value}</div></div>;
}

function Weekly({ rows }: { rows: Row[] }) {
  const { mask } = usePrivacy();
  const [open, setOpen] = useState(true);
  const { data } = usePf<DailyData>("/analytics/daily");
  const nifty = useMemo(() => {
    const m = new Map<string, { first: number; last: number; prev: number | null }>();
    let prev: number | null = null;
    for (const d of data?.days ?? []) {
      const w = monday(d.date), e = m.get(w);
      if (!e) m.set(w, { first: d.nifty_close, last: d.nifty_close, prev }); else e.last = d.nifty_close;
      prev = d.nifty_close;
    }
    return m;
  }, [data]);
  const weeks = useMemo(() => {
    const m = new Map<string, { pnl: number; invested: number; trades: number }>();
    for (const t of rows) {
      if (t.open || !t.sell_date) continue;
      const w = monday(t.sell_date), e = m.get(w) ?? { pnl: 0, invested: 0, trades: 0 };
      m.set(w, { pnl: e.pnl + t.profit, invested: e.invested + t.invested_value, trades: e.trades + 1 });
    }
    return [...m.entries()].map(([w, v]) => {
      const n = nifty.get(w);
      const niftyPct = n ? ((n.last - (n.prev ?? n.first)) / (n.prev ?? n.first)) * 100 : null;
      const ret = v.invested ? (v.pnl / v.invested) * 100 : 0;
      return { w, ...v, ret, niftyPct, alpha: niftyPct == null ? null : ret - niftyPct };
    }).sort((a, b) => b.w.localeCompare(a.w));
  }, [rows, nifty]);
  return (
    <div className="pf-card overflow-hidden">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="w-full flex items-center justify-between px-5 py-4 hover:bg-white/[0.02] transition-colors">
        <span className="text-xs uppercase tracking-widest text-slate-500 font-medium">Weekly Journal</span>{open ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
      </button>
      {open && (
        <div className="overflow-x-auto max-h-[420px] overflow-y-auto pf-scroll">
          <table className="w-full text-sm">
            <thead><tr style={{ borderTop: `1px solid ${BORDER}`, borderBottom: `1px solid ${BORDER}` }}>
              {["Week", "P&L", "Return", "Nifty 50", "Alpha", "Trades"].map((h) => <th key={h} className="text-left px-5 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium whitespace-nowrap" title={h === "Return" ? "P&L over the cost of the positions closed that week" : h === "Nifty 50" ? "Nifty 50's change over the same week" : undefined}>{h}</th>)}
            </tr></thead>
            <tbody>
              {weeks.length === 0 ? <tr><td colSpan={6} className="px-5 py-8 text-center text-slate-500 text-sm">No closed trades in this period</td></tr> : weeks.map((w) => (
                <tr key={w.w} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                  <td className="px-5 py-3 font-mono text-xs text-slate-300 whitespace-nowrap">{weekLabel(w.w)}</td>
                  <td className="px-5 py-3 font-mono font-semibold" style={{ color: clr(w.pnl) }}>{mask(fmtCurrency(w.pnl))}</td>
                  <td className="px-5 py-3 font-mono" style={{ color: clr(w.ret) }}>{fmtPct(w.ret)}</td>
                  <td className="px-5 py-3 font-mono text-xs" style={{ color: clr(w.niftyPct) }}>{fmtPct(w.niftyPct)}</td>
                  <td className="px-5 py-3 font-mono text-xs font-semibold" style={{ color: clr(w.alpha) }}>{fmtPct(w.alpha)}</td>
                  <td className="px-5 py-3 font-mono text-xs text-slate-400">{w.trades}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function Journal() {
  const { range } = useDateRange();
  const { symbol } = useSymbolFilter();
  const { mask } = usePrivacy();
  const [tab, setTab] = useState<"all" | "closed">("all");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "sell_date", desc: true });
  const q = rangeQuery(range, symbol);
  const { data, loading } = usePf<JournalData>(`/analytics/journal${q}${q ? "&" : "?"}limit=5000`);
  const { data: held } = usePf<HoldingsResponse>("/analytics/holdings");

  const rows: Row[] = useMemo(() => {
    const closed: Row[] = (data?.entries ?? []).map((e) => ({ key: `c${e.id}`, symbol: e.symbol, open: false, buy_date: e.buy_date, sell_date: e.sell_date, quantity: e.quantity,
      buy_price: e.buy_price, sell_price: e.sell_price, invested_value: e.invested_value, exit_value: e.exit_value, profit: e.profit, return_pct: e.return_pct, holding_days: e.holding_days, charges: e.charges }));
    if (tab === "closed") return closed;
    const today = Date.now();
    const open: Row[] = (held?.holdings ?? []).filter((h) => !symbol || h.symbol === symbol).map((h) => ({ key: `o${h.symbol}`, symbol: h.symbol, open: true, buy_date: h.buy_date, sell_date: null,
      quantity: h.quantity, buy_price: h.avg_cost, sell_price: h.ltp, invested_value: h.invested_value, exit_value: h.current_value, profit: h.total_pnl, return_pct: h.pnl_pct,
      holding_days: h.buy_date ? Math.round((today - new Date(`${h.buy_date}T00:00:00`).getTime()) / 86400000) : 0, charges: null }));
    return [...open, ...closed];
  }, [data, held, tab, symbol]);
  const searched = useMemo(() => (search.trim() ? rows.filter((r) => r.symbol.includes(search.trim().toUpperCase())) : rows), [rows, search]);
  const sorted = useMemo(() => [...searched].sort((a, b) => {
    const x = a[sort.key] ?? "", y = b[sort.key] ?? "";
    const c = x < y ? -1 : x > y ? 1 : 0;
    return sort.desc ? -c : c;
  }), [searched, sort]);
  const pages = Math.max(1, Math.ceil(sorted.length / PAGE));
  const shown = sorted.slice((page - 1) * PAGE, page * PAGE);
  const closed = rows.filter((r) => !r.open);
  const wins = closed.filter((r) => r.profit > 0);
  const total = closed.reduce((s, r) => s + r.profit, 0);
  const rate = closed.length ? (wins.length / closed.length) * 100 : 0;
  const setKey = (key: SortKey) => { setSort((s) => ({ key, desc: s.key === key ? !s.desc : true })); setPage(1); };
  const Sort = ({ label, k }: { label: string; k: SortKey }) => (
    <button onClick={() => setKey(k)} className={`inline-flex items-center gap-0.5 text-xs uppercase tracking-widest whitespace-nowrap transition-colors ${sort.key === k ? "text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>
      {label}{sort.key === k ? (sort.desc ? <ChevronDown className="w-3 h-3" /> : <ChevronUp className="w-3 h-3" />) : <ChevronDown className="w-3 h-3 opacity-30" />}
    </button>
  );
  const exportCsv = () => downloadCsv("trade-journal", sorted.map((t) => ({ Symbol: t.symbol, Status: t.open ? "Open" : "Closed", EntryDate: t.buy_date ?? "", ExitDate: t.sell_date ?? "",
    EntryPrice: t.buy_price.toFixed(2), ExitPrice: t.sell_price?.toFixed(2) ?? "", Quantity: t.quantity, InvestedValue: t.invested_value.toFixed(2), ExitValue: t.exit_value?.toFixed(2) ?? "",
    PnL: t.profit.toFixed(2), ReturnPercent: t.return_pct.toFixed(2), HoldingDays: t.holding_days, Charges: t.charges?.toFixed(2) ?? "" })));
  const th = "text-left px-4 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium whitespace-nowrap";

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio activity" title="Trade Journal" description={`${rows.length} trades · ${closed.length} closed${data ? ` · charges ${mask(fmtCurrency(data.charges.total))} on the closed ones` : ""}`}
        actions={<button onClick={exportCsv} disabled={!sorted.length} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 transition hover:text-emerald-400 disabled:opacity-40" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}><Download className="h-3.5 w-3.5" />Export CSV</button>} />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        <Stat label="Total Trades" value={String(rows.length)} />
        <Stat label="Winners" value={String(wins.length)} color={GREEN} />
        <Stat label="Losers" value={String(closed.length - wins.length)} color={RED} />
        <Stat label="Win Rate" value={`${rate.toFixed(1)}%`} color={rate >= 50 ? GREEN : RED} />
        <Stat label="Total Realised P&L" value={mask(fmtCurrency(total))} color={clr(total)} />
      </div>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex gap-1 p-1 rounded-lg w-fit" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
          {(["all", "closed"] as const).map((t) => <button key={t} onClick={() => { setTab(t); setPage(1); setSearch(""); }} aria-pressed={tab === t} className={`px-4 py-1.5 text-xs rounded-md font-medium transition-colors ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t === "all" ? "All Trades" : "Closed Trades"}</button>)}
        </div>
        <input type="text" placeholder="Search symbol…" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} aria-label="Search symbol"
               className="w-44 rounded-lg px-3 py-1.5 text-xs text-slate-200 placeholder-slate-600 outline-none focus:border-emerald-500/40" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }} />
      </div>
      {loading && !data ? <LoadingDot label="Loading…" /> : (
        <div className="pf-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>
                <th className={th}>Stock</th><th className={th}>Status</th><th className="text-left px-4 py-3"><Sort label="Entry" k="buy_date" /></th><th className="text-left px-4 py-3"><Sort label="Exit" k="sell_date" /></th>
                <th className="text-left px-4 py-3"><Sort label="Cost" k="invested_value" /></th><th className={th}>Exit val</th><th className="text-left px-4 py-3"><Sort label="P&L" k="profit" /></th>
                <th className="text-left px-4 py-3"><Sort label="Return %" k="return_pct" /></th><th className="text-left px-4 py-3"><Sort label="Days" k="holding_days" /></th>
              </tr></thead>
              <tbody>
                {shown.length === 0 ? <tr><td colSpan={9} className="px-4 py-10 text-center text-slate-500 text-sm">No trades</td></tr> : shown.map((t) => (
                  <tr key={t.key} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                    <td className="px-4 py-3"><SymbolBadge symbol={t.symbol} /></td>
                    <td className="px-4 py-3">{t.open
                      ? <span className="inline-flex items-center gap-1 text-xs text-amber-400"><Clock className="w-3.5 h-3.5" />Open</span>
                      : <span className="inline-flex items-center gap-1 text-xs text-emerald-400"><CheckCircle2 className="w-3.5 h-3.5" />Closed</span>}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300 whitespace-nowrap">{t.buy_date ?? "—"}<div className="text-slate-500">{mask(`₹${t.buy_price.toFixed(2)}`)} × {t.quantity.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</div></td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300 whitespace-nowrap">{t.sell_date ?? (t.open ? "now" : "—")}<div className="text-slate-500">{t.sell_price != null ? mask(`₹${t.sell_price.toFixed(2)}`) : ""}</div></td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300">{mask(fmtCurrency(t.invested_value))}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-300">{t.exit_value != null ? mask(fmtCurrency(t.exit_value)) : "—"}</td>
                    <td className="px-4 py-3 font-mono font-semibold" style={{ color: clr(t.profit) }} title={t.charges != null ? `Charges about ₹${t.charges.toFixed(0)}` : undefined}>{mask(fmtCurrency(t.profit))}</td>
                    <td className="px-4 py-3 font-mono" style={{ color: clr(t.return_pct) }}>{fmtPct(t.return_pct)}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-400">{t.holding_days}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between px-4 py-3 text-xs text-slate-500" style={{ borderTop: `1px solid ${BORDER}` }}>
            <span>{sorted.length ? `${(page - 1) * PAGE + 1}–${Math.min(page * PAGE, sorted.length)} of ${sorted.length}` : "0"}</span>
            <div className="flex items-center gap-1">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous page" className="p-1 rounded hover:bg-white/[0.05] disabled:opacity-30"><ChevronLeft className="w-4 h-4" /></button>
              <span className="font-mono">{page} / {pages}</span>
              <button disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next page" className="p-1 rounded hover:bg-white/[0.05] disabled:opacity-30"><ChevronRight className="w-4 h-4" /></button>
            </div>
          </div>
        </div>
      )}
      <Weekly rows={rows} />
    </ThemedPage>
  );
}
