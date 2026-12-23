// The chart's right-click menu (on an empty part of the chart): reset the view, copy the price under the pointer,
// add an alert at it, open the object tree or data window, remove all drawings or indicators, settings. No order items:
// the app never places orders.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Icon } from "../shell/icons";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export function ChartMenu({ anchor, at, symbol, drawings, indicators, onClose, onReset, onAlert, onObjects, onData, onRemoveDrawings, onRemoveIndicators, onSettings, onPaste, canPaste }: {
  anchor: HTMLElement | null; at: { x: number; y: number; price: number | null }; symbol: string; drawings: number; indicators: number;
  onClose: () => void; onReset: () => void; onAlert: (price: number) => void; onObjects: () => void; onData: () => void;
  onRemoveDrawings: () => void; onRemoveIndicators: () => void; onSettings: () => void; onPaste?: () => void; canPaste?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    const out = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node)) onClose(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("pointerdown", out, true); window.addEventListener("keydown", key);
    return () => { window.removeEventListener("pointerdown", out, true); window.removeEventListener("keydown", key); };
  }, [onClose]);
  if (!anchor) return null;
  const r = anchor.getBoundingClientRect();
  const left = Math.min(window.innerWidth - 300, r.left + at.x + 4), top = Math.min(window.innerHeight - 380, r.top + at.y + 4);
  const p = at.price, sym = symbol.replace(/^IDX:/, "");
  const item = (label: string, run: () => void, opts: { icon?: () => JSX.Element; keys?: string; disabled?: boolean; keep?: boolean } = {}) => (
    <button role="menuitem" disabled={opts.disabled} onClick={() => { run(); if (!opts.keep) onClose(); }}
            className="w-full flex items-center gap-3 px-3 py-1.5 rounded text-left disabled:opacity-40 hover:bg-[rgba(var(--accent-gold-rgb),0.1)]">
      <span className="w-5 flex justify-center">{opts.icon ? <opts.icon /> : null}</span>
      <span className="flex-1">{label}</span>{opts.keys && <span className="text-xs" style={{ color: "var(--text-dim)" }}>{opts.keys}</span>}
    </button>
  );
  const sep = <div className="my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />;
  return createPortal(
    <div ref={ref} role="menu" aria-label="Chart menu" className="fixed z-[80] w-72 rounded-lg p-1 shadow-2xl text-sm" style={{ ...box, left, top }}>
      {item("Reset chart view", onReset, { icon: Icon.undo, keys: "⌥R" })}
      {sep}
      {onPaste && item("Paste drawing", onPaste, { keys: "⌘V", disabled: !canPaste })}
      {p !== null && item(copied ? "Copied" : `Copy price ${p.toLocaleString("en-IN")}`, () => { void navigator.clipboard?.writeText(String(p)); setCopied(true); setTimeout(onClose, 500); }, { keep: true })}
      {p !== null && item(`Add alert on ${sym} at ${p.toLocaleString("en-IN")}…`, () => onAlert(p), { icon: Icon.alert, keys: "⌥A" })}
      {sep}
      {item("Object tree", onObjects, { icon: Icon.tree })}
      {item("Data window", onData, { icon: Icon.dataWindow })}
      {sep}
      {item(`Remove ${drawings} drawing${drawings === 1 ? "" : "s"}`, onRemoveDrawings, { icon: Icon.trash, disabled: !drawings })}
      {item(`Remove ${indicators} indicator${indicators === 1 ? "" : "s"}`, onRemoveIndicators, { icon: Icon.trash, disabled: !indicators })}
      {sep}
      {item("Settings…", onSettings, { icon: Icon.settings })}
    </div>, document.body);
}
