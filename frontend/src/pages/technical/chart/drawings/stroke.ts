// Freehand strokes (Brush, Highlighter): a stroke is thinned to the points that shape it before it is saved, and drawn
// as one smooth curve through them. Pointer moves arrive every few pixels, so a long stroke had more points than the
// server accepts (500), was refused, and vanished (found 23 Dec 2026).
import { distToSegment, type Pt } from "./geometry";
import type { XY } from "./tools";

export const FREEHAND = new Set(["freehand", "highlighter"]);
export const MAX_STROKE_POINTS = 400;          // the server takes 500 points at most (store.py MAX_POINTS)
const TOLERANCE_PX = 0.75;

/** The indexes Ramer–Douglas–Peucker keeps at this tolerance; first and last always. */
export function keepIndexes(P: XY[], tol: number): number[] {
  if (P.length < 3) return P.map((_, i) => i);
  const keep = new Uint8Array(P.length); keep[0] = keep[P.length - 1] = 1;
  const stack: [number, number][] = [[0, P.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop()!;
    let far = -1, best = tol;
    for (let i = a + 1; i < b; i++) {
      const d = distToSegment(P[i][0], P[i][1], P[a][0], P[a][1], P[b][0], P[b][1]);
      if (d > best) { best = d; far = i; }
    }
    if (far > 0) { keep[far] = 1; stack.push([a, far], [far, b]); }
  }
  return P.map((_, i) => i).filter((i) => keep[i]);
}

/** A stroke's points thinned on screen: under a pixel of change, and never more than the server takes. */
export function simplifyStroke(points: Pt[], xy: (p: Pt) => XY | null, max = MAX_STROKE_POINTS): Pt[] {
  const P = points.map(xy);
  if (P.some((p) => p === null)) return points.length <= max ? points : points.filter((_, i) => i % Math.ceil(points.length / max) === 0 || i === points.length - 1);
  let tol = TOLERANCE_PX, idx = keepIndexes(P as XY[], tol);
  while (idx.length > max) { tol *= 1.5; idx = keepIndexes(P as XY[], tol); }
  return idx.map((i) => points[i]);
}

/** One smooth curve: each point is a control point, the curve passes through the middles between them. */
export function smoothPath(ctx: Pick<CanvasRenderingContext2D, "beginPath" | "moveTo" | "lineTo" | "quadraticCurveTo">, P: XY[]) {
  ctx.beginPath();
  if (!P.length) return;
  ctx.moveTo(P[0][0], P[0][1]);
  if (P.length === 2) { ctx.lineTo(P[1][0], P[1][1]); return; }
  for (let i = 1; i < P.length - 1; i++) {
    const end = i === P.length - 2 ? P[i + 1] : [(P[i][0] + P[i + 1][0]) / 2, (P[i][1] + P[i + 1][1]) / 2];
    ctx.quadraticCurveTo(P[i][0], P[i][1], end[0], end[1]);
  }
}
