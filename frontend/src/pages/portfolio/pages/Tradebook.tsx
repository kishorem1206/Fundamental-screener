// Tradebook → Import CSV: Kite's tradebook CSV exactly as it downloads. Drop or browse the files, see a
// preview (what is new, already stored, rejected or conflicting, and the per-stock reconciliation),
// then confirm; nothing is written before that. Imports are listed with their counts and can be undone.
// Backend: app/portfolio/trade_import.py, /api/portfolio/tradebook/import*.
import { useCallback, useRef, useState, type DragEvent, type ReactNode } from "react";
import { FileUp, Undo2, X } from "lucide-react";
import { AMBER, BLUE, Card, GREEN, PageHeader, RED, ThemedPage, invalidatePortfolio, openPfPage, pfPost, tint, usePf } from "../shared";

type StockRow = { symbol: string; isin: string | null; buy_qty: number; sell_qty: number; records: number; new: number; already_stored: number; opening_lots: number;
  unmatched_sell_qty: number; held_by_trades: number; held_at_broker: number | null; status: "RECONCILED" | "UNMATCHED_SELLS" | "DIFFERS_FROM_BROKER" | "NOT_AT_BROKER" | "PENDING_COST" };
type Summary = { files: { name: string; size: number; records: number }[]; total_records: number; valid_records: number; new_records: number; duplicate_records: number;
  repeated_in_file: number; rejected_records: number; conflict_records: number; buy_records: number; sell_records: number; buy_qty: number; sell_qty: number;
  first_trade_date: string | null; last_trade_date: string | null; symbols: number; affected_stocks: number; exception_count: number; stocks: StockRow[];
  rejected: { line: number; file?: string; reason: string }[]; conflicts: { line: number; symbol: string; exchange: string; trade_id: string; stored_source: string; differences: Record<string, [string, string]> }[];
  import_id?: number; latest_stored_trade_date?: string | null };
type Hist = { id: number; filename: string; file_size: number | null; uploaded_at: string; status: string; total_records: number; new_records: number; duplicate_records: number;
  rejected_records: number; conflict_records: number; exception_count: number; first_trade_date: string | null; last_trade_date: string | null; undone_at: string | null };

const STATUS: Record<StockRow["status"], { label: string; color: string; note: string }> = {
  RECONCILED: { label: "Reconciled", color: GREEN, note: "Every sale matched to a purchase, and what is left equals the broker's holding" },
  UNMATCHED_SELLS: { label: "Unmatched sells", color: RED, note: "Sold more than the ledger shows bought: an IPO allotment, an older holding or a transfer needs an opening lot (Reconciliation page)" },
  DIFFERS_FROM_BROKER: { label: "Differs from broker", color: AMBER, note: "What the trades leave differs from the broker's holding: trades missing from the ledger, or the secondary demat" },
  NOT_AT_BROKER: { label: "Not at broker", color: AMBER, note: "The trades leave shares the broker does not report: sells missing from the ledger, or held in the secondary demat" },
  PENDING_COST: { label: "Pending cost", color: AMBER, note: "Matched to an opening lot whose cost is not entered yet: left out of realised P&L until it is" },
};
const day = (iso: string | null | undefined) => (iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");
const size = (b: number) => (b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);
const n = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 4 });

const REVIEW_NAMES: Record<string, [string, string]> = { IPO: ["IPO allotment", "IPO allotments"], EXISTING: ["older holding", "older holdings"],
  RENAME: ["symbol change", "symbol changes"], DEMERGER: ["demerger", "demergers"], MERGER: ["merger", "mergers"], DELISTING: ["delisting", "delistings"],
  BUYBACK: ["buyback", "buybacks"] };

export default function Tradebook() {
  const [files, setFiles] = useState<{ name: string; size: number; text: string }[]>([]);
  const [preview, setPreview] = useState<Summary | null>(null);
  const [done, setDone] = useState<Summary | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const { data: hist, reload } = usePf<{ imports: Hist[]; latest_trade_date: string | null }>("/tradebook/imports");
  const { data: queue } = usePf<{ total: number; counts: Record<string, number> }>("/reconcile/review");

  const look = useCallback(async (list: File[]) => {
    const csv = list.filter((f) => /\.csv$/i.test(f.name) || f.type === "text/csv");
    if (!csv.length) { setErr("Choose Kite tradebook .csv files."); return; }
    setErr(""); setDone(null); setBusy(true);
    try {
      const read = await Promise.all(csv.map(async (f) => ({ name: f.name, size: f.size, text: await f.text() })));
      setFiles(read);
      setPreview(await pfPost<Summary>("/tradebook/import/preview", { files: read.map(({ name, text }) => ({ name, text })) }));
    } catch (e) { setPreview(null); setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  }, []);
  const confirm = async () => {
    setBusy(true); setErr("");
    try {
      const out = await pfPost<Summary>("/tradebook/import", { files: files.map(({ name, text }) => ({ name, text })) });
      setDone(out); setPreview(null); setFiles([]); invalidatePortfolio(); reload();
    } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  const undo = async (h: Hist) => {
    if (!window.confirm(`Undo import #${h.id} (${h.filename})? Its ${h.new_records} trades are removed; nothing else changes.`)) return;
    setBusy(true);
    try { await pfPost(`/tradebook/imports/${h.id}/undo`); invalidatePortfolio(); reload(); } catch (e) { setErr(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); look(Array.from(e.dataTransfer.files)); };

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio · Tradebook" title="Import tradebook CSV"
        description="Kite's tradebook CSV exactly as it downloads (Console → Reports → Tradebook → Equity). Only trades not already stored are added, so a file can be uploaded again or overlap an earlier one. Nothing is written until you confirm." />
      {err && <div role="alert" className="rounded-xl px-4 py-3 text-sm" style={{ background: tint("red", 0.08), border: `1px solid ${tint("red", 0.25)}`, color: RED }}>{err}</div>}
      {!!queue?.total && <div role="status" className="rounded-xl px-4 py-3 text-sm flex flex-wrap items-center gap-2" style={{ background: tint("blue", 0.06), border: `1px solid ${tint("blue", 0.25)}` }}>
        <span style={{ color: "var(--pf-text)" }}>{queue.total} item{queue.total === 1 ? "" : "s"} to review</span>
        <span className="text-xs text-slate-500">({Object.entries(queue.counts).map(([k, n]) => `${n} ${(REVIEW_NAMES[k] ?? [k.toLowerCase(), k.toLowerCase()])[n === 1 ? 0 : 1]}`).join(", ")}): IPO allotments and corporate events the files cannot show, waiting for your approval.</span>
        <button onClick={() => openPfPage("reconciliation")} className="ml-auto text-xs underline" style={{ color: BLUE }}>Open the review</button></div>}

      <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}
           className="pf-card p-8 flex flex-col items-center justify-center gap-3 text-center cursor-pointer" onClick={() => input.current?.click()}
           style={{ borderStyle: "dashed", borderWidth: 2, borderColor: over ? "var(--pf-green)" : "var(--pf-border-strong)", background: over ? tint("green", 0.05) : undefined }}>
        <FileUp className="h-8 w-8" style={{ color: over ? GREEN : "var(--pf-muted)" }} />
        <div className="text-sm" style={{ color: "var(--pf-text)" }}>{busy ? "Reading…" : "Drop Kite tradebook CSV files here, or click to browse"}</div>
        <div className="text-xs text-slate-500">Several files at once is fine (Console gives one financial year per file)</div>
        <input ref={input} type="file" accept=".csv,text/csv" multiple className="hidden" onChange={(e) => { const l = Array.from(e.target.files ?? []); e.target.value = ""; if (l.length) look(l); }} />
      </div>

      {preview && <Result s={preview} files={files} title="Preview: nothing imported yet" action={
        <div className="flex flex-wrap items-center gap-3">
          <button disabled={busy || preview.new_records === 0} onClick={confirm} className="px-5 py-2.5 rounded-full text-sm font-semibold disabled:opacity-50" style={{ background: GREEN, color: "#ffffff" }}>
            {preview.new_records ? `Import ${preview.new_records.toLocaleString("en-IN")} new trade${preview.new_records === 1 ? "" : "s"}` : "Nothing new to import"}</button>
          <button onClick={() => { setPreview(null); setFiles([]); }} className="text-sm underline text-slate-500 flex items-center gap-1"><X className="h-3.5 w-3.5" /> Cancel</button>
        </div>} />}
      {done && <Result s={done} title={`Import #${done.import_id} completed`} action={
        <div className="text-sm" style={{ color: GREEN }}>{done.new_records.toLocaleString("en-IN")} new trades added · latest stored trade {day(done.latest_stored_trade_date)}</div>} />}

      <Card title="Import history" right={hist?.latest_trade_date ? <span className="text-[11px] text-slate-500">latest stored trade {day(hist.latest_trade_date)}</span> : undefined}>
        {!hist?.imports.length ? <div className="text-xs text-slate-500">No imports yet.</div> : (
          <div className="overflow-x-auto pf-scroll">
            <table className="w-full text-xs tabular-nums min-w-[820px]">
              <thead><tr className="text-[10px] uppercase tracking-widest text-slate-500 text-right">
                <th className="py-2 text-left font-medium">#</th><th className="py-2 text-left font-medium">File</th><th className="py-2 text-left font-medium">Uploaded</th>
                <th className="py-2 font-medium">Records</th><th className="py-2 font-medium">New</th><th className="py-2 font-medium">Already stored</th>
                <th className="py-2 font-medium">Rejected</th><th className="py-2 font-medium">Conflicts</th><th className="py-2 font-medium">Exceptions</th>
                <th className="py-2 text-left pl-3 font-medium">Trades</th><th className="py-2 text-left font-medium">Status</th><th />
              </tr></thead>
              <tbody>{hist.imports.map((h) => (
                <tr key={h.id} className="text-right" style={{ borderTop: "1px solid var(--pf-line)" }}>
                  <td className="py-2 text-left text-slate-500">{h.id}</td>
                  <td className="py-2 text-left max-w-[220px] truncate" style={{ color: "var(--pf-text)" }} title={h.filename}>{h.filename}</td>
                  <td className="py-2 text-left text-slate-400">{new Date(h.uploaded_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</td>
                  <td className="py-2">{h.total_records}</td><td className="py-2" style={{ color: h.new_records ? GREEN : undefined }}>{h.new_records}</td>
                  <td className="py-2">{h.duplicate_records}</td><td className="py-2" style={{ color: h.rejected_records ? RED : undefined }}>{h.rejected_records}</td>
                  <td className="py-2" style={{ color: h.conflict_records ? AMBER : undefined }}>{h.conflict_records}</td>
                  <td className="py-2" style={{ color: h.exception_count ? AMBER : undefined }}>{h.exception_count}</td>
                  <td className="py-2 pl-3 text-left text-slate-400">{h.first_trade_date ? `${day(h.first_trade_date)} – ${day(h.last_trade_date)}` : "—"}</td>
                  <td className="py-2 text-left" style={{ color: h.status === "COMPLETED" ? GREEN : h.status === "FAILED" ? RED : "var(--pf-muted)" }}>{h.status.toLowerCase()}</td>
                  <td className="py-2 pl-2">{h.status === "COMPLETED" && h.new_records > 0 && (
                    <button disabled={busy} onClick={() => undo(h)} className="underline text-slate-500 flex items-center gap-1" title="Remove the trades this import added"><Undo2 className="h-3 w-3" /> undo</button>)}</td>
                </tr>))}</tbody>
            </table>
          </div>)}
      </Card>
    </ThemedPage>
  );
}

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: string }) {
  return (
    <div className="rounded-lg px-3 py-2.5" style={{ border: "1px solid var(--pf-line)" }}>
      <div className="text-[10px] uppercase tracking-widest text-slate-500">{label}</div>
      <div className="text-lg font-mono font-semibold tabular-nums" style={{ color: tone ?? "var(--pf-text)" }}>{typeof value === "number" ? value.toLocaleString("en-IN") : value}</div>
    </div>
  );
}

function Result({ s, files, title, action }: { s: Summary; files?: { name: string; size: number }[]; title: string; action: ReactNode }) {
  const [only, setOnly] = useState(false);
  const stocks = only ? s.stocks.filter((x) => x.status !== "RECONCILED") : s.stocks;
  return (
    <Card title={title} right={action}>
      <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-400 mb-3">
        {(files?.length ? files.map((f) => `${f.name} · ${size(f.size)}`) : s.files.map((f) => `${f.name} · ${size(f.size)}`)).map((t) => <span key={t}>{t}</span>)}
        <span>{s.first_trade_date ? `${day(s.first_trade_date)} – ${day(s.last_trade_date)}` : ""}</span>
      </div>
      <div className="grid gap-2 grid-cols-2 sm:grid-cols-4 lg:grid-cols-8">
        <Stat label="Records" value={s.total_records} />
        <Stat label="New" value={s.new_records} tone={s.new_records ? GREEN : undefined} />
        <Stat label="Already stored" value={s.duplicate_records} />
        <Stat label="Rejected" value={s.rejected_records} tone={s.rejected_records ? RED : undefined} />
        <Stat label="Conflicts" value={s.conflict_records} tone={s.conflict_records ? AMBER : undefined} />
        <Stat label="Exceptions" value={s.exception_count} tone={s.exception_count ? AMBER : undefined} />
        <Stat label="Buys / sells" value={`${s.buy_records} / ${s.sell_records}`} />
        <Stat label="Stocks" value={`${s.symbols}${s.affected_stocks ? ` · ${s.affected_stocks} new` : ""}`} />
      </div>
      <div className="text-[11px] text-slate-500 mt-2">Buy quantity {n(s.buy_qty)} · sell quantity {n(s.sell_qty)}{s.repeated_in_file ? ` · ${s.repeated_in_file} repeated within the file(s), counted once` : ""}.</div>

      {s.rejected.length > 0 && (
        <details className="mt-3 text-xs" open>
          <summary className="cursor-pointer" style={{ color: RED }}>{s.rejected_records} rejected row{s.rejected_records === 1 ? "" : "s"} (not imported)</summary>
          <ul className="mt-1 space-y-0.5 text-slate-400">{s.rejected.slice(0, 50).map((r, i) => <li key={i}>{r.file ? `${r.file} ` : ""}line {r.line}: {r.reason}</li>)}</ul>
        </details>)}
      {s.conflicts.length > 0 && (
        <details className="mt-3 text-xs" open>
          <summary className="cursor-pointer" style={{ color: AMBER }}>{s.conflict_records} trade ID{s.conflict_records === 1 ? "" : "s"} already stored with different details: flagged, not overwritten</summary>
          <ul className="mt-1 space-y-0.5 text-slate-400">{s.conflicts.slice(0, 50).map((c) => (
            <li key={`${c.exchange}-${c.trade_id}`}>{c.symbol} {c.exchange} trade {c.trade_id} (stored from {c.stored_source}): {Object.entries(c.differences).map(([k, [a, b]]) => `${k} ${a} → ${b}`).join(", ")}</li>))}</ul>
        </details>)}

      <div className="mt-4 flex items-center justify-between">
        <div className="text-xs uppercase tracking-widest text-slate-500">Reconciliation by stock</div>
        <label className="text-xs text-slate-400 flex items-center gap-1.5"><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} /> only stocks that need a look</label>
      </div>
      <div className="overflow-auto max-h-[480px] mt-2 pf-scroll">
        <table className="w-full text-xs tabular-nums min-w-[880px]">
          <thead className="sticky top-0" style={{ background: "var(--pf-card)" }}><tr className="text-[10px] uppercase tracking-widest text-slate-500 text-right">
            <th className="py-2 text-left font-medium">Stock</th><th className="py-2 font-medium">Imported buys</th><th className="py-2 font-medium">Imported sells</th>
            <th className="py-2 font-medium">New / stored</th><th className="py-2 font-medium">Opening lots</th><th className="py-2 font-medium">Unmatched sells</th>
            <th className="py-2 font-medium">Left by trades</th><th className="py-2 font-medium">At broker</th><th className="py-2 pl-3 text-left font-medium">Status</th>
          </tr></thead>
          <tbody>{stocks.map((x) => (
            <tr key={x.symbol} className="text-right" style={{ borderTop: "1px solid var(--pf-line)" }}>
              <td className="py-1.5 text-left font-semibold" style={{ color: "var(--pf-text)" }}>{x.symbol}</td>
              <td className="py-1.5">{n(x.buy_qty)}</td><td className="py-1.5">{n(x.sell_qty)}</td>
              <td className="py-1.5 text-slate-400">{x.new} / {x.already_stored}</td><td className="py-1.5">{x.opening_lots}</td>
              <td className="py-1.5" style={{ color: x.unmatched_sell_qty ? RED : undefined }}>{x.unmatched_sell_qty ? n(x.unmatched_sell_qty) : "—"}</td>
              <td className="py-1.5">{n(x.held_by_trades)}</td><td className="py-1.5">{x.held_at_broker == null ? "—" : n(x.held_at_broker)}</td>
              <td className="py-1.5 pl-3 text-left" title={STATUS[x.status].note} style={{ color: STATUS[x.status].color }}>{STATUS[x.status].label}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <div className="text-[11px] text-slate-500 mt-2">
        Status is for the whole stored history of each stock with these trades added, matched first in, first out. A stock sold without a recorded purchase adds no profit until
        it has an <button onClick={() => openPfPage("reconciliation")} className="underline" style={{ color: BLUE }}>opening lot</button> (IPO allotment, older holding, transfer).</div>
    </Card>
  );
}
