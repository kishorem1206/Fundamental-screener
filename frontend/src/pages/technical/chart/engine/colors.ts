// Theme colours for the canvas chart. Canvas cannot read CSS variables, so each token is resolved through a probe
// element into a plain "rgb(r, g, b)" string, and re-read when the theme switches.
import { useEffect, useState } from "react";

/** A CSS colour (variables allowed) as the plain rgb() string a canvas understands. */
export function resolve(css: string): string {
  const probe = document.createElement("span");
  probe.style.color = css;
  probe.style.display = "none";
  document.body.appendChild(probe);
  const out = getComputedStyle(probe).color;
  probe.remove();
  return out || "rgb(128, 128, 128)";
}

export function alpha(rgb: string, a: number): string {
  const m = rgb.match(/(\d+(\.\d+)?)/g);
  return m && m.length >= 3 ? `rgba(${m[0]}, ${m[1]}, ${m[2]}, ${a})` : rgb;
}

export interface ChartColors { up: string; down: string; text: string; grid: string; border: string; line: string; accent: string; bg: string }

export function readColors(): ChartColors {
  return {
    up: resolve("rgb(var(--tw-green-500))"), down: resolve("rgb(var(--tw-red-500))"),
    text: resolve("var(--text-muted)"), grid: resolve("rgba(var(--overlay-rgb), 0.06)"), border: resolve("var(--border-subtle)"),
    line: resolve("rgb(var(--accent-sky-rgb))"), accent: resolve("var(--accent-gold)"), bg: resolve("var(--bg-card)"),
  };
}

export function useChartColors(): ChartColors {
  const [colors, setColors] = useState<ChartColors>(() => readColors());
  useEffect(() => {
    const obs = new MutationObserver(() => setColors(readColors()));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
    return () => obs.disconnect();
  }, []);
  return colors;
}
