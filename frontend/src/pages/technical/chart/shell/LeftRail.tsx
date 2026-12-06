// The left tool rail: drawing tools in groups, each with a fly-out listing the group's tools and their shortcuts.
// The group button repeats the tool used last from that group. W3/W4 add the remaining groups and tools.
import { useEffect, useRef, useState } from "react";
import type { DrawKind } from "../drawings/DrawingsPrimitive";
import { Icon } from "./icons";
import { box } from "./Menus";

interface Tool { id: DrawKind; label: string; key?: string }
interface Group { id: string; label: string; icon: () => JSX.Element; tools: Tool[] }

export const GROUPS: Group[] = [
  { id: "lines", label: "Lines", icon: Icon.trend, tools: [
    { id: "trendline", label: "Trendline", key: "⌥T" }, { id: "ray", label: "Ray" },
    { id: "hline", label: "Horizontal line", key: "⌥H" }, { id: "vline", label: "Vertical line", key: "⌥V" }] },
  { id: "fib", label: "Fibonacci", icon: Icon.fib, tools: [
    { id: "fib_retracement", label: "Fib retracement", key: "⌥F" }, { id: "fib_extension", label: "Trend-based fib extension" }] },
  { id: "channels", label: "Channels", icon: Icon.channel, tools: [
    { id: "channel", label: "Parallel channel" }, { id: "regression", label: "Regression trend" }] },
  { id: "shapes", label: "Shapes", icon: Icon.rect, tools: [{ id: "rect", label: "Rectangle", key: "⌥⇧R" }] },
  { id: "brush", label: "Brushes", icon: Icon.brush, tools: [{ id: "freehand", label: "Brush" }] },
  { id: "arrows", label: "Arrows", icon: Icon.arrow, tools: [{ id: "arrow", label: "Arrow" }] },
  { id: "text", label: "Text and notes", icon: Icon.text, tools: [{ id: "text", label: "Text" }] },
  { id: "measure", label: "Measure", icon: Icon.measure, tools: [{ id: "measure", label: "Measure: price, %, bars, sessions" }] },
];

const btn = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: on ? "rgba(var(--accent-gold-rgb),0.15)" : undefined });

export function LeftRail({ tool, setTool }: { tool: DrawKind | null; setTool: (t: DrawKind | null) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  const [lastUsed, setLastUsed] = useState<Record<string, DrawKind>>({});
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(null); };
    window.addEventListener("mousedown", out);
    return () => window.removeEventListener("mousedown", out);
  }, [open]);
  const pick = (g: Group, t: DrawKind) => { setLastUsed((m) => ({ ...m, [g.id]: t })); setTool(tool === t ? null : t); setOpen(null); };
  return (
    <nav ref={ref} role="toolbar" aria-label="Drawing tools" className="flex flex-col items-center gap-0.5 py-2 px-1 shrink-0" style={{ borderRight: "1px solid var(--border-subtle)" }}>
      <button title="Cross (pointer)" aria-label="Cross" onClick={() => setTool(null)} className="p-1.5 rounded" style={btn(tool === null)}><Icon.cross /></button>
      <div className="w-6 my-1" style={{ borderTop: "1px solid var(--border-subtle)" }} />
      {GROUPS.map((g) => {
        const current = lastUsed[g.id] ?? g.tools[0].id;
        const inGroup = g.tools.some((t) => t.id === tool);
        return (
          <div key={g.id} className="relative flex items-center">
            <button title={`${g.tools.find((t) => t.id === current)?.label} (${g.label})`} aria-label={g.tools.find((t) => t.id === current)?.label}
                    onClick={() => pick(g, current)} className="p-1.5 rounded" style={btn(inGroup)}><g.icon /></button>
            {g.tools.length > 1 && (
              <button aria-label={`${g.label}: more tools`} title={`${g.label}: more tools`} onClick={() => setOpen(open === g.id ? null : g.id)}
                      className="absolute -right-2 text-[10px] leading-none" style={{ color: "var(--text-dim)" }}>›</button>
            )}
            {open === g.id && (
              <div role="menu" aria-label={g.label} className="absolute left-10 top-0 z-50 w-64 rounded-lg p-1 shadow-xl text-sm" style={box}>
                <p className="eyebrow px-3 pt-1 pb-1">{g.label}</p>
                {g.tools.map((t) => (
                  <button key={t.id} role="menuitem" onClick={() => pick(g, t.id)} className="w-full flex items-center justify-between px-3 py-1.5 rounded" style={btn(t.id === tool)}>
                    <span>{t.label}</span>{t.key && <span className="text-xs" style={{ color: "var(--text-dim)" }}>{t.key}</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </nav>
  );
}
