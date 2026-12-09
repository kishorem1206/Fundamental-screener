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

export interface ChartColors {
  up: string; down: string; volMa: string; text: string; grid: string; border: string; line: string; accent: string; bg: string;
  volUp: string; volDown: string;               // volume bars
  priceLine: string | null;                     // the last-price line and label (null: the last candle's colour)
  trendline: string | null;                     // the Trendline Pressure lines (null: red, or green once broken)
  event: string | null;                         // the E / D / S markers (null: one colour each)
  panel: string;                                // the background behind the chart (markers are filled with it)
}

/** A page's own chart colour (the Daylight page sets these on <html>), or null. */
const token = (name: string): string | null => {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return v ? resolve(v) : null;
};

export function readColors(): ChartColors {
  // TradingView's candle colours (user, 7 Dec 2026), unless the page sets its own; the volume MA in the text colour
  const up = token("--chart-up") ?? "rgb(8, 153, 129)", down = token("--chart-down") ?? "rgb(242, 54, 69)";
  return {
    up, down, volMa: token("--chart-vol-ma") ?? resolve("var(--text-primary)"),
    text: token("--chart-text") ?? resolve("var(--text-muted)"), grid: token("--chart-grid") ?? resolve("rgba(var(--overlay-rgb), 0.06)"),
    border: token("--chart-border") ?? resolve("var(--border-subtle)"),
    line: resolve("rgb(var(--accent-sky-rgb))"), accent: resolve("var(--accent-gold)"), bg: resolve("var(--bg-card)"),
    volUp: token("--chart-vol-up") ?? alpha(up, 0.5), volDown: token("--chart-vol-down") ?? alpha(down, 0.5),
    priceLine: token("--chart-price-line"), trendline: token("--chart-trendline"), event: token("--chart-event"),
    panel: token("--chart-panel") ?? resolve("var(--bg-card)"),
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
