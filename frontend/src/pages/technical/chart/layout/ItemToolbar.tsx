// The small toolbar shown beside a drawing or an indicator the user picked on the chart (click or right-click):
// settings, hide, lock, alert, delete. Fixed to the window next to the point that was clicked.
import { createPortal } from "react-dom";
import { Icon } from "../shell/icons";

export interface ItemAction { label: string; icon?: () => JSX.Element; text?: string; onClick: () => void; danger?: boolean; disabled?: boolean }

export function ItemToolbar({ anchor, x, y, title, actions, onClose }: {
  anchor: HTMLElement | null; x: number; y: number; title: string; actions: ItemAction[]; onClose: () => void;
}) {
  if (!anchor) return null;
  const r = anchor.getBoundingClientRect();
  const left = Math.min(window.innerWidth - 320, r.left + x + 14), top = Math.max(8, r.top + y - 46);
  return createPortal(
    <div role="toolbar" aria-label={`${title} toolbar`} className="fixed z-[75] flex items-center gap-0.5 rounded-lg px-1.5 py-1 shadow-xl text-xs"
         style={{ left, top, background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" }}
         onPointerDown={(e) => e.stopPropagation()}>
      <span className="px-1.5 max-w-[10rem] truncate" style={{ color: "var(--text-secondary)" }}>{title}</span>
      {actions.map((a) => (
        <button key={a.label} aria-label={a.label} title={a.label} disabled={a.disabled} onClick={a.onClick}
                className="p-1 rounded disabled:opacity-40 hover:bg-[rgba(var(--accent-gold-rgb),0.12)]" style={{ color: a.danger ? "var(--accent-red)" : undefined }}>
          {a.icon ? <a.icon /> : a.text}
        </button>
      ))}
      <button aria-label="Close toolbar" title="Close" onClick={onClose} className="p-1 rounded" style={{ color: "var(--text-dim)" }}><Icon.close /></button>
    </div>, document.body);
}
