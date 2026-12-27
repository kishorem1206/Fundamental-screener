// Drop-down menus for the shell: interval (standard + your own), chart type, and the price-scale menu (right click on
// the price axis).
import { useEffect, useRef, useState } from "react";
import { CHART_TIMEFRAMES, normalizeTf, parseTf, tfLabel, type ScaleState } from "../chartApi";
import { CHART_TYPES, NOT_BUILT, type ChartType } from "../engine/transforms";

export const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

/** A button with a panel under it that closes on an outside click or Escape. */
export function Dropdown({ label, title, children, align = "left", width = "w-56", ariaLabel }: {
  label: React.ReactNode; title?: string; children: (close: () => void) => React.ReactNode; align?: "left" | "right"; width?: string; ariaLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div className="relative" ref={ref}>
      <button className="stage-pill flex items-center gap-1" aria-pressed={open} aria-haspopup="menu" aria-label={ariaLabel} title={title} onClick={() => setOpen(!open)}>{label}</button>
      {open && <div role="menu" className={`absolute z-50 mt-1 ${width} max-h-[75vh] overflow-auto rounded-lg p-1 shadow-xl text-sm ${align === "right" ? "right-0" : ""}`} style={box}>{children(() => setOpen(false))}</div>}
    </div>
  );
}

export const MenuItem = ({ onClick, active, children, disabled, title }: { onClick: () => void; active?: boolean; children: React.ReactNode; disabled?: boolean; title?: string }) => (
  <button role="menuitem" disabled={disabled} title={title} onClick={onClick} className="w-full text-left px-3 py-1.5 rounded flex items-center gap-2 disabled:opacity-40"
          style={{ background: active ? "rgba(var(--accent-gold-rgb),0.15)" : undefined, color: active ? "var(--accent-gold-bright)" : "var(--text-secondary)" }}>{children}</button>
);
export const MenuHead = ({ children }: { children: React.ReactNode }) => <p className="eyebrow px-3 pt-2 pb-1">{children}</p>;

const FAV = "chart_interval_favs_v2";
/** The intervals always on the bar (user, 7 Dec): 5m 10m 15m 30m 1H 2H 4H 1D 1W 1M. Your own additions follow them. */
export const BAR_INTERVALS = ["5m", "10m", "15m", "30m", "1H", "2H", "4H", "1D", "1W", "1M"];
const loadFavs = (): string[] => {
  let extra: string[] = [];
  try { extra = (JSON.parse(localStorage.getItem(FAV) || localStorage.getItem("chart_interval_favs_v1") || "[]") as string[]).map(normalizeTf); } catch { /* none */ }
  return [...new Set([...BAR_INTERVALS, ...extra])].filter((x) => parseTf(x));
};

/** The intervals on the bar: the ten standard ones and the user's own (kept in this browser), shared by every bar. */
export function useIntervalFavs() {
  const [favs, setFavs] = useState<string[]>(loadFavs);
  const toggleFav = (x: string) => {
    if (BAR_INTERVALS.includes(x)) return;            // the ten standard intervals always stay on the bar
    const f = favs.includes(x) ? favs.filter((y) => y !== x) : [...favs, x];
    setFavs(f); localStorage.setItem(FAV, JSON.stringify(f.filter((y) => !BAR_INTERVALS.includes(y))));
    window.dispatchEvent(new Event("chart-interval-favs"));
  };
  useEffect(() => { const re = () => setFavs(loadFavs()); window.addEventListener("chart-interval-favs", re); return () => window.removeEventListener("chart-interval-favs", re); }, []);
  return { favs, toggleFav };
}

/** Every interval by group, with stars for the bar and "your own" (n minutes, hours, days, weeks, months). */
export function IntervalChoices({ tf, onTf, indexOnly, close }: { tf: string; onTf: (tf: string) => void; indexOnly: boolean; close: () => void }) {
  const { favs, toggleFav } = useIntervalFavs();
  const [custom, setCustom] = useState("");
  const [unit, setUnit] = useState("m");
  const groups: [string, string[]][] = [
    ["Minutes", ["5m", "10m", "15m", "30m", "45m"]], ["Hours", ["1H", "2H", "3H", "4H"]], ["Days", ["1D", "2D", "3D"]],
    ["Weeks and months", ["1W", "2W", "1M", "3M", "6M", "12M"]],
  ];
  const customTf = custom ? `${custom}${unit}` : "";
  const parsed = customTf ? parseTf(customTf) : null;
  const ok = !!parsed && (unit !== "M" || parsed.kind === "month") && !(indexOnly && parsed.kind === "min");
  return <>
    {groups.map(([h, xs]) => (
      <div key={h}>
        <MenuHead>{h}</MenuHead>
        <div role="menu" aria-label={h}>{xs.map((x) => (
          <div key={x} className="flex items-center">
            <MenuItem active={x === tf} disabled={indexOnly && parseTf(x)?.kind === "min"} onClick={() => { onTf(x); close(); }}>{tfLabel(x)}</MenuItem>
            <button className="px-2" role="menuitemcheckbox" aria-checked={favs.includes(x)} aria-label={`${tfLabel(x)} on the bar`} disabled={BAR_INTERVALS.includes(x)} title={BAR_INTERVALS.includes(x) ? "Always on the bar" : favs.includes(x) ? "Remove from the bar" : "Add to the bar"} onClick={() => toggleFav(x)}
                    style={{ color: favs.includes(x) ? "var(--accent-gold-bright)" : "var(--text-dim)" }}>{favs.includes(x) ? "★" : "☆"}</button>
          </div>
        ))}</div>
      </div>
    ))}
    <MenuHead>Your own</MenuHead>
    <div className="flex gap-1 px-3 pb-2">
      <input value={custom} onChange={(e) => setCustom(e.target.value.replace(/\D/g, "").slice(0, 3))} placeholder="n" aria-label="Custom interval number" className="w-14 px-2 py-1 rounded" style={box} />
      <select value={unit} onChange={(e) => setUnit(e.target.value)} aria-label="Custom interval unit" className="px-1 py-1 rounded" style={box}>
        <option value="m">minutes (×5)</option><option value="H">hours</option><option value="D">days</option><option value="W">weeks</option><option value="M">months</option>
      </select>
      <button className="stage-pill" disabled={!ok} onClick={() => { onTf(customTf); toggleFav(customTf); setCustom(""); close(); }}>Add</button>
    </div>
    {!!customTf && !ok && <p className="px-3 pb-2 text-xs" style={{ color: "var(--accent-red)" }}>Minutes: multiples of 5 up to 375 · hours 1–6 · days 1–30 · weeks 1–26 · months 1, 2, 3, 4, 6, 12</p>}
  </>;
}

/** Daylight's "Candles ▾" chip: the chart types, every other interval (the bar keeps the ten standard ones and your own),
 *  and the chart settings. */
export function CandlesMenu({ type, onType, tf, onTf, indexOnly, onSettings }: {
  type: ChartType; onType: (t: ChartType) => void; tf: string; onTf: (tf: string) => void; indexOnly: boolean; onSettings: () => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [open]);
  const cur = CHART_TYPES.find((c) => c.id === type);
  const close = () => setOpen(false);
  return (
    <div className="relative" ref={ref}>
      <button className="dl-chip" aria-pressed={open} aria-haspopup="menu" aria-label="Chart type, intervals and settings" title="Chart type, every interval, chart settings"
              onClick={() => setOpen(!open)}>{cur?.label ?? "Candles"} ▾</button>
      {open && (
        <div role="group" aria-label="Chart type, intervals and settings" className="dl-menu" style={{ left: 0, right: "auto", width: 300 }}>
          <MenuHead>Chart type</MenuHead>
          <div role="menu" aria-label="Chart type">
          {CHART_TYPES.map((c, i) => (
            <div key={c.id}>
              {i > 0 && CHART_TYPES[i - 1].group !== c.group && <div className="my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />}
              {c.id === "tpo" && NOT_BUILT.map((n) => <MenuItem key={n.label} disabled title={n.why} onClick={() => {}}>{n.label} <span className="text-xs">(not available)</span></MenuItem>)}
              <MenuItem active={c.id === type} title={c.note} onClick={() => { onType(c.id); close(); }}>{c.label}</MenuItem>
            </div>
          ))}</div>
          <div className="my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />
          <IntervalChoices tf={tf} onTf={onTf} indexOnly={indexOnly} close={close} />
          <div className="my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />
          <div role="menu" aria-label="Settings"><MenuItem onClick={() => { onSettings(); close(); }}>Chart settings…</MenuItem></div>
        </div>
      )}
    </div>
  );
}

/** Right click on a price axis: the TradingView-style scale options for the main price pane. */
export function ScaleMenu({ at, scale, onScale, settingsScales, onSettingsScales, onClose }: {
  at: { x: number; y: number }; scale: ScaleState; onScale: (p: Partial<ScaleState>) => void;
  settingsScales: { symbolLabel?: boolean; lastValue?: boolean; countdown?: boolean; highLow?: boolean }; onSettingsScales: (p: Record<string, boolean>) => void; onClose: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) onClose(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [onClose]);
  const left = Math.min(at.x, window.innerWidth - 260), top = Math.min(at.y, window.innerHeight - 420);
  const mode = (m: ScaleState["mode"], label: string) => <MenuItem active={scale.mode === m} onClick={() => { onScale({ mode: m }); onClose(); }}>{label}</MenuItem>;
  const tick = (on: boolean | undefined) => (on ? "✓ " : "  ");
  return (
    <div ref={ref} role="menu" aria-label="Price scale" className="fixed z-[60] w-60 rounded-lg p-1 shadow-xl text-sm" style={{ ...box, left, top }}>
      <MenuItem onClick={() => { onScale({ auto: true, lockRatio: false }); onClose(); }}>Auto (fits data to screen)</MenuItem>
      <MenuItem active={scale.lockRatio} onClick={() => { onScale({ lockRatio: !scale.lockRatio, auto: false }); onClose(); }}>{tick(scale.lockRatio)}Lock price to bar ratio</MenuItem>
      <MenuHead>Scale</MenuHead>
      {mode(0, "Regular")}{mode(2, "Percent")}{mode(3, "Indexed to 100")}{mode(1, "Logarithmic")}
      <MenuItem active={scale.invert} onClick={() => { onScale({ invert: !scale.invert }); onClose(); }}>{tick(scale.invert)}Invert scale</MenuItem>
      <MenuHead>Labels</MenuHead>
      <MenuItem onClick={() => { onSettingsScales({ symbolLabel: settingsScales.symbolLabel === false }); onClose(); }}>{tick(settingsScales.symbolLabel !== false)}Symbol name on price</MenuItem>
      <MenuItem onClick={() => { onSettingsScales({ lastValue: settingsScales.lastValue === false }); onClose(); }}>{tick(settingsScales.lastValue !== false)}Last price label</MenuItem>
      <MenuItem onClick={() => { onSettingsScales({ countdown: settingsScales.countdown === false }); onClose(); }}>{tick(settingsScales.countdown !== false)}Countdown to bar close</MenuItem>
      <MenuItem onClick={() => { onSettingsScales({ highLow: !settingsScales.highLow }); onClose(); }}>{tick(settingsScales.highLow)}High and low of the view</MenuItem>
      <MenuHead>Position</MenuHead>
      <MenuItem onClick={() => { onScale({ left: !scale.left }); onClose(); }}>Move scale to the {scale.left ? "right" : "left"}</MenuItem>
      <p className="px-3 py-1 text-xs" style={{ color: "var(--text-dim)" }}>Scroll over the price axis to stretch or squeeze prices; drag it to scale; double-click to reset.</p>
    </div>
  );
}

export const STANDARD = CHART_TIMEFRAMES;
