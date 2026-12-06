// Drawing tools and the selected drawing's settings (colour, width, text, timeframe scope, lock, delete).
import type { ChartTf } from "../chartApi";
import type { DrawKind, Drawing } from "./DrawingsPrimitive";

const TOOLS: { id: DrawKind; label: string; title: string }[] = [
  { id: "trendline", label: "╱", title: "Trendline (2 clicks)" }, { id: "ray", label: "↗", title: "Ray (2 clicks)" },
  { id: "hline", label: "─", title: "Horizontal line (1 click)" }, { id: "vline", label: "│", title: "Vertical line (1 click)" },
  { id: "channel", label: "▱", title: "Parallel channel (3 clicks)" }, { id: "rect", label: "▭", title: "Rectangle / zone (2 clicks)" },
  { id: "fib_retracement", label: "Fib", title: "Fibonacci retracement (2 clicks)" }, { id: "fib_extension", label: "FibX", title: "Fibonacci extension (3 clicks)" },
  { id: "regression", label: "Reg", title: "Regression channel on closes (2 clicks)" }, { id: "arrow", label: "➚", title: "Arrow (2 clicks)" },
  { id: "text", label: "T", title: "Text (1 click, then edit)" }, { id: "freehand", label: "✎", title: "Freehand (drag)" },
  { id: "measure", label: "↕%", title: "Measure: price, %, bars, sessions, max fall/rise (2 clicks)" },
];
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export function DrawingBar({ tool, setTool, selected, update, remove, tf, count, hideTools }: {
  tool: DrawKind | null; setTool: (t: DrawKind | null) => void; selected: Drawing | null; update: (p: Partial<Drawing>) => void; remove: () => void; tf: ChartTf; count: number;
  hideTools?: boolean;                 // W1: the tools are on the left rail; this bar only edits the selected drawing
}) {
  return (
    <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label={hideTools ? "Drawing settings" : "Drawing tools"}>
      {!hideTools && TOOLS.map((t) => (
        <button key={t.id} title={t.title} aria-label={t.title} aria-pressed={tool === t.id} className="stage-pill text-xs px-2"
                onClick={() => setTool(tool === t.id ? null : t.id)}>{t.label}</button>
      ))}
      <span className="text-xs ml-1" style={{ color: "var(--text-dim)" }}>{tool ? "Click on the chart · Esc cancels" : `${count} drawing${count === 1 ? "" : "s"}`}</span>
      {selected && (
        <span className="flex items-center gap-2 ml-3 text-xs px-2 py-1 rounded" style={box} role="group" aria-label="Selected drawing">
          <input type="color" value={selected.style.color} onChange={(e) => update({ style: { ...selected.style, color: e.target.value } })} aria-label="Colour" className="w-5 h-5 p-0 border-0 bg-transparent" />
          <select value={selected.style.width ?? 1.5} onChange={(e) => update({ style: { ...selected.style, width: Number(e.target.value) } })} aria-label="Line width" style={box}>
            {[1, 1.5, 2, 3].map((w) => <option key={w} value={w}>{w}px</option>)}
          </select>
          {selected.kind === "text" && <input value={selected.text ?? ""} onChange={(e) => update({ text: e.target.value })} aria-label="Text" className="px-1 w-40" style={box} />}
          <select value={selected.tf_scope === "all" ? "all" : "tf"} onChange={(e) => update({ tf_scope: e.target.value === "all" ? "all" : tf })} aria-label="Shown on" style={box}>
            <option value="all">All timeframes</option><option value="tf">{selected.tf_scope === "all" ? tf : selected.tf_scope} only</option>
          </select>
          <label className="flex items-center gap-1"><input type="checkbox" checked={selected.locked} onChange={(e) => update({ locked: e.target.checked })} />Lock</label>
          <button onClick={remove} disabled={selected.locked} style={{ color: "var(--accent-red)" }}>Delete</button>
        </span>
      )}
    </div>
  );
}
