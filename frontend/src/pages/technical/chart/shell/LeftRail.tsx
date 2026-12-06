// The left tool rail (W1, W3): pointer modes, the drawing tools in groups from the registry (tools.ts), each group's
// fly-out with its tools and shortcuts (the group button repeats the tool used last), then Measure, Zoom in / out,
// Magnet, Stay in drawing mode, Lock, Hide and Remove.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { DEFAULT_PREFS, type DrawPrefs, type PointerMode } from "../drawings/useDrawings";
import { GROUP_ORDER, toolsIn } from "../drawings/tools";
import { Icon } from "./icons";
import { box } from "./Menus";

const GROUP_ICON: Record<string, () => JSX.Element> = {
  lines: Icon.trend, channels: Icon.channel, fib: Icon.fib, shapes: Icon.shapes, brushes: Icon.brush, arrows: Icon.arrow,
  text: Icon.text, content: Icon.image, measure: Icon.measure, emoji: Icon.smile,
  pitchforks: Icon.pitchfork, gann: Icon.gann, patterns: Icon.patterns, elliott: Icon.elliott, cycles: Icon.cycles, forecast: Icon.forecast, volume: Icon.volume,
};
const MODES: { id: PointerMode; label: string; icon: () => JSX.Element }[] = [
  { id: "cross", label: "Cross", icon: Icon.cross }, { id: "dot", label: "Dot", icon: Icon.dot }, { id: "arrow", label: "Arrow", icon: Icon.pointer },
  { id: "demo", label: "Demonstration", icon: Icon.demo }, { id: "eraser", label: "Eraser", icon: Icon.eraser },
];
/** Every tool in the registry, in rail order (the quick search and the shortcuts use this). */
export const RAIL_TOOLS = GROUP_ORDER.flatMap((g) => toolsIn(g.id).map((t) => ({ id: t.kind, label: t.label, key: t.key, group: g.label })));
export type RemoveWhat = "drawings" | "indicators" | "all";

const btn = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: on ? "rgba(var(--accent-gold-rgb),0.15)" : undefined });
const sep = <div className="w-6 my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />;

function Item({ on, onClick, children, hint }: { on?: boolean; onClick: () => void; children: React.ReactNode; hint?: string }) {
  return (
    <button role="menuitem" onClick={onClick} className="w-full flex items-center justify-between gap-3 px-3 py-1.5 rounded text-left" style={btn(!!on)}>
      <span className="flex items-center gap-2">{children}</span>{hint && <span className="text-xs" style={{ color: "var(--text-dim)" }}>{hint}</span>}
    </button>
  );
}

export function LeftRail({ tool, setTool, prefs, setPrefs, onRemove, onZoomOut, count }: {
  tool: string | null; setTool: (t: string | null) => void; prefs: DrawPrefs; setPrefs: (p: DrawPrefs) => void;
  onRemove: (what: RemoveWhat) => void; onZoomOut: () => void; count: number;
}) {
  const [open, setOpenState] = useState<string | null>(null);
  const [at, setAt] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  // menus are fixed to the window beside their button, so the rail can scroll without clipping them
  const setOpen = (id: string | null, el?: HTMLElement | null) => {
    if (id && el) { const r = el.closest("[data-rail-item]")?.getBoundingClientRect() ?? el.getBoundingClientRect(); setAt({ x: r.right + 6, y: Math.min(r.top, window.innerHeight - 320) }); }
    setOpenState(id);
  };
  const [lastUsed, setLastUsed] = useState<Record<string, string>>({});
  const ref = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node) && !menuRef.current?.contains(e.target as Node)) setOpenState(null); };
    // pointerdown in the capture phase: drawing on the chart cancels the mouse events that would follow
    window.addEventListener("pointerdown", out, true);
    return () => window.removeEventListener("pointerdown", out, true);
  }, [open]);
  const set = (p: Partial<DrawPrefs>) => setPrefs({ ...prefs, ...p });
  const pick = (g: string, t: string) => { setLastUsed((m) => ({ ...m, [g]: t })); setTool(tool === t ? null : t); setOpen(null); };
  const mode = MODES.find((m) => m.id === prefs.mode) ?? MODES[0];
  const more = (id: string, label: string) => (
    <button aria-label={`${label}: more`} title={`${label}: more`} onClick={(e) => setOpen(open === id ? null : id, e.currentTarget)} className="absolute -right-1.5 z-10 text-[10px] leading-none" style={{ color: "var(--text-dim)" }}>›</button>
  );
  // in a portal on the body: above every chart overlay, whatever their stacking
  const fly = (id: string, label: string, body: React.ReactNode) => open === id && createPortal(
    <div ref={menuRef} role="menu" aria-label={label} className="fixed z-[70] w-72 max-h-[70vh] overflow-auto rounded-lg p-1 shadow-xl text-sm" style={{ ...box, left: at.x, top: at.y }}>
      <p className="eyebrow px-3 pt-1 pb-1">{label}</p>{body}
    </div>, document.body,
  );
  return (
    <nav ref={ref} role="toolbar" aria-label="Drawing tools" className="relative z-20 flex flex-col items-center gap-0.5 py-2 pl-1 pr-2 shrink-0 overflow-y-auto overflow-x-hidden" style={{ borderRight: "1px solid var(--border-subtle)" }}>
      {/* pointer modes */}
      <div data-rail-item className="relative flex items-center">
        <button title={`${mode.label} (pointer)`} aria-label={mode.label} onClick={() => setTool(null)} className="p-1.5 rounded" style={btn(tool === null)}><mode.icon /></button>
        {more("mode", "Pointer")}
        {fly("mode", "Pointer", MODES.map((m) => <Item key={m.id} on={prefs.mode === m.id} onClick={() => { set({ mode: m.id }); setTool(null); setOpen(null); }}><m.icon />{m.label}</Item>))}
      </div>
      {sep}
      {GROUP_ORDER.filter((g) => g.id !== "measure").map((g) => {
        const tools = toolsIn(g.id);
        if (!tools.length) return null;
        const current = lastUsed[g.id] ?? tools[0].kind;
        const cur = tools.find((t) => t.kind === current) ?? tools[0];
        const GIcon = GROUP_ICON[g.id] ?? Icon.trend;
        return (
          <div key={g.id} data-rail-item className="relative flex items-center">
            <button title={`${cur.label} (${g.label})`} aria-label={cur.label} onClick={() => pick(g.id, cur.kind)} className="p-1.5 rounded" style={btn(tools.some((t) => t.kind === tool))}><GIcon /></button>
            {tools.length > 1 && more(g.id, g.label)}
            {fly(g.id, g.label, tools.map((t) => <Item key={t.kind} on={t.kind === tool} onClick={() => pick(g.id, t.kind)} hint={t.key}>{t.label}</Item>))}
          </div>
        );
      })}
      {sep}
      {/* measure, zoom */}
      <div data-rail-item className="relative flex items-center">
        <button title="Measure: price, %, bars, sessions (or Shift-drag)" aria-label="Measure" onClick={() => pick("measure", lastUsed.measure ?? "measure")} className="p-1.5 rounded"
                style={btn(toolsIn("measure").some((t) => t.kind === tool))}><Icon.measure /></button>
        {more("measure", "Measurers")}
        {fly("measure", "Measurers", toolsIn("measure").map((t) => <Item key={t.kind} on={t.kind === tool} onClick={() => pick("measure", t.kind)}>{t.label}</Item>))}
      </div>
      <button title="Zoom in: drag a box over the candles" aria-label="Zoom in" onClick={() => setTool(tool === "zoom" ? null : "zoom")} className="p-1.5 rounded" style={btn(tool === "zoom")}><Icon.zoomIn /></button>
      <button title="Zoom out" aria-label="Zoom out" onClick={onZoomOut} className="p-1.5 rounded" style={btn(false)}><Icon.zoomOut /></button>
      {sep}
      {/* magnet */}
      <div data-rail-item className="relative flex items-center">
        <button title={`Magnet: ${prefs.magnet}`} aria-label="Magnet" aria-pressed={prefs.magnet !== "off"} onClick={() => set({ magnet: prefs.magnet === "off" ? "weak" : "off" })} className="p-1.5 rounded" style={btn(prefs.magnet !== "off")}><Icon.magnet /></button>
        {more("magnet", "Magnet")}
        {fly("magnet", "Magnet", <>
          <Item on={prefs.magnet === "off"} onClick={() => set({ magnet: "off" })}>Off</Item>
          <Item on={prefs.magnet === "weak"} onClick={() => set({ magnet: "weak" })}>Weak magnet (near open, high, low, close)</Item>
          <Item on={prefs.magnet === "strong"} onClick={() => set({ magnet: "strong" })}>Strong magnet (always the nearest)</Item>
          <Item on={prefs.snapIndicators} onClick={() => set({ snapIndicators: !prefs.snapIndicators })}>Snap to indicators</Item>
        </>)}
      </div>
      <button title="Stay in drawing mode" aria-label="Stay in drawing mode" aria-pressed={prefs.stay} onClick={() => set({ stay: !prefs.stay })} className="p-1.5 rounded" style={btn(prefs.stay)}><Icon.stay /></button>
      {/* lock */}
      <div data-rail-item className="relative flex items-center">
        <button title="Lock all drawings" aria-label="Lock all drawings" aria-pressed={prefs.lockAll} onClick={() => set({ lockAll: !prefs.lockAll })} className="p-1.5 rounded" style={btn(prefs.lockAll)}>{prefs.lockAll ? <Icon.lock /> : <Icon.unlock />}</button>
        {more("lock", "Lock")}
        {fly("lock", "Lock", <>
          <Item on={prefs.lockAll} onClick={() => set({ lockAll: !prefs.lockAll })}>Lock drawings</Item>
          <Item on={prefs.lockIndicators} onClick={() => set({ lockIndicators: !prefs.lockIndicators })}>Lock indicators</Item>
          <Item on={prefs.lockAll && prefs.lockIndicators} onClick={() => { const v = !(prefs.lockAll && prefs.lockIndicators); set({ lockAll: v, lockIndicators: v }); }}>Lock all</Item>
        </>)}
      </div>
      {/* hide */}
      <div data-rail-item className="relative flex items-center">
        <button title="Hide all drawings" aria-label="Hide all drawings" aria-pressed={prefs.hideDrawings} onClick={() => set({ hideDrawings: !prefs.hideDrawings })} className="p-1.5 rounded" style={btn(prefs.hideDrawings)}>{prefs.hideDrawings ? <Icon.eyeOff /> : <Icon.eye />}</button>
        {more("hide", "Hide")}
        {fly("hide", "Hide", <>
          <Item on={prefs.hideDrawings} onClick={() => set({ hideDrawings: !prefs.hideDrawings })}>Hide drawings</Item>
          <Item on={prefs.hideIndicators} onClick={() => set({ hideIndicators: !prefs.hideIndicators })}>Hide indicators</Item>
          <Item on={prefs.hidePositions} onClick={() => set({ hidePositions: !prefs.hidePositions })}>Hide positions (long / short drawings)</Item>
          <Item on={prefs.hideDrawings && prefs.hideIndicators} onClick={() => { const v = !(prefs.hideDrawings && prefs.hideIndicators); set({ hideDrawings: v, hideIndicators: v }); }}>Hide all</Item>
        </>)}
      </div>
      {/* remove */}
      <div data-rail-item className="relative flex items-center">
        <button title={`Remove ${count} drawing${count === 1 ? "" : "s"}`} aria-label="Remove drawings" onClick={(e) => setOpen(open === "remove" ? null : "remove", e.currentTarget)} className="p-1.5 rounded" style={btn(false)}><Icon.trash /></button>
        {fly("remove", "Remove", <>
          <Item onClick={() => { onRemove("drawings"); setOpen(null); }}>Remove {count} drawing{count === 1 ? "" : "s"}</Item>
          <Item onClick={() => { onRemove("indicators"); setOpen(null); }}>Remove indicators</Item>
          <Item onClick={() => { onRemove("all"); setOpen(null); }}>Remove drawings and indicators</Item>
          <Item on={prefs.removeLocked} onClick={() => set({ removeLocked: !prefs.removeLocked })}>Always remove locked drawings too</Item>
        </>)}
      </div>
    </nav>
  );
}
export { DEFAULT_PREFS };
