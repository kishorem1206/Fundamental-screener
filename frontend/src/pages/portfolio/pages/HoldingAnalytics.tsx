// Holding Analytics: holdings grouped by how much of the book each is, by sector, and by profit or
// loss; any group opens its list of stocks.
import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { BORDER, GREEN, LoadingDot, RED, clr, fmtSigned, usePf, usePrivacy } from "../shared";
import { Slot } from "../../../daylight/AppFrame";
import { Card, Segmented } from "../../../daylight/components";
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

  const [sortBy, setSortBy] = useState<"return" | "allocation" | "pnl">("return");
  const sorted = useMemo(() => [...sectors].sort((a, b) => (sortBy === "return" ? b.pnlPct - a.pnlPct : sortBy === "allocation" ? b.port - a.port : b.pnl - a.pnl)), [sectors, sortBy]);
  const maxPort = Math.max(1, ...sectors.map((x) => x.port));
  const money = (v: number) => (hidden ? "₹ •••" : fmtSigned(v));
  if (loading && !data) return <LoadingDot label="Loading holdings…" />;
  const winS = summary(inProfit), lossS = summary(inLoss);
  const split = all.length ? (inProfit.length / all.length) * 100 : 0;
  return (
    <>
      <Slot name="right">
        <Card hero>
          <button className="r" style={{ gap: 6, fontSize: 12, color: "var(--hero-mut)" }} onClick={() => setModal({ title: "Overall", subtitle: `${all.length} holdings`, items: all })}>
            Holding analytics · {all.length} holdings · all accounts</button>
          <div className="r" style={{ gap: 8, alignItems: "baseline", margin: "4px 0 12px" }}>
            <span style={{ fontSize: 26, fontWeight: 600 }}>{money(total.pnl)}</span>
            <span style={{ fontSize: 13, fontWeight: 600, color: total.pnl >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{pct(total.pnlPct)}</span>
          </div>
          <div className="r" style={{ gap: 3, height: 7 }} role="img" aria-label={`${inProfit.length} in profit, ${inLoss.length} in loss`}>
            <span style={{ flex: split || 0.001, height: 7, borderRadius: 9, background: "var(--hero-text)" }} />
            <span style={{ flex: 100 - split || 0.001, height: 7, borderRadius: 9, background: "var(--hero-track)" }} />
          </div>
          <div className="r" style={{ gap: 12, marginTop: 12 }}>
            {[{ label: "In profit", items: inProfit, s: winS }, { label: "In loss", items: inLoss, s: lossS }].map((x) => (
              <button key={x.label} style={{ flex: 1, textAlign: "left" }} onClick={() => setModal({ title: x.label === "In profit" ? "In Profit" : "In Loss", subtitle: `${x.items.length} holdings`, items: x.items })}>
                <div style={{ fontSize: 11.5, color: "var(--hero-mut)" }}>{x.label} · {x.items.length}</div>
                <div style={{ fontWeight: 600, fontSize: 15 }}>{money(x.s.pnl)} <span style={{ fontSize: 11.5, color: x.s.pnl >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{pct(x.s.pnlPct)}</span></div>
              </button>))}
          </div>
        </Card>
        <Card title="Asset allocation" right={<span className="mut" style={{ fontSize: 11.5 }}>by share of the book</span>}>
          {tiers.map(({ tier, items, pnl, pnlPct, port, profit, loss }, i) => (
            <button key={tier.label} className="r" style={{ width: "100%", justifyContent: "space-between", padding: "9px 0", borderTop: i ? "1px solid var(--line)" : undefined, textAlign: "left" }}
                    onClick={() => setModal({ title: `${tier.label} Allocation`, subtitle: `${items.length} holdings`, items })}>
              <span><b style={{ fontWeight: 600 }}>{tier.label}</b> <span className="mut" style={{ fontSize: 11.5 }}>{items.length}×</span>
                <div className="dl-note">{port.toFixed(1)}% of book · {profit} in profit, {loss} in loss</div></span>
              <span style={{ textAlign: "right" }}><div style={{ fontWeight: 600, color: pnlPct >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{pct(pnlPct)}</div>
                <div className="dl-note">{money(pnl)}</div></span>
            </button>))}
        </Card>
      </Slot>

      <Card title="By sector" sub={`${sectors.length} sectors, ${sortBy === "return" ? "best return" : sortBy === "allocation" ? "largest share" : "largest P&L"} first. Open one for its stocks.`}
            right={<Segmented blue label="Sort sectors" value={sortBy} onChange={setSortBy} options={[{ id: "return", label: "Return" }, { id: "allocation", label: "Allocation" }, { id: "pnl", label: "P&L" }]} />}
            style={{ flex: "1 0 auto" }}>
        <div style={{ display: "grid", gap: 10, gridTemplateColumns: "repeat(auto-fill, minmax(250px, 1fr))" }}>
          {sorted.map(({ sector, items, pnl, pnlPct, port, profit, loss }) => (
            <button key={sector} className="dl-tile" onClick={() => setModal({ title: sector, subtitle: `${items.length} holdings`, items })} title={`${profit} in profit, ${loss} in loss`}>
              <div className="r" style={{ justifyContent: "space-between", gap: 8 }}>
                <b style={{ fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{sector}</b><span className="mut" style={{ fontSize: 11.5 }}>{items.length}×</span></div>
              <div className="r" style={{ justifyContent: "space-between", marginTop: 8, fontSize: 12.5 }}>
                <span className="mut">Allocation <b style={{ color: "var(--text)", fontWeight: 600 }}>{port.toFixed(1)}%</b></span>
                <b style={{ fontWeight: 600, color: pnlPct >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{pct(pnlPct)}</b></div>
              <div className="r" style={{ justifyContent: "space-between", fontSize: 12.5 }}>
                <span className="mut">P&amp;L <span style={{ fontSize: 11 }}>· ✓{profit} ✕{loss}</span></span><span>{money(pnl)}</span></div>
              <span className="dl-bar neutral" style={{ marginTop: 10, height: 4 }}><b style={{ width: `${(port / maxPort) * 100}%` }} /></span>
            </button>))}
        </div>
      </Card>
      {modal && <StockModal title={modal.title} subtitle={modal.subtitle} items={modal.items} onClose={() => setModal(null)} />}
    </>
  );
}
