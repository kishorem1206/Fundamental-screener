// Review: every stock held against the best stock in its basic industry that passes the quality
// gate (framework sections 12-13): classification, quality, size after the checks, the final
// action and why; and, for new money, stocks that pass the gate outside sectors at your limit.
import { StockGlance } from "../../../shared/components/StockGlance";
import { Fragment, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { AMBER, AccountMark, BORDER, Card, GREEN, LoadingDot, MUTED, PageHeader, RED, SymbolBadge, ThemedPage, fmtCurrency, tint, usePf, usePrivacy } from "../shared";
import type { PortfolioResponse } from "../types";
import { Empty } from "./Overview";

export const CLASS_LABEL: Record<string, string> = { EQUITY: "Stocks", EQUITY_FUND: "Equity funds", DEBT: "Debt", GOLD: "Gold", CASH: "Cash", INTERNATIONAL: "International", CRYPTO: "Crypto", OTHER: "Other" };
const ACTION: Record<string, string> = { "Add gradually": GREEN, "Add on confirmation": GREEN, Hold: "var(--pf-text-2)", Watch: AMBER, Reduce: AMBER, Replace: RED, Avoid: RED };
const n = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? "—" : v.toFixed(d));

export default function Review() {
  const { mask } = usePrivacy();
  const { data, loading, error } = usePf<PortfolioResponse>("");
  const [open, setOpen] = useState<string | null>(null);
  if (loading && !data) return <LoadingDot label="Reviewing your holdings…" />;
  if (error) return <ThemedPage><p className="text-sm" style={{ color: RED }}>{error}</p></ThemedPage>;
  if (!data || data.empty) return <ThemedPage><Empty /></ThemedPage>;
  const stocks = data.holdings.filter((h) => h.framework !== undefined || h.final_action);
  const counts = stocks.reduce<Record<string, number>>((m, h) => ({ ...m, [h.final_action ?? "—"]: (m[h.final_action ?? "—"] ?? 0) + 1 }), {});
  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio" title="Review" description="Is each holding still better than what you could own instead? Every stock is set against the best stock in its basic industry that passes the quality gate, and sized within your limits." />
      <div className="flex flex-wrap gap-2">
        {Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([a, c]) => (
          <span key={a} className="px-3 py-1.5 rounded-lg text-xs font-medium" style={{ background: "var(--pf-card)", border: `1px solid ${BORDER}`, color: ACTION[a] ?? MUTED }}>{a} · {c}</span>
        ))}
      </div>
      <div className="pf-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full" style={{ fontSize: 12 }}>
            <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }} className="text-[10px] uppercase tracking-widest text-slate-500">
              <th className="text-left py-2 px-3 font-normal">Holding</th><th className="text-right py-2 px-2 font-normal">Value</th><th className="text-right py-2 px-2 font-normal">Weight</th>
              <th className="text-left py-2 px-2 font-normal">Classification</th><th className="text-right py-2 px-2 font-normal">Quality</th>
              <th className="text-left py-2 px-2 font-normal">Final action</th><th className="text-left py-2 px-3 font-normal">Why</th>
            </tr></thead>
            <tbody>
              {stocks.map((h) => (
                <Fragment key={h.id}>
                  <tr className="hover:bg-white/[0.02] cursor-pointer" style={{ borderBottom: "1px solid var(--pf-line)" }} onClick={() => setOpen(open === h.id ? null : h.id)} aria-expanded={open === h.id}>
                    <td className="py-2 px-3">
                      <div className="flex items-center gap-1.5">{open === h.id ? <ChevronDown className="h-3 w-3 text-slate-500" /> : <ChevronRight className="h-3 w-3 text-slate-500" />}
                        {h.symbol ? <SymbolBadge symbol={h.symbol} /> : <span className="font-semibold">{h.name}</span>}<AccountMark source={h.source} /></div>
                      <div className="text-[11px] text-slate-500 ml-[18px]">{h.sector ?? CLASS_LABEL[h.asset_class]}</div>
                    </td>
                    <td className="py-2 px-2 text-right font-mono tabular-nums">{mask(fmtCurrency(h.value))}</td>
                    <td className="py-2 px-2 text-right font-mono tabular-nums text-slate-400">{h.pct_of_equity !== undefined ? `${n(h.pct_of_equity)}%` : `${n(h.pct_of_total)}%`}</td>
                    <td className="py-2 px-2 text-slate-300">{h.framework?.classification ?? "—"}</td>
                    <td className="py-2 px-2 text-right font-mono tabular-nums">{n(h.framework?.quality)}</td>
                    <td className="py-2 px-2 font-semibold" style={{ color: ACTION[h.final_action ?? ""] ?? MUTED }}>{h.final_action ?? "—"}</td>
                    <td className="py-2 px-3 text-slate-400 max-w-md">{h.final_reason ?? h.class_basis}</td>
                  </tr>
                  {open === h.id && h.framework && (
                    <tr><td colSpan={7} className="px-4 py-3 text-xs space-y-1.5 text-slate-400" style={{ background: tint("green", 0.03) }}>
                      <div>Decision: <b className="text-slate-200">{h.framework.classification} · {h.framework.action}</b>{h.framework.matrix ? ` (${h.framework.matrix})` : ""}.
                        {" "}Size after checks: {h.size_after_checks ?? "none"}{h.target_band_pct ? ` (${h.target_band_pct[0]}–${h.target_band_pct[1]}% of equity)` : ""}
                        {h.add_value_to_band_mid ? <>; adding about {mask(fmtCurrency(h.add_value_to_band_mid))} reaches the middle of the band</> : ""}.</div>
                      {h.notes && h.notes.length > 0 && <div>Checks: {h.notes.join("; ")}.</div>}
                      {h.correlation_with_rest != null && <div>Correlation with the rest of the portfolio: {h.correlation_with_rest}.</div>}
                      {h.comparison && (
                        <div>Against <b className="text-slate-200">{h.comparison.candidate}</b> ({h.comparison.candidate_classification}, {h.comparison.candidate_action.toLowerCase()}):{" "}
                          {h.comparison.better_company ? "the better company" : "not the better company"}, {h.comparison.better_opportunity ? "the better opportunity now" : "not the better opportunity now"} — {h.comparison.why}.{" "}
                          {Object.entries(h.comparison.scores).map(([k, v]) => `${k.replace(/_/g, " ")} ${n(v.held, 0)}→${n(v.candidate, 0)}`).join(", ")}.</div>
                      )}
                      {h.symbol && <div className="pt-2"><StockGlance stockId={h.symbol} hide={["combined"]} /></div>}
                    </td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {data.candidates && data.candidates.length > 0 && (
        <Card title="For new money: pass the gate, ready to buy, outside sectors at your limit">
          <table className="w-full text-xs"><tbody>
            {data.candidates.map((c) => (
              <tr key={c.symbol} style={{ borderTop: "1px solid var(--pf-line)" }}>
                <td className="py-2 px-2"><b className="text-slate-200">{c.symbol}</b> <span className="text-slate-500">{c.basic_industry ?? c.sector}</span></td>
                <td className="py-2 px-2 text-slate-300">{c.classification} · {c.action.toLowerCase()}{c.size && c.size !== "None" ? ` · ${c.size.toLowerCase()}` : ""}</td>
                <td className="py-2 px-2 font-mono tabular-nums text-slate-400">Quality {n(c.quality)} · RS {n(c.relative_strength, 0)} · technical {n(c.technical, 0)} · valuation {n(c.valuation, 0)}</td>
                <td className="py-2 px-2 text-slate-400">{c.vs_weakest_holding_in_industry ? `vs your ${c.vs_weakest_holding_in_industry.holding}: ${c.vs_weakest_holding_in_industry.why}` : `no holding in ${c.basic_industry ?? "this industry"}`}</td>
              </tr>))}
          </tbody></table>
        </Card>
      )}
    </ThemedPage>
  );
}
