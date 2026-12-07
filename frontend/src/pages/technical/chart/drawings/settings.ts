// Drawing settings (D2): which settings each tool has, and the shared helpers that apply them when a drawing is
// drawn. Everything lives in the drawing's `style` JSON (chart_drawings.style); a key that is absent means today's
// behaviour, so drawings saved before D2 look exactly as they did. Sections follow TradingView's settings dialog
// (Style, Text, Coordinates, Visibility; docs/development/TRADINGVIEW_DRAWING_PARITY_AUDIT.md, G1, G2, G4–G6, G8).
import type { Drawing, Style, XY } from "./tools";

export type LineStyle = "solid" | "dashed" | "dotted";
export type End = "normal" | "arrow";
export type TextAlign = "left" | "center" | "right";

/** Settings D2 adds to a drawing's style. */
export interface StyleX extends Style {
  opacity?: number;                 // line opacity 0..1
  lineStyle?: LineStyle;            // replaces the old `dash` flag (still read)
  leftEnd?: End; rightEnd?: End;
  extendLeft?: boolean; extendRight?: boolean;
  middlePoint?: boolean;
  priceLabels?: boolean;            // the points' prices on the price axis
  bg?: string; bgOpacity?: number;  // background colour and opacity, separate from the line
  textColor?: string; bold?: boolean; italic?: boolean; textAlign?: TextAlign;
  textBg?: string; textBorder?: string; wrap?: boolean;
}
export const styleX = (d: Drawing) => d.style as StyleX;

export type Section = "line" | "color" | "ends" | "extend" | "middle" | "priceLabels" | "background" | "text" | "textBox" | "coordinates" | "visibility";

/** Line tools in TradingView's trendline family: ends, extend, middle point, price labels, text along the line. */
export const LINE_FAMILY = new Set(["trendline", "ray", "info_line", "extended_line", "trend_angle", "arrow"]);
const HORIZONTAL = new Set(["hline", "horizontal_ray"]);
const VERTICAL = new Set(["vline", "crossline"]);
const CHANNELS = new Set(["channel", "flat_channel", "disjoint_channel", "regression"]);
const FILLED_SHAPES = new Set(["rect", "rotated_rect", "circle", "ellipse", "triangle", "arc", "polyline", "freehand"]);
const CURVES = new Set(["curve", "double_curve", "path"]);
const FIXED_MARKS = new Set(["arrow_up", "arrow_down", "flag_mark", "emoji", "idea", "pin", "arrow_marker", "image"]);
/** Tools that are text boxes: font, background, border, wrap. */
export const TEXT_BOXES = new Set(["text", "note", "price_note", "callout", "comment", "price_label", "signpost", "table"]);
const LEVEL_TOOLS = new Set(["fib_retracement", "fib_extension", "fib_channel", "fib_time_zone", "fib_speed_fan", "trend_fib_time", "fib_circles",
  "fib_spiral", "fib_speed_arcs", "fib_wedge", "pitchfan", "pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork",
  "gann_box", "gann_square_fixed", "gann_square", "gann_fan"]);
const FILLED_LEVELS = new Set(["fib_speed_fan", "pitchfork", "schiff_pitchfork", "modified_schiff_pitchfork", "inside_pitchfork", "gann_box", "gann_square_fixed", "gann_square"]);
const PATTERNS = new Set(["xabcd", "cypher", "abcd", "triangle_pattern", "three_drives", "head_shoulders", "elliott_impulse", "elliott_correction",
  "elliott_triangle", "elliott_double_combo", "elliott_triple_combo"]);
const FILLED_PATTERNS = new Set(["xabcd", "cypher"]);
const MEASURES = new Set(["price_range", "date_range", "measure"]);

/** The settings sections a tool has. Every tool has Coordinates and Visibility. */
export function sectionsFor(kind: string): Set<Section> {
  const s = new Set<Section>(["coordinates", "visibility"]);
  const add = (...x: Section[]) => x.forEach((v) => s.add(v));
  if (LINE_FAMILY.has(kind)) add("line", "ends", "extend", "middle", "priceLabels", "text");
  else if (HORIZONTAL.has(kind)) add("line", "priceLabels", "text");
  else if (VERTICAL.has(kind)) add("line", "text");
  else if (CHANNELS.has(kind)) add("line", "background", "extend", "text");
  else if (kind === "rect") add("line", "background", "extend", "text");
  else if (FILLED_SHAPES.has(kind)) add("line", "background");
  else if (CURVES.has(kind)) add("line", "ends", ...(kind === "path" ? [] : ["background" as Section]));
  else if (kind === "highlighter") add("color");
  else if (FIXED_MARKS.has(kind)) add("color", ...(kind === "arrow_marker" || kind === "arrow_up" || kind === "arrow_down" ? ["textBox" as Section] : []));
  else if (TEXT_BOXES.has(kind)) add("color", "textBox");
  else if (LEVEL_TOOLS.has(kind)) add("line", ...(FILLED_LEVELS.has(kind) ? ["background" as Section] : []));
  else if (PATTERNS.has(kind)) add("line", "textBox", ...(FILLED_PATTERNS.has(kind) ? ["background" as Section] : []));
  else if (MEASURES.has(kind)) add("background", "text");
  else add("line");                                               // cycles, forecasting, volume-based
  return s;
}

// ── applying the settings ───────────────────────────────────────────────────────────────────────────────────────
export function rgba(c: string, a: number): string {
  const m = c.replace("#", "").match(/.{2}/g);
  if (c.startsWith("#") && m && m.length >= 3) return `rgba(${parseInt(m[0], 16)}, ${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${a})`;
  const r = c.match(/rgba?\(([^)]+)\)/);
  if (r) { const p = r[1].split(",").map((x) => x.trim()); return `rgba(${p[0]}, ${p[1]}, ${p[2]}, ${a})`; }
  return c;
}

/** The line colour with its opacity. */
export const strokeOf = (d: Drawing) => { const s = styleX(d); return s.opacity === undefined || s.opacity >= 1 ? s.color : rgba(s.color, s.opacity); };

/** The dash pattern for the line style (the old `dash: true` reads as dashed). */
export function dashOf(d: Drawing): number[] {
  const s = styleX(d), ls = s.lineStyle ?? (s.dash ? "dashed" : "solid");
  return ls === "dashed" ? [6, 4] : ls === "dotted" ? [1.5, 3] : [];
}

/** A fill: the background colour and opacity when set, else the line colour at the tool's own alpha (as before D2). */
export function bgOf(d: Drawing, alpha: number): string {
  const s = styleX(d);
  return s.bg ? rgba(s.bg, s.bgOpacity ?? alpha) : rgba(s.color, s.bgOpacity ?? alpha);
}

/** The font for a drawing's text. */
export function fontOf(d: Drawing, size: number): string {
  const s = styleX(d);
  return `${s.italic ? "italic " : ""}${s.bold ? "bold " : ""}${size}px sans-serif`;
}

/** Where a segment a → b reaches when extended (left = before a, right = beyond b) to the pane's edges. */
export function extendSegment(a: XY, b: XY, W: number, H: number, left: boolean, right: boolean): [XY, XY] {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const far = (from: XY, sx: number, sy: number): XY => {
    if (Math.abs(sx) < 1e-9) return [from[0], sy > 0 ? H : 0];
    const k = ((sx > 0 ? W : 0) - from[0]) / sx;
    return [from[0] + sx * k, from[1] + sy * k];
  };
  return [left ? far(a, -dx, -dy) : a, right ? far(b, dx, dy) : b];
}

/** The two ends a line tool draws, with its extend settings (ray: right always; extended line: both unless turned off). */
export function lineEnds(d: Drawing, a: XY, b: XY, W: number, H: number): [XY, XY] {
  const s = styleX(d);
  const left = d.kind === "extended_line" ? s.extendLeft !== false : !!s.extendLeft;
  const right = d.kind === "extended_line" || d.kind === "ray" ? s.extendRight !== false || d.kind === "ray" : !!s.extendRight;
  return extendSegment(a, b, W, H, left, right);
}

export function arrowHead(ctx: CanvasRenderingContext2D, from: XY, to: XY, size = 10) {
  const ang = Math.atan2(to[1] - from[1], to[0] - from[0]);
  ctx.save(); ctx.setLineDash([]);
  ctx.beginPath(); ctx.moveTo(to[0], to[1]);
  ctx.lineTo(to[0] - size * Math.cos(ang - 0.4), to[1] - size * Math.sin(ang - 0.4));
  ctx.lineTo(to[0] - size * Math.cos(ang + 0.4), to[1] - size * Math.sin(ang + 0.4));
  ctx.closePath(); ctx.fillStyle = ctx.strokeStyle as string; ctx.fill(); ctx.restore();
}

/** What every tool with these sections gets drawn on top of its own rendering: arrow ends, the middle point and the
 *  text along the line or inside the shape. */
export function decorate(ctx: CanvasRenderingContext2D, d: Drawing, P: XY[], W: number, H: number, ownText: boolean) {
  const s = styleX(d), sec = sectionsFor(d.kind);
  // one-point lines: text runs along the line they draw
  if (P.length === 1 && sec.has("text") && d.text) {
    const [x, y] = P[0];
    const span: [XY, XY] = d.kind === "hline" || d.kind === "crossline" ? [[0, y], [W, y]] : d.kind === "horizontal_ray" ? [[x, y], [W, y]] : [[x, H], [x, 0]];
    return decorate(ctx, { ...d, kind: "trendline", style: { ...s, middlePoint: false, leftEnd: undefined, rightEnd: undefined } as StyleX }, span, W, H, false);
  }
  if (P.length < 2) return;
  const [a, b] = LINE_FAMILY.has(d.kind) ? lineEnds(d, P[0], P[1], W, H) : [P[0], P[P.length - 1]];
  if (sec.has("ends")) {
    const tail = CURVES.has(d.kind) ? P[P.length - 2] ?? P[0] : a;
    if (s.rightEnd === "arrow") arrowHead(ctx, tail, b, 9 + (s.width ?? 1.5));
    if (s.leftEnd === "arrow") arrowHead(ctx, CURVES.has(d.kind) ? P[1] : b, a, 9 + (s.width ?? 1.5));
  }
  if (sec.has("middle") && s.middlePoint) {
    const m: XY = [(P[0][0] + P[1][0]) / 2, (P[0][1] + P[1][1]) / 2];
    ctx.save(); ctx.setLineDash([]); ctx.fillStyle = strokeOf(d); ctx.beginPath(); ctx.arc(m[0], m[1], 3.5, 0, Math.PI * 2); ctx.fill(); ctx.restore();
  }
  if (sec.has("text") && !ownText && d.text) {
    ctx.save(); ctx.setLineDash([]);
    ctx.font = fontOf(d, s.size ?? 13); ctx.fillStyle = s.textColor ?? s.color;
    const align = s.textAlign ?? "center";
    if (d.kind === "rect" || MEASURES.has(d.kind) || CHANNELS.has(d.kind)) {
      const x0 = Math.min(P[0][0], P[1][0]), x1 = Math.max(P[0][0], P[1][0]), y = (P[0][1] + P[1][1]) / 2;
      ctx.textAlign = align; ctx.textBaseline = "middle";
      ctx.fillText(d.text, align === "left" ? x0 + 6 : align === "right" ? x1 - 6 : (x0 + x1) / 2, y);
    } else {
      const [p, q] = [P[0], P[1]], f = align === "left" ? 0.1 : align === "right" ? 0.9 : 0.5;
      const x = p[0] + (q[0] - p[0]) * f, y = p[1] + (q[1] - p[1]) * f, ang = Math.atan2(q[1] - p[1], q[0] - p[0]);
      const up = Math.abs(ang) > Math.PI / 2 ? ang + Math.PI : ang;
      ctx.translate(x, y); ctx.rotate(up); ctx.textAlign = "center"; ctx.textBaseline = "bottom";
      ctx.fillText(d.text, 0, -4);
    }
    ctx.restore();
  }
}

/** Defaults for a new drawing (TradingView's, D0 V18): most tools blue; a few keep their own. */
export const DEFAULT_COLOR = "#2962FF";
export const KIND_COLORS: Record<string, string> = { rect: "#9c27b0", polyline: "#00bcd4", fib_spiral: "#00bcd4", cyclic_lines: "#80ccdb", sine_line: "#159980", time_cycles: "#159980" };
