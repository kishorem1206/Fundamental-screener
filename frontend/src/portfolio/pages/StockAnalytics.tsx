// Stock analytics: every symbol traded with its P&L (realised plus unrealised), return, trades and
// win rate; a row opens that stock's realised P&L curve and monthly P&L.
import { Fragment, useMemo, useState } from "react";
import { Activity, Search, TrendingDown, TrendingUp } from "lucide-react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BORDER, CARD_BG, ChartTooltip, GREEN, LoadingDot, RED, axisTick, clr, fmtCurrency, fmtPct, rangeQuery, tint, tooltipCursorLine, useDateRange, usePf, usePrivacy, useSymbolFilter } from "../shared";
import type { CurvePoint, MonthRow, StockRow } from "../types";

type SortKey = "total_pnl" | "return_pct" | "turnover" | "win_rate" | "trade_count";
const SORTS: { key: SortKey; label: string }[] = [{ key: "total_pnl", label: "By P&L" }, { key: "return_pct", label: "By Return%" }, { key: "turnover", label: "By Turnover" },
  { key: "win_rate", label: "By Win Rate" }, { key: "trade_count", label: "By Trades" }];
const date = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });

function Detail({ symbol }: { symbol: string }) {
  const { range } = useDateRange();
  const { mask } = usePrivacy();
  const q = rangeQuery(range, symbol);
  const { data: curve } = usePf<{ points: CurvePoint[] }>(`/analytics/equity-curve${q}`);
  const { data: months } = usePf<{ months: MonthRow[] }>(`/analytics/monthly-pnl${q}`);
  const empty = (t: string) => <div className="h-40 flex items-center justify-center text-slate-500 text-sm">{t}</div>;
  return (
    <div className="grid gap-4 lg:grid-cols-2 px-4 py-4" style={{ background: tint("green", 0.03) }}>
      <div><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-2">{symbol} · realised P&amp;L over time</div>
        {!curve?.points.length ? empty("No closed trades for this symbol") : (
          <ResponsiveContainer width="100%" height={160}>
            <AreaChart data={curve.points} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
              <defs><linearGradient id="pfStockEq" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor={GREEN} stopOpacity={0.25} /><stop offset="95%" stopColor={GREEN} stopOpacity={0} /></linearGradient></defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
              <XAxis dataKey="date" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} interval="preserveStartEnd" tickFormatter={(d) => new Date(d).toLocaleDateString("en-IN", { month: "short", year: "2-digit" })} />
              <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={56} />
              <Tooltip content={<ChartTooltip name="Realised P&L" />} cursor={tooltipCursorLine} />
              <Area type="monotone" dataKey="pnl" stroke={GREEN} strokeWidth={2} fill="url(#pfStockEq)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        )}</div>
      <div><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-2">{symbol} · monthly P&amp;L</div>
        {!months?.months.length ? empty("No monthly data for this symbol") : (
          <ResponsiveContainer width="100%" height={160}>
            <BarChart data={months.months} margin={{ top: 4, right: 8, bottom: 0, left: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
              <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={56} />
              <Tooltip content={<ChartTooltip name="Realised P&L" />} cursor={{ fill: "rgb(255 255 255 / 0.04)" }} />
              <Bar dataKey="realised_pnl" radius={[4, 4, 0, 0]} maxBarSize={32}>{months.months.map((m, i) => <Cell key={i} fill={m.realised_pnl >= 0 ? GREEN : RED} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        )}</div>
    </div>
  );
}

function Summary({ icon: Icon, tone, label, s, line }: { icon: typeof TrendingUp; tone: "green" | "red" | "blue"; label: string; s?: StockRow; line: (s: StockRow) => React.ReactNode }) {
  return (
    <div className="pf-card p-4 flex gap-3 items-start">
      <div className="mt-0.5 rounded-lg p-2" style={{ background: tint(tone, 0.1) }}><Icon className="h-4 w-4" style={{ color: { green: GREEN, red: RED, blue: "var(--pf-blue)" }[tone] }} /></div>
      <div className="min-w-0">
        <div className="text-xs uppercase tracking-widest text-slate-500 mb-1">{label}</div>
        <div className="text-base font-mono font-semibold truncate" style={{ color: "var(--pf-text)" }}>{s?.symbol ?? "—"}</div>
        {s && line(s)}
      </div>
    </div>
  );
}

export default function StockAnalytics() {
  const { symbol } = useSymbolFilter();
  const { mask } = usePrivacy();
  const { data, loading } = usePf<{ stocks: StockRow[] }>("/analytics/stocks");
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "total_pnl", desc: true });
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const stocks = useMemo(() => (data?.stocks ?? []).filter((s) => !symbol || s.symbol === symbol), [data, symbol]);
  const rows = useMemo(() => {
    const q = search.trim().toUpperCase();
    return stocks.filter((s) => !q || s.symbol.includes(q)).sort((a, b) => (sort.desc ? b[sort.key] - a[sort.key] : a[sort.key] - b[sort.key]));
  }, [stocks, search, sort]);
  const best = [...stocks].sort((a, b) => b.return_pct - a.return_pct)[0];
  const worst = [...stocks].sort((a, b) => a.return_pct - b.return_pct)[0];
  const active = [...stocks].sort((a, b) => b.trade_count - a.trade_count)[0];
  const toggle = (key: SortKey) => setSort((s) => ({ key, desc: s.key === key ? !s.desc : true }));
  const cols: { label: string; key?: SortKey }[] = [{ label: "Symbol" }, { label: "Total P&L", key: "total_pnl" }, { label: "Return%", key: "return_pct" }, { label: "Avg Buy Price" },
    { label: "Holding Qty" }, { label: "Trades", key: "trade_count" }, { label: "Win Rate%", key: "win_rate" }, { label: "First Trade" }, { label: "Last Trade" }, { label: "Turnover", key: "turnover" }];

  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-2xl font-semibold">Stock Analytics</h1><p className="text-sm text-slate-500">{loading && !data ? "Loading…" : `${stocks.length} symbol${stocks.length !== 1 ? "s" : ""} traded · P&L is realised plus unrealised on what is still held`}</p></div>
      {stocks.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Summary icon={TrendingUp} tone="green" label="Best Stock" s={best} line={(s) => <><div className="text-xs font-mono mt-0.5" style={{ color: GREEN }}>{fmtPct(s.return_pct)}</div><div className="text-xs text-slate-500 mt-0.5">{mask(fmtCurrency(s.total_pnl))}</div></>} />
          <Summary icon={TrendingDown} tone="red" label="Worst Stock" s={worst} line={(s) => <><div className="text-xs font-mono mt-0.5" style={{ color: RED }}>{fmtPct(s.return_pct)}</div><div className="text-xs text-slate-500 mt-0.5">{mask(fmtCurrency(s.total_pnl))}</div></>} />
          <Summary icon={Activity} tone="blue" label="Most Active" s={active} line={(s) => <><div className="text-xs font-mono mt-0.5" style={{ color: "var(--pf-blue)" }}>{s.trade_count} trades</div><div className="text-xs text-slate-500 mt-0.5">Win rate {s.win_rate.toFixed(1)}%</div></>} />
        </div>
      )}
      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center">
        <div className="flex flex-wrap gap-1.5">
          {SORTS.map(({ key, label }) => (
            <button key={key} onClick={() => toggle(key)} aria-pressed={sort.key === key} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${sort.key === key ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300 bg-white/[0.03] hover:bg-white/[0.06]"}`}>
              {label}{sort.key === key && <span className="ml-1">{sort.desc ? "↓" : "↑"}</span>}
            </button>
          ))}
        </div>
        <div className="relative sm:ml-auto">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-500 pointer-events-none" />
          <input type="text" placeholder="Search symbol..." value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search symbol"
                 className="w-48 pl-8 pr-3 py-1.5 text-xs rounded-md text-slate-200 placeholder-slate-600 focus:outline-none" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }} />
        </div>
      </div>
      {loading && !data ? <LoadingDot label="Loading…" /> : (
        <div className="pf-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>
                {cols.map(({ label, key }) => (
                  <th key={label} onClick={key ? () => toggle(key) : undefined} className={`text-left px-4 py-3 text-xs uppercase tracking-widest text-slate-500 font-medium whitespace-nowrap ${key ? "cursor-pointer hover:text-slate-300 select-none" : ""}`}>
                    {label}{key && sort.key === key && <span className="ml-1 text-emerald-400">{sort.desc ? "↓" : "↑"}</span>}
                  </th>
                ))}
              </tr></thead>
              <tbody>
                {rows.length === 0 ? <tr><td colSpan={10} className="px-4 py-8 text-center text-slate-500 text-sm">{search ? `No symbols matching "${search}"` : "No stock data"}</td></tr> : rows.map((s) => (
                  <Fragment key={s.symbol}>
                    <tr onClick={() => setOpen(open === s.symbol ? null : s.symbol)} aria-expanded={open === s.symbol}
                        className="hover:bg-white/[0.02] transition-colors cursor-pointer" style={{ borderBottom: "1px solid var(--pf-line)", background: open === s.symbol ? tint("green", 0.06) : undefined }}>
                      <td className="px-4 py-3"><span className="font-mono text-xs font-semibold px-2 py-0.5 rounded" style={{ background: tint("blue", 0.1), color: "var(--pf-blue)" }} title={s.name}>{s.symbol}</span></td>
                      <td className="px-4 py-3 font-mono text-xs font-semibold" style={{ color: clr(s.total_pnl) }}>{mask(fmtCurrency(s.total_pnl))}</td>
                      <td className="px-4 py-3 font-mono text-xs" style={{ color: clr(s.return_pct) }}>{fmtPct(s.return_pct)}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-300">{s.avg_buy_price != null ? mask(`₹${s.avg_buy_price.toFixed(2)}`) : "—"}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-300">{s.remaining_qty ? s.remaining_qty.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : "—"}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-400">{s.trade_count}</td>
                      <td className="px-4 py-3 font-mono text-xs" style={{ color: s.closed ? (s.win_rate >= 50 ? GREEN : RED) : "var(--pf-muted)" }}>{s.closed ? `${s.win_rate.toFixed(1)}%` : "—"}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-500">{date(s.first_trade)}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-500">{date(s.last_trade)}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-400">{mask(fmtCurrency(s.turnover))}</td>
                    </tr>
                    {open === s.symbol && <tr><td colSpan={10} className="p-0"><Detail symbol={s.symbol} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
