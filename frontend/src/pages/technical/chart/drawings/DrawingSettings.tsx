// A drawing's settings dialog (D2), as TradingView's: Style, Text, Coordinates and Visibility tabs, showing only what the
// tool has (settings.ts sectionsFor). Changes show on the chart as they are made and are saved on Ok as one change
// (one undo step); Cancel puts the drawing back. Opened by double-clicking a drawing, from its floating toolbar, from
// the selected-drawing bar or from the object tree.
import { useEffect, useState } from "react";
import { Popover } from "./Popover";
import { TemplateList, type TemplateActions } from "./Templates";
import { VIS_UNITS, lookOf, nameOf, patchStyle, visRule, withLook, type Look, type Vis } from "./workflow";
import { EMOJI, TOOLS, type Drawing } from "./tools";
import { BARS_MODES, POSITION_DEFAULTS, SOURCES, positionStats, type BarsMode, type PositionInputs, type Source } from "./forecast";
import { GANN_KINDS, gannSpec, newGannStyle, type Named } from "./gann";
import { LEVEL_KINDS, PITCHFORKS, levelSpec, timeLevelsOf, type Level, type LevelSpec } from "./levels";
import { DEFAULT_COLOR, STAT_LABELS, sectionsFor, statKeys, statsOn, styleX, type End, type LineStyle, type StatKey, type StyleX, type TextAlign } from "./settings";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const tabBtn = (on: boolean) => ({ color: on ? "var(--text-primary)" : "var(--text-dim)", borderBottom: on ? "2px solid var(--accent-gold-bright)" : "2px solid transparent" });
type Tab = "style" | "levels" | "text" | "coordinates" | "visibility";
const FORK_NAMES: Record<string, string> = { pitchfork: "Original", schiff_pitchfork: "Schiff", modified_schiff_pitchfork: "Modified Schiff", inside_pitchfork: "Inside" };
/** The level settings as stored (D5): writing them turns a drawing made before D5 into an editable one. */
const specStyle = (sp: LevelSpec) => ({ levels: sp.levels, oneColor: sp.oneColor, fill: sp.fill, bgOpacity: sp.fillOpacity, extendLeft: sp.extendLeft,
  extendRight: sp.extendRight, reverse: sp.reverse, showPrices: sp.showPrices, showLevels: sp.showLevels, asPercent: sp.asPercent, labelsAt: sp.labelsAt });
const hex = (c: string | undefined, fb = DEFAULT_COLOR) => (c && /^#[0-9a-f]{6}$/i.test(c) ? c : fb);
/** Candle times are the IST wall clock written as UTC epoch seconds, so the UTC reading is the IST time. */
const toInput = (t: number) => new Date(t * 1000).toISOString().slice(0, 16);
const fromInput = (v: string) => Math.round(Date.parse(`${v}:00Z`) / 1000);
const POINT_NAMES: Record<string, string[]> = { long_position: ["Entry", "Target", "Stop"], short_position: ["Entry", "Target", "Stop"],
  xabcd: ["X", "A", "B", "C", "D"], cypher: ["X", "A", "B", "C", "D"], abcd: ["A", "B", "C", "D"], callout: ["Point", "Label"] };

export interface Screen { toXY: (t: number, p: number) => [number, number] | null; fromXY: (x: number, y: number) => { t: number; p: number } | null }

export function DrawingSettings({ drawing, tf, onPreview, onApply, onCancel, screen, templates, defaultLook }: {
  drawing: Drawing; tf: string; onPreview: (d: Drawing | null) => void; onApply: (d: Drawing) => void; onCancel: () => void; screen?: Screen;
  templates?: Omit<TemplateActions, "onApply" | "onDefault" | "onSave"> & { onSave: (name: string, look: Look) => void }; defaultLook?: Look;
}) {
  const sec = sectionsFor(drawing.kind);
  const tabs: Tab[] = ["style", ...(LEVEL_KINDS.has(drawing.kind) || GANN_KINDS.has(drawing.kind) ? ["levels" as Tab] : []), ...((sec.has("text") || sec.has("textBox")) ? ["text" as Tab] : []), "coordinates", "visibility"];
  const [tab, setTab] = useState<Tab>("style");
  const [d, setD] = useState<Drawing>(drawing);
  const s = styleX(d);
  const [renaming, setRenaming] = useState(false);
  const [tplAt, setTplAt] = useState<HTMLElement | null>(null);
  const [shift, setShift] = useState({ x: 0, y: 0 });              // the window is dragged by its title, to see what is under it
  const dragWindow = (e: React.PointerEvent) => {
    if ((e.target as HTMLElement).closest("button,input")) return;
    const x0 = e.clientX - shift.x, y0 = e.clientY - shift.y;
    const move = (ev: PointerEvent) => setShift({ x: ev.clientX - x0, y: ev.clientY - y0 });
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
  };
  const vis = (d.style as unknown as { vis?: Vis }).vis;
  useEffect(() => { onPreview(d); }, [d]);                    // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector(".dl-pop") && !(e.target as HTMLElement)?.closest?.("[data-rename]")) { e.stopPropagation(); onPreview(null); onCancel(); } }; window.addEventListener("keydown", k, true); return () => window.removeEventListener("keydown", k, true); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const put = (patch: Partial<StyleX>) => setD((x) => ({ ...x, style: { ...x.style, ...patch } }));
  const row = (label: string, control: React.ReactNode) => (
    <label className="flex items-center justify-between gap-3 py-0.5"><span style={{ color: "var(--text-secondary)" }}>{label}</span><span className="flex items-center gap-2">{control}</span></label>
  );
  const check = (label: string, on: boolean, set: (v: boolean) => void) => (
    <label className="flex items-center gap-2 py-0.5"><input type="checkbox" checked={on} onChange={(e) => set(e.target.checked)} />{label}</label>
  );
  const color = (label: string, v: string | undefined, set: (c: string) => void, fb?: string) =>
    <input type="color" aria-label={label} value={hex(v, fb)} onChange={(e) => set(e.target.value)} className="w-8 h-6 p-0 border-0 bg-transparent" />;
  const pct = (label: string, v: number, set: (n: number) => void) =>
    <input type="range" aria-label={label} min={0} max={100} value={Math.round(v * 100)} onChange={(e) => set(Number(e.target.value) / 100)} className="w-24" />;
  const lineStyle: LineStyle = s.lineStyle ?? (s.dash ? "dashed" : "solid");
  const label = TOOLS[d.kind]?.label ?? d.kind;
  const ownText = TOOLS[d.kind]?.text !== undefined;
  const inShape = d.kind === "rect" || sec.has("background");
  const isPos = d.kind === "long_position" || d.kind === "short_position";
  const x = d.style as unknown as Record<string, any>;              // eslint-disable-line @typescript-eslint/no-explicit-any
  const putX = (patch: Record<string, unknown>) => put(patch as Partial<StyleX>);
  const num = (lbl: string, v: number, set: (n: number) => void) =>
    <input type="number" aria-label={lbl} step="any" value={v} style={box} className="px-1 rounded w-24" onChange={(e) => { const n = Number(e.target.value); if (Number.isFinite(n)) set(n); }} />;
  const spec = LEVEL_KINDS.has(d.kind) ? levelSpec(d) : null;
  /** Change the level settings; a drawing from before D5 keeps its look until then, and its typed list moves into the levels. */
  const putSpec = (patch: Partial<LevelSpec>) => spec && setD((x) => ({ ...x, text: null, style: { ...x.style, ...specStyle({ ...spec, ...patch, legacy: false }) } }));
  const putLevel = (key: "levels" | "timeLevels", i: number, patch: Partial<Level> | null) => {
    const cur = key === "levels" ? spec!.levels : (timeLevelsOf(d) ?? spec!.levels);
    const next = patch === null ? cur.filter((_, j) => j !== i) : cur.map((l, j) => (j === i ? { ...l, ...patch } : l));
    if (key === "levels") putSpec({ levels: next });
    else setD((x) => ({ ...x, text: null, style: { ...x.style, ...specStyle({ ...spec!, legacy: false }), timeLevels: next } as StyleX }));
  };
  const gann = GANN_KINDS.has(d.kind) ? gannSpec(d) : null;
  /** Change a Gann setting; a drawing from before D6 first takes TradingView's defaults. */
  const gput = (patch: Record<string, unknown>) => setD((x) => ({ ...x, text: null, style: { ...x.style, ...(gannSpec(x).legacy ? newGannStyle(x.kind) : {}), ...patch } as StyleX }));
  const gList = <K extends "levels" | "timeLevels" | "fans" | "arcs">(key: K) => (key === "levels" || key === "timeLevels"
    ? (gann!.legacy ? (newGannStyle(d.kind)?.[key] as Level[] | undefined) : gann![key]) ?? []
    : (gann!.legacy ? (newGannStyle(d.kind)?.[key] as Named[] | undefined) : gann![key]) ?? []);
  const gRows = (key: "levels" | "timeLevels" | "fans" | "arcs", title: string) => {
    const list = gList(key) as (Level | Named)[];
    if (!list.length) return null;
    const set = (i: number, patch: Partial<Level & Named>) => gput({ [key]: list.map((l, j) => (j === i ? { ...l, ...patch } : l)) });
    return <>
      <p className="eyebrow mt-2">{title}</p>
      <div className="grid grid-cols-2 gap-x-3 gap-y-0.5">
        {list.map((l, i) => (
          <span key={i} className="flex items-center gap-1">
            <input type="checkbox" aria-label={`${title} ${i + 1} on`} checked={l.on} onChange={(e) => set(i, { on: e.target.checked })} />
            {"name" in l ? <span className="w-12">{l.name}</span>
              : <input type="number" aria-label={`${title} ${i + 1} value`} step="any" value={l.v} style={box} className="px-1 rounded w-16" onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v)) set(i, { v }); }} />}
            {!(s as { oneColor?: boolean }).oneColor && color(`${title} ${i + 1} colour`, l.color, (c) => set(i, { color: c }), hex(s.color))}
          </span>
        ))}
      </div>
    </>;
  };
  const levelRows = (key: "levels" | "timeLevels", list: Level[]) => (
    <div className="grid grid-cols-2 gap-x-3 gap-y-0.5">
      {list.map((l, i) => (
        <span key={i} className="flex items-center gap-1">
          <input type="checkbox" aria-label={`Level ${i + 1} on`} checked={l.on} onChange={(e) => putLevel(key, i, { on: e.target.checked })} />
          <input type="number" aria-label={`Level ${i + 1} value`} step="any" value={l.v} style={box} className="px-1 rounded w-16"
                 onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v)) putLevel(key, i, { v }); }} />
          {!spec!.oneColor && color(`Level ${i + 1} colour`, l.color, (c) => putLevel(key, i, { color: c }), hex(s.color))}
          <button aria-label={`Remove level ${i + 1}`} onClick={() => putLevel(key, i, null)} style={{ color: "var(--text-dim)" }}>✕</button>
        </span>
      ))}
    </div>
  );
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center" style={{ background: "rgba(0,0,0,0.35)" }} onPointerDown={(e) => { if (e.target === e.currentTarget) { onPreview(null); onCancel(); } }}>
      <div role="dialog" aria-label={`${label} settings`} className="w-[26rem] rounded-lg shadow-2xl text-sm" style={{ ...box, transform: `translate(${shift.x}px, ${shift.y}px)` }}>
        <div className="flex items-center justify-between px-4 pt-3" style={{ cursor: "move", touchAction: "none" }} onPointerDown={dragWindow}>
          {renaming ? (
            <input autoFocus data-rename aria-label="Drawing name" maxLength={60} defaultValue={nameOf(d) ?? ""} placeholder={label} className="px-2 py-0.5 rounded" style={box}
                   onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); if (e.key === "Escape") { e.stopPropagation(); setRenaming(false); } }}
                   onBlur={(e) => { const v = e.target.value.trim(); setD((x) => patchStyle(x, { name: v || undefined })); setRenaming(false); }} />
          ) : (
            <p className="font-medium flex items-center gap-2">{nameOf(d) ?? label}
              <button aria-label="Rename" title="Give this drawing a name (shown in the object tree)" onClick={() => setRenaming(true)} style={{ color: "var(--text-dim)" }}>
                <svg width="14" height="14" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M4 16l1-4 8-8 3 3-8 8z" /></svg></button></p>
          )}
          <button onClick={() => { onPreview(null); onCancel(); }} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button>
        </div>
        <div className="flex gap-4 px-4 mt-2" role="tablist" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
          {tabs.map((t) => <button key={t} role="tab" aria-selected={tab === t} className="py-1.5 capitalize" style={tabBtn(tab === t)} onClick={() => setTab(t)}>{t}</button>)}
        </div>
        <div className="px-4 py-3 flex flex-col gap-1 max-h-[55vh] overflow-auto">
          {tab === "style" && <>
            {(sec.has("line") || sec.has("color")) && row(sec.has("line") ? "Line" : "Colour", <>
              {color("Line colour", s.color, (c) => put({ color: c }))}
              {pct("Line opacity", s.opacity ?? 1, (n) => put({ opacity: n }))}
              {sec.has("line") && <select aria-label="Line width" value={s.width ?? 1.5} onChange={(e) => put({ width: Number(e.target.value) })} style={box} className="px-1 rounded">
                {[1, 1.5, 2, 3, 4].map((w) => <option key={w} value={w}>{w}px</option>)}</select>}
              {sec.has("line") && <select aria-label="Line style" value={lineStyle} onChange={(e) => put({ lineStyle: e.target.value as LineStyle, dash: undefined })} style={box} className="px-1 rounded">
                <option value="solid">Solid</option><option value="dashed">Dashed</option><option value="dotted">Dotted</option></select>}
            </>)}
            {sec.has("ends") && row("Ends", <>
              <select aria-label="Left end" value={s.leftEnd ?? "normal"} onChange={(e) => put({ leftEnd: e.target.value as End })} style={box} className="px-1 rounded"><option value="normal">Left: normal</option><option value="arrow">Left: arrow</option></select>
              <select aria-label="Right end" value={s.rightEnd ?? (d.kind === "arrow" || d.kind === "path" ? "arrow" : "normal")} onChange={(e) => put({ rightEnd: e.target.value as End })} style={box} className="px-1 rounded"><option value="normal">Right: normal</option><option value="arrow">Right: arrow</option></select>
            </>)}
            {sec.has("extend") && <div className="flex gap-4">
              {check("Extend left", d.kind === "extended_line" ? s.extendLeft !== false : !!s.extendLeft, (v) => put({ extendLeft: v }))}
              {d.kind !== "ray" && check("Extend right", d.kind === "extended_line" ? s.extendRight !== false : !!s.extendRight, (v) => put({ extendRight: v }))}
            </div>}
            {sec.has("middle") && check("Middle point", !!s.middlePoint, (v) => put({ middlePoint: v }))}
            {sec.has("priceLabels") && check("Price labels on the price axis", s.priceLabels ?? (d.kind === "crossline" || isPos), (v) => put({ priceLabels: v }))}
            {sec.has("inputs") && <>
              <p className="eyebrow mt-2">Inputs</p>
              {d.kind === "regression" && <>
                {row("Upper deviation", <><input type="checkbox" aria-label="Use upper deviation" checked={x.useUpper !== false} onChange={(e) => putX({ useUpper: e.target.checked })} />
                  {num("Upper deviation", x.upperDev ?? 2, (v) => putX({ upperDev: v }))}</>)}
                {row("Lower deviation", <><input type="checkbox" aria-label="Use lower deviation" checked={x.useLower !== false} onChange={(e) => putX({ useLower: e.target.checked })} />
                  {num("Lower deviation", x.lowerDev ?? -2, (v) => putX({ lowerDev: v }))}</>)}
                {row("Source", <select aria-label="Source" value={x.source ?? "close"} onChange={(e) => putX({ source: e.target.value })} style={box} className="px-1 rounded">
                  {SOURCES.map((k) => <option key={k} value={k}>{k}</option>)}</select>)}
                {check("Pearson's R", x.pearson !== false, (v) => putX({ pearson: v }))}
              </>}
              {isPos && (() => {
                const inp = { ...POSITION_DEFAULTS, ...(x as Partial<PositionInputs>) };
                const dir = d.kind === "long_position" ? 1 : -1, [en, tg, st] = d.points;
                const ps = en && tg && st ? positionStats(dir, en, tg.p, st.p, Math.max(tg.t, st.t), [], inp) : null;
                return <>
                  {row("Account size", num("Account size", inp.accountSize, (v) => putX({ accountSize: v })))}
                  {row("Lot size", num("Lot size", inp.lotSize, (v) => putX({ lotSize: v })))}
                  {row("Risk", <>{num("Risk", inp.risk, (v) => putX({ risk: v }))}
                    <select aria-label="Risk mode" value={inp.riskMode} onChange={(e) => putX({ riskMode: e.target.value })} style={box} className="px-1 rounded"><option value="%">%</option><option value="amount">Amount</option></select></>)}
                  {ps && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Quantity {ps.qty} (risk {ps.riskAmount.toLocaleString("en-IN", { maximumFractionDigits: 2 })} ÷ {Math.abs(en.p - st.p).toFixed(2)} per share, whole lots).</p>}
                  {check("Compact stats", !!x.compact, (v) => putX({ compact: v }))}
                  <p className="text-xs" style={{ color: "var(--text-dim)" }}>Theoretical figures from this drawing only: not your broker P&amp;L or holdings, and never an order.</p>
                </>;
              })()}
              {d.kind === "bars_pattern" && <>
                {row("Mode", <select aria-label="Bars mode" value={(x.mode as BarsMode) ?? "candles"} onChange={(e) => putX({ mode: e.target.value })} style={box} className="px-1 rounded">
                  {BARS_MODES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>)}
                <div className="flex gap-4">{check("Mirrored", !!x.mirrored, (v) => putX({ mirrored: v }))}{check("Flipped", !!x.flipped, (v) => putX({ flipped: v }))}</div>
              </>}
              {d.kind === "ghost_feed" && <>
                {row("Candle size", num("Candle size", x.candleSize ?? 1, (v) => putX({ candleSize: v })))}
                {row("Variance", num("Variance", x.variance ?? 1, (v) => putX({ variance: v })))}
              </>}
              {d.kind === "position_forecast" && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Success once price reaches the target by its date; failure once the date passes without it.</p>}
            </>}
            {d.kind === "signpost" && row("Emoji on the anchor", <>
              <input type="checkbox" aria-label="Emoji on the anchor" checked={!!(s as { showEmoji?: boolean }).showEmoji} onChange={(e) => put({ showEmoji: e.target.checked } as Partial<StyleX>)} />
              <select aria-label="Emoji" value={(s as { emoji?: string }).emoji ?? "🙂"} onChange={(e) => put({ emoji: e.target.value } as Partial<StyleX>)} style={box} className="px-1 rounded">
                {["🙂", ...EMOJI].map((x) => <option key={x} value={x}>{x}</option>)}</select>
            </>)}
            {sec.has("stats") && <>
              <p className="eyebrow mt-2">Stats</p>
              <div className="grid grid-cols-2 gap-x-3">
                {STAT_LABELS.filter(([k]) => statKeys(d.kind).includes(k)).map(([k, l]) =>
                  <span key={k}>{check(l, statsOn(d).includes(k), (v) => put({ stats: { ...Object.fromEntries(statKeys(d.kind).map((x) => [x, statsOn(d).includes(x)])), [k]: v } as Record<StatKey, boolean> }))}</span>)}
              </div>
              {row("Stats position", <select aria-label="Stats position" value={s.statsPos ?? "auto"} onChange={(e) => put({ statsPos: e.target.value as StyleX["statsPos"] })} style={box} className="px-1 rounded">
                <option value="auto">Auto</option><option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select>)}
              {check("Always show stats (otherwise when selected or pointed at)", s.alwaysStats ?? d.kind === "info_line", (v) => put({ alwaysStats: v }))}
            </>}
            {sec.has("timeLabel") && check("Date on the time axis", s.timeLabel !== false, (v) => put({ timeLabel: v }))}
            {sec.has("timeLabel") && check("Through every pane", s.extendPanes !== false, (v) => put({ extendPanes: v }))}
            {sec.has("background") && !(spec && !spec.legacy) && !(gann && !gann.legacy) && row("Background", <>
              <input type="checkbox" aria-label="Background" checked={s.fill !== false} onChange={(e) => put({ fill: e.target.checked })} />
              {color("Background colour", s.bg, (c) => put({ bg: c }), hex(s.color))}
              {pct("Background opacity", s.bgOpacity ?? 0.12, (n) => put({ bgOpacity: n }))}
            </>)}
          </>}

          {tab === "levels" && spec && <>
            {spec.legacy && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Drawn before level sets: any change here gives it its own editable levels.</p>}
            {PITCHFORKS.includes(d.kind) && row("Style", <select aria-label="Pitchfork style" value={d.kind} onChange={(e) => setD((x) => ({ ...x, kind: e.target.value as Drawing["kind"] }))} style={box} className="px-1 rounded">
              {PITCHFORKS.map((k) => <option key={k} value={k}>{FORK_NAMES[k]}</option>)}</select>)}
            {d.kind === "fib_speed_fan" && <p className="eyebrow mt-1">Price levels</p>}
            {levelRows("levels", spec.levels)}
            <button className="stage-pill self-start mt-1" onClick={() => putSpec({ levels: [...spec.levels, { v: (spec.levels.at(-1)?.v ?? 0) + 1, on: true, color: hex(s.color) }] })}>+ Add level</button>
            {d.kind === "fib_speed_fan" && <>
              <p className="eyebrow mt-2">Time levels</p>
              {levelRows("timeLevels", timeLevelsOf(d) ?? spec.levels)}
              <button className="stage-pill self-start mt-1" onClick={() => { const t = timeLevelsOf(d) ?? spec.levels; setD((x) => ({ ...x, text: null, style: { ...x.style, ...specStyle({ ...spec, legacy: false }), timeLevels: [...t, { v: (t.at(-1)?.v ?? 0) + 0.25, on: true }] } as StyleX })); }}>+ Add time level</button>
            </>}
            <div className="mt-2" />
            {check("Use one colour (the line colour)", spec.oneColor, (v) => putSpec({ oneColor: v }))}
            {row("Background", <>
              <input type="checkbox" aria-label="Level background" checked={spec.fill} onChange={(e) => putSpec({ fill: e.target.checked })} />
              {pct("Level background opacity", spec.fillOpacity, (n) => putSpec({ fillOpacity: n }))}
            </>)}
            {!["fib_circles", "fib_speed_arcs", "fib_wedge", "fib_spiral", "fib_time_zone", "trend_fib_time", "fib_speed_fan", "pitchfan"].includes(d.kind) && <div className="flex gap-4">
              {check(PITCHFORKS.includes(d.kind) ? "Extend back" : "Extend left", spec.extendLeft, (v) => putSpec({ extendLeft: v }))}
              {!PITCHFORKS.includes(d.kind) && check("Extend right", spec.extendRight, (v) => putSpec({ extendRight: v }))}
            </div>}
            {(d.kind === "fib_retracement" || d.kind === "fib_extension") && check("Reverse", spec.reverse, (v) => putSpec({ reverse: v }))}
            {d.kind === "fib_speed_arcs" && check("Full circles", !!(s as { fullCircles?: boolean }).fullCircles, (v) => put({ fullCircles: v } as Partial<StyleX>))}
            {d.kind === "fib_speed_fan" && check("Grid", (s as { grid?: boolean }).grid !== false, (v) => put({ grid: v } as Partial<StyleX>))}
            <div className="flex gap-4">
              {check("Levels", spec.showLevels, (v) => putSpec({ showLevels: v }))}
              {["fib_retracement", "fib_extension", "fib_channel"].includes(d.kind) && check("Prices", spec.showPrices, (v) => putSpec({ showPrices: v }))}
              {check("Levels as %", spec.asPercent, (v) => putSpec({ asPercent: v }))}
            </div>
            {["fib_retracement", "fib_extension", "fib_channel"].includes(d.kind) && row("Labels", <select aria-label="Label position" value={spec.labelsAt} onChange={(e) => putSpec({ labelsAt: e.target.value as LevelSpec["labelsAt"] })} style={box} className="px-1 rounded">
              <option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select>)}
          </>}

          {tab === "levels" && gann && <>
            {gann.legacy && <p className="text-xs" style={{ color: "var(--text-dim)" }}>Drawn before these settings: any change here gives it TradingView's default levels{d.kind === "gann_fan" ? "" : ", fans and arcs"} to edit.</p>}
            {d.kind === "gann_box" && <>{gRows("levels", "Price levels")}{gRows("timeLevels", "Time levels")}
              <div className="mt-2" />
              {check("Angles", gann.legacy ? false : gann.angles, (v) => gput({ angles: v }))}
              {check("Price levels background", gann.legacy ? true : gann.fillPrice, (v) => gput({ fillPrice: v }))}
              {check("Time levels background", gann.legacy ? true : gann.fillTime, (v) => gput({ fillTime: v }))}</>}
            {(d.kind === "gann_square" || d.kind === "gann_square_fixed") && <>{gRows("levels", "Levels")}{gRows("fans", "Fans")}{gRows("arcs", "Arcs")}
              <div className="mt-2" />
              {check("Arcs background", gann.legacy ? true : gann.fill, (v) => gput({ fill: v }))}</>}
            {d.kind === "gann_fan" && gRows("fans", "Lines")}
            {d.kind !== "gann_fan" && row("Background opacity", pct("Gann background opacity", gann.opacity, (n) => gput({ bgOpacity: n })))}
            {check("Use one colour (the line colour)", !!(s as { oneColor?: boolean }).oneColor, (v) => gput({ oneColor: v }))}
            {check("Labels", gann.showLabels, (v) => gput({ showLabels: v }))}
          </>}

          {tab === "text" && <>
            {!(ownText && TOOLS[d.kind]?.text && /^[\d.,\s-]+$/.test(TOOLS[d.kind]!.text!)) &&
              <textarea aria-label="Text" value={d.text ?? ""} rows={3} onChange={(e) => setD((x) => ({ ...x, text: e.target.value }))} className="px-2 py-1 rounded w-full" style={box} />}
            {row("Text", <>
              {color("Text colour", s.textColor ?? s.color, (c) => put({ textColor: c }))}
              <select aria-label="Font size" value={s.size ?? 13} onChange={(e) => put({ size: Number(e.target.value) })} style={box} className="px-1 rounded">
                {[10, 11, 12, 13, 14, 16, 20, 24, 28, 32].map((z) => <option key={z} value={z}>{z}</option>)}</select>
              <label className="flex items-center gap-1"><input type="checkbox" aria-label="Bold" checked={!!s.bold} onChange={(e) => put({ bold: e.target.checked })} /><b>B</b></label>
              <label className="flex items-center gap-1"><input type="checkbox" aria-label="Italic" checked={!!s.italic} onChange={(e) => put({ italic: e.target.checked })} /><i>I</i></label>
            </>)}
            {sec.has("text") && row("Alignment", <>
              <select aria-label="Text position" value={s.textValign ?? (inShape ? "middle" : "top")} onChange={(e) => put({ textValign: e.target.value as StyleX["textValign"] })} style={box} className="px-1 rounded">
                <option value="top">Top</option><option value="middle">Middle</option><option value="bottom">Bottom</option></select>
              <select aria-label="Text alignment" value={s.textAlign ?? "center"} onChange={(e) => put({ textAlign: e.target.value as TextAlign })} style={box} className="px-1 rounded">
              <option value="left">Left</option><option value="center">Centre</option><option value="right">Right</option></select></>)}
            {d.kind === "text" && <>
              {row("Background", <><input type="checkbox" aria-label="Text background" checked={!!s.textBg} onChange={(e) => put({ textBg: e.target.checked ? "rgba(41, 98, 255, 0.25)" : undefined })} />
                {s.textBg && color("Text background colour", s.textBg, (c) => put({ textBg: c }), "#2962ff")}</>)}
              {row("Border", <><input type="checkbox" aria-label="Text border" checked={!!s.textBorder} onChange={(e) => put({ textBorder: e.target.checked ? "#707070" : undefined })} />
                {s.textBorder && color("Text border colour", s.textBorder, (c) => put({ textBorder: c }), "#707070")}</>)}
              {check("Wrap text", !!s.wrap, (v) => put({ wrap: v }))}
            </>}
          </>}

          {tab === "coordinates" && <>
            {d.points.map((p, i) => (
              <div key={i} className="flex items-center justify-between gap-2 py-0.5">
                <span style={{ color: "var(--text-secondary)" }}>{(POINT_NAMES[d.kind] ?? [])[i] ?? `Point ${i + 1}`}</span>
                <span className="flex items-center gap-2">
                  <input type="datetime-local" aria-label={`Point ${i + 1} time`} value={toInput(p.t)} style={box} className="px-1 rounded"
                         onChange={(e) => { const t = fromInput(e.target.value); if (Number.isFinite(t)) setD((x) => ({ ...x, points: x.points.map((q, j) => (j === i ? { ...q, t } : q)) })); }} />
                  <input type="number" aria-label={`Point ${i + 1} price`} value={Number(p.p.toFixed(4))} step="any" style={box} className="px-1 rounded w-28"
                         onChange={(e) => { const v = Number(e.target.value); if (Number.isFinite(v)) setD((x) => ({ ...x, points: x.points.map((q, j) => (j === i ? { ...q, p: v } : q)) })); }} />
                </span>
              </div>
            ))}
            {d.kind === "trend_angle" && screen && d.points.length >= 2 && (() => {
              const a = screen.toXY(d.points[0].t, d.points[0].p), b = screen.toXY(d.points[1].t, d.points[1].p);
              if (!a || !b) return null;
              const deg = Math.atan2(-(b[1] - a[1]), b[0] - a[0]) * 180 / Math.PI, len = Math.hypot(b[0] - a[0], b[1] - a[1]);
              return row("Angle (degrees)", <input type="number" aria-label="Angle" step="0.1" value={Number(deg.toFixed(1))} style={box} className="px-1 rounded w-24"
                onChange={(e) => {
                  const v = Number(e.target.value); if (!Number.isFinite(v)) return;
                  const r = v * Math.PI / 180, q = screen.fromXY(a[0] + len * Math.cos(r), a[1] - len * Math.sin(r));
                  if (q) setD((x) => ({ ...x, points: [x.points[0], q, ...x.points.slice(2)] }));
                }} />);
            })()}
            {d.kind === "freehand" || d.kind === "highlighter" ? <p className="text-xs" style={{ color: "var(--text-dim)" }}>{d.points.length} points along the stroke.</p> : null}
          </>}

          {tab === "visibility" && <>
            <label className="flex items-center gap-2 py-0.5"><input type="radio" name="scope" checked={d.tf_scope === "all"} onChange={() => setD((x) => ({ ...x, tf_scope: "all" }))} />All timeframes</label>
            <label className="flex items-center gap-2 py-0.5"><input type="radio" name="scope" checked={d.tf_scope !== "all"} onChange={() => setD((x) => ({ ...x, tf_scope: x.tf_scope === "all" ? tf : x.tf_scope }))} />Only {d.tf_scope === "all" ? tf : d.tf_scope}</label>
            {check("Hidden (show again from the object tree)", !!s.hidden, (v) => put({ hidden: v }))}
            {d.tf_scope === "all" && <>
              <p className="eyebrow mt-2">Show on these intervals</p>
              {VIS_UNITS.map(([u, name, lo, hi]) => {
                const r = visRule(vis, u), set = (p: Partial<typeof r>) => setD((x) => patchStyle(x, { vis: { ...((x.style as unknown as { vis?: Vis }).vis ?? {}), [u]: { ...r, ...p } } }));
                const box1 = (lab: string, v: number, on: (n: number) => void) => <input type="number" aria-label={`${name} ${lab}`} min={lo} max={hi} value={v} disabled={!r.on} style={box} className="px-1 rounded w-16 disabled:opacity-40"
                  onChange={(e) => { const n = Math.round(Number(e.target.value)); if (Number.isFinite(n)) on(Math.max(lo, Math.min(hi, n))); }} />;
                return (
                  <div key={u} className="flex items-center gap-2 py-0.5">
                    <label className="flex items-center gap-2 w-24"><input type="checkbox" aria-label={name} checked={r.on} onChange={(e) => set({ on: e.target.checked })} />{name}</label>
                    {box1("from", r.from, (n) => set({ from: n, to: Math.max(n, r.to) }))}<span style={{ color: "var(--text-dim)" }}>to</span>{box1("to", r.to, (n) => set({ to: n, from: Math.min(n, r.from) }))}
                  </div>
                );
              })}
            </>}
          </>}
        </div>
        <div className="flex justify-end gap-2 px-4 pb-3">
          {templates && <button className="stage-pill" aria-haspopup style={{ marginRight: "auto" }} onClick={(e) => setTplAt(tplAt ? null : e.currentTarget)}>Template</button>}
          {templates && tplAt && <Popover anchor={tplAt} onClose={() => setTplAt(null)} label="Drawing templates" role="menu" width={260}>
            <TemplateList templates={templates.templates} onDelete={templates.onDelete} onDone={() => setTplAt(null)}
                          onApply={(look) => setD((x) => withLook(x, look))} onDefault={() => defaultLook && setD((x) => withLook(x, defaultLook))} onSave={(n) => templates.onSave(n, lookOf(d))} /></Popover>}
          <button className="stage-pill" onClick={() => { onPreview(null); onCancel(); }}>Cancel</button>
          <button className="stage-pill" aria-pressed onClick={() => onApply(d)}>Ok</button>
        </div>
      </div>
    </div>
  );
}
