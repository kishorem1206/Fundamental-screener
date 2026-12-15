// Trade reconciliation: sales with no purchase behind them, shares held but never bought in the
// tradebook, and opening lots of unknown cost; each resolved with an opening lot (IPO allotment,
// pre-existing holding, transfer, corporate action, other). An opening lot is never a trade; every
// change is audited and the FIFO ledger is rebuilt. Backend: app/portfolio/reconcile.py, fifo_ledger.py.
// At the top, the review queue (ReconcileReview): IPOs and corporate events proposed for approval (review.py).
import { Fragment, useState } from "react";
import { AMBER, BLUE, Card, GREEN, PageHeader, RED, ThemedPage, fmtCurrency, invalidatePortfolio, pfPost, tint, usePf, usePrivacy } from "../shared";
import ReconcileReview, { reviewAnchor, type ReviewQueue } from "./ReconcileReview";

type Exception = { kind: "UNMATCHED_SELL" | "HELD_NOT_BOUGHT" | "PENDING_COST" | "NOT_AT_BROKER" | "TRANSFER_UNCOVERED"; symbol: string; isin: string | null; name: string; quantity: number;
  first_date: string | null; first_price?: number; proceeds?: number; sales?: number; partial_sales?: number; suggested?: string; listing_date?: string | null;
  default_date?: string; held_at_broker?: number; held_by_trades?: number; lot_id?: number; source_type?: string; proposal?: string | null; waiting?: string };
type Lot = { id: number; symbol: string; isin: string | null; source_type: string; source_label: string; quantity: number; price: number | null; cost: number | null;
  pending_cost: boolean; acquired_on: string; credited_on: string | null; notes: string | null; created_at: string; updated_at: string; deleted_at: string | null };
type Data = { summary: { pending: number; unmatched_sell_qty: number; ipo_to_enter: number; opening_to_enter: number; missing_cost: number; pending_cost_sold_qty: number;
  partial_sales: number; completed: number; transfers_to_enter?: number; to_review?: number }; exceptions: Exception[]; lots: Lot[]; source_types: Record<string, string>;
  review?: ReviewQueue;
  audit: { lot_id: number; action: string; before: Lot | null; after: Lot | null; at: string }[] };
type Alloc = { sell_trade_pk: number | null; sale_kind?: string; event_id?: number | null; transfer_lot_id?: number | null; lot_kind: string; opening_lot_id: number | null; sell_date: string; buy_date: string | null; quantity: number;
  buy_price: number | null; sell_price: number; cost: number | null; proceeds: number; realised: number | null; holding_days: number | null };

const KIND = { UNMATCHED_SELL: { label: "Sold, no purchase", color: RED }, HELD_NOT_BOUGHT: { label: "Held, never bought", color: AMBER },
  PENDING_COST: { label: "Cost not known", color: AMBER }, NOT_AT_BROKER: { label: "Not at broker", color: AMBER },
  TRANSFER_UNCOVERED: { label: "Transfer larger than holding", color: RED } } as const;
const FILTERS: [string, string][] = [["pending", "Pending"], ["completed", "Completed"], ["IPO", "IPO allotments"], ["EXISTING", "Existing holdings"],
  ["TRANSFER", "Transferred holdings"], ["CORPORATE_ACTION", "Corporate actions"], ["TRANSFER_OUT", "Transferred out"]];
const day = (iso: string | null | undefined) => (iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");
const q = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 4 });
const field = { background: "var(--pf-bg)", border: "1px solid var(--pf-border)", color: "var(--pf-text)" };

type Form = { symbol: string; isin: string; source_type: string; quantity: string; price: string; cost_unknown: boolean; acquired_on: string; credited_on: string; notes: string };

function LotForm({ start, types, onSave, onCancel, busy }: { start: Form; types: Record<string, string>; onSave: (f: Form) => void; onCancel: () => void; busy: boolean }) {
  const [f, setF] = useState<Form>(start);
  const cost = !f.cost_unknown && Number(f.quantity) > 0 && f.price !== "" ? Number(f.quantity) * Number(f.price) : null;
  const ipo = f.source_type === "IPO";
  const out = f.source_type === "TRANSFER_OUT";   // leaves at the cost of the lots it takes: no price
  return (
    <div className="rounded-lg p-4 space-y-3" style={{ border: "1px solid var(--pf-border-strong)", background: tint("blue", 0.03) }}>
      <div className="flex flex-wrap gap-3 text-[11px] text-slate-500">
        <label>Source<select value={f.source_type} onChange={(e) => setF({ ...f, source_type: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs" style={field}>
          {Object.entries(types).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label>Stock<input value={f.symbol} readOnly className="block mt-1 rounded-md px-2 py-1.5 text-xs w-32 opacity-80" style={field} /></label>
        <label>ISIN<input value={f.isin} onChange={(e) => setF({ ...f, isin: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs w-36" style={field} /></label>
        <label>{ipo ? "Allotted quantity" : "Quantity"}<input type="number" min="0" value={f.quantity} onChange={(e) => setF({ ...f, quantity: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs w-28" style={field} /></label>
        {!out && <label>{ipo ? "Allotment price ₹" : "Acquisition price ₹"}<input type="number" min="0" step="0.01" value={f.cost_unknown ? "" : f.price} disabled={f.cost_unknown}
          onChange={(e) => setF({ ...f, price: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs w-28 disabled:opacity-40" style={field} /></label>}
        <label>{ipo ? "Allotment date" : out ? "Transfer date" : "Acquisition date"}<input type="date" value={f.acquired_on} onChange={(e) => setF({ ...f, acquired_on: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs" style={field} /></label>
        {ipo && <label>Demat credit date (optional)<input type="date" value={f.credited_on} onChange={(e) => setF({ ...f, credited_on: e.target.value })} className="block mt-1 rounded-md px-2 py-1.5 text-xs" style={field} /></label>}
      </div>
      <div className="flex flex-wrap items-center gap-4 text-xs">
        {out ? <span className="text-slate-400">The shares leave at the cost of the lots they take, first in, first out: no gain or loss, nothing taxed.</span> :
        <label className="flex items-center gap-1.5 text-slate-400"><input type="checkbox" checked={f.cost_unknown} onChange={(e) => setF({ ...f, cost_unknown: e.target.checked })} />
          Cost not known yet (kept as pending cost basis, left out of realised P&amp;L and tax; never taken as zero)</label>}
        <input value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} placeholder="Notes (optional)" className="rounded-md px-2 py-1.5 text-xs flex-1 min-w-[200px]" style={field} />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button disabled={busy || !(Number(f.quantity) > 0) || !f.acquired_on || (!out && !f.cost_unknown && f.price === "")} onClick={() => onSave(f)}
                className="px-4 py-1.5 rounded-full text-xs font-semibold disabled:opacity-40" style={{ background: GREEN, color: "#ffffff" }}>{out ? "Save transfer" : "Save opening lot"}</button>
        <button onClick={onCancel} className="text-xs underline text-slate-500">Cancel</button>
        <span className="text-xs text-slate-400">{out ? "" : cost != null ? `Acquisition cost ₹${cost.toLocaleString("en-IN", { maximumFractionDigits: 2 })}` : f.cost_unknown ? "Cost: pending" : ""}</span>
      </div>
    </div>
  );
}

function Matching({ symbol }: { symbol: string }) {
  const { data } = usePf<{ allocations: Alloc[] }>(`/fifo/${encodeURIComponent(symbol)}`);
  const { mask } = usePrivacy();
  if (!data) return <div className="text-xs text-slate-500">Loading…</div>;
  if (!data.allocations.length) return <div className="text-xs text-slate-500">No sales of {symbol} yet.</div>;
  return (
    <table className="w-full text-[11px] tabular-nums">
      <thead><tr className="text-slate-500 text-right"><th className="py-1 text-left font-medium">Sale</th><th className="font-medium">Qty</th><th className="py-1 text-left pl-3 font-medium">Matched to</th>
        <th className="font-medium">Bought</th><th className="font-medium">Buy price</th><th className="font-medium">Sell price</th><th className="font-medium">Realised</th><th className="font-medium">Days</th></tr></thead>
      <tbody>{data.allocations.map((a, i) => (
        <tr key={i} className="text-right" style={{ borderTop: "1px solid var(--pf-line)" }}>
          <td className="py-1 text-left">{day(a.sell_date)}{a.sale_kind && a.sale_kind !== "SALE" && <span className="ml-1 text-[10px]" style={{ color: BLUE }}>{a.sale_kind === "TRANSFER_OUT" ? "transfer out" : a.sale_kind.toLowerCase()}</span>}</td><td>{q(a.quantity)}</td>
          <td className="pl-3 text-left" style={{ color: a.lot_kind === "UNMATCHED" ? RED : a.lot_kind === "OPENING" ? BLUE : undefined }}>
            {a.lot_kind === "UNMATCHED" ? "nothing (unmatched)" : a.lot_kind === "OPENING" ? `opening lot #${a.opening_lot_id}` : "purchase"}
            {a.event_id != null && a.lot_kind !== "UNMATCHED" && <span className="ml-1 text-[10px] text-slate-500">via event #{a.event_id}</span>}</td>
          <td>{day(a.buy_date)}</td><td>{a.buy_price == null ? (a.lot_kind === "OPENING" ? "pending" : "—") : a.buy_price.toFixed(2)}</td><td>{a.sell_price.toFixed(2)}</td>
          <td style={{ color: a.realised == null ? undefined : a.realised >= 0 ? GREEN : RED }}>{a.realised == null ? "—" : mask(fmtCurrency(a.realised))}</td>
          <td>{a.holding_days ?? "—"}</td>
        </tr>))}</tbody>
    </table>
  );
}

export default function Reconciliation() {
  const { data, reload } = usePf<Data>("/reconciliation");
  const [filter, setFilter] = useState("pending");
  const [editing, setEditing] = useState<string | null>(null);   // "exc:SYMBOL:KIND" or "lot:ID"
  const [open, setOpen] = useState<string | null>(null);         // symbol whose FIFO matching is shown
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  if (!data) return <ThemedPage><div className="text-sm text-slate-500">Matching every sale first in, first out…</div></ThemedPage>;
  const s = data.summary;

  const save = async (f: Form, lotId?: number) => {
    setBusy(true); setMsg(null);
    try {
      const body = { symbol: f.symbol, isin: f.isin || null, source_type: f.source_type, quantity: Number(f.quantity), price: f.cost_unknown || f.source_type === "TRANSFER_OUT" ? null : Number(f.price),
                     cost_unknown: f.cost_unknown, acquired_on: f.acquired_on, credited_on: f.credited_on || null, notes: f.notes || null };
      const r = await pfPost<{ changed_symbols: string[] }>(lotId ? `/opening-lots/${lotId}` : "/opening-lots", body, lotId ? "PUT" : "POST");
      setMsg({ ok: true, text: `Saved. FIFO rematched${r.changed_symbols.length ? `: ${r.changed_symbols.join(", ")}` : ""}; realised P&L and tax now include it.` });
      setEditing(null); invalidatePortfolio(); reload();
    } catch (e) { setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) }); } finally { setBusy(false); }
  };
  const remove = async (lot: Lot) => {
    if (!window.confirm(`Remove the ${lot.source_label.toLowerCase()} lot of ${lot.symbol} (${q(lot.quantity)})? It is kept in the audit trail.`)) return;
    setBusy(true);
    try { await pfPost(`/opening-lots/${lot.id}`, undefined, "DELETE"); invalidatePortfolio(); reload(); } catch (e) { setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) }); } finally { setBusy(false); }
  };

  const live = data.lots.filter((l) => !l.deleted_at);
  const lots = filter === "completed" ? live.filter((l) => !l.pending_cost) : live.filter((l) => l.source_type === filter);
  const stat = (label: string, v: number | string, tone?: string) => (
    <div className="pf-card p-3"><div className="text-[10px] uppercase tracking-widest text-slate-500">{label}</div>
      <div className="text-xl font-mono font-semibold tabular-nums" style={{ color: tone ?? "var(--pf-text)" }}>{typeof v === "number" ? v.toLocaleString("en-IN") : v}</div></div>);

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio · Tradebook" title="Trade reconciliation"
        description="Sales with no purchase behind them, shares held but never bought in the tradebook, and lots whose cost is not known. Resolve each with an opening lot: it is kept apart from your Kite trades, audited, and matched first in, first out." />
      {msg && <div role={msg.ok ? "status" : "alert"} className="rounded-lg px-4 py-2.5 text-xs" style={{ background: tint(msg.ok ? "green" : "red", 0.08), border: `1px solid ${tint(msg.ok ? "green" : "red", 0.25)}`, color: msg.ok ? GREEN : RED }}>{msg.text}</div>}
      <div className="grid gap-3 grid-cols-2 md:grid-cols-4 xl:grid-cols-8">
        {stat("To review", s.to_review ?? 0, s.to_review ? BLUE : GREEN)}
        {stat("Pending", s.pending, s.pending ? AMBER : GREEN)}
        {stat("Unmatched sell qty", q(s.unmatched_sell_qty), s.unmatched_sell_qty ? RED : undefined)}
        {stat("IPO allotments to enter", s.ipo_to_enter)}
        {stat("Opening positions to enter", s.opening_to_enter)}
        {!!s.transfers_to_enter && stat("Transfers to enter", s.transfers_to_enter, AMBER)}
        {stat("Missing cost basis", s.missing_cost, s.missing_cost ? AMBER : undefined)}
        {stat("Partly matched sales", s.partial_sales)}
        {stat("Completed", s.completed, GREEN)}
      </div>
      {data.review && <ReconcileReview queue={data.review} reload={reload} onMessage={setMsg} />}
      <div className="flex flex-wrap gap-2">
        {FILTERS.map(([k, label]) => <button key={k} onClick={() => setFilter(k)} className="px-3 py-1.5 rounded-lg text-xs font-medium"
          style={{ background: filter === k ? tint("green", 0.15) : "transparent", color: filter === k ? GREEN : "var(--pf-text-2)", border: `1px solid ${filter === k ? tint("green", 0.3) : "var(--pf-border)"}` }}>{label}</button>)}
      </div>

      {filter === "pending" ? (
        <Card title={`Needs your input · ${data.exceptions.length}`}>
          {!data.exceptions.length ? <div className="text-sm" style={{ color: GREEN }}>Everything reconciles: every sale is matched and every holding is accounted for.</div> : (
            <div className="space-y-2">{data.exceptions.map((e) => {
              const key = `exc:${e.symbol}:${e.kind}`;
              return (
                <div key={key} className="rounded-lg px-4 py-3" style={{ border: "1px solid var(--pf-line)" }}>
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
                    <button className="font-mono font-bold text-sm" style={{ color: "var(--pf-text)" }} onClick={() => setOpen(open === e.symbol ? null : e.symbol)} title="Show how its sales were matched">{e.symbol}</button>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold" style={{ background: tint(e.kind === "UNMATCHED_SELL" ? "red" : "amber", 0.12), color: KIND[e.kind].color }}>{KIND[e.kind].label}</span>
                    <span className="text-slate-400">{e.name !== e.symbol ? e.name : ""}{e.isin ? ` · ${e.isin}` : ""}</span>
                    {e.kind === "UNMATCHED_SELL" && <span className="text-slate-300">{q(e.quantity)} sold without a purchase · first on {day(e.first_date)} at ₹{e.first_price?.toFixed(2)}{e.partial_sales ? ` · ${e.partial_sales} sale(s) partly matched` : ""}</span>}
                    {e.kind === "HELD_NOT_BOUGHT" && <span className="text-slate-300">broker holds {q(e.held_at_broker ?? 0)}, the trades leave {q(e.held_by_trades ?? 0)}: {q(e.quantity)} unaccounted for</span>}
                    {e.kind === "PENDING_COST" && <span className="text-slate-300">{q(e.quantity)} in an opening lot of unknown cost</span>}
                    {e.kind === "NOT_AT_BROKER" && <span className="text-slate-300">the trades leave {q(e.held_by_trades ?? 0)}, the broker holds {q(e.held_at_broker ?? 0)}: {q(e.quantity)} transferred out, or sold in a trade the ledger lacks</span>}
                    {e.kind === "TRANSFER_UNCOVERED" && <span className="text-slate-300">a transfer out of {q(e.quantity)} more than was held: check its quantity and date</span>}
                    {e.waiting && <span className="basis-full" style={{ color: AMBER }}>{e.waiting}.</span>}
                    {e.proposal ? <button className="underline" style={{ color: BLUE }} onClick={() => document.getElementById(reviewAnchor(e.proposal!))?.scrollIntoView({ behavior: "smooth", block: "center" })}>
                      proposed in the review above</button>
                      : e.suggested && <span className="text-slate-500">likely: {data.source_types[e.suggested]}{e.listing_date ? ` (listed ${day(e.listing_date)})` : ""}</span>}
                    {e.kind === "TRANSFER_UNCOVERED" ? null : e.kind !== "PENDING_COST" ? <button onClick={() => setEditing(editing === key ? null : key)} className="ml-auto px-3 py-1 rounded-md text-xs font-medium"
                      style={{ background: tint("green", 0.12), color: GREEN, border: `1px solid ${tint("green", 0.25)}` }}>Resolve</button>
                      : <button onClick={() => setEditing(`lot:${e.lot_id}`)} className="ml-auto px-3 py-1 rounded-md text-xs font-medium" style={{ background: tint("amber", 0.12), color: AMBER }}>Enter cost</button>}
                  </div>
                  {editing === key && <div className="mt-3"><LotForm busy={busy} types={data.source_types} onCancel={() => setEditing(null)} onSave={(f) => save(f)}
                    start={{ symbol: e.symbol, isin: e.isin ?? "", source_type: e.suggested ?? "EXISTING", quantity: String(e.quantity), price: "", cost_unknown: false,
                             acquired_on: e.default_date ?? "", credited_on: "", notes: "" }} /></div>}
                  {e.kind === "PENDING_COST" && editing === `lot:${e.lot_id}` && (() => { const lot = data.lots.find((l) => l.id === e.lot_id); return lot ? (
                    <div className="mt-3"><LotForm busy={busy} types={data.source_types} onCancel={() => setEditing(null)} onSave={(f) => save(f, lot.id)}
                      start={{ symbol: lot.symbol, isin: lot.isin ?? "", source_type: lot.source_type, quantity: String(lot.quantity), price: "", cost_unknown: false,
                               acquired_on: lot.acquired_on, credited_on: lot.credited_on ?? "", notes: lot.notes ?? "" }} /></div>) : null; })()}
                  {open === e.symbol && <div className="mt-3"><Matching symbol={e.symbol} /></div>}
                </div>);
            })}</div>)}
        </Card>
      ) : (
        <Card title={`${FILTERS.find(([k]) => k === filter)![1]} · ${lots.length} opening lot${lots.length === 1 ? "" : "s"}`}>
          {!lots.length ? <div className="text-xs text-slate-500">None.</div> : (
            <table className="w-full text-xs tabular-nums">
              <thead><tr className="text-[10px] uppercase tracking-widest text-slate-500 text-right">
                <th className="py-2 text-left font-medium">Stock</th><th className="py-2 text-left font-medium">Source</th><th className="font-medium">Quantity</th><th className="font-medium">Price</th>
                <th className="font-medium">Cost</th><th className="font-medium">Acquired</th><th className="py-2 pl-3 text-left font-medium">Notes</th><th /></tr></thead>
              <tbody>{lots.map((l) => (
                <Fragment key={l.id}>
                  <tr className="text-right" style={{ borderTop: "1px solid var(--pf-line)" }}>
                    <td className="py-2 text-left"><button className="font-mono font-bold" onClick={() => setOpen(open === l.symbol ? null : l.symbol)}>{l.symbol}</button></td>
                    <td className="py-2 text-left text-slate-400">{l.source_label}</td><td>{q(l.quantity)}</td>
                    <td style={{ color: l.pending_cost ? AMBER : undefined }}>{l.source_type === "TRANSFER_OUT" ? "at cost" : l.price == null ? "pending" : l.price.toFixed(2)}</td>
                    <td>{l.cost == null ? "—" : fmtCurrency(l.cost)}</td><td>{day(l.acquired_on)}{l.credited_on ? ` (credited ${day(l.credited_on)})` : ""}</td>
                    <td className="pl-3 text-left text-slate-500 max-w-[220px] truncate" title={l.notes ?? undefined}>{l.notes ?? ""}</td>
                    <td className="py-2 pl-2 whitespace-nowrap">
                      <button onClick={() => setEditing(editing === `lot:${l.id}` ? null : `lot:${l.id}`)} className="underline text-slate-500 mr-2">edit</button>
                      <button onClick={() => remove(l)} className="underline text-slate-500">remove</button></td>
                  </tr>
                  {editing === `lot:${l.id}` && <tr><td colSpan={8} className="py-2"><LotForm busy={busy} types={data.source_types} onCancel={() => setEditing(null)} onSave={(f) => save(f, l.id)}
                    start={{ symbol: l.symbol, isin: l.isin ?? "", source_type: l.source_type, quantity: String(l.quantity), price: l.price == null ? "" : String(l.price),
                             cost_unknown: l.price == null, acquired_on: l.acquired_on, credited_on: l.credited_on ?? "", notes: l.notes ?? "" }} /></td></tr>}
                  {open === l.symbol && <tr><td colSpan={8} className="py-2"><Matching symbol={l.symbol} /></td></tr>}
                </Fragment>))}</tbody>
            </table>)}
        </Card>
      )}

      <Card title={`Audit trail · ${data.audit.length}`}>
        {!data.audit.length ? <div className="text-xs text-slate-500">No manual entries yet.</div> : (
          <ul className="space-y-1 text-xs text-slate-400">{data.audit.map((a, i) => {
            const lot = a.after ?? a.before;
            return <li key={i}><span className="text-slate-500">{new Date(a.at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</span>{" "}
              <b style={{ color: a.action === "DELETE" ? RED : a.action === "CREATE" ? GREEN : AMBER }}>{a.action.toLowerCase()}</b> opening lot #{a.lot_id} {lot?.symbol}:{" "}
              {a.action === "UPDATE" && a.before && a.after
                ? Object.entries(a.after).filter(([k, v]) => ["quantity", "price", "acquired_on", "source_type", "credited_on", "notes"].includes(k) && (a.before as Record<string, unknown>)[k] !== v)
                    .map(([k, v]) => `${k} ${String((a.before as Record<string, unknown>)[k] ?? "—")} → ${String(v ?? "—")}`).join(", ") || "no change"
                : `${q(lot?.quantity ?? 0)} @ ${lot?.source_type === "TRANSFER_OUT" ? "cost" : lot?.price == null ? "pending" : lot.price} (${lot?.source_label})`}</li>;
          })}</ul>)}
      </Card>
    </ThemedPage>
  );
}
