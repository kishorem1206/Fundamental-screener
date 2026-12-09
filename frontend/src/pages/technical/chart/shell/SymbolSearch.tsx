// Stock and NSE index search, shared by the top bar, the compare dialog and quick search.
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../../../api";
import { findStocks } from "../../../../app/stockSearch";
import type { Stock } from "../../../../types";
import { getIndices, type IndexInfo } from "../chartApi";

let stockCache: Stock[] | null = null;
let stockLoad: Promise<Stock[]> | null = null;
export function loadStocks(): Promise<Stock[]> {
  if (stockCache) return Promise.resolve(stockCache);
  return (stockLoad ??= api.getStocks(undefined, 5000).then(({ stocks }) => (stockCache = stocks)).catch((e) => { stockLoad = null; throw e; }));
}

export interface Pick { symbol: string; label: string; kind: "stock" | "index" }

export function useSymbolMatches(query: string, limit = 8) {
  const [stocks, setStocks] = useState<Stock[]>(stockCache ?? []);
  const [indices, setIndices] = useState<IndexInfo[]>([]);
  useEffect(() => { loadStocks().then(setStocks).catch(() => {}); getIndices().then((r) => setIndices(r.indices)).catch(() => {}); }, []);
  return useMemo<Pick[]>(() => {
    if (!query.trim()) return [];
    const s = findStocks(stocks, query, limit).map((x) => ({ symbol: x.symbol, label: x.company_name, kind: "stock" as const }));
    const q = query.toLowerCase();
    const i = query.length >= 2 ? indices.filter((x) => x.name.toLowerCase().includes(q)).slice(0, 6)
      .map((x) => ({ symbol: x.symbol, label: `NSE index${x.ohlc ? "" : " (close only)"}`, kind: "index" as const })) : [];
    return [...s, ...i];
  }, [stocks, indices, query, limit]);
}

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;

export function SymbolSearch({ value, onPick, placeholder, autoFocus, seed, className = "w-44", label = "Search a stock", bare = false, inputRef }: {
  value: string; onPick: (symbol: string) => void; placeholder?: string; autoFocus?: boolean; seed?: { text: string; n: number }; className?: string; label?: string;
  /** Daylight's top bar: a plain input inside the page's search pill, the results under the pill */
  bare?: boolean; inputRef?: React.MutableRefObject<HTMLInputElement | null>;
}) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const matches = useSymbolMatches(q);
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => { if (inputRef) inputRef.current = ref.current; });
  useEffect(() => { if (seed) { setQ(seed.text); setOpen(true); ref.current?.focus(); } }, [seed?.n]);   // eslint-disable-line react-hooks/exhaustive-deps
  const pick = (s: string) => { onPick(s); setQ(""); setOpen(false); setHi(0); ref.current?.blur(); };
  const shown = value.startsWith("IDX:") ? value.slice(4) : value;
  return (
    <div className={bare ? "flex-1 min-w-0 flex" : "relative"}>
      <input ref={ref} value={q} autoFocus={autoFocus} aria-label={label} placeholder={placeholder ?? shown}
             onChange={(e) => { setQ(e.target.value); setOpen(true); setHi(0); }}
             onKeyDown={(e) => {
               if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(matches.length - 1, h + 1)); }
               else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(0, h - 1)); }
               else if (e.key === "Enter" && matches[hi]) pick(matches[hi].symbol);
               else if (e.key === "Escape") { setQ(""); setOpen(false); ref.current?.blur(); }
             }}
             onBlur={() => window.setTimeout(() => setOpen(false), 150)}
             className={bare ? "" : `px-3 py-1.5 rounded-full text-sm font-semibold ${className}`} style={bare ? undefined : box} />
      {open && matches.length > 0 && (
        <div className={bare ? "dl-results" : "absolute z-50 mt-1 w-80 max-h-96 overflow-auto rounded shadow-lg"} style={bare ? undefined : box} role="listbox">
          {matches.map((m, i) => (
            <button key={m.symbol} role="option" aria-selected={i === hi} onMouseDown={(e) => { e.preventDefault(); pick(m.symbol); }}
                    className={bare ? "" : "w-full text-left px-3 py-1.5 text-sm"} style={bare ? undefined : { color: "var(--text-secondary)", background: i === hi ? "rgba(var(--accent-gold-rgb),0.12)" : undefined }}>
              <span className="font-semibold" style={{ color: "var(--text-primary)" }}>{m.kind === "index" ? m.symbol.slice(4) : m.symbol}</span> · {m.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
