// How an indicator looks (colours per line, histogram colours, bands and fills), with TradingView's familiar defaults
// for RSI and MACD; the user's choices are kept on the indicator (spec.style). Indicators without an entry here draw
// in the indicator's single colour, as before.
import type { IndicatorSpec } from "../chartApi";

export interface LineDef { label: string; color: string; width?: 1 | 2 | 3 | 4 }
export interface StudyStyle {
  lines?: Record<string, LineDef>;
  /** four colours: rising above zero, falling above zero, rising below zero, falling below zero */
  hist?: Record<string, { label: string; colors: [string, string, string, string] }>;
  /** one per level the indicator returns, in order; `param` is the input holding its value */
  bands?: { label: string; color: string; param?: string }[];
  fills?: Record<string, { label: string; color: string }>;
  /** TradingView's names for the inputs (the band values are set on the Style tab, as there) */
  inputs?: Record<string, string>;
}

const STOCH_LOOK = (k: string, d: string): StudyStyle => ({
  lines: { k: { label: k, color: "#2962FF" }, d: { label: d, color: "#FF6D00" } },
  bands: [{ label: "Upper Band", color: "#787B86", param: "upper" }, { label: "Middle Band", color: "rgba(120,123,134,0.5)", param: "middle" },
          { label: "Lower Band", color: "#787B86", param: "lower" }],
  fills: { background: { label: "Background", color: "rgba(33,150,243,0.10)" } },
});

export const STYLES: Record<string, StudyStyle> = {
  rsi: {
    lines: { rsi: { label: "RSI", color: "#7E57C2" }, rsi_ma: { label: "RSI-based MA", color: "#F7D84A" } },
    inputs: { length: "RSI Length", source: "Source", ma_type: "Type", ma_length: "MA Length" },
    bands: [{ label: "RSI Upper Band", color: "#787B86", param: "upper" }, { label: "RSI Middle Band", color: "rgba(120,123,134,0.5)", param: "middle" },
            { label: "RSI Lower Band", color: "#787B86", param: "lower" }],
    fills: { background: { label: "RSI Background Fill", color: "rgba(126,87,194,0.10)" }, overbought: { label: "Overbought Gradient Fill", color: "#4CAF50" },
             oversold: { label: "Oversold Gradient Fill", color: "#F23645" } },
  },
  macd: {
    hist: { hist: { label: "Histogram", colors: ["#26A69A", "#B2DFDB", "#FFCDD2", "#FF5252"] } },
    lines: { macd: { label: "MACD", color: "#2962FF" }, signal: { label: "Signal line", color: "#FF6D00" } },
    bands: [{ label: "Zero", color: "rgba(120,123,134,0.5)" }],
    inputs: { fast: "Fast Length", slow: "Slow Length", source: "Source", signal: "Signal Smoothing", osc_ma: "Oscillator MA Type", signal_ma: "Signal Line MA Type" },
  },
  stoch: { ...STOCH_LOOK("%K", "%D"), inputs: { k_length: "%K Length", k_smooth: "%K Smoothing", d_length: "%D Smoothing" } },
  stoch_rsi: { ...STOCH_LOOK("K", "D"), inputs: { k_smooth: "K", d_length: "D", rsi_length: "RSI Length", stoch_length: "Stochastic Length", source: "RSI Source" } },
};

export interface SpecStyle {
  colors?: Record<string, string>;        // line name → colour
  hidden?: string[];                      // line, histogram, band ("band:0") or fill ("fill:background") names turned off
  hist?: Record<string, string[]>;        // histogram name → four colours
  bands?: string[];                       // band colours, in order
  fills?: Record<string, string>;         // fill name → colour
  priceLabels?: boolean;                  // labels on the price scale (default on)
  statusValues?: boolean;                 // values in the legend (default on)
}

export const styleOf = (spec: IndicatorSpec) => (spec as IndicatorSpec & { style?: SpecStyle }).style ?? {};
export const shown = (spec: IndicatorSpec, name: string) => !(styleOf(spec).hidden ?? []).includes(name);

// ── every other indicator: the same colour coding, generated from what it draws (user, 2026-12-07) ──────────────
// first line in the indicator's own colour, the others in distinct TradingView colours (a signal line orange, an
// upper band red, a lower band green), histograms in the four-colour scheme, grey bands, and a light background
// between an oscillator's outer bands.
export const TV_COLORS = ["#2962FF", "#FF6D00", "#089981", "#F23645", "#7E57C2", "#F7D84A", "#00BCD4", "#E91E63"];
const TV_HIST: [string, string, string, string] = ["#26A69A", "#B2DFDB", "#FFCDD2", "#FF5252"];
const NO_FILL = new Set(["adx"]);          // its two levels (20, 25) are thresholds, not a range

export interface Shape { lines: string[]; hist: string[]; levels: number[]; own: boolean }
const SHAPES = new Map<string, Shape>();   // spec key → what the indicator drew last
export const rememberShape = (key: string, s: Shape) => { SHAPES.set(key, s); };

const pretty = (n: string) => (n.length <= 2 ? n.toUpperCase() : n.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()));
const rgba = (c: string, a: number) => {
  const m = /^#([0-9a-f]{6})$/i.exec(c);
  if (!m) return c;
  const v = parseInt(m[1], 16);
  return `rgba(${v >> 16}, ${(v >> 8) & 255}, ${v & 255}, ${a})`;
};

function generated(spec: IndicatorSpec): StudyStyle {
  const sh = SHAPES.get(spec.key);
  if (!sh) return {};
  const used = new Set<string>([spec.color.toLowerCase()]);
  const pick = (want?: string) => {
    const c = want && !used.has(want.toLowerCase()) ? want : TV_COLORS.find((x) => !used.has(x.toLowerCase())) ?? spec.color;
    used.add(c.toLowerCase());
    return c;
  };
  // a signal line, an upper and a lower band keep their own colours; the first other line is the indicator's own
  const named = (n: string) => (/signal/i.test(n) ? "#FF6D00" : /upper/i.test(n) ? "#F23645" : /lower/i.test(n) ? "#089981" : undefined);
  const main = sh.lines.find((n) => !named(n)) ?? sh.lines[0];
  const lines: Record<string, LineDef> = {};
  for (const n of sh.lines) lines[n] = { label: pretty(n), color: n === main ? spec.color : "" };
  for (const n of sh.lines) if (n !== main) lines[n].color = pick(named(n));
  const hist = Object.fromEntries(sh.hist.map((n) => [n, { label: pretty(n), colors: TV_HIST }]));
  const mid = (v: number, k: number) => v === 0 || (sh.levels.length === 3 && k === 1);
  const bands = sh.levels.map((v, k) => ({ label: `Level ${v}`, color: mid(v, k) ? "rgba(120,123,134,0.5)" : "#787B86" }));
  const first = main ? lines[main].color : spec.color;
  const fills = sh.own && sh.levels.length >= 2 && !NO_FILL.has(spec.id) ? { background: { label: "Background", color: rgba(first, 0.08) } } : undefined;
  return { lines, hist, bands, fills };
}

/** How an indicator looks: its TradingView entry above, or the generated one. */
export const lookOf = (spec: IndicatorSpec): StudyStyle => STYLES[spec.id] ?? generated(spec);

/** The colour of one of an indicator's lines: the user's choice, then the indicator's look. */
export function lineColor(spec: IndicatorSpec, name: string): string | null {
  return styleOf(spec).colors?.[name] ?? lookOf(spec).lines?.[name]?.color ?? null;
}
export function histColors(spec: IndicatorSpec, name: string): string[] | null {
  return styleOf(spec).hist?.[name] ?? lookOf(spec).hist?.[name]?.colors ?? null;
}
export function bandColor(spec: IndicatorSpec, i: number): string | null {
  return styleOf(spec).bands?.[i] ?? lookOf(spec).bands?.[i]?.color ?? null;
}
export function fillColor(spec: IndicatorSpec, name: string): string | null {
  return styleOf(spec).fills?.[name] ?? lookOf(spec).fills?.[name]?.color ?? null;
}
