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
}

export const STYLES: Record<string, StudyStyle> = {
  rsi: {
    lines: { rsi: { label: "RSI", color: "#7E57C2" }, rsi_ma: { label: "RSI-based MA", color: "#F7D84A" } },
    bands: [{ label: "RSI Upper Band", color: "#787B86", param: "upper" }, { label: "RSI Middle Band", color: "rgba(120,123,134,0.5)", param: "middle" },
            { label: "RSI Lower Band", color: "#787B86", param: "lower" }],
    fills: { background: { label: "RSI Background Fill", color: "rgba(126,87,194,0.10)" }, overbought: { label: "Overbought Gradient Fill", color: "#4CAF50" },
             oversold: { label: "Oversold Gradient Fill", color: "#F23645" } },
  },
  macd: {
    hist: { hist: { label: "Histogram", colors: ["#26A69A", "#B2DFDB", "#FFCDD2", "#FF5252"] } },
    lines: { macd: { label: "MACD", color: "#2962FF" }, signal: { label: "Signal line", color: "#FF6D00" } },
    bands: [{ label: "Zero", color: "rgba(120,123,134,0.5)" }],
  },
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

/** The colour of one of an indicator's lines: the user's choice, the indicator's default, or the single colour. */
export function lineColor(spec: IndicatorSpec, name: string): string | null {
  return styleOf(spec).colors?.[name] ?? STYLES[spec.id]?.lines?.[name]?.color ?? null;
}
export function histColors(spec: IndicatorSpec, name: string): string[] | null {
  return styleOf(spec).hist?.[name] ?? STYLES[spec.id]?.hist?.[name]?.colors ?? null;
}
export function bandColor(spec: IndicatorSpec, i: number): string | null {
  return styleOf(spec).bands?.[i] ?? STYLES[spec.id]?.bands?.[i]?.color ?? null;
}
export function fillColor(spec: IndicatorSpec, name: string): string | null {
  return styleOf(spec).fills?.[name] ?? STYLES[spec.id]?.fills?.[name]?.color ?? null;
}
