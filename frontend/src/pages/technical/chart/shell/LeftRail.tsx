// The drawing toolbar (Daylight look, TradingView's order; 23 Dec 2026): the pointer, seven tool groups, the ruler and
// zoom; magnet, stay in drawing mode, lock all, hide all; remove, and the star for the favourites bar. A click picks the
// group's tool used last; the small arrow on the button, a right-click or a long press opens its list. Each tool in a list
// has a star that puts it on the favourites bar.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { DEFAULT_PREFS, type DrawPrefs, type PointerMode } from "../drawings/useDrawings";
import { Glyph } from "../drawings/glyphs";
import { GROUP_ORDER, TOOLS, toolsIn } from "../drawings/tools";
import { toggleFavorite, type DrawStore } from "../drawings/workflow";
import { Icon } from "./icons";
import { ToolIcon } from "../../../../daylight/icons";

const MODES: { id: PointerMode; label: string }[] = [
  { id: "cross", label: "Cross" }, { id: "dot", label: "Dot" }, { id: "arrow", label: "Arrow" }, { id: "demo", label: "Demonstration" }, { id: "eraser", label: "Eraser" },
];
/** Every tool in the registry, in toolbar order (the quick search and the shortcuts use this). */
export const RAIL_TOOLS = GROUP_ORDER.flatMap((g) => toolsIn(g.id).map((t) => ({ id: t.kind, label: t.label, key: t.key, group: g.label })));
export type RemoveWhat = "drawings" | "indicators" | "all";

/** The buttons with tools behind them, and the registry groups each one holds (TradingView's arrangement). */
export const BAR: { id: string; label: string; groups: string[] }[] = [
  { id: "lines", label: "Trend line tools", groups: ["lines", "channels", "pitchforks"] }, { id: "fib", label: "Gann and Fibonacci tools", groups: ["fib", "gann"] },
  { id: "shapes", label: "Geometric shapes", groups: ["brushes", "arrows", "shapes"] }, { id: "text", label: "Annotation tools", groups: ["text", "content"] },
  { id: "patterns", label: "Patterns", groups: ["patterns", "elliott", "cycles"] }, { id: "forecast", label: "Prediction and measurement tools", groups: ["forecast", "volume", "measure"] },
  { id: "emoji", label: "Icons", groups: ["emoji"] },
];
const groupLabel = (id: string) => GROUP_ORDER.find((g) => g.id === id)?.label ?? id;
const LONG_PRESS_MS = 500, LAST_KEY = "chart_last_tools_v1";
const HIDE: [keyof DrawPrefs, string][] = [["hideDrawings", "Hide drawings"], ["hideIndicators", "Hide indicators"], ["hidePositions", "Hide positions (long / short drawings)"]];

export function LeftRail({ tool, setTool, prefs, setPrefs, onRemove, onZoomOut, count, store, setStore }: {
  tool: string | null; setTool: (t: string | null) => void; prefs: DrawPrefs; setPrefs: (p: DrawPrefs) => void;
  onRemove: (what: RemoveWhat) => void; onZoomOut: () => void; count: number; store: DrawStore; setStore: (s: DrawStore) => void;
}) {
  const [open, setOpenState] = useState<string | null>(null);
  const [at, setAt] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [lastUsed, setLastUsed] = useState<Record<string, string>>(() => { try { return JSON.parse(localStorage.getItem(LAST_KEY) ?? "{}"); } catch { return {}; } });
  const ref = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const press = useRef<{ timer: number; fired: boolean } | null>(null);
  // a list that would run off the bottom of the window is moved up (it scrolls when taller than the window)
  useLayoutEffect(() => { const m = menuRef.current; if (!m) return; const over = m.getBoundingClientRect().bottom - (window.innerHeight - 8); if (over > 0) setAt((c) => ({ ...c, y: Math.max(8, c.y - over) })); }, [open]);
  // menus are fixed to the window beside their button, so the chart's overlays never clip them
  const setOpen = (id: string | null, el?: HTMLElement | null) => {
    if (id && el) { const r = el.getBoundingClientRect(); setAt({ x: r.right + 8, y: Math.max(8, Math.min(r.top, window.innerHeight - Math.min(560, window.innerHeight * 0.72) - 8)) }); }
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
  // a tool picked anywhere (menu, shortcut, search, favourites) becomes its button's tool
  useEffect(() => {
    const b = tool && TOOLS[tool] ? BAR.find((x) => x.groups.includes(TOOLS[tool].group)) : undefined;
    if (!b || !tool) return;
    setLastUsed((m) => { if (m[b.id] === tool) return m; const n = { ...m, [b.id]: tool }; localStorage.setItem(LAST_KEY, JSON.stringify(n)); return n; });
  }, [tool]);
  const pick = (t: string) => { setTool(tool === t ? null : t); setOpenState(null); };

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

  const item = (key: string, label: React.ReactNode, onClick: () => void, on?: boolean, hint?: string) => (
    <button key={key} role="menuitemcheckbox" aria-checked={!!on} aria-pressed={!!on} onClick={onClick}><span>{label}</span>{hint && <span className="key">{hint}</span>}</button>
  );
  const toolItem = (kind: string) => {
    const t = TOOLS[kind], fav = store.favorites.includes(kind);
    return (
      <div key={kind} className="row">
        <button role="menuitemcheckbox" aria-checked={kind === tool} aria-pressed={kind === tool} onClick={() => pick(kind)}><span style={{ display: "flex", alignItems: "center", gap: 10 }}><Glyph kind={kind} group={t.group} />{t.label}</span>{t.key && <span className="key">{t.key}</span>}</button>
        <button className="star" aria-label={fav ? `Remove ${t.label} from favourites` : `Add ${t.label} to favourites`} aria-pressed={fav} title={fav ? "Remove from favourites" : "Add to favourites"} onClick={() => setStore(toggleFavorite(store, kind))}>{fav ? "★" : "☆"}</button>
      </div>
    );
  };
  const MENUS: Record<string, { label: string; body: React.ReactNode }> = {
    pointer: { label: "Pointer", body: MODES.map((m) => item(m.id, m.label, () => { set({ mode: m.id }); setTool(null); setOpenState(null); }, prefs.mode === m.id)) },
    ...Object.fromEntries(BAR.map((b) => [b.id, { label: b.label, body: b.groups.map((g) => <div key={g}>{b.groups.length > 1 && <p className="h">{groupLabel(g)}</p>}{toolsIn(g).map((t) => toolItem(t.kind))}</div>) }])),
    zoom: { label: "Zoom", body: <>{item("in", "Zoom in: drag a box over the candles", () => { setTool(tool === "zoom" ? null : "zoom"); setOpenState(null); }, tool === "zoom")}{item("out", "Zoom out", () => { onZoomOut(); setOpenState(null); })}</> },
    magnet: { label: "Magnet", body: <>
      {item("off", "Off", () => set({ magnet: "off" }), prefs.magnet === "off")}
      {item("weak", "Weak magnet (near open, high, low, close)", () => set({ magnet: "weak" }), prefs.magnet === "weak")}
      {item("strong", "Strong magnet (always the nearest)", () => set({ magnet: "strong" }), prefs.magnet === "strong")}
      {item("ind", "Snap to indicators", () => set({ snapIndicators: !prefs.snapIndicators }), prefs.snapIndicators)}</> },
    lock: { label: "Lock", body: <>
      {item("d", "Lock drawings", () => set({ lockAll: !prefs.lockAll }), prefs.lockAll)}
      {item("i", "Lock indicators", () => set({ lockIndicators: !prefs.lockIndicators }), prefs.lockIndicators)}
      {item("a", "Lock all", () => { const v = !(prefs.lockAll && prefs.lockIndicators); set({ lockAll: v, lockIndicators: v }); }, prefs.lockAll && prefs.lockIndicators)}</> },
    hide: { label: "Hide", body: <>
      {HIDE.map(([k, l]) => item(k, l, () => set({ [k]: !prefs[k] }), !!prefs[k]))}
      {item("all", "Hide all", () => { const v = !HIDE.every(([k]) => prefs[k]); set({ hideDrawings: v, hideIndicators: v, hidePositions: v }); }, HIDE.every(([k]) => prefs[k]))}</> },
    remove: { label: "Remove", body: <>
      {item("d", `Remove ${count} drawing${count === 1 ? "" : "s"}`, () => { onRemove("drawings"); setOpenState(null); })}
      {item("i", "Remove indicators", () => { onRemove("indicators"); setOpenState(null); })}
      {item("a", "Remove drawings and indicators", () => { onRemove("all"); setOpenState(null); })}
      {item("l", "Always remove locked drawings too", () => set({ removeLocked: !prefs.removeLocked }), prefs.removeLocked)}</> },
  };
  const menu = open && MENUS[open] && createPortal(
    <div ref={menuRef} role="menu" aria-label={MENUS[open].label} className="dl-flyout" style={{ left: at.x, top: at.y }}>
      <p className="h">{MENUS[open].label}</p>{MENUS[open].body}
    </div>, document.body,
  );
  const button = (id: string, label: string, title: string, on: boolean, run: (el: HTMLElement) => void, icon: React.ReactNode, menuFor = id) => (
    <span key={id} className="dl-tool">
      <button className="dl-ic" aria-pressed={on} title={title} aria-label={label} {...menuProps(menuFor)} onClick={(e) => { if (clicked()) run(e.currentTarget); }}>{icon}</button>
      <button className="caret" aria-label={`${MENUS[menuFor].label}: open the list`} title={MENUS[menuFor].label} aria-expanded={open === menuFor} onClick={(e) => setOpen(open === menuFor ? null : menuFor, e.currentTarget.parentElement)}>
        <svg width="5" height="8" viewBox="0 0 5 8" fill="none" stroke="currentColor" strokeWidth="1.3"><path d="m1 1 3 3-3 3" /></svg></button>
    </span>
  );
  const mode = MODES.find((m) => m.id === prefs.mode) ?? MODES[0], anyHidden = HIDE.some(([k]) => prefs[k]);
  const MODE_ICON = { cross: <ToolIcon.cross />, dot: <Icon.dot />, arrow: <Icon.pointer />, demo: <Icon.demo />, eraser: <Icon.eraser /> };
  return (
    <div ref={ref} role="toolbar" aria-label="Drawing tools" aria-orientation="vertical" className="dl-draw">
      {button("pointer", mode.label, `${mode.label} (pointer)`, tool === null, () => setTool(null), MODE_ICON[prefs.mode] ?? MODE_ICON.cross)}
      {BAR.map((b) => {
        const kinds = b.groups.flatMap((g) => toolsIn(g));
        const cur = kinds.find((t) => t.kind === lastUsed[b.id]) ?? kinds[0];
        return button(b.id, cur.label, `${cur.label}${cur.key ? ` (${cur.key})` : ""}`, kinds.some((t) => t.kind === tool), () => pick(cur.kind), <Glyph kind={cur.kind} group={cur.group} size={20} />);
      })}
      <hr />
      <button className="dl-ic" aria-pressed={tool === "ruler"} aria-label="Measure" title="Measure: click twice, click again to clear (or Shift-click the chart). Nothing is saved" onClick={() => pick("ruler")}><ToolIcon.measure /></button>
      {button("zoom", "Zoom in", "Zoom in: drag a box over the candles", tool === "zoom", () => pick("zoom"), <Icon.zoomIn />)}
      <hr />
      {button("magnet", "Magnet", `Magnet: ${prefs.magnet}`, prefs.magnet !== "off", () => set({ magnet: prefs.magnet === "off" ? "weak" : "off" }), <ToolIcon.magnet />)}
      <button className="dl-ic" aria-pressed={prefs.stay} aria-label="Stay in drawing mode" title="Stay in drawing mode: keep the tool after each drawing" onClick={() => set({ stay: !prefs.stay })}><Icon.stay /></button>
      {button("lock", "Lock all drawings", prefs.lockAll ? "Unlock all drawings" : "Lock all drawings", prefs.lockAll, () => set({ lockAll: !prefs.lockAll }), prefs.lockAll ? <Icon.lock /> : <Icon.unlock />)}
      {button("hide", "Hide all drawings", anyHidden ? "Show everything" : "Hide all drawings", anyHidden, () => set(anyHidden ? { hideDrawings: false, hideIndicators: false, hidePositions: false } : { hideDrawings: true }), anyHidden ? <Icon.eyeOff /> : <Icon.eye />)}
      <hr />
      {button("remove", "Remove drawings", `Remove ${count} drawing${count === 1 ? "" : "s"}`, false, (el) => setOpen(open === "remove" ? null : "remove", el), <ToolIcon.trash />)}
      {store.favorites.length > 0 && <button className="dl-ic" aria-pressed={store.favBar} aria-label="Favourites bar" title={store.favBar ? "Hide the favourites bar" : "Show the favourites bar"} onClick={() => setStore({ ...store, favBar: !store.favBar })}><span style={{ fontSize: 17, lineHeight: 1 }}>{store.favBar ? "★" : "☆"}</span></button>}
      {menu}
    </div>
  );
}
export { DEFAULT_PREFS };
