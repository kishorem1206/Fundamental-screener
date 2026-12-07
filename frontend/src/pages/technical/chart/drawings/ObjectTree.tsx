// Object tree (W3): every drawing on this chart and every indicator, with show / hide, lock, delete and order. The
// list runs front to back, as the chart paints them.
import type { IndicatorSpec } from "../chartApi";
import { Icon } from "../shell/icons";
import type { Drawing } from "./DrawingsPrimitive";
import { TOOLS } from "./tools";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const day = (t: number) => new Date(t * 1000).toISOString().slice(0, 10);

export function ObjectTree({ drawings, selected, select, patch, reorder, remove, lockAll, specs, labelOf, onSpecs, onClose, onSettings }: {
  drawings: Drawing[]; selected: string | null; select: (id: string | null) => void;
  patch: (id: string, p: Partial<Drawing> | ((d: Drawing) => Partial<Drawing>)) => void; reorder: (id: string, dir: 1 | -1) => void;
  remove: (id: string) => void; lockAll: boolean;
  specs: IndicatorSpec[]; labelOf: (id: string) => string; onSpecs?: (s: IndicatorSpec[]) => void; onClose: () => void; onSettings?: (id: string) => void;
}) {
  const ordered = [...drawings].sort((a, b) => (b.style.z ?? 0) - (a.style.z ?? 0));
  return (
    <aside className="w-[22rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Object tree">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">Object tree</p><button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
      <p className="eyebrow mt-1 mb-1">Drawings ({drawings.length})</p>
      {!ordered.length && <p style={{ color: "var(--text-dim)" }}>No drawings on this chart and timeframe.</p>}
      <ul aria-label="Drawings">
        {ordered.map((d) => {
          const hidden = !!d.style.hidden, locked = d.locked || lockAll;
          return (
            <li key={d.id} className="flex items-center gap-1 py-1" style={{ ...row, background: d.id === selected ? "rgba(var(--accent-gold-rgb),0.12)" : undefined }}>
              <span className="w-2 h-2 rounded-full shrink-0" style={{ background: d.style.color }} />
              <button className="flex-1 text-left truncate" onClick={() => select(d.id)} style={{ color: hidden ? "var(--text-dim)" : "var(--text-primary)" }}
                      title={d.text ?? undefined}>
                {TOOLS[d.kind]?.label ?? d.kind}{d.text && d.kind !== "image" ? ` · ${d.text.split("\n")[0].slice(0, 24)}` : ""}
                <span style={{ color: "var(--text-dim)" }}> · {d.points.length ? day(d.points[0].t) : ""}{d.tf_scope !== "all" ? ` · ${d.tf_scope}` : ""}</span>
              </button>
              {onSettings && <button aria-label="Settings" title="Settings" className="scale-75" onClick={() => onSettings(d.id)}><Icon.settings /></button>}
              <button aria-label={hidden ? "Show" : "Hide"} title={hidden ? "Show" : "Hide"} className="scale-75" onClick={() => patch(d.id, (x) => ({ style: { ...x.style, hidden: !hidden } }))}>{hidden ? <Icon.eyeOff /> : <Icon.eye />}</button>
              <button aria-label={d.locked ? "Unlock" : "Lock"} title={d.locked ? "Unlock" : "Lock"} className="scale-75" onClick={() => patch(d.id, { locked: !d.locked })}>{d.locked ? <Icon.lock /> : <Icon.unlock />}</button>
              <button aria-label="Bring forward" title="Bring to front" onClick={() => reorder(d.id, 1)}>▲</button>
              <button aria-label="Send backward" title="Send to back" onClick={() => reorder(d.id, -1)}>▼</button>
              <button aria-label="Delete" title={locked ? "Unlock to delete" : "Delete"} className="scale-75" disabled={locked} onClick={() => remove(d.id)} style={{ color: locked ? "var(--text-dim)" : "var(--accent-red)" }}><Icon.trash /></button>
            </li>
          );
        })}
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
