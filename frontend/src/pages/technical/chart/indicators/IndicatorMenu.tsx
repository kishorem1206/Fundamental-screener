// Indicators: search the catalog, add (several of the same allowed), edit inputs and colour, show/hide, remove;
// save the set as a named template and apply it to any stock or timeframe (templates are saved per user).
import { useEffect, useMemo, useState } from "react";
import { deleteTemplate, getCatalog, listTemplates, saveTemplate, type CatalogItem, type IndicatorSpec, type Template } from "../chartApi";

const PALETTE = ["#f5b942", "#38bdf8", "#a78bfa", "#f472b6", "#34d399", "#fb923c", "#60a5fa", "#e879f9"];
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export function IndicatorMenu({ specs, onChange, errors, intraday }: { specs: IndicatorSpec[]; onChange: (s: IndicatorSpec[]) => void; errors: Record<string, string>; intraday: boolean }) {
  const [open, setOpen] = useState(false);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [q, setQ] = useState("");
  const [templates, setTemplates] = useState<Template[]>([]);
  const [tplName, setTplName] = useState("");
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => { getCatalog().then((r) => setCatalog(r.indicators)).catch(() => {}); }, []);
  useEffect(() => { if (open) listTemplates().then((r) => setTemplates(r.templates)).catch(() => {}); }, [open]);
  const byId = useMemo(() => Object.fromEntries(catalog.map((c) => [c.id, c])), [catalog]);
  const found = catalog.filter((c) => !q || `${c.label} ${c.id} ${c.group}`.toLowerCase().includes(q.toLowerCase()));

  const add = (c: CatalogItem) => onChange([...specs, { key: `${c.id}-${Date.now().toString(36)}`, id: c.id, params: { ...c.inputs }, color: PALETTE[specs.length % PALETTE.length], visible: true }]);
  const patch = (key: string, p: Partial<IndicatorSpec>) => onChange(specs.map((s) => (s.key === key ? { ...s, ...p } : s)));

  return (
    <div className="relative">
      <button className="stage-pill" data-indicators-button aria-pressed={open} onClick={() => setOpen(!open)}>Indicators{specs.length ? ` (${specs.length})` : ""}</button>
      {open && (
        <div role="dialog" aria-label="Indicators" className="absolute z-40 mt-2 w-[30rem] max-h-[70vh] overflow-auto rounded-lg p-3 shadow-xl text-sm" style={box}>
          <div className="flex items-center justify-between mb-2">
            <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search indicators" className="px-2 py-1 rounded w-60" style={box} />
            <button onClick={() => setOpen(false)} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button>
          </div>
          <div className="grid grid-cols-2 gap-1 mb-3">
            {found.map((c) => (
              <button key={c.id} onClick={() => add(c)} disabled={c.intraday_only && !intraday} title={c.note || c.label}
                      className="text-left px-2 py-1 rounded hover:opacity-80 disabled:opacity-40" style={{ color: "var(--text-secondary)" }}>
                <span style={{ color: "var(--text-dim)" }}>{c.group} · </span>{c.label}
              </button>
            ))}
          </div>
          {specs.length > 0 && <p className="eyebrow mb-1">On the chart</p>}
          {specs.map((s) => {
            const c = byId[s.id];
            return (
              <div key={s.key} className="py-1.5" style={{ borderTop: "1px solid var(--border-subtle)" }}>
                <div className="flex items-center gap-2">
                  <input type="color" value={s.color} onChange={(e) => patch(s.key, { color: e.target.value })} aria-label="Colour" className="w-6 h-6 p-0 border-0 bg-transparent" />
                  <span className="flex-1" style={{ color: s.visible ? "var(--text-primary)" : "var(--text-dim)" }}>{c?.label ?? s.id}</span>
                  <button onClick={() => patch(s.key, { visible: !s.visible })} className="text-xs" style={{ color: "var(--text-dim)" }}>{s.visible ? "Hide" : "Show"}</button>
                  <button onClick={() => onChange(specs.filter((x) => x.key !== s.key))} className="text-xs" style={{ color: "var(--accent-red)" }}>Remove</button>
                </div>
                <div className="flex flex-wrap gap-2 mt-1 ml-8">
                  {Object.entries(s.params).map(([k, v]) => (
                    <label key={k} className="text-xs flex items-center gap-1" style={{ color: "var(--text-dim)" }}>{k}
                      <input value={String(v)} onChange={(e) => patch(s.key, { params: { ...s.params, [k]: typeof c?.inputs[k] === "number" ? Number(e.target.value) : e.target.value } })}
                             className="w-16 px-1 rounded" style={box} />
                    </label>
                  ))}
                </div>
                {errors[s.key] && <p className="text-xs ml-8" style={{ color: "var(--accent-red)" }}>{errors[s.key]}</p>}
              </div>
            );
          })}
          <p className="eyebrow mt-3 mb-1">Templates</p>
          <div className="flex gap-2 mb-2">
            <input value={tplName} onChange={(e) => setTplName(e.target.value)} placeholder="Name this set" className="px-2 py-1 rounded flex-1" style={box} />
            <button className="stage-pill" disabled={!tplName.trim() || !specs.length}
                    onClick={() => saveTemplate(tplName.trim(), specs).then(() => { setNote(`Saved “${tplName.trim()}”`); setTplName(""); return listTemplates(); }).then((r) => r && setTemplates(r.templates)).catch((e: Error) => setNote(e.message))}>Save</button>
          </div>
          {templates.map((t) => (
            <div key={t.name} className="flex items-center gap-2 py-0.5">
              <button className="flex-1 text-left hover:opacity-80" onClick={() => onChange(t.specs.map((s, i) => ({ ...s, key: `${s.id}-${Date.now().toString(36)}${i}` })))}>{t.name} <span style={{ color: "var(--text-dim)" }}>({t.specs.length})</span></button>
              <button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={() => deleteTemplate(t.name).then(() => setTemplates(templates.filter((x) => x.name !== t.name))).catch(() => {})}>Delete</button>
            </div>
          ))}
          {note && <p className="text-xs mt-1" style={{ color: "var(--text-dim)" }}>{note}</p>}
        </div>
      )}
    </div>
  );
}
