// Renders the user's drawings on the price pane (a Lightweight Charts series primitive). Geometry comes from candle
// time and price through the Mapper; nothing is stored as pixels.
import type { IPrimitivePaneRenderer, IPrimitivePaneView, ISeriesPrimitive, SeriesAttachedParameter, Time } from "lightweight-charts";
import type { CanvasRenderingTarget2D } from "fancy-canvas";
import type { ChartCandle } from "../chartApi";
import type { Mapper, Pt } from "./geometry";
import { measure } from "./measure";

export type DrawKind = "trendline" | "ray" | "hline" | "vline" | "channel" | "rect" | "fib_retracement" | "fib_extension" | "text" | "arrow" | "measure" | "freehand" | "regression";
export interface Drawing { id: string; stock_id: string; tf_scope: string; kind: DrawKind; points: Pt[]; style: { color: string; width?: number }; text?: string | null; locked: boolean; version: number }

export const FIB_RET = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
export const FIB_EXT = [0, 0.618, 1, 1.272, 1.618, 2, 2.618];

export interface DrawState { drawings: Drawing[]; selected: string | null; draft: Drawing | null; candles: ChartCandle[]; mapper: Mapper | null; text: string }

function rgba(hex: string, a: number) {
  const m = hex.replace("#", "").match(/.{2}/g);
  return m && m.length >= 3 ? `rgba(${parseInt(m[0], 16)}, ${parseInt(m[1], 16)}, ${parseInt(m[2], 16)}, ${a})` : hex;
}

const fmt = (x: number, d = 2) => x.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });

/** Closes inside [t0, t1] fitted by least squares; returns the line and the standard deviation of the residuals. */
export function regression(cands: ChartCandle[], t0: number, t1: number) {
  const pts = cands.filter((c) => c.t >= Math.min(t0, t1) && c.t <= Math.max(t0, t1));
  if (pts.length < 2) return null;
  const n = pts.length, xs = pts.map((_, i) => i), ys = pts.map((c) => c.c);
  const mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
  const slope = xs.reduce((s, x, i) => s + (x - mx) * (ys[i] - my), 0) / xs.reduce((s, x) => s + (x - mx) ** 2, 0);
  const icpt = my - slope * mx;
  const sd = Math.sqrt(ys.reduce((s, y, i) => s + (y - (icpt + slope * xs[i])) ** 2, 0) / n);
  return { start: { t: pts[0].t, p: icpt }, end: { t: pts[n - 1].t, p: icpt + slope * (n - 1) }, sd };
}

class Renderer implements IPrimitivePaneRenderer {
  constructor(private s: DrawState) {}
  draw(target: CanvasRenderingTarget2D) {
    const { mapper } = this.s;
    if (!mapper) return;
    target.useMediaCoordinateSpace(({ context: ctx, mediaSize }) => {
      const all = this.s.draft ? [...this.s.drawings, this.s.draft] : this.s.drawings;
      for (const d of all) this.one(ctx, d, mapper, mediaSize.width, mediaSize.height, d.id === this.s.selected || d === this.s.draft);
    });
  }

  private one(ctx: CanvasRenderingContext2D, d: Drawing, m: Mapper, W: number, H: number, sel: boolean) {
    const xy = (p: Pt): [number, number] | null => { const x = m.toX(p.t), y = m.toY(p.p); return x === null || y === null ? null : [x, y]; };
    const P = d.points.map(xy);
    if (P.some((p) => p === null) && d.kind !== "freehand") return;
    const pts = P as [number, number][];
    const col = d.style.color || "#f5b942";
    ctx.save();
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = d.style.width ?? 1.5; ctx.font = "11px sans-serif";
    const line = (a: [number, number], b: [number, number]) => { ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); };
    const label = (txt: string, x: number, y: number, align: CanvasTextAlign = "left") => { ctx.textAlign = align; ctx.fillText(txt, x, y); };
    const extend = (a: [number, number], b: [number, number]): [number, number] => {
      const dx = b[0] - a[0], dy = b[1] - a[1];
      if (Math.abs(dx) < 1e-6) return [b[0], dy > 0 ? H : 0];
      const k = ((dx > 0 ? W : 0) - a[0]) / dx;
      return [a[0] + dx * k, a[1] + dy * k];
    };
    switch (d.kind) {
      case "trendline": if (pts[1]) line(pts[0], pts[1]); break;
      case "ray": if (pts[1]) line(pts[0], extend(pts[0], pts[1])); break;
      case "arrow": if (pts[1]) {
        line(pts[0], pts[1]);
        const ang = Math.atan2(pts[1][1] - pts[0][1], pts[1][0] - pts[0][0]);
        ctx.beginPath(); ctx.moveTo(pts[1][0], pts[1][1]);
        ctx.lineTo(pts[1][0] - 10 * Math.cos(ang - 0.4), pts[1][1] - 10 * Math.sin(ang - 0.4));
        ctx.lineTo(pts[1][0] - 10 * Math.cos(ang + 0.4), pts[1][1] - 10 * Math.sin(ang + 0.4));
        ctx.closePath(); ctx.fill();
      } break;
      case "hline": line([0, pts[0][1]], [W, pts[0][1]]); label(fmt(d.points[0].p), W - 4, pts[0][1] - 3, "right"); break;
      case "vline": line([pts[0][0], 0], [pts[0][0], H]); break;
      case "rect": if (pts[1]) {
        ctx.fillStyle = rgba(col, 0.12); ctx.fillRect(pts[0][0], pts[0][1], pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]);
        ctx.strokeRect(pts[0][0], pts[0][1], pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]);
      } break;
      case "channel": if (pts[1]) {
        line(pts[0], pts[1]);
        if (pts[2] && d.points[2]) {
          const a = d.points[0], b = d.points[1], c = d.points[2];
          const at = b.t === a.t ? a.p : a.p + ((c.t - a.t) / (b.t - a.t)) * (b.p - a.p);
          const off = c.p - at;
          const q0 = xy({ t: a.t, p: a.p + off }), q1 = xy({ t: b.t, p: b.p + off });
          if (q0 && q1) {
            line(q0, q1);
            ctx.fillStyle = rgba(col, 0.08); ctx.beginPath(); ctx.moveTo(...pts[0]); ctx.lineTo(...pts[1]); ctx.lineTo(...q1); ctx.lineTo(...q0); ctx.closePath(); ctx.fill();
          }
        }
      } break;
      case "fib_retracement": if (pts[1]) {
        const a = d.points[0].p, b = d.points[1].p, x0 = Math.min(pts[0][0], pts[1][0]);
        for (const f of FIB_RET) {
          const price = b + (a - b) * f, y = m.toY(price);
          if (y === null) continue;
          ctx.globalAlpha = f === 0 || f === 1 ? 1 : 0.7; line([x0, y], [W, y]); ctx.globalAlpha = 1;
          label(`${(f * 100).toFixed(1)}%  ${fmt(price)}`, x0 + 4, y - 3);
        }
      } break;
      case "fib_extension": if (pts[1]) {
        line(pts[0], pts[1]);
        if (pts[2]) {
          line(pts[1], pts[2]);
          const move = d.points[1].p - d.points[0].p, base = d.points[2].p, x0 = pts[2][0];
          for (const f of FIB_EXT) {
            const price = base + move * f, y = m.toY(price);
            if (y === null) continue;
            ctx.globalAlpha = 0.75; line([x0, y], [W, y]); ctx.globalAlpha = 1;
            label(`${(f * 100).toFixed(1)}%  ${fmt(price)}`, x0 + 4, y - 3);
          }
        }
      } break;
      case "regression": if (pts[1]) {
        const r = regression(this.s.candles, d.points[0].t, d.points[1].t);
        if (r) for (const k of [-2, 0, 2]) {
          const a = xy({ t: r.start.t, p: r.start.p + k * r.sd }), b = xy({ t: r.end.t, p: r.end.p + k * r.sd });
          if (a && b) { ctx.globalAlpha = k === 0 ? 1 : 0.6; line(a, b); ctx.globalAlpha = 1; }
        }
      } break;
      case "freehand": {
        const ok = P.filter((p): p is [number, number] => p !== null);
        ctx.beginPath(); ok.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]))); ctx.stroke();
      } break;
      case "text": {
        ctx.font = "13px sans-serif"; label(d.text || "Text", pts[0][0], pts[0][1]);
      } break;
      case "measure": if (pts[1]) {
        const mm = measure(this.s.candles, d.points[0], d.points[1]);
        const up = mm.priceChange >= 0, c = up ? "#22c55e" : "#ef4444";
        ctx.fillStyle = rgba(c, 0.12); ctx.fillRect(pts[0][0], pts[0][1], pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]);
        ctx.strokeStyle = c; ctx.strokeRect(pts[0][0], pts[0][1], pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]);
        const lines = [
          `${up ? "+" : ""}${fmt(mm.priceChange)} (${up ? "+" : ""}${mm.pct.toFixed(2)}%) between levels`,
          mm.closePct !== null ? `Close→close ${mm.closePct >= 0 ? "+" : ""}${mm.closePct.toFixed(2)}%` : "No candles in range",
          `${mm.bars} bars · ${mm.sessions} sessions`,
          mm.drawdownPct !== null ? `Max fall ${mm.drawdownPct.toFixed(2)}% · max rise +${(mm.recoveryPct ?? 0).toFixed(2)}%` : "",
        ].filter(Boolean);
        const right = Math.max(pts[0][0], pts[1][0]) + 6, left = Math.min(pts[0][0], pts[1][0]) - 256;
        const bx = right + 250 <= W ? right : Math.max(0, left), by = Math.max(0, Math.min(Math.min(pts[0][1], pts[1][1]), H - (16 * lines.length + 6)));
        ctx.fillStyle = "rgba(15, 23, 42, 0.9)"; ctx.fillRect(bx, by, 250, 16 * lines.length + 6);
        ctx.fillStyle = "#e2e8f0"; lines.forEach((t, i) => label(t, bx + 6, by + 15 + i * 16));
      } break;
    }
    if (sel) {
      ctx.fillStyle = "#ffffff"; ctx.strokeStyle = col; ctx.lineWidth = 1.5;
      for (const p of pts.slice(0, 3)) if (p) { ctx.beginPath(); ctx.arc(p[0], p[1], 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
    }
    ctx.restore();
  }
}

class View implements IPrimitivePaneView {
  constructor(private s: DrawState) {}
  zOrder() { return "top" as const; }
  renderer() { return new Renderer(this.s); }
}

export class DrawingsPrimitive implements ISeriesPrimitive<Time> {
  state: DrawState = { drawings: [], selected: null, draft: null, candles: [], mapper: null, text: "" };
  private request: (() => void) | null = null;
  private views = [new View(this.state)];
  attached(p: SeriesAttachedParameter<Time>) { this.request = p.requestUpdate; }
  detached() { this.request = null; }
  paneViews() { return this.views; }
  updateAllViews() { /* the view reads the shared state */ }
  update(patch: Partial<DrawState>) { Object.assign(this.state, patch); this.request?.(); }
}
