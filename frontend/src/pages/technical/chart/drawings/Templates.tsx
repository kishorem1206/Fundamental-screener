// A tool's saved looks: save, apply, delete, and back to its default. Used by the quick menu (before and after drawing)
// and by the settings dialog.
import { useState } from "react";
import type { Look } from "./workflow";

export interface TemplateActions { templates: Record<string, Look>; onApply: (look: Look) => void; onSave: (name: string) => void; onDelete: (name: string) => void; onDefault: () => void }

export function TemplateList({ templates, onApply, onSave, onDelete, onDefault, canSave = true, onDone }: TemplateActions & { canSave?: boolean; onDone: () => void }) {
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState("");
  const names = Object.keys(templates).sort((a, b) => a.localeCompare(b));
  const clash = names.includes(name.trim());
  const save = () => { if (!name.trim()) return; onSave(name.trim()); onDone(); };
  if (naming) return (
    <form onSubmit={(e) => { e.preventDefault(); save(); }} className="dl-pop-form">
      <label>Template name<input autoFocus maxLength={80} value={name} onChange={(e) => setName(e.target.value)} aria-label="Template name" /></label>
      {clash && <p>A template with this name exists. Saving replaces it.</p>}
      <div className="r"><button type="button" onClick={() => setNaming(false)}>Cancel</button><button type="submit" className="go" disabled={!name.trim()}>{clash ? "Replace" : "Save"}</button></div>
    </form>
  );
  return (
    <>
      {canSave && <button role="menuitem" onClick={() => setNaming(true)}>Save drawing template as…</button>}
      <button role="menuitem" onClick={() => { onDefault(); onDone(); }}>Apply default drawing template</button>
      {names.length > 0 && <div className="sep" />}
      {names.map((n) => (
        <span key={n} className="dl-tpl">
          <button role="menuitem" onClick={() => { onApply(templates[n]); onDone(); }}><i style={{ background: String(templates[n].color ?? "transparent") }} />{n}</button>
          <button aria-label={`Delete template ${n}`} title="Delete this template" onClick={() => onDelete(n)}>✕</button>
        </span>
      ))}
    </>
  );
}
