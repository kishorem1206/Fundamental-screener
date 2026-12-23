// The colour grid of the drawing menus: greys, then ten hues in eight shades, light to dark. Drawing colours are the
// user's data (saved with the drawing), so they are fixed values, not theme tokens.
function hex(h: number, s: number, l: number): string {
  const a = s * Math.min(l, 1 - l), f = (n: number) => { const k = (n + h / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
  return `#${[f(0), f(8), f(4)].map((x) => x.toString(16).padStart(2, "0")).join("")}`;
}
const HUES = [4, 32, 52, 122, 174, 190, 224, 262, 291, 340];
export const PALETTE: string[][] = [
  Array.from({ length: 10 }, (_, i) => hex(0, 0, 1 - i / 9)),
  HUES.map((h) => hex(h, 0.85, 0.55)),
  ...[0.88, 0.78, 0.68, 0.45, 0.35, 0.24].map((l) => HUES.map((h) => hex(h, 0.7, l))),
];
