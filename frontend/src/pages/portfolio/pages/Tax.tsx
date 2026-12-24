// Tax center: capital gains on listed shares by financial year. Sales are matched to purchases first
// in, first out (as the Income Tax Act does), at the rate on each sale date, with set-off and the yearly
// long-term exemption. An estimate, not tax advice.
import { useMemo, useState } from "react";
import { AlertCircle, Download, FileText, TrendingDown, TrendingUp } from "lucide-react";
import { useExplain } from "../../../insights/useExplain";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { AMBER, BLUE, BORDER, CARD_BG, GREEN, LoadingDot, RED, SymbolBadge, clr, downloadCsv, fmtCurrency, openPfPage, tint, usePf, usePrivacy } from "../shared";
import type { TaxData, TaxEntry } from "../types";

function Card({ label, value, sub, color, icon }: { label: string; value: string; sub?: string; color?: string; icon?: React.ReactNode }) {
  return (
    <div className="pf-card p-4">
      <div className="flex items-center justify-between mb-2"><span className="text-xs uppercase tracking-widest text-slate-500">{label}</span>{icon}</div>
      <div className="text-2xl font-mono font-semibold tabular-nums" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}
    </div>
  );
}
const Badge = ({ type }: { type: "STCG" | "LTCG" }) => <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold" style={{ background: tint(type === "STCG" ? "amber" : "blue", 0.15), color: type === "STCG" ? AMBER : BLUE }}>{type}</span>;

export default function Tax() {
  const { mask } = usePrivacy();
  const [fy, setFy] = useState<string>("");
  const [tab, setTab] = useState<"All" | "STCG" | "LTCG">("All");
  const [sort, setSort] = useState<{ key: keyof TaxEntry; desc: boolean }>({ key: "sell_date", desc: true });
  useExplain("pf.tax", fy ? { fy } : {});
  const { data: d, loading } = usePf<TaxData>(`/analytics/tax${fy ? `?fy=${encodeURIComponent(fy)}` : ""}`);
  const rows = useMemo(() => (d?.entries ?? []).filter((e) => tab === "All" || e.tax_type === tab).sort((a, b) => {
    const x = a[sort.key], y = b[sort.key]; const c = x < y ? -1 : x > y ? 1 : 0; return sort.desc ? -c : c;
  }), [d, tab, sort]);
  if (loading && !d) return <LoadingDot label="Working out capital gains…" />;
  if (!d || !d.financial_year) return <div className="pf-card p-10 text-center text-sm text-slate-500">No sales yet, so no capital gains.</div>;
  const stTax = d.taxable_stcg * d.stcg_rate / 100, ltTax = d.taxable_ltcg * d.ltcg_rate / 100;
  const split = [{ name: "Net STCG", value: Math.abs(d.net_stcg), fill: AMBER }, { name: "Net LTCG", value: Math.abs(d.net_ltcg), fill: BLUE }].filter((s) => s.value > 0);
  const Th = ({ label, k, right }: { label: string; k?: keyof TaxEntry; right?: boolean }) => (
    <th onClick={k ? () => setSort((s) => ({ key: k, desc: s.key === k ? !s.desc : true })) : undefined}
        className={`px-4 py-3 text-xs uppercase tracking-widest font-medium whitespace-nowrap ${right ? "text-right" : "text-left"} ${k ? "cursor-pointer select-none hover:text-slate-300" : ""}`}
        style={{ color: k && sort.key === k ? GREEN : "var(--pf-muted)" }}>{label}{k && sort.key === k ? (sort.desc ? " ↓" : " ↑") : ""}</th>
  );
  const exportCsv = () => downloadCsv(`capital-gains-${d.financial_year}`, rows.map((e) => ({ Symbol: e.symbol, Type: e.tax_type, BuyDate: e.buy_date, SellDate: e.sell_date, HoldingDays: e.holding_days,
    Quantity: e.quantity, BuyValue: e.buy_value.toFixed(2), SellValue: e.sell_value.toFixed(2), Gain: e.profit.toFixed(2), "Rate%": e.rate })));
  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      {!!d.pending_cost?.length && (
        <div role="note" className="rounded-lg px-4 py-2.5 text-xs" style={{ background: tint("amber", 0.08), border: `1px solid ${tint("amber", 0.25)}`, color: AMBER }}>
          {d.pending_cost.length} sale{d.pending_cost.length === 1 ? "" : "s"} ({d.pending_cost.map((p) => p.symbol).filter((v, i, a) => a.indexOf(v) === i).join(", ")}) came from opening lots whose cost is not entered yet, so they are left out of these figures.{" "}
          <button onClick={() => openPfPage("reconciliation")} className="underline font-semibold">Enter the cost on the Reconciliation page</button>
        </div>)}
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <div>
          <p className="text-xs uppercase tracking-widest text-slate-500 mb-1">Capital gains</p>
          <h1 className="text-2xl font-semibold">Tax Center</h1>
          <p className="text-sm text-slate-500 mt-0.5">Listed shares · STCG 20% and LTCG 12.5% from 23 July 2024 (15% and 10% before) · LTCG exempt up to {d.ltcg_exemption === 125000 ? "₹1,25,000" : "₹1,00,000"} a year</p>
        </div>
        <div className="flex items-center gap-2">
          <select value={fy || d.financial_year} onChange={(e) => setFy(e.target.value)} aria-label="Financial year" className="rounded-lg px-3 py-2 text-sm text-slate-200 outline-none cursor-pointer" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
            {[...d.financial_years].reverse().map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
          <button onClick={exportCsv} className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 hover:text-slate-100" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}><Download className="h-3.5 w-3.5" />Export CSV</button>
        </div>
      </div>
      <div>
        <p className="text-xs uppercase tracking-widest text-slate-500 mb-3">Short term · held 12 months or less</p>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <Card label="STCG Profit" value={mask(fmtCurrency(d.stcg_profit))} icon={<TrendingUp className="h-4 w-4 text-emerald-400" />} color={GREEN} />
          <Card label="STCG Loss" value={mask(fmtCurrency(d.stcg_loss))} icon={<TrendingDown className="h-4 w-4 text-red-400" />} color={RED} />
          <Card label="Net STCG" value={mask(fmtCurrency(d.net_stcg))} sub={`Tax at ${d.stcg_rate.toFixed(1)}% = ${mask(fmtCurrency(stTax))}`} color={clr(d.net_stcg)} />
        </div>
      </div>
      <div>
        <p className="text-xs uppercase tracking-widest text-slate-500 mb-3">Long term · held more than 12 months</p>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <Card label="LTCG Profit" value={mask(fmtCurrency(d.ltcg_profit))} icon={<TrendingUp className="h-4 w-4 text-emerald-400" />} color={GREEN} />
          <Card label="LTCG Loss" value={mask(fmtCurrency(d.ltcg_loss))} icon={<TrendingDown className="h-4 w-4 text-red-400" />} color={RED} />
          <Card label="Net LTCG" value={mask(fmtCurrency(d.net_ltcg))} sub={`Taxable after the exemption: ${mask(fmtCurrency(d.taxable_ltcg))}`} color={clr(d.net_ltcg)} />
          <Card label="LTCG Exemption" value={mask(fmtCurrency(d.ltcg_exemption))} sub={`${mask(fmtCurrency(Math.max(0, d.ltcg_exemption - Math.max(0, d.net_ltcg - d.short_term_loss_set_off))))} of it unused`} />
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div className="pf-card p-6">
          <div className="flex items-center gap-2 mb-3"><AlertCircle className="h-4 w-4" style={{ color: AMBER }} /><span className="text-xs uppercase tracking-widest text-slate-500">Estimated tax · {d.financial_year}</span></div>
          <div className="text-4xl font-mono font-bold tabular-nums mb-1" style={{ color: d.tax > 0 ? AMBER : GREEN }}>{mask(fmtCurrency(d.tax))}</div>
          <p className="text-xs text-slate-500 mb-5">Short-term and long-term tax on listed shares for the year</p>
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg p-3" style={{ background: tint("amber", 0.06), border: `1px solid ${tint("amber", 0.2)}` }}>
              <div className="text-xs uppercase tracking-widest mb-1" style={{ color: AMBER }}>STCG tax at {d.stcg_rate.toFixed(1)}%</div>
              <div className="text-xl font-mono font-semibold tabular-nums" style={{ color: AMBER }}>{mask(fmtCurrency(stTax))}</div>
              <div className="text-xs text-slate-500 mt-0.5">On {mask(fmtCurrency(d.taxable_stcg))} of net short-term gains</div>
            </div>
            <div className="rounded-lg p-3" style={{ background: tint("blue", 0.06), border: `1px solid ${tint("blue", 0.2)}` }}>
              <div className="text-xs uppercase tracking-widest mb-1" style={{ color: BLUE }}>LTCG tax at {d.ltcg_rate.toFixed(1)}%</div>
              <div className="text-xl font-mono font-semibold tabular-nums" style={{ color: BLUE }}>{mask(fmtCurrency(ltTax))}</div>
              <div className="text-xs text-slate-500 mt-0.5">On {mask(fmtCurrency(d.taxable_ltcg))} of taxable long-term gains</div>
            </div>
          </div>
          <ul className="text-xs text-slate-500 mt-4 pt-3 space-y-1" style={{ borderTop: "1px solid var(--pf-line)" }}>
            {d.short_term_loss_set_off > 0 && <li>A net short-term loss of {mask(fmtCurrency(d.short_term_loss_set_off))} is set off against long-term gains.</li>}
            {(d.carried_forward_loss.short_term > 0 || d.carried_forward_loss.long_term > 0) && <li>Loss to carry forward (up to 8 years, if you file on time): short term {mask(fmtCurrency(d.carried_forward_loss.short_term))}, long term {mask(fmtCurrency(d.carried_forward_loss.long_term))}.</li>}
            <li>Sales are matched to purchases first in, first out; a year with sales at both old and new rates uses each sale's own rate. Brokerage and charges are not deducted here. An estimate for planning, not tax advice: your broker's tax P&amp;L and a tax adviser are the authority.</li>
          </ul>
        </div>
        <div className="pf-card p-6 flex flex-col">
          <p className="text-xs uppercase tracking-widest text-slate-500 mb-4">STCG vs LTCG split</p>
          {!split.length ? <div className="flex-1 flex items-center justify-center text-slate-600 text-sm">No gains this year</div> : (
            <>
              <ResponsiveContainer width="100%" height={180}>
                <PieChart>
                  <Pie data={split} dataKey="value" nameKey="name" innerRadius={50} outerRadius={78} paddingAngle={2} stroke="var(--pf-card)">{split.map((s) => <Cell key={s.name} fill={s.fill} />)}</Pie>
                  <Tooltip content={({ active, payload }) => !active || !payload?.length ? null : <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}` }}>{payload[0].name}: <span className="font-mono">{mask(fmtCurrency(payload[0].value as number))}</span></div>} />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-1.5 mt-2">{split.map((s) => <div key={s.name} className="flex items-center justify-between text-xs"><span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: s.fill }} /><span className="text-slate-400">{s.name}</span></span><span className="font-mono text-slate-300">{mask(fmtCurrency(s.value))}</span></div>)}</div>
            </>
          )}
        </div>
      </div>
      <div className="pf-card overflow-hidden">
        <div className="flex items-center justify-between gap-3 px-4 py-3 flex-wrap" style={{ borderBottom: `1px solid ${BORDER}` }}>
          <div className="flex items-center gap-2"><FileText className="h-4 w-4 text-slate-500" /><span className="text-sm font-medium text-slate-200">Sales matched to purchases</span><span className="text-xs text-slate-500">{rows.length} lots</span></div>
          <div className="flex gap-1">{(["All", "STCG", "LTCG"] as const).map((t) => <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t}</button>)}</div>
        </div>
        {!rows.length ? <div className="text-slate-600 text-sm text-center py-12">No sales in this view</div> : (
          <div className="overflow-x-auto max-h-[560px] overflow-y-auto pf-scroll">
            <table className="w-full text-sm">
              <thead className="sticky top-0" style={{ background: "var(--pf-card)" }}><tr style={{ borderBottom: `1px solid ${BORDER}` }}>
                <Th label="Symbol" /><Th label="Sell date" k="sell_date" /><Th label="Buy date" /><Th label="Days held" k="holding_days" /><Th label="Qty" right /><Th label="Buy value" right />
                <Th label="Sell value" right /><Th label="Gain" k="profit" right /><Th label="Type" /><Th label="Rate" />
              </tr></thead>
              <tbody>{rows.map((e, i) => (
                <tr key={i} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                  <td className="px-4 py-2.5 whitespace-nowrap"><SymbolBadge symbol={e.symbol} /></td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-400 whitespace-nowrap">{e.sell_date}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-500 whitespace-nowrap">{e.buy_date}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-400">{e.holding_days}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-300 text-right">{e.quantity.toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-400 text-right">{mask(fmtCurrency(e.buy_value))}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-400 text-right">{mask(fmtCurrency(e.sell_value))}</td>
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold text-right tabular-nums" style={{ color: clr(e.profit) }}>{mask(fmtCurrency(e.profit))}</td>
                  <td className="px-4 py-2.5"><Badge type={e.tax_type} /></td>
                  <td className="px-4 py-2.5 font-mono text-xs text-slate-500">{e.rate}%</td>
                </tr>))}</tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
