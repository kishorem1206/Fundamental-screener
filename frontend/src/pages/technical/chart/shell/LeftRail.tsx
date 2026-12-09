// The drawing bar (Daylight, 8 Dec 2026; before it, the W1/W3 rail down the chart's left edge). Twelve buttons float over
// the chart: the pointer, the eight most used tool groups, Measure, Magnet and Remove. A click picks the group's tool used
// last (the pointer, magnet and remove act as before). A right-click or a long press on any button opens its menu: that
// group's tools with their shortcuts, then every other tool and option (the other tool groups, zoom in and out, stay
// in drawing mode, lock, hide, pointer modes), so nothing the old rail offered is out of reach.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { DEFAULT_PREFS, type DrawPrefs, type PointerMode } from "../drawings/useDrawings";
import { GROUP_ORDER, toolsIn } from "../drawings/tools";
import { ToolIcon } from "../../../../daylight/icons";

const MODES: { id: PointerMode; label: string }[] = [
  { id: "cross", label: "Cross" }, { id: "dot", label: "Dot" }, { id: "arrow", label: "Arrow" }, { id: "demo", label: "Demonstration" }, { id: "eraser", label: "Eraser" },
];
/** Every tool in the registry, in rail order (the quick search and the shortcuts use this). */
export const RAIL_TOOLS = GROUP_ORDER.flatMap((g) => toolsIn(g.id).map((t) => ({ id: t.kind, label: t.label, key: t.key, group: g.label })));
export type RemoveWhat = "drawings" | "indicators" | "all";

/** The groups with a button of their own, in the picture's order. */
const BAR: { id: string; icon: () => JSX.Element }[] = [
  { id: "lines", icon: ToolIcon.trend }, { id: "channels", icon: ToolIcon.channel }, { id: "fib", icon: ToolIcon.fib }, { id: "shapes", icon: ToolIcon.shapes },
  { id: "brushes", icon: ToolIcon.brush }, { id: "arrows", icon: ToolIcon.arrow }, { id: "text", icon: ToolIcon.text }, { id: "patterns", icon: ToolIcon.patterns },
];
const OTHER_GROUPS = GROUP_ORDER.filter((g) => !BAR.some((b) => b.id === g.id) && g.id !== "measure");
const groupLabel = (id: string) => GROUP_ORDER.find((g) => g.id === id)?.label ?? id;
const LONG_PRESS_MS = 500;

export function LeftRail({ tool, setTool, prefs, setPrefs, onRemove, onZoomOut, count }: {
  tool: string | null; setTool: (t: string | null) => void; prefs: DrawPrefs; setPrefs: (p: DrawPrefs) => void;
  onRemove: (what: RemoveWhat) => void; onZoomOut: () => void; count: number;
}) {
  const [open, setOpenState] = useState<string | null>(null);
  const [at, setAt] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [lastUsed, setLastUsed] = useState<Record<string, string>>({});
  const ref = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const press = useRef<{ timer: number; fired: boolean } | null>(null);
  // menus are fixed to the window beside their button, so the chart's overlays never clip them
  const setOpen = (id: string | null, el?: HTMLElement | null) => {
    if (id && el) { const r = el.getBoundingClientRect(); setAt({ x: r.right + 8, y: Math.max(8, Math.min(r.top, window.innerHeight - 420)) }); }
    setOpenState(id);
  };
  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node) && !menuRef.current?.contains(e.target as Node)) setOpenState(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpenState(null); };
    // pointerdown in the capture phase: drawing on the chart cancels the mouse events that would follow
    window.addEventListener("pointerdown", out, true); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("pointerdown", out, true); window.removeEventListener("keydown", esc); };
  }, [open]);
  const set = (p: Partial<DrawPrefs>) => setPrefs({ ...prefs, ...p });
  const pick = (g: string, t: string) => { setLastUsed((m) => ({ ...m, [g]: t })); setTool(tool === t ? null : t); setOpenState(null); };

  // right-click, or a press held for half a second, opens the button's menu (the click that ends a long press is ignored)
  const menuProps = (id: string) => ({
    onContextMenu: (e: React.MouseEvent<HTMLButtonElement>) => { e.preventDefault(); setOpen(open === id ? null : id, e.currentTarget); },
    onPointerDown: (e: React.PointerEvent<HTMLButtonElement>) => {
      if (e.button !== 0) return;
      const el = e.currentTarget;
      press.current = { fired: false, timer: window.setTimeout(() => { if (press.current) { press.current.fired = true; setOpen(id, el); } }, LONG_PRESS_MS) };
    },
    onPointerUp: () => { if (press.current) window.clearTimeout(press.current.timer); },
    onPointerLeave: () => { if (press.current) window.clearTimeout(press.current.timer); },
  });
  const clicked = () => { const fired = press.current?.fired; press.current = null; return !fired; };

  const Item = ({ on, onClick, children, hint }: { on?: boolean; onClick: () => void; children: React.ReactNode; hint?: string }) => (
    <button role="menuitemcheckbox" aria-checked={!!on} aria-pressed={!!on} onClick={onClick}><span>{children}</span>{hint && <span className="key">{hint}</span>}</button>
  );
  const groupItems = (g: string) => toolsIn(g).map((t) => <Item key={t.kind} on={t.kind === tool} onClick={() => pick(g, t.kind)} hint={t.key}>{t.label}</Item>);
  const moreTools = <>
    {OTHER_GROUPS.map((g) => toolsIn(g.id).length > 0 && <div key={g.id}><p className="h">{g.label}</p>{groupItems(g.id)}</div>)}
    <p className="h">View</p>
    <Item on={tool === "zoom"} onClick={() => { setTool(tool === "zoom" ? null : "zoom"); setOpenState(null); }}>Zoom in: drag a box over the candles</Item>
    <Item onClick={() => { onZoomOut(); setOpenState(null); }}>Zoom out</Item>
    <Item on={prefs.stay} onClick={() => set({ stay: !prefs.stay })}>Stay in drawing mode</Item>
    <p className="h">Lock</p>
    <Item on={prefs.lockAll} onClick={() => set({ lockAll: !prefs.lockAll })}>Lock drawings</Item>
    <Item on={prefs.lockIndicators} onClick={() => set({ lockIndicators: !prefs.lockIndicators })}>Lock indicators</Item>
    <Item on={prefs.lockAll && prefs.lockIndicators} onClick={() => { const v = !(prefs.lockAll && prefs.lockIndicators); set({ lockAll: v, lockIndicators: v }); }}>Lock all</Item>
    <p className="h">Hide</p>
    <Item on={prefs.hideDrawings} onClick={() => set({ hideDrawings: !prefs.hideDrawings })}>Hide drawings</Item>
    <Item on={prefs.hideIndicators} onClick={() => set({ hideIndicators: !prefs.hideIndicators })}>Hide indicators</Item>
    <Item on={prefs.hidePositions} onClick={() => set({ hidePositions: !prefs.hidePositions })}>Hide positions (long / short drawings)</Item>
    <Item on={prefs.hideDrawings && prefs.hideIndicators} onClick={() => { const v = !(prefs.hideDrawings && prefs.hideIndicators); set({ hideDrawings: v, hideIndicators: v }); }}>Hide all</Item>
  </>;
  const pointerItems = MODES.map((m) => <Item key={m.id} on={prefs.mode === m.id} onClick={() => { set({ mode: m.id }); setTool(null); setOpenState(null); }}>{m.label}</Item>);
  const magnetItems = <>
    <Item on={prefs.magnet === "off"} onClick={() => set({ magnet: "off" })}>Off</Item>
    <Item on={prefs.magnet === "weak"} onClick={() => set({ magnet: "weak" })}>Weak magnet (near open, high, low, close)</Item>
    <Item on={prefs.magnet === "strong"} onClick={() => set({ magnet: "strong" })}>Strong magnet (always the nearest)</Item>
    <Item on={prefs.snapIndicators} onClick={() => set({ snapIndicators: !prefs.snapIndicators })}>Snap to indicators</Item>
  </>;
  const removeItems = <>
    <Item onClick={() => { onRemove("drawings"); setOpenState(null); }}>Remove {count} drawing{count === 1 ? "" : "s"}</Item>
    <Item onClick={() => { onRemove("indicators"); setOpenState(null); }}>Remove indicators</Item>
    <Item onClick={() => { onRemove("all"); setOpenState(null); }}>Remove drawings and indicators</Item>
    <Item on={prefs.removeLocked} onClick={() => set({ removeLocked: !prefs.removeLocked })}>Always remove locked drawings too</Item>
  </>;
  const MENUS: Record<string, { label: string; body: React.ReactNode }> = {
    pointer: { label: "Pointer", body: pointerItems },
    ...Object.fromEntries(BAR.map((b) => [b.id, { label: groupLabel(b.id), body: groupItems(b.id) }])),
    measure: { label: "Measurers", body: groupItems("measure") },
    magnet: { label: "Magnet", body: magnetItems },
    remove: { label: "Remove", body: removeItems },
  };
  const menu = open && MENUS[open] && createPortal(
    <div ref={menuRef} role="menu" aria-label={MENUS[open].label} className="dl-flyout" style={{ left: at.x, top: at.y }}>
      <p className="h">{MENUS[open].label}</p>{MENUS[open].body}
      {open !== "remove" && <><p className="h" style={{ marginTop: 6 }}>More tools</p>{moreTools}</>}
    </div>, document.body,
  );

  const mode = MODES.find((m) => m.id === prefs.mode) ?? MODES[0];
  return (
    <div ref={ref} role="toolbar" aria-label="Drawing tools" aria-orientation="vertical" className="dl-draw">
      <button className="dl-ic" aria-pressed={tool === null} title={`${mode.label} (pointer) · right-click or hold for every tool`} aria-label={mode.label}
              {...menuProps("pointer")} onClick={() => { if (clicked()) setTool(null); }}><ToolIcon.cross /></button>
      {BAR.map((b) => {
        const tools = toolsIn(b.id);
        if (!tools.length) return null;
        const cur = tools.find((t) => t.kind === lastUsed[b.id]) ?? tools[0];
        return (
          <button key={b.id} className="dl-ic" aria-pressed={tools.some((t) => t.kind === tool)} title={`${cur.label} (${groupLabel(b.id)}) · right-click or hold for the rest`}
                  aria-label={cur.label} {...menuProps(b.id)} onClick={() => { if (clicked()) pick(b.id, cur.kind); }}><b.icon /></button>
        );
      })}
      <button className="dl-ic" aria-pressed={toolsIn("measure").some((t) => t.kind === tool)} title="Measure: price, %, bars, sessions (or Shift-drag) · right-click or hold for more"
              aria-label="Measure" {...menuProps("measure")} onClick={() => { if (clicked()) pick("measure", lastUsed.measure ?? "measure"); }}><ToolIcon.measure /></button>
      <button className="dl-ic" aria-pressed={prefs.magnet !== "off"} title={`Magnet: ${prefs.magnet} · right-click or hold for options`} aria-label="Magnet"
              {...menuProps("magnet")} onClick={() => { if (clicked()) set({ magnet: prefs.magnet === "off" ? "weak" : "off" }); }}><ToolIcon.magnet /></button>
      <button className="dl-ic" title={`Remove ${count} drawing${count === 1 ? "" : "s"}`} aria-label="Remove drawings" aria-haspopup="menu"
              {...menuProps("remove")} onClick={(e) => { if (clicked()) setOpen(open === "remove" ? null : "remove", e.currentTarget); }}><ToolIcon.trash /></button>
      {menu}
    </div>
  );
}
export { DEFAULT_PREFS };
