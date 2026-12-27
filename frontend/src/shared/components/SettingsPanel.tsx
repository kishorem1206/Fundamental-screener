// Editable numbers for a screen, grouped by what they affect, each with its standard value and what it may be. It opens as a sheet over the
// page, so the list behind it stays where it was; saving hands back to the page. Closing keeps nothing.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

export interface Setting { key: string; value: number; default: number; min: number; max: number; group: string; label: string }

export default function SettingsPanel({ title, note, load, save, onClose, onSaved, children }: { title: string; /** the page's other choices, after the numbers */ children?: ReactNode; note: string; load: () => Promise<Setting[]>; save: (changes: Record<string, number>) => Promise<unknown>; onClose: () => void; onSaved: () => void }) {
  const [rows, setRows] = useState<Setting[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const box = useRef<HTMLDivElement>(null), close = useRef(onClose); close.current = onClose;
  useEffect(() => { load().then(setRows).catch((e: Error) => setError(e.message)); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);
  useEffect(() => {
    const from = document.activeElement as HTMLElement | null, page = document.querySelectorAll(".dl-app > :not(.tr-sheet)");
    page.forEach((e) => e.setAttribute("inert", "")); box.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.preventDefault(); close.current(); } };
    window.addEventListener("keydown", key);
    return () => { window.removeEventListener("keydown", key); page.forEach((e) => e.removeAttribute("inert")); from?.focus?.(); };
  }, []);
  const groups = [...new Set(rows.map((r) => r.group))], changed = Object.keys(edits).length;
  const submit = async () => {
    try {
      await save(Object.fromEntries(Object.entries(edits).map(([k, v]) => [k, Number(v)])));
      onSaved();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : "Could not save"); }
  };
  return createPortal(
    <div className="tr-sheet">
      <div className="shade" onClick={onClose} />
      <div className="box" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={box}>
        <header><div><h2>{title}</h2><p>{note}</p></div><button className="dl-btn panel" aria-label={`Close ${title.toLowerCase()}`} title="Close (Esc)" onClick={onClose}><X size={16} /></button></header>
        <div className="body">
          {!rows.length && !error && <p className="dl-note">Loading…</p>}
          {groups.map((g) => (
            <fieldset key={g}><legend>{g}</legend>
              {rows.filter((r) => r.group === g).map((r) => { const v = edits[r.key] ?? r.value, off = v === "" || Number(v) < r.min || Number(v) > r.max; return (
                <label key={r.key} className={r.key in edits ? "changed" : ""} title={`Default ${r.default}, allowed ${r.min} to ${r.max}`}>
                  <span>{r.label}<small className={off ? "bad" : ""}>Standard {r.default}, from {r.min} to {r.max}</small></span>
                  <input className="dl-field" type="number" step="any" min={r.min} max={r.max} aria-invalid={off || undefined} value={v} onChange={(e) => setEdits({ ...edits, [r.key]: e.target.value })} />
                </label>); })}
            </fieldset>))}
          {children}
        </div>
        <footer>{error && <p role="alert">{error}</p>}
          <button onClick={submit} disabled={!changed} className="dl-btn dark">Save and recalculate</button>
          <span className="dl-note">{changed ? `${changed} changed, not saved yet` : "Nothing changed"}</span></footer>
      </div>
    </div>, document.querySelector(".dl-app") ?? document.body);
}
