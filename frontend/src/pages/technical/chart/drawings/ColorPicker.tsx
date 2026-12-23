// The colour grid with custom colours and opacity (TradingView's), used by the quick menu and the settings dialog.
import { useRef, useState } from "react";
import { PALETTE } from "./palette";

const KEY = "chart_custom_colors_v1";
const load = (): string[] => { try { return (JSON.parse(localStorage.getItem(KEY) ?? "[]") as string[]).slice(0, 20); } catch { return []; } };

export function ColorGrid({ value, onPick, opacity, onOpacity }: { value?: string; onPick: (c: string) => void; opacity?: number; onOpacity?: (n: number) => void }) {
  const [custom, setCustom] = useState(load);
  const input = useRef<HTMLInputElement>(null);
  const on = (c: string) => value?.toLowerCase() === c;
  const swatch = (c: string) => <button key={c} aria-label={c} aria-pressed={on(c)} title={c} className="dl-swatch" style={{ background: c }} onClick={() => onPick(c)} />;
  const add = (c: string) => { onPick(c); setCustom((cur) => { const next = [c, ...cur.filter((x) => x !== c)].slice(0, 20); localStorage.setItem(KEY, JSON.stringify(next)); return next; }); };
  return (
    <div>
      <div className="dl-swatches">{PALETTE.flat().map(swatch)}</div>
      <div className="dl-swatches" style={{ marginTop: 8 }}>
        {custom.map(swatch)}
        <button aria-label="Add a custom colour" title="Add a custom colour" className="dl-swatch add" onClick={() => input.current?.click()}>+</button>
        <input ref={input} type="color" aria-label="Custom colour" defaultValue={value?.startsWith("#") && value.length === 7 ? value : "#2962ff"} onChange={(e) => onPick(e.target.value)} onBlur={(e) => add(e.target.value)} style={{ width: 0, height: 0, opacity: 0, position: "absolute" }} />
      </div>
      {onOpacity && (
        <label className="dl-opacity"><span>Opacity</span>
          <input type="range" min={0} max={100} aria-label="Opacity" value={Math.round((opacity ?? 1) * 100)} onChange={(e) => onOpacity(Number(e.target.value) / 100)} />
          <span className="num">{Math.round((opacity ?? 1) * 100)}%</span></label>
      )}
    </div>
  );
}
