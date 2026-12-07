// One indicator's settings (W5): Inputs (numbers, choices, the price source or another indicator on the chart),
// Style (colour, line width) and Visibility (the interval units it shows on).
import { useState } from "react";
import { createPortal } from "react-dom";
import type { CatalogItem, IndicatorSpec, ParamValue, SourceRef } from "../chartApi";
import { STYLES, bandColor, fillColor, histColors, lineColor, lookOf, styleOf, type SpecStyle } from "./styles";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const PRICE = ["close", "open", "high", "low", "hl2", "hlc3", "ohlc4"];
const CHOICES: Record<string, string[]> = {
  type: ["traditional", "fibonacci", "woodie", "classic", "dm", "camarilla"],
  period: ["auto", "D", "W", "M", "Q", "Y"], anchor: ["auto", "D", "W", "M", "Q", "Y"], smoothing: ["sma", "rma"],
  pane: ["own", "price"], direction: ["both", "long", "short"],
  osc_ma: ["EMA", "SMA"], signal_ma: ["EMA", "SMA"], ma_type: ["SMA", "EMA", "RMA", "WMA", "None"],
};
export const UNITS: { id: string; label: string }[] = [{ id: "m", label: "Minutes" }, { id: "H", label: "Hours" }, { id: "D", label: "Days" }, { id: "W", label: "Weeks" }, { id: "M", label: "Months" }];
/** The interval unit of a timeframe: 15m → m, 4H → H, 1D → D, 1W → W, 3M → M. */
export const tfUnit = (tf: string) => tf.slice(-1);
export const shownOn = (s: IndicatorSpec, tf: string) => !s.showOn || s.showOn.includes(tfUnit(tf));

export function IndicatorSettings({ spec, item, others, labelOf, onChange, onClose }: {
  spec: IndicatorSpec; item?: CatalogItem; others: IndicatorSpec[]; labelOf: (id: string) => string;
  onChange: (s: IndicatorSpec) => void; onClose: () => void;
}) {
  const [tab, setTab] = useState<"inputs" | "style" | "visibility">("inputs");
  // band values are edited on the Style tab beside their colours (as TradingView), not repeated under Inputs
  const bandParams = new Set((STYLES[spec.id]?.bands ?? []).map((b) => b.param).filter(Boolean) as string[]);
  // the look: TradingView's entry, or the one generated from what the indicator drew (none until it has been drawn)
  const look = lookOf(spec), hasLook = !!(Object.keys(look.lines ?? {}).length || Object.keys(look.hist ?? {}).length);
  const set = (k: string, v: ParamValue) => onChange({ ...spec, params: { ...spec.params, [k]: v } });
  const tabBtn = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", borderBottom: on ? "2px solid var(--accent-gold-bright)" : "2px solid transparent" });
  const srcValue = (v: ParamValue) => (typeof v === "object" ? `ind:${(v as SourceRef).key ?? ""}` : String(v));
  return createPortal(
    <div className="fixed inset-0 z-[90] flex items-start justify-center pt-24" style={{ background: "rgba(0,0,0,0.35)" }} onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-label={`${item?.label ?? spec.id} settings`} className="w-[26rem] rounded-lg shadow-2xl text-sm" style={box}>
        <div className="flex items-center justify-between px-4 pt-3">
          <p className="font-medium">{item?.label ?? spec.id}</p>
          <button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button>
        </div>
        <div className="flex gap-4 px-4 mt-2" role="tablist" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
          {(["inputs", "style", "visibility"] as const).map((t) => <button key={t} role="tab" aria-selected={tab === t} className="py-1.5 capitalize" style={tabBtn(tab === t)} onClick={() => setTab(t)}>{t}</button>)}
        </div>
        <div className="px-4 py-3 flex flex-col gap-2 max-h-[50vh] overflow-auto">
          {tab === "inputs" && (Object.keys(spec.params).length ? Object.entries(spec.params).filter(([k]) => !bandParams.has(k)).map(([k, v]) => (
            <label key={k} className="flex items-center justify-between gap-3">
              <span style={{ color: "var(--text-secondary)" }}>{STYLES[spec.id]?.inputs?.[k] ?? k.replace(/_/g, " ")}</span>
              {k === "source" ? (
                <select aria-label="source" value={srcValue(v)} style={box} className="px-1 py-0.5 rounded w-44"
                        onChange={(e) => {
                          const x = e.target.value;
                          if (!x.startsWith("ind:")) return set(k, x);
                          const o = others.find((s) => `ind:${s.key}` === x);
                          if (o) set(k, { study: o.id, params: Object.fromEntries(Object.entries(o.params).filter(([, pv]) => typeof pv !== "object")), key: o.key });
                        }}>
                  {PRICE.map((p) => <option key={p} value={p}>{p}</option>)}
                  {others.filter((o) => typeof o.params.source !== "object").map((o) => <option key={o.key} value={`ind:${o.key}`}>{labelOf(o.id)} (on the chart)</option>)}
                </select>
              ) : k === "code" ? (
                <textarea aria-label="code" defaultValue={String(v)} key={`${spec.key}-code`} rows={6} spellCheck={false} className="px-1 py-0.5 rounded w-56 font-mono text-xs" style={box}
                          onBlur={(e) => set(k, e.target.value)} />
              ) : CHOICES[k] ? (
                <select aria-label={k} value={String(v)} onChange={(e) => set(k, e.target.value)} style={box} className="px-1 py-0.5 rounded w-44">
                  {CHOICES[k].map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              ) : (
                <input aria-label={k} defaultValue={String(v)} key={`${spec.key}-${k}`} className="px-1 py-0.5 rounded w-44" style={box}
                       onBlur={(e) => set(k, typeof item?.inputs[k] === "number" ? Number(e.target.value) : e.target.value)}
                       onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
              )}
            </label>
          )) : <p style={{ color: "var(--text-dim)" }}>This indicator has no inputs.</p>)}
          {tab === "inputs" && item?.note && <p className="text-xs" style={{ color: "var(--text-dim)" }}>{item.note}</p>}
          {tab === "style" && hasLook && (() => {
            const def = look, st = styleOf(spec), firstLine = Object.entries(def.lines ?? {}).find(([, l]) => l.color === spec.color)?.[0];
            const put = (patch: Partial<SpecStyle>) => onChange({ ...spec, style: { ...st, ...patch } } as IndicatorSpec);
            const hidden = st.hidden ?? [];
            const toggle = (name: string, on: boolean) => put({ hidden: on ? hidden.filter((x) => x !== name) : [...hidden, name] });
            const hex = (c: string | null) => (c && /^#[0-9a-f]{6}$/i.test(c) ? c : "#787b86");
            const row = (name: string, label: string, swatch: React.ReactNode, extra?: React.ReactNode) => (
              <div key={name} className="flex items-center gap-3">
                <label className="flex items-center gap-2 flex-1"><input type="checkbox" checked={!hidden.includes(name)} onChange={(e) => toggle(name, e.target.checked)} />{label}</label>
                {swatch}{extra}
              </div>
            );
            return (
              <>
                {Object.entries(def.hist ?? {}).map(([name, h]) => (
                  <div key={name}>
                    {row(name, h.label, null)}
                    {(histColors(spec, name) ?? h.colors).map((c, k) => (
                      <label key={k} className="flex items-center justify-between pl-7 py-0.5"><span style={{ color: "var(--text-secondary)" }}>Color {k}</span>
                        <input type="color" aria-label={`${h.label} colour ${k}`} value={hex(c)} className="w-8 h-6 p-0 border-0 bg-transparent"
                               onChange={(e) => { const cs = [...(histColors(spec, name) ?? h.colors)]; cs[k] = e.target.value; put({ hist: { ...(st.hist ?? {}), [name]: cs } }); }} /></label>
                    ))}
                  </div>
                ))}
                {Object.entries(def.lines ?? {}).map(([name, l]) => row(name, l.label,
                  <input type="color" aria-label={`${l.label} colour`} value={hex(lineColor(spec, name))} className="w-8 h-6 p-0 border-0 bg-transparent"
                         onChange={(e) => (!STYLES[spec.id] && name === firstLine ? onChange({ ...spec, color: e.target.value })   // the indicator's own colour
                                           : put({ colors: { ...(st.colors ?? {}), [name]: e.target.value } }))} />))}
                {!STYLES[spec.id] && (
                  <label className="flex items-center justify-between"><span>Line width</span>
                    <select aria-label="Line width" value={spec.width ?? 1} onChange={(e) => onChange({ ...spec, width: Number(e.target.value) })} style={box} className="px-1 rounded">
                      {[1, 2, 3, 4].map((w) => <option key={w} value={w}>{w}px</option>)}
                    </select>
                  </label>)}
                {(def.bands ?? []).map((b, k) => row(`band:${k}`, b.label,
                  <input type="color" aria-label={`${b.label} colour`} value={hex(bandColor(spec, k))} className="w-8 h-6 p-0 border-0 bg-transparent"
                         onChange={(e) => { const bs = [...(st.bands ?? def.bands!.map((x) => x.color))]; bs[k] = e.target.value; put({ bands: bs }); }} />,
                  b.param ? <input aria-label={`${b.label} value`} type="number" defaultValue={String(spec.params[b.param] ?? "")} key={`${spec.key}-${b.param}`} className="w-16 px-1 rounded" style={box}
                                   onBlur={(e) => set(b.param!, Number(e.target.value))} /> : null))}
                {Object.entries(def.fills ?? {}).map(([name, f]) => row(`fill:${name}`, f.label,
                  <input type="color" aria-label={`${f.label} colour`} value={hex(fillColor(spec, name))} className="w-8 h-6 p-0 border-0 bg-transparent"
                         onChange={(e) => put({ fills: { ...(st.fills ?? {}), [name]: name === "background" ? `${e.target.value}1a` : e.target.value } })} />))}
                <p className="eyebrow mt-2">Output values</p>
                <label className="flex items-center gap-2"><input type="checkbox" checked={st.priceLabels !== false} onChange={(e) => put({ priceLabels: e.target.checked })} />Labels on price scale</label>
                <label className="flex items-center gap-2"><input type="checkbox" checked={st.statusValues !== false} onChange={(e) => put({ statusValues: e.target.checked })} />Values in status line</label>
                <label className="flex items-center gap-2"><input type="checkbox" checked={spec.visible} onChange={(e) => onChange({ ...spec, visible: e.target.checked })} />Visible</label>
              </>
            );
          })()}
          {tab === "style" && !hasLook && (
            <>
              <label className="flex items-center justify-between"><span>Colour</span><input type="color" aria-label="Colour" value={spec.color} onChange={(e) => onChange({ ...spec, color: e.target.value })} className="w-8 h-6 p-0 border-0 bg-transparent" /></label>
              <label className="flex items-center justify-between"><span>Line width</span>
                <select aria-label="Line width" value={spec.width ?? 2} onChange={(e) => onChange({ ...spec, width: Number(e.target.value) })} style={box} className="px-1 rounded">
                  {[1, 2, 3, 4].map((w) => <option key={w} value={w}>{w}px</option>)}
                </select>
              </label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={spec.visible} onChange={(e) => onChange({ ...spec, visible: e.target.checked })} />Visible</label>
            </>
          )}
          {tab === "visibility" && (
            <>
              <p className="text-xs" style={{ color: "var(--text-dim)" }}>Show this indicator on these intervals:</p>
              {UNITS.map((u) => {
                const on = !spec.showOn || spec.showOn.includes(u.id);
                return (
                  <label key={u.id} className="flex items-center gap-2">
                    <input type="checkbox" checked={on} onChange={(e) => {
                      const cur = spec.showOn ?? UNITS.map((x) => x.id);
                      const next = e.target.checked ? [...new Set([...cur, u.id])] : cur.filter((x) => x !== u.id);
                      onChange({ ...spec, showOn: next.length === UNITS.length ? undefined : next });
                    }} />{u.label}
                  </label>
                );
              })}
            </>
          )}
        </div>
        <div className="flex justify-end px-4 pb-3"><button className="stage-pill" onClick={onClose}>Done</button></div>
      </div>
    </div>, document.body);
}
