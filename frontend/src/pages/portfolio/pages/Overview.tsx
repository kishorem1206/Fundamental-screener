// Overview: value, today's and overall P&L, XIRR, today against Nifty, top and worst performers,
// the holdings through the day (DayCurve), sector allocation, market cap, mutual funds, and what the closed trades show (the old Insights page).
import { useMemo, useState } from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import {
  AMBER, AccountMark, BLUE, CAP_COLORS, Card, GREEN, KpiCard, LoadingDot, MUTED, PALETTE, RED, ThemedPage, clr, fmtCurrency, fmtPct, rangeQuery, tint,
  useDateRange, usePf, usePrivacy, useSymbolFilter,
} from "../shared";
import DayCurve from "./DayCurve";
import type { Funds, HoldingsResponse, Insight, Insights, OverviewData, StockRow } from "../types";

export default function Overview() {
  const { range } = useDateRange();
  const { symbol } = useSymbolFilter();
  const { hidden, mask } = usePrivacy();
  const { data: ov, loading } = usePf<OverviewData>(`/analytics/overview${rangeQuery(range, symbol)}`);
  const { data: h } = usePf<HoldingsResponse>("/analytics/holdings");
  const { data: st } = usePf<{ stocks: StockRow[] }>("/analytics/stocks");
  const today = new Date(Date.now() - 6 * 86400000).toISOString().slice(0, 10);
  const { data: daily } = usePf<{ days: { date: string; day_return_pct: number; nifty_day_pct: number | null }[] }>(`/analytics/daily?from=${today}`);

  const holdings = useMemo(() => (h?.holdings ?? []).filter((x) => !symbol || x.symbol === symbol), [h, symbol]);
  const invested = holdings.reduce((s, x) => s + x.invested_value, 0);
  const current = holdings.reduce((s, x) => s + x.current_value, 0);
  const overall = current - invested;
  const todayPnl = holdings.some((x) => x.today_pnl != null) ? holdings.reduce((s, x) => s + (x.today_pnl ?? 0), 0) : null;
  const yesterday = current - (todayPnl ?? 0);
  const todayPct = todayPnl != null && yesterday > 0 ? (todayPnl / yesterday) * 100 : null;
  const last = daily?.days?.[daily.days.length - 1];
  const niftyPct = last?.nifty_day_pct ?? null;

  if (loading && !ov) return <ThemedPage><LoadingDot label="Loading portfolio data..." /></ThemedPage>;
  if (ov?.empty) return <ThemedPage><Empty /></ThemedPage>;

  return (
    <ThemedPage>
      <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Portfolio Value" value={mask(fmtCurrency(current))} subtitle={`Invested: ${mask(fmtCurrency(invested))}`} />
        <KpiCard label="Today's P&L"
                 value={todayPnl != null ? <span style={{ color: clr(todayPnl) }}>{mask(fmtCurrency(todayPnl))}</span> : <span className="text-slate-500">—</span>}
                 subtitle={todayPct != null ? fmtPct(todayPct) : "No price change yet today"} subtitleColor={todayPnl != null ? clr(todayPnl) : MUTED} />
        <KpiCard label="Overall Gain / Loss" value={<span style={{ color: clr(overall) }}>{mask(fmtCurrency(overall))}</span>}
                 subtitle={invested > 0 ? fmtPct((overall / invested) * 100) : undefined} subtitleColor={clr(overall)} />
        {range.label === "All Time" ? (
          <KpiCard label="Portfolio XIRR" value={ov?.xirr != null ? <span style={{ color: clr(ov.xirr) }}>{fmtPct(ov.xirr)}</span> : <span className="text-slate-500">—</span>}
                   subtitle={`Annualised return · all cash flows${ov?.xirr_left_out && Object.keys(ov.xirr_left_out).length ? ` · leaves out unreconciled sales of ${Object.keys(ov.xirr_left_out).join(", ")}` : ""}`} />
        ) : (
          <KpiCard label="Realised XIRR" value={ov?.realised_xirr != null ? <span style={{ color: clr(ov.realised_xirr) }}>{fmtPct(ov.realised_xirr)}</span> : <span className="text-slate-500">—</span>}
                   subtitle={`Shares sold in ${range.label} · unrealised ${ov?.unrealised_xirr != null ? fmtPct(ov.unrealised_xirr) : "—"}`} />
        )}
      </div>

      {todayPct != null && niftyPct != null && <BeatNifty mine={todayPct} nifty={niftyPct} />}

      <Card title={<span className="flex items-center gap-2"><span className="h-px w-5" style={{ background: tint("green", 0.5) }} />Top &amp; Worst Performers</span>}>
        <Performers holdings={holdings} stocks={(st?.stocks ?? []).filter((s) => !symbol || s.symbol === symbol)} hidden={hidden} />
      </Card>

      <DayCurve />

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Sector Allocation"><Sectors rows={holdings} hidden={hidden} /></Card>
        <Card title="Market Cap"><CapDonut rows={holdings} hidden={hidden} /></Card>
        <Card title="Mutual Funds" right={<span className="text-[10px] px-1.5 py-0.5 rounded font-medium" style={{ background: tint("blue", 0.1), color: "var(--pf-blue)" }}>Coin</span>}>
          <MutualFunds hidden={hidden} />
        </Card>
      </div>

      <Card title="What Your Trades Show" right={<span className="text-[10px] text-slate-500">Fixed rules on closed trades · also in the AI Assistant</span>}>
        <TradeInsights hidden={hidden} />
      </Card>
    </ThemedPage>
  );
}

export function Empty() {
  return (
    <div className="pf-card max-w-md mx-auto mt-16 p-8 text-center flex flex-col items-center gap-4">
      <div className="w-14 h-14 rounded-2xl flex items-center justify-center text-2xl" style={{ background: tint("green", 0.1), color: GREEN }}>₹</div>
      <h2 className="text-xl font-semibold" style={{ color: "var(--pf-text)" }}>Welcome to your portfolio</h2>
      <p className="text-sm text-slate-500">Connect Kite, Dhan or Upstox in Broker settings, or upload Console's tradebook, and the analytics build from your own trades.</p>
    </div>
  );
}

function BeatNifty({ mine, nifty }: { mine: number; nifty: number }) {
  const delta = mine - nifty, beats = delta >= 0, c = beats ? GREEN : RED;
  return (
    <div className="flex items-center gap-4 rounded-xl px-5 py-3" style={{ background: tint(beats ? "green" : "red", 0.07), border: `1px solid ${tint(beats ? "green" : "red", 0.2)}` }}>
      <img src={beats ? "https://i.postimg.cc/9m1Dw6mM/IMG-20181112-222014.jpg" : "https://i.postimg.cc/5xWWdpcj/Siva.jpg"} alt={beats ? "Beats Nifty" : "Lags Nifty"}
           className="h-24 w-24 rounded-2xl object-cover object-center border-2 shrink-0 self-center" style={{ borderColor: c }} />
      <div className="flex flex-col gap-2">
        <div className="text-base font-bold" style={{ color: c }}>{beats ? `✓ Beats Nifty by ${Math.abs(delta).toFixed(2)}%` : `✗ Lags Nifty by ${Math.abs(delta).toFixed(2)}%`}</div>
        <div className="flex items-center gap-4 text-sm">
          <span className="flex items-center gap-1.5"><span className="text-slate-500 text-xs">My portfolio today</span><span className="font-mono font-bold" style={{ color: clr(mine) }}>{fmtPct(mine)}</span></span>
          <span className="h-3 w-px bg-white/[0.1]" />
          <span className="flex items-center gap-1.5"><span className="text-slate-500 text-xs">Nifty 50</span><span className="font-mono font-bold" style={{ color: clr(nifty) }}>{fmtPct(nifty)}</span></span>
        </div>
      </div>
    </div>
  );
}

type PerfRow = { symbol: string; pnl: number; pct: number };
function Performers({ holdings, stocks, hidden }: { holdings: HoldingsResponse["holdings"]; stocks: StockRow[]; hidden: boolean }) {
  const [tab, setTab] = useState<"overall" | "today">("overall");
  const rows: PerfRow[] = useMemo(() => tab === "today"
    ? holdings.filter((h) => h.day_change_pct != null).map((h) => ({ symbol: h.symbol, pnl: h.today_pnl ?? 0, pct: h.day_change_pct ?? 0 }))
    : stocks.filter((s) => s.buy_value > 0).map((s) => ({ symbol: s.symbol, pnl: s.total_pnl, pct: (s.total_pnl / s.buy_value) * 100 })), [tab, holdings, stocks]);
  const top = rows.filter((r) => r.pct > 0).sort((a, b) => b.pct - a.pct).slice(0, 5);
  const worst = rows.filter((r) => r.pct < 0).sort((a, b) => a.pct - b.pct).slice(0, 5);
  const Table = ({ list, color }: { list: PerfRow[]; color: string }) => list.length === 0 ? <div className="flex items-center justify-center h-24 text-slate-600 text-xs">No data</div> : (
    <table className="w-full" style={{ fontSize: 11 }}>
      <thead><tr style={{ borderBottom: "1px solid var(--pf-border)" }}>
        <th className="py-1.5 text-left text-[10px] uppercase tracking-widest text-slate-600 font-normal">Stock</th>
        <th className="py-1.5 text-right text-[10px] uppercase tracking-widest text-slate-600 font-normal">P&amp;L</th>
        <th className="py-1.5 text-right text-[10px] uppercase tracking-widest text-slate-600 font-normal">Return</th>
      </tr></thead>
      <tbody>{list.map((r) => (
        <tr key={r.symbol} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
          <td className="py-2 font-semibold" style={{ color: "var(--pf-text)" }}>{r.symbol}</td>
          <td className="py-2 text-right font-mono" style={{ color }}>{hidden ? "•••" : fmtCurrency(r.pnl)}</td>
          <td className="py-2 text-right font-mono font-bold" style={{ color }}>{fmtPct(r.pct)}</td>
        </tr>))}</tbody>
    </table>
  );
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-1">
        {(["overall", "today"] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t}
                  className={`px-3 py-1 text-xs rounded-md font-medium transition-colors ${tab === t ? "" : "text-slate-500 hover:text-slate-300"}`}
                  style={tab === t ? { background: tint("blue", 0.2), color: "var(--pf-blue)" } : undefined}>{t === "today" ? "Today" : "All Time"}</button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div><div className="flex items-center gap-1.5 mb-2 text-xs font-semibold" style={{ color: GREEN }}>▲ Top Gainers</div><Table list={top} color={GREEN} /></div>
        <div style={{ borderLeft: "1px solid var(--pf-border)", paddingLeft: 16 }}>
          <div className="flex items-center gap-1.5 mb-2 text-xs font-semibold" style={{ color: RED }}>▼ Top Losers</div><Table list={worst} color={RED} />
        </div>
      </div>
    </div>
  );
}

function Sectors({ rows, hidden }: { rows: HoldingsResponse["holdings"]; hidden: boolean }) {
  const sectors = useMemo(() => {
    const m = new Map<string, { invested: number; pnl: number }>();
    for (const h of rows) { const e = m.get(h.sector) ?? { invested: 0, pnl: 0 }; m.set(h.sector, { invested: e.invested + h.invested_value, pnl: e.pnl + h.total_pnl }); }
    const total = [...m.values()].reduce((s, v) => s + v.invested, 0);
    return [...m.entries()].map(([name, v]) => ({ name, ...v, pct: total ? (v.invested / total) * 100 : 0, pnlPct: v.invested ? (v.pnl / v.invested) * 100 : 0 }))
      .sort((a, b) => b.invested - a.invested);
  }, [rows]);
  if (!sectors.length) return <div className="h-full flex items-center justify-center text-slate-500 text-sm">No holdings</div>;
  return (
    <div className="flex flex-col gap-4">
      <div className="h-3 rounded-full flex overflow-hidden gap-px">
        {sectors.map((s, i) => <div key={s.name} style={{ width: `${s.pct}%`, background: PALETTE[i % PALETTE.length] }} title={`${s.name}: ${s.pct.toFixed(1)}%`} />)}
      </div>
      <div className="flex flex-col gap-2">
        {sectors.map((s, i) => (
          <div key={s.name} className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0">
              <span className="h-2 w-2 rounded-full shrink-0" style={{ background: PALETTE[i % PALETTE.length] }} />
              <span className="text-xs text-slate-400 truncate">{s.name}</span>
              <span className="text-xs text-slate-600 tabular-nums">{s.pct.toFixed(1)}%</span>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              <span className="text-xs font-mono text-slate-400">{hidden ? "•••••" : fmtCurrency(s.invested)}</span>
              <span className="text-xs font-mono tabular-nums" style={{ color: clr(s.pnlPct) }}>{fmtPct(s.pnlPct)}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function CapDonut({ rows, hidden, size = 160 }: { rows: HoldingsResponse["holdings"]; hidden: boolean; size?: number }) {
  const data = useMemo(() => {
    const m = new Map<string, number>();
    for (const h of rows) m.set(h.market_cap, (m.get(h.market_cap) ?? 0) + h.invested_value);
    const total = [...m.values()].reduce((s, v) => s + v, 0);
    return [...m.entries()].map(([name, value]) => ({ name, value, pct: total ? (value / total) * 100 : 0, color: CAP_COLORS[name] ?? MUTED })).sort((a, b) => b.value - a.value);
  }, [rows]);
  if (!data.length) return <div className="flex items-center justify-center h-48 text-slate-600 text-xs">No holdings</div>;
  return (
    <div className="flex items-center gap-4 h-full">
      <div className="shrink-0" style={{ width: size, height: size }}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={size * 0.3} outerRadius={size * 0.45} paddingAngle={2} startAngle={90} endAngle={-270} stroke="var(--pf-card)">
              {data.map((d) => <Cell key={d.name} fill={d.color} />)}
            </Pie>
            <Tooltip content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const p = payload[0].payload as (typeof data)[number];
              return (
                <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: "1px solid var(--pf-border-strong)" }}>
                  <div className="font-semibold" style={{ color: "var(--pf-text)" }}>{p.name}</div>
                  <div className="font-mono mt-0.5" style={{ color: p.color }}>{p.pct.toFixed(1)}%</div>
                  {!hidden && <div className="text-slate-400">{fmtCurrency(p.value)}</div>}
                </div>
              );
            }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <div className="flex-1 space-y-2">
        {data.map((d) => (
          <div key={d.name} className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 min-w-0"><span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ background: d.color }} /><span className="text-xs text-slate-400 truncate">{d.name}</span></div>
            <div className="flex items-center gap-2 shrink-0">
              {!hidden && <span className="text-[10px] font-mono text-slate-600">{fmtCurrency(d.value)}</span>}
              <span className="text-xs font-mono font-semibold w-12 text-right" style={{ color: "var(--pf-text)" }}>{d.pct.toFixed(1)}%</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function MutualFunds({ hidden }: { hidden: boolean }) {
  const { data, loading } = usePf<Funds>("/funds");
  if (loading && !data) return <div className="flex items-center justify-center h-24 text-slate-600 text-xs">Loading…</div>;
  if (!data?.funds.length) return <div className="flex items-center justify-center h-24 text-slate-600 text-xs text-center px-4">No mutual funds. Kite imports your Coin funds with your holdings.</div>;
  const pct = data.invested ? ((data.pnl ?? 0) / data.invested) * 100 : null;
  const box = "rounded-lg bg-white/[0.03] border border-white/[0.05] px-3 py-2.5";
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-3 gap-3">
        <div className={box}><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Invested</div><div className="text-sm font-mono font-semibold" style={{ color: "var(--pf-text)" }}>{hidden ? "•••••" : fmtCurrency(data.invested)}</div></div>
        <div className={box}><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">Current</div><div className="text-sm font-mono font-semibold" style={{ color: "var(--pf-text)" }}>{hidden ? "•••••" : fmtCurrency(data.value)}</div></div>
        <div className={box}><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">P&amp;L</div>
          <div className="text-sm font-mono font-semibold" style={{ color: clr(data.pnl) }}>{hidden ? "•••••" : data.pnl != null ? fmtCurrency(data.pnl) : "—"}</div>
          <div className="text-[10px] font-mono mt-0.5" style={{ color: clr(pct) }}>{fmtPct(pct)}</div></div>
      </div>
      <div className="flex flex-col gap-1.5 mt-1">
        {data.funds.map((f) => {
          const p = f.invested ? ((f.value - f.invested) / f.invested) * 100 : null;
          return (
            <div key={`${f.isin}-${f.source}`} className="flex items-center justify-between gap-3 rounded-lg px-3 py-2.5 hover:bg-white/[0.03] transition-colors" style={{ border: "1px solid var(--pf-line)" }}>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold truncate" style={{ color: "var(--pf-text)" }}>{f.name}<AccountMark source={f.source} /></div>
                <div className="text-[10px] text-slate-500 mt-0.5">{f.quantity?.toFixed(3)} units · NAV {hidden ? "•••" : f.last_price != null ? `₹${f.last_price.toFixed(2)}` : "—"}{f.nav_date ? ` · ${f.nav_date}` : ""}</div>
              </div>
              <div className="text-right shrink-0">
                <div className="text-xs font-mono font-semibold" style={{ color: clr(f.pnl) }}>{hidden ? "•••••" : fmtCurrency(f.value)}</div>
                <div className="text-[10px] font-mono" style={{ color: clr(p) }}>{fmtPct(p)}</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

const KINDS: { key: keyof Insights; label: string; color: "green" | "red" | "blue" | "amber"; ink: string }[] = [
  { key: "insights", label: "Insight", color: "blue", ink: BLUE }, { key: "warnings", label: "Watch", color: "red", ink: RED },
  { key: "opportunities", label: "Worked", color: "green", ink: GREEN }, { key: "recommendations", label: "Pattern", color: "amber", ink: AMBER },
];

function TradeInsights({ hidden }: { hidden: boolean }) {
  const { data, loading } = usePf<Insights>("/analytics/insights");
  if (loading && !data) return <div className="flex items-center justify-center h-16 text-slate-600 text-xs">Loading…</div>;
  const rows: { kind: (typeof KINDS)[number]; i: Insight }[] = KINDS.flatMap((kind) => (data?.[kind.key] ?? []).map((i) => ({ kind, i })));
  if (!rows.length) return <div className="text-xs text-slate-500">No closed trades to read yet.</div>;
  const veil = (t: string) => (hidden ? t.replace(/₹[\d,.-]+/g, "₹•••••") : t);
  return (
    <div className="grid gap-2 md:grid-cols-2">
      {rows.map(({ kind, i }) => (
        <div key={i.id} className="rounded-lg px-3 py-2.5" style={{ border: "1px solid var(--pf-line)", background: tint(kind.color, 0.04) }}>
          <div className="flex items-center gap-2">
            <span className="text-[10px] px-1.5 py-0.5 rounded font-medium" style={{ background: tint(kind.color, 0.12), color: kind.ink }}>{kind.label}</span>
            <span className="text-xs font-semibold" style={{ color: "var(--pf-text)" }}>{i.title}</span>
          </div>
          <div className="text-[11px] text-slate-400 mt-1">{veil(i.description)}</div>
        </div>
      ))}
    </div>
  );
}
