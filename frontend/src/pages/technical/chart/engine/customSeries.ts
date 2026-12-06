// Chart types Lightweight Charts does not draw itself (W2), as custom series: volume candles, HLC area, columns,
// high-low, Kagi, point & figure, and the session profiles (TPO letters, volume profile). Each view draws in media
// coordinates from the bars the library hands it (x per bar, price → y through the converter).
import { customSeriesDefaultOptions, type CustomData, type CustomSeriesOptions, type CustomSeriesWhitespaceData, type ICustomSeriesPaneRenderer,
  type ICustomSeriesPaneView, type PaneRendererCustomData, type PriceToCoordinateConverter, type Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";

export interface Palette { up: string; down: string; line: string; text: string; accent: string }

export interface OhlcvItem extends CustomData<Time> { open: number; high: number; low: number; close: number; volume: number; prev: number; faint?: boolean }
export interface KagiItem extends CustomData<Time> { value: number; from: number; thick: boolean }
export interface PnfItem extends CustomData<Time> { top: number; bottom: number; box: number; up: boolean }
export interface ProfileItem extends CustomData<Time> { o: number; h: number; l: number; c: number; row: number; poc: number; vah: number; val: number; rows: { p: number; n: number; letters?: string }[] }

type Draw<T extends CustomData<Time>> = (ctx: CanvasRenderingContext2D, bars: PaneRendererCustomData<Time, T>["bars"], spacing: number, y: PriceToCoordinateConverter, H: number, k: Palette) => void;

const rgba = (c: string, a: number) => {
  const m = c.match(/(\d+(\.\d+)?)/g);
  if (c.startsWith("#") && c.length === 7) return `rgba(${parseInt(c.slice(1, 3), 16)}, ${parseInt(c.slice(3, 5), 16)}, ${parseInt(c.slice(5, 7), 16)}, ${a})`;
  return m && m.length >= 3 ? `rgba(${m[0]}, ${m[1]}, ${m[2]}, ${a})` : c;
};

class View<T extends CustomData<Time>> implements ICustomSeriesPaneView<Time, T, CustomSeriesOptions> {
  private data: PaneRendererCustomData<Time, T> | null = null;
  constructor(private draw: Draw<T>, private values: (d: T) => number[], private blank: (d: T) => boolean, public k: Palette) {}
  renderer(): ICustomSeriesPaneRenderer {
    return {
      draw: (target: CanvasRenderingTarget2D, y: PriceToCoordinateConverter) => {
        const d = this.data;
        if (!d || !d.visibleRange) return;
        const bars = d.bars.slice(Math.max(0, d.visibleRange.from - 1), d.visibleRange.to + 1);
        target.useMediaCoordinateSpace(({ context, mediaSize }) => { context.save(); this.draw(context, bars, d.barSpacing, y, mediaSize.height, this.k); context.restore(); });
      },
    };
  }
  update(data: PaneRendererCustomData<Time, T>) { this.data = data; }
  priceValueBuilder(row: T) { return this.values(row); }
  isWhitespace(row: T | CustomSeriesWhitespaceData<Time>): row is CustomSeriesWhitespaceData<Time> { return this.blank(row as T); }
  defaultOptions(): CustomSeriesOptions { return { ...customSeriesDefaultOptions, color: this.k.line }; }
}

const num = (v: number | null) => (v === null ? null : v as number);

/** Candle width follows volume: the largest volume in view gets the full bar width. */
const volumeCandles: Draw<OhlcvItem> = (ctx, bars, sp, y, _H, k) => {
  const maxV = Math.max(1, ...bars.map((b) => b.originalData.volume || 0));
  for (const b of bars) {
    const d = b.originalData, w = Math.max(1, sp * 0.95 * Math.max(0.12, (d.volume || 0) / maxV));
    const yo = num(y(d.open)), yc = num(y(d.close)), yh = num(y(d.high)), yl = num(y(d.low));
    if (yo === null || yc === null || yh === null || yl === null) continue;
    const col = d.close >= d.open ? k.up : k.down;
    ctx.strokeStyle = col; ctx.fillStyle = d.faint ? rgba(col, 0.45) : col; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(b.x, yh); ctx.lineTo(b.x, yl); ctx.stroke();
    ctx.fillRect(b.x - w / 2, Math.min(yo, yc), w, Math.max(1, Math.abs(yc - yo)));
  }
};

/** High, low and close lines; green between high and close, red between close and low. */
const hlcArea: Draw<OhlcvItem> = (ctx, bars, _sp, y, _H, k) => {
  const pts = bars.map((b) => ({ x: b.x, h: num(y(b.originalData.high)), l: num(y(b.originalData.low)), c: num(y(b.originalData.close)) }))
    .filter((p): p is { x: number; h: number; l: number; c: number } => p.h !== null && p.l !== null && p.c !== null);
  if (pts.length < 2) return;
  const band = (top: "h" | "c", bot: "c" | "l", fill: string) => {
    ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p[top]) : ctx.moveTo(p.x, p[top])));
    [...pts].reverse().forEach((p) => ctx.lineTo(p.x, p[bot])); ctx.closePath(); ctx.fillStyle = fill; ctx.fill();
  };
  band("h", "c", rgba(k.up, 0.18)); band("c", "l", rgba(k.down, 0.18));
  const line = (key: "h" | "l" | "c", col: string, w: number) => { ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p[key]) : ctx.moveTo(p.x, p[key]))); ctx.strokeStyle = col; ctx.lineWidth = w; ctx.stroke(); };
  line("h", rgba(k.up, 0.8), 1); line("l", rgba(k.down, 0.8), 1); line("c", k.line, 1.5);
};

/** Columns from the bottom of the pane to the close, coloured by the change from the previous close. */
const columns: Draw<OhlcvItem> = (ctx, bars, sp, y, H, k) => {
  for (const b of bars) {
    const d = b.originalData, yc = num(y(d.close));
    if (yc === null) continue;
    ctx.fillStyle = rgba(d.close >= d.prev ? k.up : k.down, d.faint ? 0.4 : 0.75);
    const w = Math.max(1, sp * 0.8);
    ctx.fillRect(b.x - w / 2, yc, w, H - yc);
  }
};

/** A bar from low to high, no open or close ticks. */
const highLow: Draw<OhlcvItem> = (ctx, bars, sp, y, _H, k) => {
  for (const b of bars) {
    const d = b.originalData, yh = num(y(d.high)), yl = num(y(d.low));
    if (yh === null || yl === null) continue;
    ctx.fillStyle = rgba(k.line, d.faint ? 0.45 : 0.85);
    const w = Math.max(1, sp * 0.6);
    ctx.fillRect(b.x - w / 2, yh, w, Math.max(1, yl - yh));
  }
};

/** Kagi: a horizontal step from the last turn, then the vertical move; thick (yang) or thin (yin). */
const kagiDraw: Draw<KagiItem> = (ctx, bars, _sp, y, _H, k) => {
  let px: number | null = null;
  for (const b of bars) {
    const d = b.originalData, yf = num(y(d.from)), yv = num(y(d.value));
    if (yf === null || yv === null) { px = b.x; continue; }
    ctx.strokeStyle = d.thick ? k.up : k.down; ctx.lineWidth = d.thick ? 3 : 1.2;
    ctx.beginPath();
    if (px !== null) { ctx.moveTo(px, yf); ctx.lineTo(b.x, yf); } else ctx.moveTo(b.x, yf);
    ctx.lineTo(b.x, yv); ctx.stroke();
    px = b.x;
  }
};

/** Point & figure: X boxes in rising columns, O boxes in falling ones. */
const pnfDraw: Draw<PnfItem> = (ctx, bars, sp, y, _H, k) => {
  for (const b of bars) {
    const d = b.originalData, w = Math.max(3, Math.min(sp * 0.8, 18));
    ctx.strokeStyle = d.up ? k.up : k.down; ctx.lineWidth = 1.3;
    for (let p = d.bottom; p <= d.top + 1e-9; p += d.box) {
      const y0 = num(y(p + d.box)), y1 = num(y(p));
      if (y0 === null || y1 === null) continue;
      const h = Math.max(2, (y1 - y0) * 0.85), cy = (y0 + y1) / 2;
      if (d.up) { ctx.beginPath(); ctx.moveTo(b.x - w / 2, cy - h / 2); ctx.lineTo(b.x + w / 2, cy + h / 2); ctx.moveTo(b.x + w / 2, cy - h / 2); ctx.lineTo(b.x - w / 2, cy + h / 2); ctx.stroke(); }
      else { ctx.beginPath(); ctx.ellipse(b.x, cy, w / 2, h / 2, 0, 0, Math.PI * 2); ctx.stroke(); }
    }
  }
};

/** A session's profile beside its x: TPO letters, or volume bars; point of control and value area. */
function profileDraw(letters: boolean): Draw<ProfileItem> {
  return (ctx, bars, sp, y, _H, k) => {
    for (const b of bars) {
      const d = b.originalData, left = b.x - sp * 0.45, width = sp * 0.9;
      const maxN = Math.max(1, ...d.rows.map((r) => r.n));
      const yt = num(y(d.vah + d.row)), yb = num(y(d.val));
      if (yt !== null && yb !== null) { ctx.fillStyle = rgba(k.accent, 0.07); ctx.fillRect(left, yt, width, yb - yt); }
      for (const r of d.rows) {
        const y0 = num(y(r.p + d.row)), y1 = num(y(r.p));
        if (y0 === null || y1 === null) continue;
        const h = Math.max(1, y1 - y0), inVa = r.p >= d.val && r.p <= d.vah;
        if (letters && r.letters) {
          const size = Math.max(6, Math.min(11, h * 0.95, width / Math.max(1, r.letters.length) * 1.6));
          ctx.font = `${size}px monospace`; ctx.fillStyle = r.p === d.poc ? k.accent : inVa ? k.text : rgba(k.text, 0.55);
          ctx.fillText(r.letters.slice(0, Math.max(1, Math.floor(width / (size * 0.62)))), left, y1 - 1);
        } else {
          ctx.fillStyle = r.p === d.poc ? rgba(k.accent, 0.85) : rgba(inVa ? k.line : k.text, inVa ? 0.55 : 0.25);
          ctx.fillRect(left, y0 + 0.5, width * (r.n / maxN), Math.max(1, h - 1));
        }
      }
      const yp = num(y(d.poc + d.row / 2));
      if (yp !== null) { ctx.strokeStyle = k.accent; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(left, yp); ctx.lineTo(left + width, yp); ctx.stroke(); }
    }
  };
}

export type CustomKind = "volume_candles" | "hlc_area" | "columns" | "high_low" | "kagi" | "pnf" | "tpo" | "svp";
type AnyItem = OhlcvItem | KagiItem | PnfItem | ProfileItem;

export function makeView(kind: CustomKind, k: Palette): ICustomSeriesPaneView<Time, AnyItem, CustomSeriesOptions> {
  const ohlc = (d: OhlcvItem) => [d.low, d.high, d.close];
  const blankO = (d: OhlcvItem) => d.close === undefined;
  switch (kind) {
    case "volume_candles": return new View<OhlcvItem>(volumeCandles, ohlc, blankO, k) as never;
    case "hlc_area": return new View<OhlcvItem>(hlcArea, ohlc, blankO, k) as never;
    case "columns": return new View<OhlcvItem>(columns, (d) => [d.close], blankO, k) as never;
    case "high_low": return new View<OhlcvItem>(highLow, (d) => [d.low, d.high, d.close], blankO, k) as never;
    case "kagi": return new View<KagiItem>(kagiDraw, (d) => [Math.min(d.value, d.from), Math.max(d.value, d.from), d.value], (d) => d.value === undefined, k) as never;
    case "pnf": return new View<PnfItem>(pnfDraw, (d) => [d.bottom, d.top + d.box, d.up ? d.top + d.box : d.bottom], (d) => d.top === undefined, k) as never;
    case "tpo": return new View<ProfileItem>(profileDraw(true), (d) => [d.l, d.h + d.row, d.c], (d) => d.rows === undefined, k) as never;
    case "svp": return new View<ProfileItem>(profileDraw(false), (d) => [d.l, d.h + d.row, d.c], (d) => d.rows === undefined, k) as never;
  }
}
