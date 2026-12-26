/** One way of rounding a figure for a reader, everywhere: a tie goes away from zero, judged on the figure as written in decimals.
 *  56.25 is 56.3 and −56.25 is −56.3; 12.35 is 12.4, although the computer holds it as 12.3499…. The same rule in Python is
 *  backend/app/fundamental/calculations/display.py, so that the words of the commentary and the page never differ in the last digit.
 *  Rounding is for display only: nothing is calculated from a rounded figure. */
export function fixed(v: number, digits?: number): string;
export function fixed(v: number | null | undefined, digits?: number): string | undefined;
export function fixed(v: number | null | undefined, digits = 0): string | undefined {
  if (v == null) return undefined;
  const size = String(Math.abs(v));
  if (!Number.isFinite(v) || size.includes("e")) return v.toFixed(digits);      // out of the range of anything a report prints
  const rounded = Number(`${Math.round(Number(`${size}e${digits}`))}e-${digits}`);
  return (v < 0 && rounded !== 0 ? -rounded : rounded).toFixed(digits);          // never "-0.0"
}
