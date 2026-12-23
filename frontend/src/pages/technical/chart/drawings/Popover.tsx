// A small panel hung from a button in the drawing menus. Fixed to the window, closes on Escape or a press outside.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

export function Popover({ anchor, onClose, children, label, width, role = "dialog" }: { anchor: HTMLElement | null; onClose: () => void; children: React.ReactNode; label: string; width?: number; role?: "dialog" | "menu" | "listbox" }) {
  const ref = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<{ left: number; top: number } | null>(null);
  useLayoutEffect(() => {
    if (!anchor || !ref.current) return;
    const a = anchor.getBoundingClientRect(), b = ref.current.getBoundingClientRect();
    const below = a.bottom + 6 + b.height <= window.innerHeight - 8;
    setAt({ left: Math.max(8, Math.min(a.left, window.innerWidth - b.width - 8)), top: below ? a.bottom + 6 : Math.max(8, a.top - b.height - 6) });
  }, [anchor]);
  useEffect(() => {
    const out = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node) && !anchor?.contains(e.target as Node)) onClose(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    window.addEventListener("pointerdown", out, true); window.addEventListener("keydown", key, true);
    return () => { window.removeEventListener("pointerdown", out, true); window.removeEventListener("keydown", key, true); };
  }, [anchor, onClose]);
  return createPortal(
    <div ref={ref} role={role} aria-label={label} className="dl-pop" style={{ left: at?.left ?? 0, top: at?.top ?? 0, visibility: at ? "visible" : "hidden", width }} onPointerDown={(e) => e.stopPropagation()}>{children}</div>, document.body);
}
