// Finding a stock from typed or spoken text. Speech spells names its own way ("Petro net",
// "Wadilal"), so matching ignores spaces and punctuation. Only when nothing matches outright
// does it accept a close spelling, then names that open the same way ("Universe 2 India" for
// Univastu India), which leaves the choice to you.
import type { Stock } from "../types";

const OPENING = 4;
const squash = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

function distance(a: string, b: string): number {
  let row = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const next = [i];
    for (let j = 1; j <= b.length; j++) next[j] = Math.min(row[j] + 1, next[j - 1] + 1, row[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    row = next;
  }
  return row[b.length];
}

export function findStocks(stocks: Stock[], query: string, limit = 8): Stock[] {
  const q = query.trim().toLowerCase(), tight = squash(query);
  if (!tight) return [];
  // Real bug found live 2026-09-17: with 1610 tracked stocks, a plain
  // `.filter(...).slice(0, 8)` (no ranking) let alphabetically-earlier
  // "contains" matches (e.g. "Lupin", "Spinners", "CAPINVIT" for query
  // "pin") crowd "Pine Labs" — a "starts with" match — out of the first
  // 8 results entirely. Rank starts-with (symbol, then name) above
  // contains-anywhere before slicing, so the obvious match always wins.
  const rank = (s: Stock): number => {
    const name = s.company_name.toLowerCase();
    const symbol = s.symbol.toLowerCase();
    if (symbol === q) return 0;
    if (symbol.startsWith(q)) return 1;
    if (name.startsWith(q)) return 2;
    if (symbol.includes(q)) return 3;
    if (name.includes(q)) return 4;
    return 5; // the same letters, spaced differently: "petro net", "hdfcbank"
  };
  const found = stocks.filter((s) => squash(s.company_name).includes(tight) || squash(s.symbol).includes(tight));
  if (found.length) return found.sort((a, b) => rank(a) - rank(b)).slice(0, limit);
  const allowed = tight.length < 4 ? 0 : tight.length < 8 ? 1 : 2;
  if (!allowed) return [];
  const close = stocks
    .map((s) => ({ s, off: Math.min(distance(tight, squash(s.symbol)), distance(tight, squash(s.company_name).slice(0, tight.length))) }))
    .filter((x) => x.off <= allowed)
    .sort((a, b) => a.off - b.off)
    .slice(0, limit)
    .map((x) => x.s);
  if (close.length) return close;
  const opening = squash(query.trim().split(/\s+/)[0]).slice(0, OPENING);
  if (opening.length < OPENING) return [];
  return stocks
    .filter((s) => squash(s.company_name).startsWith(opening) || squash(s.symbol).startsWith(opening))
    .sort((a, b) => distance(tight, squash(a.company_name)) - distance(tight, squash(b.company_name)))
    .slice(0, limit);
}
