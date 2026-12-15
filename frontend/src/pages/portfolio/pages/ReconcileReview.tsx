// The review queue on the Reconciliation page: what the tradebook cannot show (IPO allotments, renames,
// demergers, mergers, delistings, buybacks, holdings from before the files), proposed from NSE's records and
// the person's own trades. Nothing changes P&L, FIFO or tax until it is approved here; a rejection is kept so
// it is not proposed again. Backend: app/portfolio/review.py (GET /reconcile/review, POST …/approve, …/reject).
import { useState } from "react";
import { AMBER, BLUE, Card, GREEN, RED, fmtCurrency, invalidatePortfolio, pfPost, tint } from "../shared";

export type Proposal = {
  id: string; kind: "IPO" | "EXISTING" | "RENAME" | "DEMERGER" | "MERGER" | "DELISTING" | "BUYBACK"; label: string; symbol: string;
  new_symbol?: string | null; isin?: string | null; quantity?: number | null; price?: number | null; acquired_on?: string; credited_on?: string | null;
  effective_on?: string; ratio?: number | null; cost_share?: number | null; cost_share_hint?: { cost_share: number; source: string } | null;
  held_on_date?: number; summary: string; why: string; needs?: string | null; evidence?: Record<string, unknown> | null; after?: string[] | null;
};
export type CorporateEvent = {
  id: number; event_type: string; label: string; symbol: string; isin: string | null; new_symbol: string | null; effective_on: string; ratio: number | null;
  cost_share: number | null; price: number | null; quantity: number | null; status: "PROPOSED" | "APPROVED" | "REJECTED"; source: "AUTO" | "USER";
  notes: string | null; decided_at: string | null;
};
/** Held back while trading days since the last uploaded tradebook are missing: a trade on one of them probably explains it. */
export type Waiting = { symbol: string; isin: string | null; quantity: number; sold_without_purchase: number; held_beyond_trades: number; first_sale: string | null; why: string };
export type ReviewQueue = { items: Proposal[]; counts: Record<string, number>; total: number; events: CorporateEvent[]; waiting?: Waiting[]; missing_days?: string[] };

const TONE: Record<Proposal["kind"], "blue" | "amber" | "red" | "green"> = { IPO: "blue", EXISTING: "amber", RENAME: "blue", DEMERGER: "amber", MERGER: "amber",
  DELISTING: "red", BUYBACK: "blue" };
const COLOR = { blue: BLUE, amber: AMBER, red: RED, green: GREEN };
const field = { background: "var(--pf-bg)", border: "1px solid var(--pf-border)", color: "var(--pf-text)" };
const day = (iso: string | null | undefined) => (iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");
const num = (s: string) => (s.trim() === "" ? null : Number(s));
const str = (v: number | null | undefined) => (v == null ? "" : String(v));
const button = (tone: "green" | "red" | "blue" | "amber") => ({ background: tint(tone, 0.12), color: COLOR[tone], border: `1px solid ${tint(tone, 0.3)}` });

export const reviewAnchor = (id: string) => `review-${id.replace(/[^A-Za-z0-9-]/g, "-")}`;

function Input({ label, value, onChange, type = "text", width = "w-28", step }: { label: string; value: string; onChange: (v: string) => void; type?: string; width?: string; step?: string }) {
  return <label className="text-[11px] text-slate-500">{label}
    <input type={type} step={step} min={type === "number" ? "0" : undefined} value={value} onChange={(e) => onChange(e.target.value)}
      className={`block mt-1 rounded-md px-2 py-1.5 text-xs ${width}`} style={field} /></label>;
}

function Evidence({ e }: { e: Record<string, unknown> | null | undefined }) {
  if (!e) return null;
  const rows = Object.entries(e).filter(([k, v]) => k !== "proposed" && v != null && v !== "" && !(Array.isArray(v) && !v.length));
  if (!rows.length) return null;
  const show = (v: unknown) => (Array.isArray(v) ? v.join(" – ") : typeof v === "boolean" ? (v ? "yes" : "no") : typeof v === "number" ? v.toLocaleString("en-IN") : String(v));
  return <div className="flex flex-wrap gap-1.5 mt-2">{rows.map(([k, v]) => (
    <span key={k} className="px-1.5 py-0.5 rounded text-[10px]" style={{ background: "var(--pf-card-2)", border: "1px solid var(--pf-line)", color: "var(--pf-text-2)" }}>
      <span className="text-slate-500">{k.replace(/_/g, " ")}:</span> {show(v)}</span>))}</div>;
}

function ProposalCard({ p, busy, act, fetchIpo }: { p: Proposal; busy: boolean; act: (p: Proposal, verb: "approve" | "reject", body: Record<string, unknown>) => void;
  fetchIpo: (symbol: string) => void }) {
  const [f, setF] = useState({ quantity: str(p.quantity), price: str(p.price), acquired_on: p.acquired_on ?? "", credited_on: p.credited_on ?? "",
    effective_on: p.effective_on ?? "", new_symbol: p.new_symbol ?? "", ratio: str(p.ratio ?? (p.kind === "DEMERGER" || p.kind === "MERGER" ? 1 : null)),
    cost_share: p.cost_share == null ? "" : String(+(p.cost_share * 100).toFixed(4)), unknown: false, notes: "" });
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });
  const tone = TONE[p.kind];
  const lot = p.kind === "IPO" || p.kind === "EXISTING";
  const share = num(f.cost_share);
  const body = (): Record<string, unknown> => {
    const notes = f.notes.trim() || undefined;
    switch (p.kind) {
      case "IPO": case "EXISTING":
        return { quantity: num(f.quantity), price: f.unknown ? null : num(f.price), acquired_on: f.acquired_on, credited_on: f.credited_on || null, notes };
      case "RENAME": return { new_symbol: f.new_symbol, effective_on: f.effective_on, notes };
      case "DEMERGER": return { new_symbol: f.new_symbol, ratio: num(f.ratio), cost_share: share, effective_on: f.effective_on, notes };
      case "MERGER": return { new_symbol: f.new_symbol, ratio: num(f.ratio), effective_on: f.effective_on, notes };
      case "BUYBACK": return { quantity: num(f.quantity), price: num(f.price), effective_on: f.effective_on, notes };
      case "DELISTING": return { price: num(f.price), quantity: num(f.quantity), effective_on: f.effective_on, notes };
    }
  };
  const ready = lot ? num(f.quantity)! > 0 && !!f.acquired_on && (f.unknown ? p.kind === "EXISTING" : f.price !== "" && num(f.price)! > 0)
    : p.kind === "RENAME" ? !!f.new_symbol.trim()
    : p.kind === "DEMERGER" ? !!f.new_symbol.trim() && num(f.ratio)! > 0 && share != null && share > 0 && share < 100
    : p.kind === "MERGER" ? !!f.new_symbol.trim() && num(f.ratio)! > 0
    : p.kind === "BUYBACK" ? num(f.quantity)! > 0 && num(f.price)! > 0
    : f.price !== "" && num(f.price)! >= 0;
  const cost = lot && !f.unknown && num(f.quantity) && num(f.price) ? num(f.quantity)! * num(f.price)! : null;

  return (
    <div id={reviewAnchor(p.id)} className="rounded-lg px-4 py-3 scroll-mt-24" style={{ border: `1px solid ${tint(tone === "green" ? "green" : tone, 0.3)}`, background: tint(tone === "green" ? "green" : tone, 0.03) }}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
        <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wide" style={{ background: tint(tone, 0.14), color: COLOR[tone] }}>{p.label}</span>
        <span className="font-mono font-bold text-sm" style={{ color: "var(--pf-text)" }}>{p.symbol}{p.new_symbol && p.kind !== "IPO" ? <span className="text-slate-500"> → {p.new_symbol}</span> : null}</span>
        <span style={{ color: "var(--pf-text-2)" }}>{p.summary}</span>
        {p.after?.length ? <span className="text-[11px]" style={{ color: AMBER }}>approve {p.after.map((a) => a.split(":")[1]).join(", ")}'s rename first, or with it</span> : null}
      </div>
      <div className="mt-1.5 text-xs text-slate-400">{p.why}</div>
      <Evidence e={p.evidence} />

      <div className="mt-3 flex flex-wrap items-end gap-3">
        {lot && <>
          <Input label={p.kind === "IPO" ? "Allotted quantity" : "Quantity"} type="number" value={f.quantity} onChange={set("quantity")} />
          {!f.unknown && <Input label={p.kind === "IPO" ? "Allotment price ₹" : "Acquisition price ₹"} type="number" step="0.01" value={f.price} onChange={set("price")} />}
          <Input label={p.kind === "IPO" ? "Allotment date" : "Acquisition date"} type="date" value={f.acquired_on} onChange={set("acquired_on")} width="w-36" />
          {p.kind === "IPO" && <Input label="Demat credit date" type="date" value={f.credited_on} onChange={set("credited_on")} width="w-36" />}
          {p.kind === "IPO" && p.price == null && <button disabled={busy} onClick={() => fetchIpo(p.symbol)} className="px-3 py-1.5 rounded-md text-xs font-medium disabled:opacity-40" style={button("blue")}>Fetch from NSE</button>}
          {p.kind === "EXISTING" && <label className="flex items-center gap-1.5 text-[11px] text-slate-400"><input type="checkbox" checked={f.unknown} onChange={(e) => setF({ ...f, unknown: e.target.checked })} />
            cost not known yet (stays pending, never zero)</label>}
        </>}
        {(p.kind === "RENAME" || p.kind === "DEMERGER" || p.kind === "MERGER") &&
          <Input label={p.kind === "RENAME" ? "New symbol" : p.kind === "DEMERGER" ? "New company's symbol" : "Merged into"} value={f.new_symbol} onChange={set("new_symbol")} />}
        {(p.kind === "DEMERGER" || p.kind === "MERGER") && <Input label="New shares per share held" type="number" step="0.0001" value={f.ratio} onChange={set("ratio")} />}
        {p.kind === "DEMERGER" && <>
          <Input label={`Cost ${p.symbol} keeps %`} type="number" step="0.0001" value={f.cost_share} onChange={set("cost_share")} />
          {p.cost_share_hint && <button onClick={() => setF({ ...f, cost_share: String(+(p.cost_share_hint!.cost_share * 100).toFixed(4)) })}
            className="px-2 py-1.5 rounded-md text-[11px]" style={button("amber")}>use {(p.cost_share_hint.cost_share * 100).toFixed(2)}% ({p.cost_share_hint.source})</button>}
        </>}
        {p.kind === "BUYBACK" && <>
          <Input label="Shares accepted" type="number" value={f.quantity} onChange={set("quantity")} />
          <Input label="Buyback price ₹" type="number" step="0.01" value={f.price} onChange={set("price")} />
        </>}
        {p.kind === "DELISTING" && <>
          <Input label="Exit price ₹ (0 writes it off)" type="number" step="0.01" value={f.price} onChange={set("price")} width="w-36" />
          <Input label="Quantity (blank: all held)" type="number" value={f.quantity} onChange={set("quantity")} width="w-36" />
        </>}
        {!lot && <Input label="Effective date" type="date" value={f.effective_on} onChange={set("effective_on")} width="w-36" />}
        <input value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} placeholder="Note (optional)" className="rounded-md px-2 py-1.5 text-xs flex-1 min-w-[160px]" style={field} />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-3 text-xs">
        <button disabled={busy || !ready} onClick={() => act(p, "approve", body())} className="px-4 py-1.5 rounded-full font-semibold disabled:opacity-40" style={button("green")}>
          {p.kind === "BUYBACK" ? "Approve: I tendered" : "Approve"}</button>
        <button disabled={busy} onClick={() => act(p, "reject", { notes: f.notes.trim() || null })} className="px-3 py-1.5 rounded-full disabled:opacity-40" style={button("red")}>
          {p.kind === "BUYBACK" ? "I did not tender" : "Reject"}</button>
        {cost != null && <span className="text-slate-400">cost {fmtCurrency(cost)}</span>}
        {p.kind === "DEMERGER" && share != null && share > 0 && share < 100 && <span className="text-slate-400">
          each lot: {p.symbol} keeps {share}% of its cost, {f.new_symbol || "the new company"} takes {+(100 - share).toFixed(4)}%; buy dates stay the original ones</span>}
        {p.needs && <span style={{ color: AMBER }}>needs {p.needs}</span>}
      </div>
    </div>
  );
}

const EVENT_TYPES: [string, string][] = [["RENAME", "Symbol change"], ["DEMERGER", "Demerger"], ["MERGER", "Merger"], ["DELISTING", "Delisting"], ["BUYBACK", "Buyback (tendered)"]];

function EventForm({ busy, onSave, onCancel }: { busy: boolean; onSave: (b: Record<string, unknown>) => void; onCancel: () => void }) {
  const [f, setF] = useState({ event_type: "RENAME", symbol: "", effective_on: "", new_symbol: "", ratio: "1", cost_share: "", price: "", quantity: "", notes: "" });
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });
  const t = f.event_type;
  return (
    <div className="rounded-lg p-4 space-y-3" style={{ border: "1px solid var(--pf-border-strong)", background: tint("blue", 0.03) }}>
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-[11px] text-slate-500">Event<select value={t} onChange={(e) => set("event_type")(e.target.value)} className="block mt-1 rounded-md px-2 py-1.5 text-xs" style={field}>
          {EVENT_TYPES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <Input label="Stock held" value={f.symbol} onChange={set("symbol")} />
        <Input label="Effective date" type="date" value={f.effective_on} onChange={set("effective_on")} width="w-36" />
        {(t === "RENAME" || t === "DEMERGER" || t === "MERGER") && <Input label={t === "RENAME" ? "New symbol" : t === "DEMERGER" ? "New company" : "Merged into"} value={f.new_symbol} onChange={set("new_symbol")} />}
        {(t === "DEMERGER" || t === "MERGER") && <Input label="New shares per share" type="number" step="0.0001" value={f.ratio} onChange={set("ratio")} />}
        {t === "DEMERGER" && <Input label="Cost parent keeps %" type="number" step="0.0001" value={f.cost_share} onChange={set("cost_share")} />}
        {(t === "BUYBACK" || t === "DELISTING") && <Input label={t === "BUYBACK" ? "Price ₹" : "Exit price ₹ (0 = write off)"} type="number" step="0.01" value={f.price} onChange={set("price")} width="w-36" />}
        {(t === "BUYBACK" || t === "DELISTING") && <Input label={t === "BUYBACK" ? "Shares accepted" : "Quantity (blank: all)"} type="number" value={f.quantity} onChange={set("quantity")} width="w-36" />}
        <input value={f.notes} onChange={(e) => set("notes")(e.target.value)} placeholder="Note (optional)" className="rounded-md px-2 py-1.5 text-xs flex-1 min-w-[160px]" style={field} />
      </div>
      <div className="flex items-center gap-3 text-xs">
        <button disabled={busy || !f.symbol.trim() || !f.effective_on} onClick={() => onSave({ event_type: t, symbol: f.symbol.trim().toUpperCase(), effective_on: f.effective_on,
          new_symbol: f.new_symbol.trim().toUpperCase() || null, ratio: num(f.ratio), cost_share: num(f.cost_share), price: num(f.price), quantity: num(f.quantity), notes: f.notes.trim() || null })}
          className="px-4 py-1.5 rounded-full font-semibold disabled:opacity-40" style={button("green")}>Record event</button>
        <button onClick={onCancel} className="underline text-slate-500">Cancel</button>
        <span className="text-slate-400">Recorded as approved; FIFO, P&amp;L and tax are rematched at once.</span>
      </div>
    </div>
  );
}

function eventValues(e: CorporateEvent): string {
  const bits: string[] = [];
  if (e.new_symbol) bits.push(`→ ${e.new_symbol}`);
  if (e.ratio != null && (e.event_type === "DEMERGER" || e.event_type === "MERGER")) bits.push(`${e.ratio} per share`);
  if (e.cost_share != null) bits.push(`parent keeps ${(e.cost_share * 100).toFixed(2)}% of cost`);
  if (e.quantity != null) bits.push(`${e.quantity.toLocaleString("en-IN")} shares`);
  if (e.price != null) bits.push(`at ₹${e.price.toLocaleString("en-IN")}`);
  return bits.join(" · ");
}

export default function ReconcileReview({ queue, reload, onMessage }: { queue: ReviewQueue; reload: () => void; onMessage: (m: { ok: boolean; text: string }) => void }) {
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState(false);
  const [showDecided, setShowDecided] = useState(false);
  const run = async (fn: () => Promise<string>) => {
    setBusy(true);
    try { onMessage({ ok: true, text: await fn() }); invalidatePortfolio(); reload(); }
    catch (e) { onMessage({ ok: false, text: e instanceof Error ? e.message : String(e) }); }
    finally { setBusy(false); }
  };
  const changed = (r: { changed_symbols?: string[] }) => (r.changed_symbols?.length ? ` FIFO rematched: ${r.changed_symbols.join(", ")}.` : "");
  const act = (p: Proposal, verb: "approve" | "reject", body: Record<string, unknown>) => run(async () => {
    const r = await pfPost<{ changed_symbols?: string[] }>(`/reconcile/review/${encodeURIComponent(p.id)}/${verb}`, body);
    return verb === "approve" ? `${p.label} for ${p.symbol} approved.${changed(r)} Realised P&L and tax now include it.` : `${p.label} for ${p.symbol} rejected: it will not be proposed again.`;
  });
  const renames = queue.items.filter((p) => p.kind === "RENAME");
  const approveRenames = () => run(async () => {
    const all: string[] = [];
    for (const p of renames) all.push(...((await pfPost<{ changed_symbols?: string[] }>(`/reconcile/review/${encodeURIComponent(p.id)}/approve`, {})).changed_symbols ?? []));
    return `${renames.length} renames approved (${renames.map((p) => `${p.symbol} → ${p.new_symbol}`).join(", ")}).${all.length ? ` FIFO rematched: ${[...new Set(all)].join(", ")}.` : ""}`;
  });
  const fetchIpo = (symbol: string) => run(async () => {
    const r = await pfPost<{ proposal: Proposal | null }>(`/reconcile/review/ipo/${encodeURIComponent(symbol)}/fetch`);
    return r.proposal?.price != null ? `NSE's issue price for ${symbol}: ₹${r.proposal.price}.` : `NSE's past issues still have no price for ${symbol}: type it in.`;
  });
  const addEvent = (b: Record<string, unknown>) => run(async () => { const r = await pfPost<{ changed_symbols?: string[] }>("/reconcile/events", b); setAdding(false); return `Event recorded.${changed(r)}`; });
  const withdraw = (e: CorporateEvent) => { if (window.confirm(`Withdraw the ${e.label.toLowerCase()} of ${e.symbol}? FIFO is rematched without it; its history is kept.`))
    run(async () => `Withdrawn.${changed(await pfPost<{ changed_symbols?: string[] }>(`/reconcile/events/${e.id}`, undefined, "DELETE"))}`); };
  const reopen = (e: CorporateEvent) => run(async () => { await pfPost(`/reconcile/events/${e.id}/reopen`); return `${e.label} for ${e.symbol} offered again.`; });
  const decided = queue.events;

  return (
    <Card title={<span>To review · {queue.total}</span>} right={<div className="flex items-center gap-2">
      {renames.length > 1 && <button disabled={busy} onClick={approveRenames} className="px-3 py-1 rounded-md text-xs font-medium disabled:opacity-40" style={button("green")}>Approve all {renames.length} renames</button>}
      <button onClick={() => setAdding(!adding)} className="px-3 py-1 rounded-md text-xs font-medium" style={button("blue")}>Record an event</button></div>}>
      <div className="space-y-3">
        <div className="text-xs text-slate-400">Proposed from NSE's records and your trades. Nothing here changes P&amp;L, FIFO or tax until you approve it; edit any value first.</div>
        {adding && <EventForm busy={busy} onSave={addEvent} onCancel={() => setAdding(false)} />}
        {!queue.items.length ? <div className="text-sm" style={{ color: GREEN }}>Nothing waiting for a decision.</div>
          : queue.items.map((p) => <ProposalCard key={p.id} p={p} busy={busy} act={act} fetchIpo={fetchIpo} />)}
        {!!queue.waiting?.length && <div className="rounded-lg px-4 py-3 text-xs" style={{ border: `1px dashed ${tint("amber", 0.4)}`, background: tint("amber", 0.05) }}>
          <div className="font-semibold" style={{ color: AMBER }}>Waiting for the tradebook upload · {queue.waiting.length}</div>
          <div className="mt-1 text-slate-400">{queue.waiting[0].why}. These are not offered for approval until then: approving one now could count a purchase twice.</div>
          <ul className="mt-2 space-y-1">{queue.waiting.map((w) => (
            <li key={w.symbol} className="flex flex-wrap gap-x-3"><span className="font-mono font-semibold" style={{ color: "var(--pf-text)" }}>{w.symbol}</span>
              <span className="text-slate-400">{w.held_beyond_trades ? `${w.held_beyond_trades} held beyond the trades` : ""}{w.held_beyond_trades && w.sold_without_purchase ? " · " : ""}
                {w.sold_without_purchase ? `${w.sold_without_purchase} sold without a purchase from ${day(w.first_sale)}` : ""}</span></li>))}</ul>
        </div>}
        {!!decided.length && <div>
          <button onClick={() => setShowDecided(!showDecided)} className="text-xs underline text-slate-500">{showDecided ? "Hide" : "Show"} decided events ({decided.length})</button>
          {showDecided && <table className="w-full text-xs tabular-nums mt-2">
            <thead><tr className="text-[10px] uppercase tracking-widest text-slate-500 text-left">
              <th className="py-1.5 font-medium">Event</th><th className="font-medium">Stock</th><th className="font-medium">Date</th><th className="font-medium">Values</th>
              <th className="font-medium">Status</th><th className="font-medium">Note</th><th /></tr></thead>
            <tbody>{decided.map((e) => (
              <tr key={e.id} style={{ borderTop: "1px solid var(--pf-line)" }}>
                <td className="py-1.5">{e.label}</td><td className="font-mono font-semibold">{e.symbol}</td><td>{day(e.effective_on)}</td>
                <td className="text-slate-400">{eventValues(e)}</td>
                <td style={{ color: e.status === "APPROVED" ? GREEN : e.status === "REJECTED" ? RED : AMBER }}>{e.status.toLowerCase()}{e.source === "USER" ? " (entered)" : ""}</td>
                <td className="text-slate-500 max-w-[220px] truncate" title={e.notes ?? undefined}>{e.notes ?? ""}</td>
                <td className="whitespace-nowrap">
                  {e.status === "APPROVED" && <button disabled={busy} onClick={() => withdraw(e)} className="underline text-slate-500">withdraw</button>}
                  {e.status === "REJECTED" && <button disabled={busy} onClick={() => reopen(e)} className="underline text-slate-500">offer again</button>}</td>
              </tr>))}</tbody>
          </table>}
        </div>}
      </div>
    </Card>
  );
}
