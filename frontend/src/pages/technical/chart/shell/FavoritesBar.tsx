// The favourites bar (TradingView): the starred tools on a small bar over the chart, dragged by its handle.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Glyph } from "../drawings/glyphs";
import { TOOLS } from "../drawings/tools";
import type { DrawStore } from "../drawings/workflow";

const KEY = "chart_favbar_pos_v1";

export function FavoritesBar({ store, tool, setTool }: { store: DrawStore; tool: string | null; setTool: (t: string | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ x: number; y: number } | null>(() => { try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; } });
  // kept inside the chart when it was left near an edge of a larger window
  const [, setSize] = useState(0);
  useEffect(() => { const f = () => setSize((n) => n + 1); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);
  useLayoutEffect(() => {
    const el = ref.current, box = el?.offsetParent as HTMLElement | null;
    if (!el || !box || !pos) return;
    const x = Math.max(0, Math.min(pos.x, box.clientWidth - el.offsetWidth)), y = Math.max(0, Math.min(pos.y, box.clientHeight - el.offsetHeight));
    if (x !== pos.x || y !== pos.y) setPos({ x, y });
  });
  const kinds = store.favorites.filter((k) => TOOLS[k]);
  if (!store.favBar || !kinds.length) return null;
  const drag = (e: React.PointerEvent) => {
    const el = ref.current; if (!el) return;
    e.preventDefault();
    const sx = e.clientX - el.offsetLeft, sy = e.clientY - el.offsetTop;
    let last = { x: el.offsetLeft, y: el.offsetTop };
    const move = (ev: PointerEvent) => { last = { x: ev.clientX - sx, y: ev.clientY - sy }; setPos(last); };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); localStorage.setItem(KEY, JSON.stringify(last)); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  return (
    <div ref={ref} role="toolbar" aria-label="Favourite tools" className="dl-quick fav" style={pos ? { left: pos.x, top: pos.y } : { left: 76, bottom: 170 }}>
      <span className="grip" title="Drag to move this bar" onPointerDown={drag}><i /><i /><i /><i /><i /><i /></span>
      {kinds.map((k) => <button key={k} aria-label={TOOLS[k].label} title={`${TOOLS[k].label}${TOOLS[k].key ? ` (${TOOLS[k].key})` : ""}`} aria-pressed={tool === k} onClick={() => setTool(tool === k ? null : k)}><Glyph kind={k} group={TOOLS[k].group} /></button>)}
    </div>
  );
}
