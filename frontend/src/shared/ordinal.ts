// 43 -> "43rd", 11 -> "11th"
export function ordinal(n: number): string {
  const tens = Math.abs(n) % 100, ones = Math.abs(n) % 10;
  return `${n}${tens >= 11 && tens <= 13 ? "th" : ones === 1 ? "st" : ones === 2 ? "nd" : ones === 3 ? "rd" : "th"}`;
}
