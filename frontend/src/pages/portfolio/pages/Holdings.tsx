// Holdings: every stock and ETF held, its cost (the tradebook's average), value at today's price,
// day and overall P&L, weights, and the industry and market-cap split.
import { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, LabelList, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ChevronDown, ChevronUp, ChevronsUpDown, Download, Radio, Search } from "lucide-react";
import { liveTime, useLive } from "../../../shared/hooks/useLive";
import {
  AMBER, AccountMark, BORDER, OpeningMark, CARD_BG, GREEN, LoadingDot, MUTED, PALETTE, PageHeader, RED, SymbolBadge, ThemedPage, axisTick, downloadCsv,
  fmtCurrency, fmtRupees, tint, useKiteLive, usePf, usePrivacy, useSymbolFilter, type KiteLive,
} from "../shared";
import type { Holding, HoldingsResponse } from "../types";

type Row = Holding & { group_weight: number };
type Key = keyof Row;

/** Each holding at Kite's own last price (and day change against Kite's previous close) when Kite has it. */
function withKitePrices(rows: Holding[], kite: KiteLive | null): Holding[] {
  const prices = kite?.prices;
  if (!prices) return rows;
  return rows.map((h) => {
    const p = prices[h.symbol];
    if (!p?.ltp) return h;
    const value = h.quantity * p.ltp;
    const pnl = value - h.invested_value;
    return { ...h, ltp: p.ltp, current_value: value, total_pnl: pnl, pnl_pct: h.invested_value ? (pnl / h.invested_value) * 100 : 0, priced: true,
             today_pnl: p.close ? h.quantity * (p.ltp - p.close) : h.today_pnl, day_change_pct: p.close ? (p.ltp / p.close - 1) * 100 : h.day_change_pct };
  });
}

export function Money({ value, signed }: { value: number | null; signed?: boolean }) {
  const { hidden } = usePrivacy();
  if (value === null) return <span className="text-slate-600">—</span>;
  const c = signed ? (value >= 0 ? GREEN : RED) : undefined;
  return <span className={`font-mono tabular-nums ${signed ? "font-semibold" : ""}`} style={{ color: c }}>{hidden ? "•••••" : `${signed && value >= 0 ? "+" : ""}${fmtCurrency(value)}`}</span>;
}

export function Pct({ value }: { value: number | null }) {
  if (value === null || !Number.isFinite(value)) return <span className="text-slate-600">—</span>;
  return <span className="font-mono tabular-nums font-semibold" style={{ color: value >= 0 ? GREEN : RED }}>{`${value >= 0 ? "+" : ""}${value.toFixed(2)}%`}</span>;
}

export function Kpi({ label, value, sub, color }: { label: string; value: React.ReactNode; sub?: React.ReactNode; color?: string }) {
  return (
    <div className="pf-card p-4 flex flex-col gap-1">
      <div className="text-xs uppercase tracking-widest text-slate-500">{label}</div>
      <div className="text-2xl font-mono font-semibold tabular-nums" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>
      {sub && <div className="text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

export default function Holdings() {
  const { hidden, mask } = usePrivacy();
  const { symbol } = useSymbolFilter();
  const live = useLive();
  const { data, loading } = usePf<HoldingsResponse>("/analytics/holdings?by=account");   // the secondary demat in rows of its own, as Kite lists it
  const [tab, setTab] = useState<"all" | "gainers" | "losers">("all");
  const [sector, setSector] = useState("");
  const [cap, setCap] = useState("");
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<{ key: Key; desc: boolean }>({ key: "weight", desc: true });

  const kite = useKiteLive();
  const all = useMemo(() => withKitePrices(data?.holdings ?? [], kite), [data, kite]);
  const filtered = useMemo(() => {
    let rows = all;
    if (symbol) rows = rows.filter((h) => h.symbol === symbol);
    if (tab === "gainers") rows = rows.filter((h) => h.total_pnl >= 0);
    if (tab === "losers") rows = rows.filter((h) => h.total_pnl < 0);
    if (sector) rows = rows.filter((h) => h.sector === sector);
    if (cap) rows = rows.filter((h) => h.market_cap === cap);
    const q = search.trim().toLowerCase();
    if (q) rows = rows.filter((h) => h.symbol.toLowerCase().includes(q) || h.sector.toLowerCase().includes(q) || h.name.toLowerCase().includes(q));
    const groupCost = rows.reduce((s, h) => s + h.invested_value, 0);
    return rows.map((h) => ({ ...h, group_weight: groupCost ? (h.invested_value / groupCost) * 100 : 0 }));
  }, [all, symbol, tab, sector, cap, search]);
  const sorted = useMemo(() => [...filtered].sort((a, b) => {
    const x = a[sort.key] as unknown, y = b[sort.key] as unknown;
    const c = typeof x === "number" || typeof y === "number" ? ((x as number) ?? -Infinity) - ((y as number) ?? -Infinity) : String(x ?? "").localeCompare(String(y ?? ""));
    return sort.desc ? -c : c;
  }), [filtered, sort]);

  const invested = all.reduce((s, h) => s + h.invested_value, 0);
  const value = all.reduce((s, h) => s + h.current_value, 0);
  const pnl = value - invested;
  const today = all.some((h) => h.today_pnl != null) ? all.reduce((s, h) => s + (h.today_pnl ?? 0), 0) : null;
  const winners = all.filter((h) => h.total_pnl >= 0).length;
  const sectors = useMemo(() => [...new Set(all.map((h) => h.sector))].sort(), [all]);
  const caps = useMemo(() => [...new Set(all.map((h) => h.market_cap))].sort(), [all]);
  const groupLabel = sector ? `% ${sector.split(" ")[0]}` : cap ? `% ${cap}` : "% Group";

  const Th = ({ label, k, right }: { label: string; k: Key; right?: boolean }) => {
    const on = sort.key === k;
    const Icon = on ? (sort.desc ? ChevronDown : ChevronUp) : ChevronsUpDown;
    return (
      <th className={`px-2 py-2 text-[10px] uppercase tracking-widest text-slate-500 whitespace-nowrap select-none font-normal cursor-pointer hover:text-slate-300 transition-colors ${right ? "text-right" : "text-left"}`}
          onClick={() => setSort({ key: k, desc: on ? !sort.desc : true })} aria-sort={on ? (sort.desc ? "descending" : "ascending") : "none"}>
        <span className="inline-flex items-center gap-1">{label}<Icon className="h-3 w-3 opacity-60" /></span>
      </th>
    );
  };

  const exportCsv = () => downloadCsv("holdings", sorted.map((h) => ({
    Symbol: h.symbol, Demat: h.account === "SECONDARY" ? "Secondary" : "Primary", Name: h.name, Sector: h.sector, MarketCap: h.market_cap, Quantity: h.quantity, AvgCost: h.avg_cost.toFixed(2), LTP: h.ltp?.toFixed(2) ?? "",
    Invested: h.invested_value.toFixed(2), CurrentValue: h.current_value.toFixed(2), PnL: h.total_pnl.toFixed(2), "PnL%": h.pnl_pct.toFixed(2),
    "Today PnL": h.today_pnl?.toFixed(2) ?? "", "Weight%": h.weight.toFixed(2), FirstBuy: h.buy_date ?? "",
  })));

  const industry = data?.distribution.by_sector ?? [];
  const capPie = (data?.distribution.by_market_cap ?? []).map((d) => ({ name: d.label, value: d.invested_value }));
  const capTotal = capPie.reduce((s, d) => s + d.value, 0);
  const tipStyle = { background: "var(--pf-raised)", border: `1px solid ${BORDER}` };

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio" title="Holdings"
        description={<><span className="font-mono">{filtered.length}</span> open positions · Invested <span className="font-mono">{mask(fmtCurrency(invested))}</span>
          {data?.source === "tradebook" && <> · from your tradebook (import from your broker for the exact list)</>}</>}
        actions={<button onClick={exportCsv} disabled={!sorted.length} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 transition hover:text-slate-100 disabled:opacity-40"
                         style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}><Download className="h-3.5 w-3.5" />Export CSV</button>} />

      {kite && live?.market_open ? (
        <div className="flex items-center gap-2 rounded-lg px-4 py-2.5 text-xs font-medium" style={{ background: tint("green", 0.08), border: `1px solid ${tint("green", 0.2)}`, color: GREEN }}>
          <Radio className="h-3.5 w-3.5 animate-pulse" />Live prices from Kite: values and today's P&amp;L follow Kite, which refreshes them about every 30 seconds (last read {kite.at?.slice(11, 19)})
        </div>
      ) : live && (live.market_open ? (
        <div className="flex items-center gap-2 rounded-lg px-4 py-2.5 text-xs font-medium" style={{ background: tint("green", 0.08), border: `1px solid ${tint("green", 0.2)}`, color: GREEN }}>
          <Radio className="h-3.5 w-3.5 animate-pulse" />Live prices: values and today's P&amp;L follow NSE every minute (last {liveTime(live.updated_at)})
        </div>
      ) : (
        <div className="flex items-center gap-2 rounded-lg px-4 py-2.5 text-xs font-medium" style={{ background: tint("amber", 0.08), border: `1px solid ${tint("amber", 0.25)}`, color: AMBER }}>
          Market closed: values are at the latest close{live.updated_at ? ` (${live.updated_at.slice(0, 10)})` : ""}
        </div>
      ))}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Current Value" value={mask(fmtCurrency(value))} sub={mask(`Invested ${fmtCurrency(invested)}`)} />
        <Kpi label={live?.market_open ? "Today's P&L" : "Day P&L (last close)"} value={today === null ? <span className="text-slate-600">—</span> : mask(`${today >= 0 ? "+" : ""}${fmtCurrency(today)}`)}
             color={today === null ? undefined : today >= 0 ? GREEN : RED} sub={live?.market_open ? "Live" : "Last close against the one before"} />
        <Kpi label="Overall Gain" value={mask(`${pnl >= 0 ? "+" : ""}${fmtCurrency(pnl)}`)} color={pnl >= 0 ? GREEN : RED}
             sub={invested ? `${pnl >= 0 ? "+" : ""}${((pnl / invested) * 100).toFixed(2)}%` : undefined} />
        <Kpi label="Holdings" value={all.length} sub={`${winners} profit · ${all.length - winners} loss`} />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-slate-500" />
          <input type="text" placeholder="Search…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search holdings"
                 className="w-32 rounded-lg py-1.5 pl-7 pr-2 text-xs text-slate-200 placeholder:text-slate-600 outline-none focus:ring-1 focus:ring-emerald-500/40" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }} />
        </div>
        <div className="flex gap-0.5 rounded-lg p-0.5" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
          {(["all", "gainers", "losers"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-2.5 py-1 text-[11px] rounded-md font-medium transition-colors capitalize ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t}</button>
          ))}
        </div>
        <select value={sector} onChange={(e) => { setSector(e.target.value); setCap(""); }} aria-label="Sector" className="rounded-lg px-2 py-1.5 text-[11px] text-slate-300 outline-none cursor-pointer max-w-[180px]" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
          <option value="">All Sectors</option>{sectors.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select value={cap} onChange={(e) => { setCap(e.target.value); setSector(""); }} aria-label="Market cap" className="rounded-lg px-2 py-1.5 text-[11px] text-slate-300 outline-none cursor-pointer" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
          <option value="">All Market Caps</option>{caps.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
        {(sector || cap) && (
          <button onClick={() => { setSector(""); setCap(""); }} className="flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/10 transition-colors">
            {sector || cap} · {filtered.length} · {mask(fmtCurrency(filtered.reduce((s, h) => s + h.invested_value, 0)))}<span className="text-slate-500">✕</span>
          </button>
        )}
      </div>

      {loading && !data ? <LoadingDot label="Loading holdings…" /> : sorted.length === 0 ? (
        <div className="flex h-40 items-center justify-center rounded-xl text-xs text-slate-500" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>No holdings found</div>
      ) : (
        <div className="pf-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full" style={{ fontSize: 11 }}>
              <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>
                <Th label="Symbol" k="symbol" /><Th label="Sector" k="sector" /><Th label="Qty" k="quantity" right /><Th label="Avg" k="avg_cost" right />
                <Th label="LTP" k="ltp" right /><Th label="Invested" k="invested_value" right /><Th label="Value" k="current_value" right />
                <Th label="P&L" k="total_pnl" right /><Th label="P&L%" k="pnl_pct" right /><Th label="Day P&L" k="today_pnl" right />
                <Th label="Day %" k="day_change_pct" right /><Th label="% Cost" k="weight" right /><Th label="% Value" k="weight_now" right />
                <Th label={groupLabel} k="group_weight" right /><Th label="First Buy" k="buy_date" />
              </tr></thead>
              <tbody>
                {sorted.map((h) => (
                  <tr key={`${h.symbol}:${h.account ?? ""}`} className="transition-colors hover:bg-white/[0.02]" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                    <td className="px-2 py-2 whitespace-nowrap" title={h.name}><SymbolBadge symbol={h.symbol} /><AccountMark accounts={h.accounts} /><OpeningMark qty={h.opening_qty} pending={h.pending_cost_qty} /></td>
                    <td className="px-2 py-2 whitespace-nowrap max-w-[120px] truncate text-slate-400" title={h.industry ?? h.sector}>{h.sector}</td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-300">{h.quantity.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-300 text-xs">{hidden ? "•••••" : fmtRupees(h.avg_cost)}</td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums text-xs text-slate-200">{h.ltp != null ? fmtRupees(h.ltp) : "—"}</td>
                    <td className="px-2 py-2 text-right"><Money value={h.invested_value} /></td>
                    <td className="px-2 py-2 text-right"><Money value={h.current_value} /></td>
                    <td className="px-2 py-2 text-right"><Money value={h.priced ? h.total_pnl : null} signed /></td>
                    <td className="px-2 py-2 text-right"><Pct value={h.priced ? h.pnl_pct : null} /></td>
                    <td className="px-2 py-2 text-right"><Money value={h.today_pnl} signed /></td>
                    <td className="px-2 py-2 text-right"><Pct value={h.day_change_pct} /></td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-400">{h.weight.toFixed(1)}%</td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums text-slate-500">{h.weight_now.toFixed(1)}%</td>
                    <td className="px-2 py-2 text-right font-mono tabular-nums font-semibold" style={{ color: sector || cap ? GREEN : MUTED }}>{h.group_weight.toFixed(1)}%</td>
                    <td className="px-2 py-2 whitespace-nowrap font-mono text-slate-500">{h.buy_date ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 items-stretch">
        <div className="pf-card p-5 flex flex-col">
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">Industry Distribution</div>
          {!industry.length ? <div className="text-sm text-slate-600 h-64 flex items-center justify-center">No data</div> : (
            <ResponsiveContainer width="100%" height={Math.max(260, industry.length * 28)}>
              <BarChart data={industry} layout="vertical" margin={{ top: 0, right: 48, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" horizontal={false} />
                <XAxis type="number" tick={{ ...axisTick, fontSize: 10 }} axisLine={false} tickLine={false} tickFormatter={(v) => (hidden ? "•" : fmtCurrency(v))} />
                <YAxis dataKey="label" type="category" width={150} tick={{ ...axisTick, fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "rgb(255 255 255 / 0.03)" }} content={({ active, payload, label }) => !active || !payload?.length ? null : (
                  <div className="rounded-lg px-3 py-2 text-xs" style={tipStyle}>
                    <div className="text-slate-400 mb-1">{label}</div>
                    <div className="font-mono text-slate-200">{hidden ? "•••••" : fmtCurrency(payload[0].value as number)}</div>
                    <div className="font-mono" style={{ color: GREEN }}>{(payload[0].payload.weight as number).toFixed(1)}% of portfolio</div>
                  </div>
                )} />
                <Bar dataKey="invested_value" radius={[0, 4, 4, 0]} maxBarSize={16}>
                  {industry.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  <LabelList dataKey="weight" position="right" formatter={(v: number) => `${v.toFixed(1)}%`} style={{ fontSize: 10, fill: "var(--pf-muted)" }} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
        <div className="pf-card p-5 flex flex-col">
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">Market Cap Distribution</div>
          {!capPie.length ? <div className="text-sm text-slate-600 h-64 flex items-center justify-center">No data</div> : (
            <div className="flex flex-col h-full">
              <ResponsiveContainer width="100%" height={200}>
                <PieChart>
                  <Pie data={capPie} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={52} outerRadius={85} paddingAngle={2} stroke="var(--pf-card)">
                    {capPie.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Pie>
                  <Tooltip content={({ active, payload }) => !active || !payload?.length ? null : (
                    <div className="rounded-lg px-3 py-2 text-xs" style={tipStyle}>
                      <div className="text-slate-400 mb-1">{payload[0].name}</div>
                      <div className="font-mono text-slate-200">{hidden ? "•••••" : fmtCurrency(payload[0].value as number)}</div>
                      <div className="font-mono" style={{ color: GREEN }}>{capTotal ? (((payload[0].value as number) / capTotal) * 100).toFixed(1) : 0}%</div>
                    </div>
                  )} />
                </PieChart>
              </ResponsiveContainer>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 mt-2 px-2">
                {capPie.map((d, i) => (
                  <div key={d.name} className="flex items-center gap-1.5 min-w-0">
                    <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ background: PALETTE[i % PALETTE.length] }} />
                    <span className="text-[10px] text-slate-400 truncate">{d.name}</span>
                    <span className="text-[10px] font-mono text-slate-300 ml-auto shrink-0">{capTotal ? ((d.value / capTotal) * 100).toFixed(1) : 0}%</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </ThemedPage>
  );
}
