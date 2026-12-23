// Object tree: every drawing on this stock and every indicator. The list runs front to back, as the chart paints them;
// dragging a row changes that order. Shift or ⌘ / Ctrl picks several, the folder button groups them, and a group is
// locked, hidden, renamed or deleted as one. A gold eye marks a drawing shown on some intervals only.
import { useMemo, useState } from "react";
import type { IndicatorSpec } from "../chartApi";
import { Icon } from "../shell/icons";
import type { Drawing } from "./DrawingsPrimitive";
import { Glyph } from "./glyphs";
import { onTimeframe } from "./interaction";
import { TOOLS } from "./tools";
import { groupNameOf, groupOf, limited, nameOf, patchStyle, stacked } from "./workflow";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
export const titleOf = (d: Drawing) => nameOf(d) ?? `${TOOLS[d.kind]?.label ?? d.kind}${d.text && d.kind !== "image" && !/^[\d.,\s-]+$/.test(d.text) ? ` · ${d.text.split("\n")[0].slice(0, 24)}` : ""}`;

type Row = { kind: "one"; d: Drawing } | { kind: "group"; id: string; name: string; ds: Drawing[] };
/** Rows from the top of the stack down; a group sits where its front-most drawing is. */
export function treeRows(all: Drawing[]): Row[] {
  const out: Row[] = [], seen = new Map<string, Drawing[]>();
  for (const d of stacked(all).reverse()) {
    const g = groupOf(d);
    if (!g) { out.push({ kind: "one", d }); continue; }
    const ds = seen.get(g);
    if (ds) ds.push(d); else { const first = [d]; seen.set(g, first); out.push({ kind: "group", id: g, name: groupNameOf(d), ds: first }); }
  }
  return out;
}

export function ObjectTree({ drawings, tf, selected, also, select, setAlso, patchMany, removeMany, orderAs, clone, lockAll, specs, labelOf, onSpecs, onClose, onSettings }: {
  drawings: Drawing[]; tf: string; selected: string | null; also: string[]; select: (id: string | null) => void; setAlso: (ids: string[]) => void;
  patchMany: (ids: string[], to: (d: Drawing) => Drawing) => void; removeMany: (ids: string[]) => void; orderAs: (topToBottom: string[]) => void; clone: () => void; lockAll: boolean;
  specs: IndicatorSpec[]; labelOf: (id: string) => string; onSpecs?: (s: IndicatorSpec[]) => void; onClose: () => void; onSettings?: (id: string) => void;
}) {
  const rows = useMemo(() => treeRows(drawings), [drawings]);
  const flat = rows.flatMap((r) => (r.kind === "one" ? [r.d] : r.ds));
  const [closed, setClosed] = useState<string[]>([]);
  const [rename, setRename] = useState<{ ids: string[]; group: boolean } | null>(null);
  const [drag, setDrag] = useState<string[] | null>(null);
  const [over, setOver] = useState<string | null>(null);
  const picked = [selected, ...also].filter((x): x is string => !!x);
  const pick = (d: Drawing, e: React.MouseEvent) => {
    if (e.shiftKey && selected) {
      const a = flat.findIndex((x) => x.id === selected), b = flat.findIndex((x) => x.id === d.id);
      setAlso(flat.slice(Math.min(a, b), Math.max(a, b) + 1).map((x) => x.id).filter((id) => id !== selected));
    } else if ((e.metaKey || e.ctrlKey) && selected && d.id !== selected) setAlso(also.includes(d.id) ? also.filter((x) => x !== d.id) : [...also, d.id]);
    else { setAlso([]); select(d.id); }
  };
  const group = () => {
    const id = crypto.randomUUID?.() ?? String(Date.now()), n = new Set(drawings.map(groupOf).filter(Boolean)).size + 1;
    patchMany(picked, (d) => patchStyle(d, { groupId: id, groupName: `Group ${n}` }));
  };
  const drop = (target: Row) => {
    if (!drag) return;
    const ids = flat.map((d) => d.id).filter((id) => !drag.includes(id));
    const first = target.kind === "one" ? target.d.id : target.ds[0].id;
    if (!drag.includes(first)) { const at = ids.indexOf(first); orderAs([...ids.slice(0, at), ...drag, ...ids.slice(at)]); }
    setDrag(null); setOver(null);
  };
  const allOn = (ds: Drawing[], f: (d: Drawing) => boolean) => ds.every(f);
  const flags = (ds: Drawing[]) => {
    const ids = ds.map((d) => d.id), hidden = allOn(ds, (d) => !!d.style.hidden), locked = allOn(ds, (d) => d.locked), part = !hidden && ds.some(limited);
    return <>
      <button aria-label={locked ? "Unlock" : "Lock"} title={locked ? "Unlock" : "Lock"} className="scale-75" style={{ color: locked ? "var(--text-primary)" : "var(--text-dim)" }}
              onClick={() => patchMany(ids, (d) => ({ ...d, locked: !locked }))}>{locked ? <Icon.lock /> : <Icon.unlock />}</button>
      <button aria-label={hidden ? "Show" : "Hide"} title={hidden ? "Show" : part ? "Shown on some intervals only (see its Visibility settings). Click to hide" : "Hide"} className="scale-75"
              style={{ color: part ? "var(--accent-yellow)" : hidden ? "var(--text-dim)" : undefined }}
              onClick={() => patchMany(ids, (d) => patchStyle(d, { hidden: hidden ? undefined : true }))}>{hidden ? <Icon.eyeOff /> : <Icon.eye />}</button>
      <button aria-label="Delete" title={ds.some((d) => d.locked) || lockAll ? "Unlock to delete" : "Delete"} className="scale-75" disabled={lockAll || allOn(ds, (d) => d.locked)} onClick={() => removeMany(ids)}
              style={{ color: lockAll || locked ? "var(--text-dim)" : "var(--accent-red)" }}><Icon.trash /></button>
    </>;
  };
  const nameBox = (value: string, ids: string[], isGroup: boolean) => (
    <input autoFocus defaultValue={value} aria-label={isGroup ? "Group name" : "Drawing name"} maxLength={60} className="flex-1 min-w-0 px-1 rounded" style={{ background: "var(--bg-input)", color: "var(--text-primary)" }}
           onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") { e.stopPropagation(); setRename(null); } }}
           onBlur={(e) => { const v = e.target.value.trim(); patchMany(ids, (d) => patchStyle(d, isGroup ? { groupName: v || "Group" } : { name: v || undefined })); setRename(null); }} />
  );
  const one = (d: Drawing, inside = false) => {
    const here = onTimeframe(d, tf), on = picked.includes(d.id);
    return (
      <li key={d.id} draggable={!rename} onDragStart={() => setDrag(on ? flat.filter((x) => picked.includes(x.id)).map((x) => x.id) : [d.id])} onDragEnd={() => { setDrag(null); setOver(null); }}
          onDragOver={(e) => { e.preventDefault(); setOver(d.id); }} onDrop={(e) => { e.preventDefault(); drop({ kind: "one", d }); }}
          className="flex items-center gap-1.5 py-1" style={{ ...row, paddingLeft: inside ? 18 : 0, background: on ? "rgba(var(--accent-gold-rgb),0.14)" : undefined, boxShadow: over === d.id && drag ? "inset 0 2px 0 var(--accent-gold-bright)" : undefined }}>
        <span style={{ color: d.style.color, display: "flex" }}><Glyph kind={d.kind} group={TOOLS[d.kind]?.group} size={15} /></span>
        {rename && !rename.group && rename.ids[0] === d.id ? nameBox(nameOf(d) ?? "", [d.id], false) : (
          <button className="flex-1 text-left truncate" onClick={(e) => pick(d, e)} onDoubleClick={() => onSettings?.(d.id)} onContextMenu={(e) => { e.preventDefault(); setRename({ ids: [d.id], group: false }); }}
                  title={`${titleOf(d)}${here ? "" : " (not shown on this interval)"}. Double-click for settings, right-click to rename`} style={{ color: d.style.hidden || !here ? "var(--text-dim)" : "var(--text-primary)" }}>{titleOf(d)}</button>)}
        {flags([d])}
      </li>
    );
  };
  return (
    <aside className="w-[22rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Object tree">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">Object tree</p><button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
      <div className="flex items-center gap-2 mb-1">
        <p className="eyebrow flex-1">Drawings ({drawings.length})</p>
        <button aria-label="Group the selected drawings" title="Group the selected drawings (Shift or ⌘ / Ctrl picks several)" disabled={!picked.length} onClick={group} className="disabled:opacity-40">
          <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M2 5h6l2 2h8v9H2zM10 9.500v4M8 11.500h4" /></svg></button>
        <button aria-label="Clone the selected drawings" title="Clone the selected drawings" disabled={!picked.length} onClick={clone} className="disabled:opacity-40">
          <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="3" y="3" width="10" height="10" /><path d="M7 13v4h10V7h-4" /></svg></button>
      </div>
      {!rows.length && <p style={{ color: "var(--text-dim)" }}>No drawings on this stock.</p>}
      <ul aria-label="Drawings">
        {rows.map((r) => r.kind === "one" ? one(r.d) : (
          <li key={r.id} aria-label={r.name}>
            <div className="flex items-center gap-1.5 py-1" draggable={!rename} onDragStart={() => setDrag(r.ds.map((d) => d.id))} onDragEnd={() => { setDrag(null); setOver(null); }} onDragOver={(e) => { e.preventDefault(); setOver(r.id); }}
                 onDrop={(e) => { e.preventDefault(); drop(r); }} style={{ ...row, boxShadow: over === r.id && drag ? "inset 0 2px 0 var(--accent-gold-bright)" : undefined }}>
              <button aria-label={closed.includes(r.id) ? "Open the group" : "Close the group"} aria-expanded={!closed.includes(r.id)} onClick={() => setClosed((c) => (c.includes(r.id) ? c.filter((x) => x !== r.id) : [...c, r.id]))} style={{ width: 14 }}>{closed.includes(r.id) ? "▸" : "▾"}</button>
              {rename?.group && rename.ids[0] === r.id ? nameBox(r.name, r.ds.map((d) => d.id), true) : (
                <button className="flex-1 text-left truncate font-medium" title="Click to select the group, right-click to rename" style={{ color: "var(--text-primary)" }}
                        onClick={() => { select(r.ds[0].id); setAlso(r.ds.slice(1).map((d) => d.id)); }} onContextMenu={(e) => { e.preventDefault(); setRename({ ids: [r.id], group: true }); }}>{r.name} ({r.ds.length})</button>)}
              <button aria-label="Ungroup" title="Ungroup" onClick={() => patchMany(r.ds.map((d) => d.id), (d) => patchStyle(d, { groupId: undefined, groupName: undefined }))} style={{ color: "var(--text-dim)" }}>⇱</button>
              {flags(r.ds)}
            </div>
            {!closed.includes(r.id) && <ul>{r.ds.map((d) => one(d, true))}</ul>}
          </li>
        ))}
      </ul>
      <p className="eyebrow mt-3 mb-1">Indicators ({specs.length})</p>
      {!specs.length && <p style={{ color: "var(--text-dim)" }}>No indicators.</p>}
      <ul aria-label="Indicators">
        {specs.map((s, i) => (
          <li key={s.key} className="flex items-center gap-1 py-1" style={row}>
            <span className="w-2 h-2 rounded-full shrink-0" style={{ background: s.color }} />
            <span className="flex-1 truncate" style={{ color: s.visible ? "var(--text-primary)" : "var(--text-dim)" }}>{labelOf(s.id)} {Object.values(s.params).filter((v) => typeof v !== "object").join(", ")}</span>
            {onSpecs ? <>
              <button aria-label={s.visible ? "Hide" : "Show"} className="scale-75" onClick={() => onSpecs(specs.map((x) => (x.key === s.key ? { ...x, visible: !x.visible } : x)))}>{s.visible ? <Icon.eye /> : <Icon.eyeOff />}</button>
              <button aria-label="Move up" disabled={i === 0} onClick={() => { const n = [...specs]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; onSpecs(n); }}>▲</button>
              <button aria-label="Move down" disabled={i === specs.length - 1} onClick={() => { const n = [...specs]; [n[i + 1], n[i]] = [n[i], n[i + 1]]; onSpecs(n); }}>▼</button>
              <button aria-label="Remove" className="scale-75" onClick={() => onSpecs(specs.filter((x) => x.key !== s.key))} style={{ color: "var(--accent-red)" }}><Icon.trash /></button>
            </> : <span title="Indicators are locked"><Icon.lock /></span>}
          </li>
        ))}
      </ul>
    </aside>
  );
}
