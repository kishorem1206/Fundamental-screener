// The selected drawing's settings: colour, width, dash, fill, size, text (multi-line for notes and tables), emoji,
// image upload, timeframe scope, lock, hide, order, delete. The tools themselves are on the left rail (W1, W3).
import { useRef, useState } from "react";
import { uploadChartImage, type ChartTf } from "../chartApi";
import type { Drawing } from "./DrawingsPrimitive";
import { EMOJI, TOOLS } from "./tools";
import type { LineStyle, StyleX } from "./settings";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const MULTILINE = new Set(["note", "table", "callout", "comment", "idea", "signpost", "pin"]);
const SIZED = new Set(["text", "note", "price_note", "pin", "callout", "comment", "price_label", "signpost", "flag_mark", "emoji", "idea", "table", "arrow_up", "arrow_down"]);
const FILLABLE = new Set(["rect", "rotated_rect", "circle", "ellipse", "triangle", "path", "channel", "flat_channel", "disjoint_channel", "regression", "price_range", "date_range", "measure"]);

const ALERTABLE = new Set(["hline", "horizontal_ray", "trendline", "ray", "extended_line", "info_line", "trend_angle", "channel", "flat_channel", "disjoint_channel", "rect", "price_range"]);

export function DrawingBar({ selected, update, remove, tf, reorder, onAlert, onSettings }: {
  selected: Drawing; update: (p: Partial<Drawing>) => void; remove: () => void; tf: ChartTf; reorder: (dir: 1 | -1) => void; onAlert?: () => void; onSettings?: () => void;
}) {
  const s = selected.style;
  const tool = TOOLS[selected.kind];
  const file = useRef<HTMLInputElement>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const hasText = tool?.text !== undefined && selected.kind !== "image" && !(selected.style as { levels?: unknown }).levels;   // D5: levels are edited in settings
  const isLevels = !!tool?.text && /^[\d.,\s-]+$/.test(tool.text);
  const upload = async (f: File | undefined) => {
    if (!f) return;
    setErr(null); setBusy(true);
    try { update({ text: await uploadChartImage(f) }); } catch (e) { setErr(e instanceof Error ? e.message : "upload failed"); } finally { setBusy(false); }
  };
  return (
    <span className="flex flex-nowrap whitespace-nowrap items-center gap-2 text-xs px-2 py-0.5 rounded" style={box} role="group" aria-label="Selected drawing">
      <span style={{ color: "var(--text-dim)" }}>{tool?.label ?? selected.kind}</span>
      <input type="color" value={s.color.startsWith("#") && s.color.length === 7 ? s.color : "#2962ff"} onChange={(e) => update({ style: { ...s, color: e.target.value } })} aria-label="Colour" className="w-5 h-5 p-0 border-0 bg-transparent" />
      <select value={s.width ?? 1.5} onChange={(e) => update({ style: { ...s, width: Number(e.target.value) } })} aria-label="Line width" style={box}>
        {[1, 1.5, 2, 3, 4].map((w) => <option key={w} value={w}>{w}px</option>)}
      </select>
      <select aria-label="Line style" value={(s as StyleX).lineStyle ?? (s.dash ? "dashed" : "solid")} style={box}
              onChange={(e) => update({ style: { ...s, dash: undefined, lineStyle: e.target.value as LineStyle } as StyleX })}>
        <option value="solid">Solid</option><option value="dashed">Dashed</option><option value="dotted">Dotted</option>
      </select>
      {FILLABLE.has(selected.kind) && <label className="flex items-center gap-1"><input type="checkbox" checked={s.fill !== false} onChange={(e) => update({ style: { ...s, fill: e.target.checked } })} />Fill</label>}
      {SIZED.has(selected.kind) && (
        <select value={s.size ?? 12} onChange={(e) => update({ style: { ...s, size: Number(e.target.value) } })} aria-label="Font size" style={box}>
          {[10, 11, 12, 14, 16, 20, 24, 32].map((z) => <option key={z} value={z}>{z}</option>)}
        </select>
      )}
      {hasText && selected.kind === "emoji" && (
        <span className="flex flex-wrap gap-0.5 max-w-[22rem]" role="listbox" aria-label="Emoji">
          {EMOJI.map((e) => <button key={e} role="option" aria-selected={selected.text === e} onClick={() => update({ text: e })} className="px-0.5 rounded" style={{ outline: selected.text === e ? "1px solid var(--accent-gold-bright)" : undefined }}>{e}</button>)}
        </span>
      )}
      {hasText && selected.kind !== "emoji" && (MULTILINE.has(selected.kind)
        ? <textarea defaultValue={selected.text ?? ""} key={selected.id} rows={1} onBlur={(e) => update({ text: e.target.value })} aria-label="Text"
                    title={selected.kind === "table" ? "One row per line; separate cells with |" : undefined} className="px-1 w-56 h-7 font-mono resize-none" style={box} />
        : <input defaultValue={selected.text ?? ""} key={selected.id} onBlur={(e) => update({ text: e.target.value })} onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }}
                 aria-label={isLevels ? "Levels" : "Text"} title={isLevels ? "Levels, comma-separated" : undefined} className={`px-1 ${isLevels ? "w-64" : "w-40"}`} style={box} />)}
      {selected.kind === "image" && (
        <>
          <input ref={file} type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="hidden" onChange={(e) => void upload(e.target.files?.[0])} aria-label="Image file" />
          <button className="stage-pill" onClick={() => file.current?.click()} disabled={busy}>{busy ? "Uploading…" : selected.text ? "Replace image" : "Choose image"}</button>
          {err && <span style={{ color: "var(--accent-red)" }}>{err}</span>}
        </>
      )}
      <select value={selected.tf_scope === "all" ? "all" : "tf"} onChange={(e) => update({ tf_scope: e.target.value === "all" ? "all" : tf })} aria-label="Shown on" style={box}>
        <option value="all">All timeframes</option><option value="tf">{selected.tf_scope === "all" ? tf : selected.tf_scope} only</option>
      </select>
      <button onClick={() => reorder(1)} title="Bring to front" aria-label="Bring to front">▲</button>
      <button onClick={() => reorder(-1)} title="Send to back" aria-label="Send to back">▼</button>
      <label className="flex items-center gap-1"><input type="checkbox" checked={selected.locked} onChange={(e) => update({ locked: e.target.checked })} />Lock</label>
      <button onClick={() => update({ style: { ...s, hidden: true } })} title="Hide (show again from the object tree)">Hide</button>
      {onAlert && ALERTABLE.has(selected.kind) && <button onClick={onAlert} title="Alert when the price crosses this drawing">Alert</button>}
      {onSettings && <button onClick={onSettings} title="All settings (or double-click the drawing)">Settings…</button>}
      <button onClick={remove} disabled={selected.locked} style={{ color: "var(--accent-red)" }}>Delete</button>
    </span>
  );
}
