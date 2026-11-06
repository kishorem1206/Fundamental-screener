// Holding Analytics: holdings grouped by how much of the book each is, by sector, and by profit or
// loss; any group opens its list of stocks.
import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { BORDER, GREEN, LoadingDot, RED, clr, fmtSigned, usePf, usePrivacy } from "../shared";
import type { Holding, HoldingsResponse } from "../types";

const pct = (n: number) => `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;
const TIERS = [
  { label: ">4%", min: 4, max: Infinity }, { label: "3–4%", min: 3, max: 4 }, { label: "2–3%", min: 2, max: 3 }, { label: "1–2%", min: 1, max: 2 },
  { label: "0.5–1%", min: 0.5, max: 1 }, { label: "0.1–0.5%", min: 0.1, max: 0.5 }, { label: "<0.1%", min: 0, max: 0.1 },
];

function summary(items: Holding[]) {
  const inv = items.reduce((s, h) => s + h.invested_value, 0);
  const cur = items.reduce((s, h) => s + h.current_value, 0);
  return { inv, pnl: cur - inv, pnlPct: inv ? ((cur - inv) / inv) * 100 : 0, profit: items.filter((h) => h.total_pnl >= 0).length, loss: items.filter((h) => h.total_pnl < 0).length };
}

function StockModal({ title, subtitle, items, onClose }: { title: string; subtitle?: string; items: Holding[]; onClose: () => void }) {
  const { hidden } = usePrivacy();
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k); }, [onClose]);
  const profit = items.filter((h) => h.total_pnl >= 0), loss = items.filter((h) => h.total_pnl < 0);
  const rows = [
    { icon: "✓", label: "In Profit", ...summary(profit), count: profit.length, color: GREEN },
    { icon: "✕", label: "In Loss", ...summary(loss), count: loss.length, color: RED },
    { icon: "", label: "Overall", ...summary(items), count: items.length, color: clr(summary(items).pnl) },
  ];
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: "rgb(0 0 0 / 0.65)" }} onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={title} className="relative w-full max-w-sm rounded-xl p-4 space-y-3 flex flex-col"
           style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}`, maxHeight: "85vh" }} onClick={(e) => e.stopPropagation()}>
        <button onClick={onClose} aria-label="Close" className="absolute top-3 right-3 p-1 rounded hover:bg-white/10"><X className="w-4 h-4 text-slate-400" /></button>
        <div><div className="text-sm font-semibold pr-6" style={{ color: "var(--pf-text)" }}>{title}</div>{subtitle && <div className="text-xs text-slate-500 mt-0.5">{subtitle}</div>}</div>
        {items.length > 0 && profit.length !== items.length && loss.length !== items.length && (
          <div className="space-y-1.5">
            {rows.map((r) => (
              <div key={r.label} className="pf-card rounded-lg px-3 py-2 flex items-center justify-between">
                <div className="flex items-center gap-1.5">{r.icon && <span style={{ color: r.color }} className="text-xs">{r.icon}</span>}
                  <span className="text-xs font-medium text-slate-300">{r.label}</span><span className="text-xs text-slate-500">{r.count}×</span></div>
                <div className="flex items-center gap-2">
                  {!hidden && <span className="font-mono text-xs font-semibold" style={{ color: r.color }}>{fmtSigned(r.pnl)}</span>}
                  <span className="font-mono text-xs" style={{ color: r.color }}>{pct(r.pnlPct)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="overflow-y-auto space-y-0.5 flex-1 pf-scroll">
          {[...items].sort((a, b) => b.total_pnl - a.total_pnl).map((h) => (
            <div key={h.symbol} className="flex items-center justify-between px-3 py-2 rounded-lg hover:bg-white/[0.04]">
              <div>
                <div className="text-xs font-medium text-slate-200">{h.symbol}</div>
                {!hidden && <div className="text-xs text-slate-500">{h.quantity.toLocaleString("en-IN")} × ₹{h.avg_cost.toFixed(2)} avg · {h.weight.toFixed(1)}%</div>}
              </div>
              <div className="text-right">
                {!hidden && <div className="font-mono text-xs font-semibold" style={{ color: clr(h.total_pnl) }}>{fmtSigned(h.total_pnl)}</div>}
                <div className="font-mono text-xs" style={{ color: clr(h.pnl_pct) }}>{pct(h.pnl_pct)}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function HoldingAnalytics() {
  const { hidden } = usePrivacy();
  const { data, loading } = usePf<HoldingsResponse>("/analytics/holdings");
  const [modal, setModal] = useState<{ title: string; subtitle?: string; items: Holding[] } | null>(null);
  const all = data?.holdings ?? [];
  const total = summary(all);
  const inProfit = all.filter((h) => h.total_pnl >= 0), inLoss = all.filter((h) => h.total_pnl < 0);
  const tiers = useMemo(() => TIERS.map((tier) => {
    const items = all.filter((h) => h.weight >= tier.min && h.weight < tier.max);
    return items.length ? { tier, items, ...summary(items), port: total.inv ? (summary(items).inv / total.inv) * 100 : 0 } : null;
  }).filter((x): x is NonNullable<typeof x> => x !== null), [all, total.inv]);
  const sectors = useMemo(() => {
    const m = new Map<string, Holding[]>();
    for (const h of all) m.set(h.sector, [...(m.get(h.sector) ?? []), h]);
    return [...m.entries()].map(([sector, items]) => ({ sector, items, ...summary(items), port: total.inv ? (summary(items).inv / total.inv) * 100 : 0 })).sort((a, b) => b.pnl - a.pnl);
  }, [all, total.inv]);

  if (loading && !data) return <LoadingDot label="Loading holdings…" />;
  const head = "px-4 py-2.5 border-b flex items-center gap-1.5";
  return (
    <div className="space-y-3 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div className="grid grid-cols-2 gap-2 items-stretch">
        <div className="pf-card rounded-lg px-4 py-3 flex flex-col justify-center">
          <h1 className="text-sm font-semibold" style={{ color: "var(--pf-text)" }}>Holding Analytics</h1>
          <p className="text-xs text-slate-500 mt-0.5">{all.length} holdings · all accounts</p>
        </div>
        <div className="pf-card rounded-lg overflow-hidden">
          <div className="px-4 py-1.5 border-b flex items-center gap-1.5" style={{ borderColor: BORDER }}><span className="text-xs">💰</span><span className="text-xs font-semibold text-slate-300">P&amp;L Breakdown</span></div>
          <div className="grid grid-cols-3">
            {[{ icon: "✓", label: "In Profit", items: inProfit, color: GREEN }, { icon: "✕", label: "In Loss", items: inLoss, color: RED },
              { icon: "", label: "Overall", items: all, color: clr(total.pnl) }].map((r, i) => {
              const s = summary(r.items);
              return (
                <button key={r.label} className="text-left px-4 py-2.5 hover:bg-white/[0.03] transition-colors" style={{ borderLeft: i ? `1px solid ${BORDER}` : undefined }}
                        onClick={() => setModal({ title: r.label, subtitle: `${r.items.length} holdings`, items: r.items })}>
                  <div className="text-[10px] text-slate-500 uppercase tracking-wider mb-1">{r.icon && <span style={{ color: r.color }} className="mr-0.5">{r.icon}</span>}{r.label}</div>
                  <div className="text-xl font-mono font-bold" style={{ color: r.color }}>{r.items.length}</div>
                  <div className="font-mono text-xs mt-0.5" style={{ color: r.color }}>{hidden ? "•••" : fmtSigned(s.pnl)}</div>
                  <div className="font-mono text-xs" style={{ color: r.color }}>{pct(s.pnlPct)}</div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 items-start">
        <div className="pf-card overflow-hidden">
          <div className={head} style={{ borderColor: BORDER }}><span className="text-sm">📊</span><span className="text-sm font-semibold text-slate-200">Asset Allocation</span><span className="text-xs text-slate-500 ml-auto">by share of the book</span></div>
          {tiers.map(({ tier, items, pnl, pnlPct, port, profit, loss }) => (
            <button key={tier.label} className="w-full text-left px-4 py-2.5 hover:bg-white/[0.03] transition-colors" style={{ borderTop: `1px solid ${BORDER}` }}
                    onClick={() => setModal({ title: `${tier.label} Allocation`, subtitle: `${items.length} holdings`, items })}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5"><span className="text-xs font-medium text-slate-200">{tier.label}</span><span className="text-xs text-slate-500">{items.length}×</span></div>
                <div className="text-right">
                  <div className="flex items-center justify-end gap-1"><span className="text-[10px] text-slate-500">Allocation</span><span className="text-xs text-slate-300 font-medium">{port.toFixed(1)}%</span></div>
                  <div className="flex items-center justify-end gap-1"><span className="text-[10px] text-slate-500">Returns</span><span className="font-mono text-xs font-semibold" style={{ color: clr(pnlPct) }}>{pct(pnlPct)}</span></div>
                </div>
              </div>
              <div className="flex items-center justify-between mt-1">
                <div className="flex items-center gap-2 text-xs"><span style={{ color: GREEN }}>✓{profit}</span><span style={{ color: RED }}>✕{loss}</span></div>
                <span className="font-mono text-xs text-slate-500">{hidden ? "₹ •••" : fmtSigned(pnl)}</span>
              </div>
              <div className="mt-1.5 h-0.5 rounded-full bg-white/[0.06] overflow-hidden"><div className="h-full rounded-full" style={{ width: `${Math.min((port / 35) * 100, 100)}%`, background: clr(pnlPct), opacity: 0.7 }} /></div>
            </button>
          ))}
        </div>
        <div className="pf-card overflow-hidden">
          <div className={head} style={{ borderColor: BORDER }}><span className="text-sm">🏭</span><span className="text-sm font-semibold text-slate-200">By Sector</span><span className="text-xs text-slate-500 ml-auto">{sectors.length} sectors</span></div>
          <div className="p-3 grid grid-cols-2 gap-2">
            {sectors.map(({ sector, items, pnl, pnlPct, port, profit, loss }) => (
              <button key={sector} className="text-left rounded-lg px-3 py-2.5 hover:bg-white/[0.04] transition-colors" style={{ border: `1px solid ${BORDER}` }}
                      onClick={() => setModal({ title: sector, subtitle: `${items.length} holdings`, items })}>
                <div className="flex items-center gap-1 min-w-0 mb-1"><span className="text-xs font-medium text-slate-200 truncate">{sector}</span><span className="text-[10px] text-slate-500 shrink-0">{items.length}×</span></div>
                <div className="flex items-center justify-between">
                  <div className="space-y-0.5">
                    <div className="text-[10px] text-slate-500">Allocation <span className="text-slate-300 font-medium">{port.toFixed(1)}%</span></div>
                    <div className="text-[10px] text-slate-500">Returns <span className="font-mono font-semibold" style={{ color: clr(pnlPct) }}>{pct(pnlPct)}</span></div>
                    <div className="flex items-center gap-1.5 pt-0.5"><span className="text-[10px]" style={{ color: GREEN }}>✓{profit}</span><span className="text-[10px]" style={{ color: RED }}>✕{loss}</span></div>
                  </div>
                  <div className="font-mono text-xs font-semibold text-slate-400">{hidden ? "•••" : fmtSigned(pnl)}</div>
                </div>
                <div className="mt-1.5 h-0.5 rounded-full bg-white/[0.06] overflow-hidden"><div className="h-full rounded-full" style={{ width: `${Math.min((port / 25) * 100, 100)}%`, background: clr(pnlPct), opacity: 0.65 }} /></div>
              </button>
            ))}
          </div>
        </div>
      </div>
      {modal && <StockModal title={modal.title} subtitle={modal.subtitle} items={modal.items} onClose={() => setModal(null)} />}
    </div>
  );
}
