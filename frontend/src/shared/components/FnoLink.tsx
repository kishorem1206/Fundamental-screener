// From a stock on the Investing or Trading side to its option chain on the F&O side. Shown only for names that have options.
import { useEffect, useState } from "react";
import { useSide } from "../../daylight/WorkspaceSwitch";
import { writeParams } from "../../app/urlState";

let names: Promise<Set<string>> | null = null;
const read = () => (names ??= fetch("/api/fno/underlyings").then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
  .then((rows: { symbol: string }[]) => new Set(rows.map((x) => x.symbol))).catch(() => { names = null; return new Set<string>(); }));

const INDEX: Record<string, string> = { "NIFTY 50": "NIFTY", NIFTY50: "NIFTY", "NIFTY BANK": "BANKNIFTY", NIFTYBANK: "BANKNIFTY" };
/** The name's symbol among futures and options, or null when it has none (or the F&O side is not this person's). */
export function useFnoName(symbol: string | null | undefined): string | null {
  const allowed = useSide().sides.includes("fno");
  const [all, setAll] = useState<Set<string> | null>(null);
  useEffect(() => { if (!allowed) return; let on = true; read().then((s) => { if (on) setAll(s); }); return () => { on = false; }; }, [allowed]);
  const plain = (symbol ?? "").replace(/^NSE:/, "").toUpperCase();
  const name = INDEX[plain] ?? plain;
  return allowed && all?.has(name) ? name : null;
}

/** App.tsx listens for "open-section" and switches the page; the F&O side reads its page and symbol from the address. */
export function openFno(name: string, page = "chain") {
  writeParams({ fno: page, fno_symbol: name, fno_expiry: null, fno_tab: null });
  window.dispatchEvent(new CustomEvent("open-section", { detail: "fno" }));
}

export function FnoLink({ symbol, className, style, onOpen }: { symbol: string | null | undefined; className?: string; style?: React.CSSProperties; onOpen?: () => void }) {
  const name = useFnoName(symbol);
  if (!name) return null;
  return <button className={className ?? "dl-btn panel"} style={style} title={`Option chain of ${name}, under F&O`} onClick={() => { onOpen?.(); openFno(name); }}>Option chain</button>;
}
