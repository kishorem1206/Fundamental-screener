// Editable numbers for a screen, grouped, with what each may be. Saving hands back to the page.
import { useEffect, useState } from "react";
import { X } from "lucide-react";

export interface Setting { key: string; value: number; default: number; min: number; max: number; group: string; label: string }

export default function SettingsPanel({ title, note, load, save, onClose, onSaved }: { title: string; note: string; load: () => Promise<Setting[]>; save: (changes: Record<string, number>) => Promise<unknown>; onClose: () => void; onSaved: () => void }) {
  const [rows, setRows] = useState<Setting[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  useEffect(() => { load().then(setRows).catch((e: Error) => setError(e.message)); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, []);
  const groups = [...new Set(rows.map((r) => r.group))];
  const submit = async () => {
    try {
      await save(Object.fromEntries(Object.entries(edits).map(([k, v]) => [k, Number(v)])));
      onSaved();
    } catch (e: unknown) { setError(e instanceof Error ? e.message : "Could not save"); }
  };
  return (
    <div className="card-rich p-6 mb-6">
      <div className="flex items-center justify-between mb-1">
        <h2 className="text-lg font-semibold">{title}</h2>
        <button aria-label={`Close ${title.toLowerCase()}`} onClick={onClose}><X size={16} /></button>
      </div>
      <p className="text-xs mb-4" style={{ color: "var(--text-secondary)" }}>{note}</p>
      {error && <p className="text-sm mb-2" style={{ color: "var(--stage-4)" }}>{error}</p>}
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-x-8 gap-y-4">
        {groups.map((g) => (
          <div key={g}>
            <p className="eyebrow mb-2">{g}</p>
            {rows.filter((r) => r.group === g).map((r) => (
              <label key={r.key} className="flex items-center justify-between gap-3 text-xs py-1" style={{ color: "var(--text-secondary)" }}>
                <span title={`Default ${r.default}, allowed ${r.min} to ${r.max}`}>{r.label}</span>
                <input type="number" step="any" min={r.min} max={r.max} value={edits[r.key] ?? r.value} onChange={(e) => setEdits({ ...edits, [r.key]: e.target.value })}
                       className="w-16 rounded-md px-2 py-1 text-right tabular-nums" />
              </label>
            ))}
          </div>
        ))}
      </div>
      <button onClick={submit} disabled={!Object.keys(edits).length} className="stage-pill mt-4" aria-pressed="true" style={{ opacity: Object.keys(edits).length ? 1 : 0.4 }}>Save and recalculate</button>
    </div>
  );
}
