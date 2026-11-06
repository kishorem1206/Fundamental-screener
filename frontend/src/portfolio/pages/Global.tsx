// US shares and crypto: the earlier dashboard's US Investments and Crypto pages. Entered by hand or
// from a CSV (ticker, quantity, average cost), valued from Yahoo in dollars and in rupees.
import { useState } from "react";
import { BORDER, Card, GREEN, KpiCard, LoadingDot, MUTED, PageHeader, RED, ThemedPage, clr, fmtCurrency, fmtPct, invalidatePortfolio, pfPost, tint, usePf, usePrivacy } from "../shared";
import type { GlobalData, GlobalRow } from "../types";

const field = { background: "rgb(255 255 255 / 0.04)", border: `1px solid ${BORDER}`, color: "var(--pf-text)" };
const usd = (v: number | null | undefined, d = 2) => (v == null ? "—" : `${v < 0 ? "-" : ""}$${Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d })}`);
const qty = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 6 });
const KIND_LABEL = { US: "US shares", CRYPTO: "Crypto" } as const;

export default function Global() {
  const { mask, hidden } = usePrivacy();
  const { data, loading, error } = usePf<GlobalData>("/global");
  const [form, setForm] = useState({ kind: "US" as "US" | "CRYPTO", ticker: "", quantity: "", avg_cost: "", cost_currency: "USD", name: "" });
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (work: () => Promise<string>) => {
    setBusy(true); setMsg(null);
    try { setMsg({ ok: true, text: await work() }); invalidatePortfolio(); } catch (e) { setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) }); } finally { setBusy(false); }
  };
  if (loading && !data) return <ThemedPage><LoadingDot label="Pricing US shares and crypto…" /></ThemedPage>;

  const t = data?.totals;
  const value = (t?.US.value ?? 0) + (t?.CRYPTO.value ?? 0);
  const invested = (t?.US.invested ?? 0) + (t?.CRYPTO.invested ?? 0);
  const pnlKnown = t ? [t.US, t.CRYPTO].every((x) => x.count === 0 || x.pnl !== null) : false;
  const pnl = pnlKnown ? value - invested : null;
  const canAdd = form.ticker.trim() && Number(form.quantity) > 0 && form.avg_cost !== "" && Number(form.avg_cost) >= 0;

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio" title="US & Crypto" description="US-listed shares and crypto that no Indian broker reports: from INDmoney (connect it in Broker settings) or entered here. Valued from Yahoo Finance in dollars, then in rupees at today's USD/INR. Counted in Allocation and Review." />
      {error && <div role="alert" className="text-xs" style={{ color: RED }}>{error}</div>}
      {msg && <div role={msg.ok ? "status" : "alert"} className="rounded-lg px-4 py-2.5 text-xs whitespace-pre-line" style={{ background: tint(msg.ok ? "green" : "red", 0.08), border: `1px solid ${tint(msg.ok ? "green" : "red", 0.25)}`, color: msg.ok ? GREEN : RED }}>{msg.text}</div>}

      <div className="grid gap-4 grid-cols-2 lg:grid-cols-4">
        <KpiCard label="US & Crypto Value" value={mask(fmtCurrency(value))} subtitle={`Invested: ${mask(fmtCurrency(invested))}`} />
        <KpiCard label="Gain / Loss" value={pnl == null ? <span className="text-slate-500">—</span> : <span style={{ color: clr(pnl) }}>{mask(fmtCurrency(pnl))}</span>}
                 subtitle={pnl != null && invested > 0 ? fmtPct((pnl / invested) * 100) : undefined} subtitleColor={clr(pnl)} />
        <KpiCard label="US Shares" value={mask(fmtCurrency(t?.US.value ?? 0))} subtitle={`${t?.US.count ?? 0} holding${t?.US.count === 1 ? "" : "s"}`} />
        <KpiCard label="Crypto" value={mask(fmtCurrency(t?.CRYPTO.value ?? 0))} subtitle={`${t?.CRYPTO.count ?? 0} line${t?.CRYPTO.count === 1 ? "" : "s"}`} />
      </div>

      {(["US", "CRYPTO"] as const).map((kind) => {
        const rows = (data?.holdings ?? []).filter((r) => r.kind === kind);
        if (!rows.length) return null;
        return (
          <Card key={kind} title={KIND_LABEL[kind]} right={data?.usd_inr ? <span className="text-[10px] text-slate-500 font-mono">USD/INR {data.usd_inr.toFixed(2)}</span> : undefined}>
            <div className="overflow-x-auto pf-scroll">
              <table className="w-full text-xs min-w-[760px] table-fixed">
                <colgroup><col className="w-[18%]" /><col /><col /><col /><col className="w-[8%]" /><col /><col /><col className="w-[9%]" /><col className="w-[8%]" /></colgroup>
                <thead><tr className="text-[10px] uppercase tracking-widest text-slate-500 text-right">
                  <th className="py-2 text-left font-medium">Holding</th><th className="py-2 font-medium">Qty</th><th className="py-2 font-medium">Avg cost</th>
                  <th className="py-2 font-medium">Price</th><th className="py-2 font-medium">Day</th><th className="py-2 font-medium">Value</th>
                  <th className="py-2 font-medium">P&amp;L ₹</th><th className="py-2 font-medium">Return</th><th className="py-2" />
                </tr></thead>
                <tbody>{rows.map((r) => <Row key={r.id} r={r} hidden={hidden} mask={mask} onRemove={() => run(async () => { await pfPost(`/holdings/${r.id}`, undefined, "DELETE"); return `Removed ${r.symbol}.`; })} />)}</tbody>
              </table>
            </div>
          </Card>
        );
      })}
      {data && data.holdings.length === 0 && (
        <Card><div className="text-xs text-slate-500">No US shares or crypto yet. Add them below, one at a time or from a CSV.</div></Card>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Add or update a holding">
          <div className="flex flex-wrap gap-2">
            <select value={form.kind} aria-label="Kind" className="rounded-md px-2 py-1.5 text-xs" style={field}
                    onChange={(e) => { const k = e.target.value as "US" | "CRYPTO"; setForm({ ...form, kind: k, cost_currency: k === "CRYPTO" ? "INR" : "USD" }); }}>
              <option value="US">US share</option><option value="CRYPTO">Crypto</option>
            </select>
            <input placeholder={form.kind === "US" ? "Ticker (AAPL)" : "Coin (BTC)"} value={form.ticker} onChange={(e) => setForm({ ...form, ticker: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-32" style={field} />
            <input placeholder="Quantity" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-24" style={field} />
            <input placeholder="Average cost" value={form.avg_cost} onChange={(e) => setForm({ ...form, avg_cost: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-28" style={field} />
            <select value={form.cost_currency} aria-label="Cost currency" className="rounded-md px-2 py-1.5 text-xs" style={field} onChange={(e) => setForm({ ...form, cost_currency: e.target.value })}>
              <option value="USD">in $</option><option value="INR">in ₹</option>
            </select>
            <input placeholder="Name (optional)" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-40" style={field} />
            <button disabled={busy || !canAdd} className="px-3 py-1.5 rounded-md text-xs font-medium disabled:opacity-40" style={{ background: tint("green", 0.15), color: GREEN, border: `1px solid ${tint("green", 0.25)}` }}
                    onClick={() => run(async () => {
                      const r = await pfPost<{ symbol: string }>("/global", { kind: form.kind, ticker: form.ticker, quantity: Number(form.quantity), avg_cost: Number(form.avg_cost), cost_currency: form.cost_currency, name: form.name || null });
                      setForm({ ...form, ticker: "", quantity: "", avg_cost: "", name: "" });
                      return `Saved ${r.symbol}.`;
                    })}>Save</button>
          </div>
          <p className="text-[11px] text-slate-500 mt-2">Saving a ticker you already hold replaces it. A cost in rupees is what you actually paid, so the rupee P&amp;L includes the currency move; a cost in dollars is turned into rupees at today's rate and leaves it out.</p>
        </Card>
        <Card title="From a CSV">
          <label className="inline-block px-3 py-1.5 rounded-md text-xs cursor-pointer text-slate-300" style={field}>
            Upload CSV
            <input type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => {
              const f = e.target.files?.[0]; e.target.value = ""; if (!f) return;
              run(async () => {
                const r = await fetch("/api/portfolio/global/csv", { method: "POST", body: await f.text(), headers: { "Content-Type": "text/csv" } });
                const b = await r.json(); if (!r.ok) throw new Error(b.detail ?? "Upload failed");
                return `Saved ${b.added.length} holdings${b.added.length ? ` (${b.added.join(", ")})` : ""}.${b.problems.length ? `\n${b.problems.join("\n")}` : ""}`;
              });
            }} />
          </label>
          <pre className="text-[11px] mt-3 rounded-md px-3 py-2 overflow-x-auto" style={{ ...field, color: MUTED }}>{"kind,ticker,quantity,avg_cost,cost_currency,name\nUS,AAPL,4,182.50,USD,Apple\nCRYPTO,BTC,0.015,5200000,INR,Bitcoin"}</pre>
          <p className="text-[11px] text-slate-500 mt-2">cost_currency and name are optional (dollars by default). {data?.source}.</p>
        </Card>
      </div>
    </ThemedPage>
  );
}

function Row({ r, hidden, mask, onRemove }: { r: GlobalRow; hidden: boolean; mask: (s: string) => string; onRemove: () => void }) {
  const cost = r.avg_cost == null ? "—" : r.cost_currency === "INR" ? `₹${r.avg_cost.toLocaleString("en-IN", { maximumFractionDigits: 2 })}` : usd(r.avg_cost);
  const fromIndmoney = r.source === "INDMONEY";
  const sub = [r.name !== r.symbol ? r.name : null, fromIndmoney ? `INDmoney${r.note && !r.as_entered ? ` · ${r.note}` : ""}` : null,
               r.as_entered ? (fromIndmoney ? "INDmoney's value" : "valued as entered") : fromIndmoney ? null : r.note].filter(Boolean).join(" · ");
  return (
    <tr className="text-right font-mono tabular-nums" style={{ borderTop: "1px solid var(--pf-line)" }}
        title={r.as_entered ? `${r.note ?? "Entered as a value"}; as of ${r.price_date}` : `Yahoo ${r.yahoo}${r.price_date ? `, ${r.price_date}` : ""}`}>
      <td className="py-2 text-left font-sans">
        <div className="font-semibold" style={{ color: "var(--pf-text)" }}>{r.symbol}</div>
        {sub && <div className="text-[10px] text-slate-500 truncate">{sub}</div>}
      </td>
      <td className="py-2">{r.quantity == null ? "—" : hidden ? "•••" : qty(r.quantity)}</td>
      <td className="py-2 text-slate-400">{hidden ? "•••" : cost}</td>
      <td className="py-2">{usd(r.price_usd, r.price_usd != null && r.price_usd < 1 ? 4 : 2)}</td>
      <td className="py-2" style={{ color: clr(r.day_change_pct) }}>{fmtPct(r.day_change_pct)}</td>
      <td className="py-2"><div style={{ color: "var(--pf-text)" }}>{mask(fmtCurrency(r.value))}</div><div className="text-[10px] text-slate-500">{hidden ? "•••" : usd(r.value_usd, 0)}</div></td>
      <td className="py-2" style={{ color: clr(r.pnl) }}>{r.pnl == null ? "—" : mask(fmtCurrency(r.pnl))}</td>
      <td className="py-2" style={{ color: clr(r.pnl_pct) }}>{fmtPct(r.pnl_pct)}</td>
      <td className="py-2 pl-3">{fromIndmoney ? <span className="text-[10px] text-slate-500 font-sans" title="Updated from INDmoney every night; disconnect in Broker settings">synced</span>
        : <button className="underline text-slate-500 font-sans" onClick={onRemove}>remove</button>}</td>
    </tr>
  );
}
