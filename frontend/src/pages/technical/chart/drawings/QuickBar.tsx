// The floating quick menu (TradingView): shown for the selected drawing, and before drawing for the tool just picked.
// Template, line colour, text colour, fill, width, style, settings, alert, lock, delete, and more (order, clone, copy,
// hide). It can be dragged by its handle and stays where it was put.
import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { uploadChartImage } from "../chartApi";
import { Icon } from "../shell/icons";
import { ColorGrid } from "./ColorPicker";
import { Popover } from "./Popover";
import { TemplateList, type TemplateActions } from "./Templates";
import { LEVEL_KINDS } from "./levels";
import { DEFAULT_COLOR, dashOf, sectionsFor, styleX, type LineStyle, type StyleX } from "./settings";
import { EMOJI, TOOLS, type Drawing } from "./tools";
import type { Order } from "./workflow";

export const ALERTABLE = new Set(["hline", "horizontal_ray", "trendline", "ray", "extended_line", "info_line", "trend_angle", "channel", "flat_channel", "disjoint_channel", "rect", "price_range"]);
const WIDTHS = [1, 2, 3, 4], SIZES = [10, 11, 12, 14, 16, 20, 24, 28, 32, 40];
const STYLES: [LineStyle, string][] = [["solid", "Line"], ["dashed", "Dashed line"], ["dotted", "Dotted line"]];
const POS_KEY = "chart_quickbar_pos_v1";
const mac = typeof navigator !== "undefined" && /Mac/.test(navigator.platform);
export const MOD = mac ? "⌘" : "Ctrl+";
type Open = "template" | "color" | "fill" | "text" | "width" | "style" | "size" | "emoji" | "more" | null;

function Btn({ open, toggle, shut, k, title, onClick, children, pressed, disabled, danger }: { open: Open; toggle: (k: Open) => (e: React.MouseEvent<HTMLButtonElement>) => void; shut: () => void;
  k?: Open; title: string; onClick?: () => void; children: React.ReactNode; pressed?: boolean; disabled?: boolean; danger?: boolean }) {
  return (
    <button aria-label={title} title={title} aria-haspopup={k ? true : undefined} aria-expanded={k ? open === k : undefined} aria-pressed={pressed} disabled={disabled}
            className={danger ? "danger" : undefined} onClick={k ? toggle(k) : () => { shut(); onClick?.(); }}>{children}</button>
  );
}

export interface QuickBarProps {
  /** the drawing, or for a tool about to draw, a stand-in that carries its look */
  d: Drawing; drawing: boolean; anchor: HTMLElement | null; count?: number;
  setStyle: (p: Partial<StyleX>) => void; update?: (p: Partial<Drawing>) => void; templates: TemplateActions;
  onSettings?: () => void; onAlert?: () => void; onRemove?: () => void; onOrder?: (o: Order) => void; onClone?: () => void; onCopy?: () => void; onHide?: () => void; lockAll?: boolean;
  /** a drawing is half made: faint, and clicks go to the chart under it */ quiet?: boolean;
}

export function QuickBar({ d, drawing, anchor, count = 1, setStyle, update, templates, onSettings, onAlert, onRemove, onOrder, onClone, onCopy, onHide, lockAll, quiet }: QuickBarProps) {
  const [open, setOpen] = useState<Open>(null);
  const [btn, setBtn] = useState<HTMLElement | null>(null);
  const [pos, setPos] = useState<{ x: number; y: number } | null>(() => { try { return JSON.parse(localStorage.getItem(POS_KEY) ?? "null"); } catch { return null; } });
  const [note, setNote] = useState<string | null>(null);
  const bar = useRef<HTMLDivElement>(null), file = useRef<HTMLInputElement>(null);
  const [w, setW] = useState(420);
  useLayoutEffect(() => { if (bar.current) setW(bar.current.offsetWidth); });
  const close = useCallback(() => setOpen(null), []);
  if (!anchor) return null;
  const s = styleX(d), sec = sectionsFor(d.kind), label = TOOLS[d.kind]?.label ?? d.kind;
  const r = anchor.getBoundingClientRect();
  // its place is kept as a fraction of the chart, so it stays put when the window or the panels change size
  const left = Math.max(8, Math.min(window.innerWidth - w - 8, pos ? r.left + pos.x * r.width : r.left + (r.width - w) / 2)), top = Math.max(8, Math.min(window.innerHeight - 48, pos ? r.top + pos.y * r.height : r.top + 44));
  const toggle = (k: Open) => (e: React.MouseEvent<HTMLButtonElement>) => { setBtn(e.currentTarget); setOpen(open === k ? null : k); };
  const startDrag = (e: React.PointerEvent) => {
    e.preventDefault(); const dx = e.clientX - left, dy = e.clientY - top;
    let last = pos;
    const move = (ev: PointerEvent) => { last = { x: (ev.clientX - dx - r.left) / r.width, y: (ev.clientY - dy - r.top) / r.height }; setPos(last); };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); if (last) localStorage.setItem(POS_KEY, JSON.stringify(last)); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  const lineStyle: LineStyle = s.lineStyle ?? (s.dash ? "dashed" : "solid");
  const hasFill = sec.has("background") && !LEVEL_KINDS.has(d.kind), textColor = sec.has("text") || d.kind === "text" || d.kind === "anchored_text";
  const locked = d.locked || !!lockAll;
  const bp = { open, toggle, shut: close };
  const upload = async (f: File | undefined) => {
    if (!f) return;
    setNote("Uploading…");
    try { update?.({ text: await uploadChartImage(f) }); setNote(null); } catch (e) { setNote(e instanceof Error ? e.message : "Upload failed"); }
  };
  const strip = (c: string, o = 1) => <i className="strip" style={{ background: c, opacity: Math.max(0.15, o) }} />;
  return createPortal(
    <div ref={bar} role="toolbar" aria-label={drawing ? `${label} toolbar` : `${label} before drawing`} className="dl-quick" style={{ left, top, ...(quiet ? { opacity: 0.35, pointerEvents: "none" as const } : {}) }} onPointerDown={(e) => e.stopPropagation()}>
      <span className="grip" title="Drag to move this menu" onPointerDown={startDrag}><i /><i /><i /><i /><i /><i /></span>
      {count > 1 && <span className="n">{count} selected</span>}
      <Btn {...bp} k="template" title="Template"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4"><rect x="3" y="3" width="6" height="6" /><rect x="11" y="3" width="6" height="6" /><rect x="3" y="11" width="6" height="6" /><path d="M14 11v6M11 14h6" /></svg></Btn>
      {(sec.has("line") || sec.has("color")) && <Btn {...bp} k="color" title={LEVEL_KINDS.has(d.kind) ? "Colour of every level" : "Line colour"}><Icon.brush />{strip(s.color, s.opacity)}</Btn>}
      {textColor && <Btn {...bp} k="text" title="Text colour"><b style={{ fontSize: 14 }}>T</b>{strip(s.textColor ?? s.color)}</Btn>}
      {hasFill && <Btn {...bp} k="fill" title="Background colour"><svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4"><path d="M4 10 10 4l6 6-6 6zM17 14c1 1.500 1 3 0 3s-1-1.500 0-3" /></svg>{strip(s.fill === false ? "transparent" : s.bg ?? s.color, s.bgOpacity ?? 0.4)}</Btn>}
      {sec.has("line") && <Btn {...bp} k="width" title="Line width"><i style={{ width: 16, height: Math.max(1, Math.round(s.width ?? 1.5)), background: "currentColor" }} /><span className="v">{s.width ?? 1.5}px</span></Btn>}
      {sec.has("line") && <Btn {...bp} k="style" title="Line style"><svg width="20" height="18" viewBox="0 0 20 18"><path d="M1 9h18" stroke="currentColor" strokeWidth="1.800" strokeDasharray={dashOf(d).join(" ") || undefined} strokeLinecap={lineStyle === "dotted" ? "round" : undefined} /></svg></Btn>}
      {(sec.has("textBox") || d.kind === "emoji") && <Btn {...bp} k="size" title="Font size"><span className="v">{s.size ?? (d.kind === "emoji" ? 28 : 13)}</span></Btn>}
      {drawing && d.kind === "emoji" && <Btn {...bp} k="emoji" title="Choose an icon">{d.text || "🚀"}</Btn>}
      {drawing && d.kind === "image" && <><Btn {...bp} title={d.text ? "Replace image" : "Choose image"} onClick={() => file.current?.click()}><Icon.image /></Btn>
        <input ref={file} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="hidden" onChange={(e) => void upload(e.target.files?.[0])} aria-label="Image file" /></>}
      {note && <span className="n">{note}</span>}
      {drawing && <>
        <span className="bar" />
        {onSettings && count === 1 && <Btn {...bp} title="Settings" onClick={onSettings}><Icon.settings /></Btn>}
        {onAlert && count === 1 && ALERTABLE.has(d.kind) && <Btn {...bp} title="Create alert on this drawing" onClick={onAlert}><Icon.alert /></Btn>}
        <Btn {...bp} title={d.locked ? "Unlock" : "Lock"} pressed={d.locked} onClick={() => update?.({ locked: !d.locked })}>{d.locked ? <Icon.lock /> : <Icon.unlock />}</Btn>
        <Btn {...bp} title="Delete drawing" danger disabled={locked} onClick={onRemove}><Icon.trash /></Btn>
        <Btn {...bp} k="more" title="More">⋯</Btn>
      </>}
      {open === "template" && <Popover anchor={btn} onClose={close} label="Drawing templates" role="menu" width={260}><TemplateList {...templates} canSave={drawing} onDone={close} /></Popover>}
      {open === "color" && <Popover anchor={btn} onClose={close} label="Line colour"><ColorGrid value={s.color} opacity={s.opacity} onPick={(c) => setStyle(LEVEL_KINDS.has(d.kind) ? { color: c, oneColor: true } as Partial<StyleX> : { color: c })} onOpacity={(o) => setStyle({ opacity: o })} /></Popover>}
      {open === "text" && <Popover anchor={btn} onClose={close} label="Text colour"><ColorGrid value={s.textColor ?? s.color} onPick={(c) => setStyle({ textColor: c })} /></Popover>}
      {open === "fill" && <Popover anchor={btn} onClose={close} label="Background colour"><ColorGrid value={s.bg} opacity={s.fill === false ? 0 : s.bgOpacity ?? 0.12} onPick={(c) => setStyle({ bg: c, fill: true })} onOpacity={(o) => setStyle({ bgOpacity: o, fill: o > 0 })} /></Popover>}
      {open === "width" && <Popover anchor={btn} onClose={close} label="Line width" role="menu" width={130}>{WIDTHS.map((x) => <button key={x} role="menuitemradio" aria-checked={s.width === x} onClick={() => { setStyle({ width: x }); close(); }}><i style={{ width: 40, height: x, background: "currentColor" }} />{x}px</button>)}</Popover>}
      {open === "style" && <Popover anchor={btn} onClose={close} label="Line style" role="menu" width={170}>{STYLES.map(([x, l]) => <button key={x} role="menuitemradio" aria-checked={lineStyle === x} onClick={() => { setStyle({ lineStyle: x, dash: undefined }); close(); }}>{l}</button>)}</Popover>}
      {open === "size" && <Popover anchor={btn} onClose={close} label="Font size" role="menu" width={100}>{SIZES.map((x) => <button key={x} role="menuitemradio" aria-checked={s.size === x} onClick={() => { setStyle({ size: x }); close(); }}>{x}</button>)}</Popover>}
      {open === "emoji" && <Popover anchor={btn} onClose={close} label="Icons" role="listbox" width={230}><div className="dl-emoji">{EMOJI.map((x) => <button key={x} role="option" aria-selected={d.text === x} onClick={() => { update?.({ text: x }); close(); }}>{x}</button>)}</div></Popover>}
      {open === "more" && <Popover anchor={btn} onClose={close} label="More" role="menu" width={230}>
        {count === 1 && <OrderItems onOrder={(o) => { onOrder?.(o); close(); }} />}
        <button role="menuitem" onClick={() => { onClone?.(); close(); }}>Clone</button>
        <button role="menuitem" onClick={() => { onCopy?.(); close(); }}>Copy<span className="key">{MOD}C</span></button>
        <button role="menuitem" onClick={() => { onHide?.(); close(); }}>Hide</button>
      </Popover>}
    </div>, document.body);
}

export const OrderItems = ({ onOrder }: { onOrder: (o: Order) => void }) => <>
  <p className="h">Visual order</p>
  <button role="menuitem" onClick={() => onOrder("front")}>Bring to front</button>
  <button role="menuitem" onClick={() => onOrder("forward")}>Bring forward</button>
  <button role="menuitem" onClick={() => onOrder("backward")}>Send backward</button>
  <button role="menuitem" onClick={() => onOrder("back")}>Send to back</button>
  <div className="sep" />
</>;

/** The colour a tool starts with, when it has no last look. */
export const startColor = (kind: string) => TOOLS[kind]?.color ?? DEFAULT_COLOR;
