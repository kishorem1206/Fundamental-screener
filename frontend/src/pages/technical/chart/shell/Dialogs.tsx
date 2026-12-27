// Settings (saved per user), quick search (⌘K / Ctrl+K), the shortcuts panel, and comparing with other symbols.
import { CROSS_COLOR } from "../engine/ChartView";
import { useEffect, useMemo, useRef, useState } from "react";
import type { ChartSettings } from "../chartApi";
import { Icon } from "./icons";
import { box } from "./Menus";
import { SymbolSearch } from "./SymbolSearch";
import { SidePanel } from "../panels/SidePanel";

function Modal({ title, onClose, children, width = "w-[34rem]" }: { title: string; onClose: () => void; children: React.ReactNode; width?: string }) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-[70] flex items-start justify-center pt-24" style={{ background: "rgba(0,0,0,0.35)" }} onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-label={title} className={`${width} max-h-[75vh] overflow-auto rounded-xl p-4 shadow-2xl text-sm`} style={box}>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-base font-semibold">{title}</h2>
          <button aria-label="Close" onClick={onClose} style={{ color: "var(--text-dim)" }}><Icon.close /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

type Section = keyof ChartSettings;
const Toggle = ({ label, on, set }: { label: string; on: boolean; set: (v: boolean) => void }) => (
  <label className="flex items-center justify-between py-1"><span>{label}</span><input type="checkbox" checked={on} onChange={(e) => set(e.target.checked)} /></label>
);
const ColorRow = ({ label, value, set }: { label: string; value: string; set: (v: string) => void }) => (
  <label className="flex items-center justify-between py-1"><span>{label}</span>
    <span className="flex items-center gap-2"><input type="color" value={value || "#000000"} onChange={(e) => set(e.target.value)} aria-label={label} className="w-8 h-6 p-0 border-0 bg-transparent" />
      {value && <button className="text-xs" style={{ color: "var(--text-dim)" }} onClick={() => set("")}>theme</button>}</span>
  </label>
);

export function SettingsDialog({ settings, onSave, onClose }: { settings: ChartSettings; onSave: (s: ChartSettings) => void; onClose: () => void }) {
  const [s, setS] = useState<ChartSettings>(settings);
  const [tab, setTab] = useState<Section>("symbol");
  const put = <K extends Section>(sec: K, patch: NonNullable<ChartSettings[K]>) => setS((cur) => ({ ...cur, [sec]: { ...(cur[sec] ?? {}), ...patch } }));
  const tabs: [Section, string][] = [["symbol", "Symbol"], ["status", "Status line"], ["scales", "Scales"], ["canvas", "Canvas"], ["events", "Events"]];
  const sy = s.symbol ?? {}, st = s.status ?? {}, sc = s.scales ?? {}, cv = s.canvas ?? {}, ev = s.events ?? {};
  return (
    <Modal title="Chart settings" onClose={onClose}>
      <div className="flex gap-4">
        <div className="flex flex-col gap-1 w-32 shrink-0">
          {tabs.map(([k, l]) => <button key={k} className="text-left px-2 py-1 rounded" onClick={() => setTab(k)}
                                         style={{ background: tab === k ? "rgba(var(--accent-gold-rgb),0.15)" : undefined, color: tab === k ? "var(--accent-gold-bright)" : "var(--text-secondary)" }}>{l}</button>)}
        </div>
        <div className="flex-1">
          {tab === "symbol" && <>
            <ColorRow label="Up candles" value={sy.up ?? ""} set={(v) => put("symbol", { up: v })} />
            <ColorRow label="Down candles" value={sy.down ?? ""} set={(v) => put("symbol", { down: v })} />
            <ColorRow label="Up borders" value={sy.borderUp ?? ""} set={(v) => put("symbol", { borderUp: v })} />
            <ColorRow label="Down borders" value={sy.borderDown ?? ""} set={(v) => put("symbol", { borderDown: v })} />
            <ColorRow label="Up wicks" value={sy.wickUp ?? ""} set={(v) => put("symbol", { wickUp: v })} />
            <ColorRow label="Down wicks" value={sy.wickDown ?? ""} set={(v) => put("symbol", { wickDown: v })} />
          </>}
          {tab === "status" && <>
            <Toggle label="Open, high, low, close" on={st.ohlc !== false} set={(v) => put("status", { ohlc: v })} />
            <Toggle label="Change" on={st.change !== false} set={(v) => put("status", { change: v })} />
            <Toggle label="Volume" on={st.volume !== false} set={(v) => put("status", { volume: v })} />
            <Toggle label="Indicator values" on={st.indicatorValues !== false} set={(v) => put("status", { indicatorValues: v })} />
            <Toggle label="Screener signals (Stage, Bollinger, RSI, MACD)" on={st.signals !== false} set={(v) => put("status", { signals: v })} />
          </>}
          {tab === "scales" && <>
            <Toggle label="Symbol name on the last price" on={sc.symbolLabel !== false} set={(v) => put("scales", { symbolLabel: v })} />
            <Toggle label="Last price label" on={sc.lastValue !== false} set={(v) => put("scales", { lastValue: v })} />
            <Toggle label="Countdown to bar close" on={sc.countdown !== false} set={(v) => put("scales", { countdown: v })} />
            <Toggle label="High and low of the view" on={!!sc.highLow} set={(v) => put("scales", { highLow: v })} />
          </>}
          {tab === "canvas" && <>
            <ColorRow label="Background" value={cv.background ?? ""} set={(v) => put("canvas", { background: v })} />
            <Toggle label="Vertical grid lines" on={cv.gridVert !== false} set={(v) => put("canvas", { gridVert: v })} />
            <Toggle label="Horizontal grid lines" on={cv.gridHorz !== false} set={(v) => put("canvas", { gridHorz: v })} />
            <label className="flex items-center justify-between py-1"><span>Crosshair</span>
              <select value={cv.crosshair ?? "normal"} onChange={(e) => put("canvas", { crosshair: e.target.value as "normal" })} className="px-2 py-1 rounded" style={box} aria-label="Crosshair">
                <option value="normal">Free</option><option value="magnet">Snap to close</option><option value="hidden">Hidden</option>
              </select></label>
            {(cv.crosshair ?? "normal") !== "hidden" && <>
              <ColorRow label="Crosshair colour" value={cv.crosshairColor || CROSS_COLOR} set={(v) => put("canvas", { crosshairColor: v })} />
              <label className="flex items-center justify-between py-1"><span>Crosshair opacity</span>
                <input type="range" min={0} max={100} aria-label="Crosshair opacity" value={Math.round((cv.crosshairOpacity ?? 1) * 100)} onChange={(e) => put("canvas", { crosshairOpacity: Number(e.target.value) / 100 })} className="w-32" /></label>
              <label className="flex items-center justify-between py-1"><span>Crosshair line</span><span className="flex gap-2">
                <select aria-label="Crosshair width" value={cv.crosshairWidth ?? 1} onChange={(e) => put("canvas", { crosshairWidth: Number(e.target.value) })} className="px-2 py-1 rounded" style={box}>{[1, 2, 3, 4].map((w) => <option key={w} value={w}>{w}px</option>)}</select>
                <select aria-label="Crosshair style" value={cv.crosshairStyle ?? "dashed"} onChange={(e) => put("canvas", { crosshairStyle: e.target.value as "dashed" })} className="px-2 py-1 rounded" style={box}><option value="dashed">Dashed</option><option value="dotted">Dotted</option><option value="solid">Solid</option></select></span></label>
            </>}
            <Toggle label="Symbol watermark" on={!!cv.watermark} set={(v) => put("canvas", { watermark: v })} />
          </>}
          {tab === "events" && <>
            <Toggle label="Results (E)" on={ev.earnings !== false} set={(v) => put("events", { earnings: v })} />
            <Toggle label="Dividends (D)" on={ev.dividends !== false} set={(v) => put("events", { dividends: v })} />
            <Toggle label="Splits and bonuses (S)" on={ev.splits !== false} set={(v) => put("events", { splits: v })} />
            <Toggle label="Trendline Pressure lines (1D, 1W)" on={ev.trendlines !== false} set={(v) => put("events", { trendlines: v })} />
          </>}
        </div>
      </div>
      <div className="flex justify-end gap-2 mt-4">
        <button className="stage-pill" onClick={() => setS({})}>Reset to defaults</button>
        <button className="stage-pill" aria-pressed onClick={() => { onSave(s); onClose(); }}>Save</button>
      </div>
    </Modal>
  );
}

export interface Command { id: string; label: string; group: string; keys?: string; run: () => void }

export function QuickSearch({ commands, onClose }: { commands: Command[]; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [hi, setHi] = useState(0);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { ref.current?.focus(); }, []);
  const found = useMemo(() => commands.filter((c) => !q || `${c.group} ${c.label}`.toLowerCase().includes(q.toLowerCase())).slice(0, 40), [commands, q]);
  const run = (c: Command) => { onClose(); c.run(); };
  return (
    <Modal title="Quick search" onClose={onClose}>
      <input ref={ref} value={q} onChange={(e) => { setQ(e.target.value); setHi(0); }} placeholder="Tools, intervals, chart types, panels, actions…" aria-label="Quick search"
             onKeyDown={(e) => {
               if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(found.length - 1, h + 1)); }
               if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(0, h - 1)); }
               if (e.key === "Enter" && found[hi]) run(found[hi]);
             }} className="w-full px-3 py-2 rounded mb-2" style={box} />
      {found.map((c, i) => (
        <button key={c.id} onClick={() => run(c)} className="w-full flex items-center justify-between px-3 py-1.5 rounded text-left"
                style={{ background: i === hi ? "rgba(var(--accent-gold-rgb),0.12)" : undefined }}>
          <span><span style={{ color: "var(--text-dim)" }}>{c.group} · </span>{c.label}</span>{c.keys && <span className="text-xs" style={{ color: "var(--text-dim)" }}>{c.keys}</span>}
        </button>
      ))}
      {!found.length && <p style={{ color: "var(--text-dim)" }}>Nothing matches.</p>}
    </Modal>
  );
}

export const SHORTCUTS: [string, string][] = [
  ["⌥T", "Trendline"], ["⌥H", "Horizontal line"], ["⌥V", "Vertical line"], ["⌥J", "Horizontal ray"], ["⌥C", "Crossline"], ["⌥F", "Fib retracement"], ["⌥⇧R", "Rectangle"],
  ["Esc", "Cancel drawing / unselect"], ["Enter / double-click", "Finish a path or polyline"], ["Long press", "Candle values at the pointer"], ["Delete", "Remove the selected drawing"], ["⌘Z / Ctrl+Z", "Undo"], ["⌘⇧Z / Ctrl+Y", "Redo"],
  ["⌘K / Ctrl+K", "Quick search"], ["/", "Indicators"], ["⌥R", "Reset the chart view"], ["⌥S", "Screenshot"], ["⌥A", "Create alert"], ["⇧F", "Full screen"],
  ["A–Z, 0–9", "Start typing to change symbol"], ["Wheel on price axis", "Stretch or squeeze prices"], ["Drag price axis", "Scale prices"],
  ["Double-click an axis", "Reset that axis"], ["Right-click price axis", "Scale menu"],
];

const DRAWING = /^(⌥[THVJCF]$|⌥⇧R|Esc|Enter|Delete)/, SCALE = /axis/;
export function HelpPanel({ onClose }: { onClose: () => void }) {
  const [q, setQ] = useState("");
  const hit = SHORTCUTS.filter(([k, v]) => `${k} ${v}`.toLowerCase().includes(q.trim().toLowerCase()));
  const groups: [string, typeof SHORTCUTS][] = [["Drawing", hit.filter(([k]) => DRAWING.test(k))], ["Chart and panels", hit.filter(([k]) => !DRAWING.test(k) && !SCALE.test(k))], ["Price scale", hit.filter(([k]) => SCALE.test(k))]];
  return (
    <SidePanel label="Shortcuts" title="Keyboard shortcuts" onClose={onClose} pinned={<input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a shortcut" aria-label="Find a shortcut" style={{ width: "100%" }} />}>
      {groups.map(([name, rows]) => rows.length > 0 && <section key={name}><p className="eyebrow mt-3">{name}</p><table className="w-full"><tbody>{rows.map(([k, v]) => (
        <tr key={k} style={{ borderTop: "1px solid var(--border-subtle)" }}><td className="py-1 pr-2" style={{ width: "42%" }}><kbd>{k}</kbd></td><td className="py-1">{v}</td></tr>
      ))}</tbody></table></section>)}
      {!groups.some(([, r]) => r.length) && <p style={{ color: "var(--text-dim)" }}>No shortcut matches “{q}”.</p>}
      <p className="mt-3" style={{ color: "var(--text-dim)" }}>On Windows and Linux use Alt for ⌥ and Ctrl for ⌘. Pitchforks, Gann, patterns, Elliott waves, cycles and positions arrive with W4.</p>
    </SidePanel>
  );
}

export function CompareDialog({ primary, overlays, onPrimary, onOverlays, onClose, sectorIndex }: {
  primary: string | null; overlays: string[]; onPrimary: (s: string | null) => void; onOverlays: (o: string[]) => void; onClose: () => void;
  /** the stock's NSE sector index, offered as a one-click comparison (it was a separate button on the old bar) */
  sectorIndex?: string | null;
}) {
  const name = (s: string) => (s.startsWith("IDX:") ? s.slice(4) : s);
  return (
    <Modal title="Compare symbols" onClose={onClose}>
      <p className="mb-2" style={{ color: "var(--text-secondary)" }}>Add a stock or NSE index. Each is drawn on the price pane, starting where this chart's first candle starts. The first one also gets a ratio pane (this ÷ that) with the Market Structure page's RS-Ratio. Daily, weekly and monthly charts only.</p>
      <SymbolSearch value="" placeholder="Add a symbol to compare…" autoFocus className="w-full" label="Compare symbol"
                    onPick={(s) => { if (!primary) onPrimary(s); else if (s !== primary && !overlays.includes(s) && overlays.length < 5) onOverlays([...overlays, s]); }} />
      {sectorIndex && primary !== sectorIndex && !overlays.includes(sectorIndex) && (
        <button className="stage-pill mt-2" title="Compare with this stock's NSE sector index"
                onClick={() => { if (!primary) onPrimary(sectorIndex); else if (overlays.length < 5) onOverlays([...overlays, sectorIndex]); }}>vs {sectorIndex.replace(/^IDX:/, "")} (sector index)</button>
      )}
      <div className="mt-3">
        {primary && <div className="flex items-center justify-between py-1"><span><b>{name(primary)}</b> · ratio pane</span><button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={() => { onPrimary(overlays[0] ?? null); onOverlays(overlays.slice(1)); }}>Remove</button></div>}
        {overlays.map((o) => <div key={o} className="flex items-center justify-between py-1"><span>{name(o)}</span><button className="text-xs" style={{ color: "var(--accent-red)" }} onClick={() => onOverlays(overlays.filter((x) => x !== o))}>Remove</button></div>)}
        {!primary && <p style={{ color: "var(--text-dim)" }}>Nothing compared yet.</p>}
      </div>
    </Modal>
  );
}
