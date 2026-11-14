// What every portfolio page shares: the earlier dashboard's colours (as theme tokens), number
// formats, the privacy mask, the date range and symbol filters, and one cached data hook.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export const GREEN = "var(--pf-green)";
export const RED = "var(--pf-red)";
export const BLUE = "var(--pf-blue)";
export const AMBER = "var(--pf-amber)";
export const MUTED = "var(--pf-muted)";
export const CARD_BG = "var(--pf-card)";
export const BORDER = "var(--pf-border)";
export const PALETTE = ["var(--pf-blue)", "var(--pf-green)", "var(--pf-amber)", "var(--pf-violet)", "var(--pf-pink)", "var(--pf-teal)",
  "var(--pf-orange)", "var(--pf-indigo)", "var(--pf-red)", "var(--pf-lime)"];
export const CAP_COLORS: Record<string, string> = { "Large Cap": "var(--pf-blue)", "Mid Cap": "var(--pf-green)", "Small Cap": "var(--pf-amber)",
  "Micro Cap": "var(--pf-violet)", ETF: "var(--pf-pink)", Liquid: "var(--pf-teal)" };
/** rgba() of a token that has an -rgb twin, for tinted backgrounds. */
const RGB = { green: "var(--pf-green-rgb)", red: "var(--pf-red-rgb)", blue: "var(--pf-blue-rgb)", amber: "var(--pf-amber-rgb)" };
export const tint = (name: keyof typeof RGB, alpha: number) => `rgb(${RGB[name]} / ${alpha})`;

export const fmtCurrency = (n: number) => {
  const abs = Math.abs(n), sign = n < 0 ? "-" : "";
  if (abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)}Cr`;
  if (abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)}L`;
  return `${sign}₹${abs.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
};
export const fmtRupees = (n: number, digits = 2) => `₹${n.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const fmtPct = (n: number | null | undefined, digits = 2) => (n == null || !Number.isFinite(n) ? "—" : `${n >= 0 ? "+" : ""}${n.toFixed(digits)}%`);
export const clr = (n: number | null | undefined) => (n == null ? MUTED : n >= 0 ? GREEN : RED);
export const fmtDate = (iso: string | null | undefined) => (iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "—");

// ── Privacy ───────────────────────────────────────────────────────────────────
const PrivacyContext = createContext({ hidden: false, toggle: () => {}, mask: (v: string) => v });
export function PrivacyProvider({ children }: { children: ReactNode }) {
  const [hidden, setHidden] = useState(() => { try { return localStorage.getItem("pf-privacy") === "1"; } catch { return false; } });
  const toggle = useCallback(() => setHidden((h) => { try { localStorage.setItem("pf-privacy", h ? "0" : "1"); } catch { /* private window */ } return !h; }), []);
  const mask = useCallback((v: string) => (hidden && !v.includes("%") ? "••••••" : v), [hidden]);
  return <PrivacyContext.Provider value={{ hidden, toggle, mask }}>{children}</PrivacyContext.Provider>;
}
export const usePrivacy = () => useContext(PrivacyContext);

// ── Date range (financial years, calendar year, recent days) ──────────────────
export type DateRange = { from: string; to: string; label: string };
const iso = (d: Date) => d.toISOString().slice(0, 10);
const fy = (y: number): DateRange => ({ from: `${y}-04-01`, to: `${y + 1}-03-31`, label: `FY ${y}-${String(y + 1).slice(2)}` });
function lastDays(n: number): DateRange { const from = new Date(); from.setDate(from.getDate() - n); return { from: iso(from), to: iso(new Date()), label: `Last ${n} days` }; }
const now = new Date();
const currentFY = now.getMonth() >= 3 ? now.getFullYear() : now.getFullYear() - 1;
export const DATE_PRESETS: DateRange[] = [
  { from: "2000-01-01", to: iso(now), label: "All Time" }, fy(currentFY), fy(currentFY - 1), fy(currentFY - 2), fy(currentFY - 3),
  lastDays(90), lastDays(30), { from: `${now.getFullYear()}-01-01`, to: `${now.getFullYear()}-12-31`, label: `CY ${now.getFullYear()}` },
];
const RangeContext = createContext<{ range: DateRange; setRange: (r: DateRange) => void }>({ range: DATE_PRESETS[0], setRange: () => {} });
export function DateRangeProvider({ children }: { children: ReactNode }) {
  const [range, setRange] = useState<DateRange>(DATE_PRESETS[1]);
  return <RangeContext.Provider value={{ range, setRange }}>{children}</RangeContext.Provider>;
}
export const useDateRange = () => useContext(RangeContext);
/** `from`/`to` query parameters for the range ("All Time" sends none). */
export function rangeQuery(range: DateRange, symbol?: string | null): string {
  const q = new URLSearchParams();
  if (range.label !== "All Time") { q.set("from", range.from); q.set("to", range.to); }
  if (symbol) q.set("symbol", symbol);
  const s = q.toString();
  return s ? `?${s}` : "";
}

// ── Symbol filter (clicking a symbol anywhere filters the whole area) ─────────
const SymbolContext = createContext<{ symbol: string | null; setSymbol: (s: string | null) => void }>({ symbol: null, setSymbol: () => {} });
export function SymbolProvider({ children }: { children: ReactNode }) {
  const [symbol, setSymbol] = useState<string | null>(null);
  return <SymbolContext.Provider value={{ symbol, setSymbol }}>{children}</SymbolContext.Provider>;
}
export const useSymbolFilter = () => useContext(SymbolContext);

/** The small "S" on anything held in the Zerodha secondary demat (uploaded from Console). `accounts`: {source: quantity}. */
export const SECONDARY = "ZERODHA_SECONDARY";
export function AccountMark({ accounts, source }: { accounts?: Record<string, number> | null; source?: string | null }) {
  const inSecondary = source ? source === SECONDARY : !!accounts && SECONDARY in accounts;
  if (!inSecondary) return null;
  const there = accounts?.[SECONDARY];
  const both = !!accounts && Object.keys(accounts).some((k) => k !== SECONDARY);
  return (
    <span className="ml-1 inline-flex items-center justify-center rounded px-1 text-[9px] font-bold leading-[14px] align-middle"
          style={{ background: tint("blue", 0.15), color: BLUE }}
          title={`Secondary demat${there != null ? `: ${there} ${both ? "of the shares here (the rest in the primary demat)" : "shares"}` : ""}`}>S</span>
  );
}

/** The small "O" on a holding that includes shares from opening lots (IPO allotment, older holding, transfer:
 *  the Reconciliation page), so they stay apart from shares bought in Kite trades. Amber when some have no cost yet. */
export function OpeningMark({ qty, pending }: { qty?: number; pending?: number }) {
  if (!qty && !pending) return null;
  const n = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  const tip = [qty ? `${n(qty)} from opening lots (IPO allotment, older holding or transfer), not Kite trades` : "",
               pending ? `${n(pending)} in an opening lot whose cost is not entered yet` : ""].filter(Boolean).join("; ");
  return (
    <span className="ml-1 inline-flex items-center justify-center rounded px-1 text-[9px] font-bold leading-[14px] align-middle"
          style={{ background: tint(pending ? "amber" : "green", 0.15), color: pending ? AMBER : GREEN }}
          title={tip}>O</span>
  );
}

export function SymbolBadge({ symbol, className = "" }: { symbol: string; className?: string }) {
  const { symbol: active, setSymbol } = useSymbolFilter();
  const on = active === symbol;
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); setSymbol(on ? null : symbol); }}
            title={on ? `Clear filter on ${symbol}` : `Filter the portfolio to ${symbol}`}
            className={`font-mono font-bold underline-offset-2 transition-colors hover:underline active:scale-95 ${on ? "rounded px-1 -mx-1 no-underline" : ""} ${className}`}
            style={{ color: GREEN, background: on ? tint("green", 0.15) : undefined }}>
      {symbol}
    </button>
  );
}

// ── Data ──────────────────────────────────────────────────────────────────────
const cache = new Map<string, { at: number; data: unknown }>();
const subscribers = new Set<() => void>();
const FRESH_MS = 30_000;

/** Forget cached answers (after an import or an edit) so every page reloads. */
/** Switch the portfolio area to another page (its sidebar listens). */
export function openPfPage(id: string) { window.dispatchEvent(new CustomEvent("pf-open-page", { detail: id })); }

export function invalidatePortfolio() {
  cache.clear();
  subscribers.forEach((s) => s());
}

export function usePf<T>(path: string | null): { data: T | undefined; loading: boolean; error: string | null; reload: () => void } {
  const url = path === null ? null : `/api/portfolio${path}`;   // "" is the review itself, GET /api/portfolio
  const hit = url ? cache.get(url) : undefined;
  const [state, setState] = useState<{ url: string | null; data: T | undefined; loading: boolean; error: string | null }>(
    { url, data: hit?.data as T | undefined, loading: !!url && !hit, error: null });
  const [tick, setTick] = useState(0);
  useEffect(() => { const s = () => setTick((t) => t + 1); subscribers.add(s); return () => { subscribers.delete(s); }; }, []);
  useEffect(() => {
    if (!url) return;
    const c = cache.get(url);
    if (c && Date.now() - c.at < FRESH_MS) { setState({ url, data: c.data as T, loading: false, error: null }); return; }
    let live = true;
    setState((s) => ({ url, data: s.url === url ? s.data : (c?.data as T | undefined), loading: true, error: null }));
    fetch(url).then(async (r) => {
      const body = await r.json().catch(() => null);
      if (!r.ok) throw new Error(body?.detail?.message ?? body?.detail ?? body?.message ?? `HTTP ${r.status}`);
      cache.set(url, { at: Date.now(), data: body });
      if (live) setState({ url, data: body as T, loading: false, error: null });
    }).catch((e: Error) => live && setState((s) => ({ ...s, loading: false, error: e.message })));
    return () => { live = false; };
  }, [url, tick]);
  const reload = useCallback(() => { if (url) cache.delete(url); setTick((t) => t + 1); }, [url]);
  return { data: state.url === url ? state.data : (hit?.data as T | undefined), loading: state.loading, error: state.error, reload };
}

export async function pfPost<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const r = await fetch(`/api/portfolio${path}`, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new Error(data?.detail?.message ?? data?.detail ?? data?.message ?? `HTTP ${r.status}`);
  return data as T;
}

// ── Pieces ────────────────────────────────────────────────────────────────────
export function ThemedPage({ children }: { children: ReactNode }) {
  return <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>{children}</div>;
}

export function PageHeader({ eyebrow, title, description, actions }: { eyebrow: string; title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div className="flex items-center gap-2">
          <span className="h-px w-6" style={{ background: tint("green", 0.6) }} />
          <p className="text-xs uppercase tracking-widest text-slate-500">{eyebrow}</p>
        </div>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl" style={{ color: "var(--pf-text)" }}>{title}</h1>
        {description && <p className="mt-1.5 max-w-2xl text-sm text-slate-500">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}

export function LoadingDot({ label }: { label: string }) {
  return (
    <div className="flex h-48 flex-col items-center justify-center gap-3 text-slate-500" role="status">
      <span className="relative flex h-2 w-2">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full" style={{ background: tint("green", 0.6) }} />
        <span className="relative inline-flex h-2 w-2 rounded-full" style={{ background: GREEN }} />
      </span>
      <span className="text-sm">{label}</span>
    </div>
  );
}

export function ErrorNote({ text }: { text: string }) {
  return <div role="alert" className="rounded-xl px-4 py-3 text-sm" style={{ background: tint("red", 0.08), border: `1px solid ${tint("red", 0.25)}`, color: RED }}>{text}</div>;
}

export function Card({ children, className = "", title, right }: { children: ReactNode; className?: string; title?: ReactNode; right?: ReactNode }) {
  return (
    <div className={`pf-card p-5 ${className}`}>
      {(title || right) && (
        <div className="flex items-center gap-2 mb-4">
          {title && <div className="text-xs uppercase tracking-widest text-slate-500">{title}</div>}
          {right && <div className="ml-auto">{right}</div>}
        </div>
      )}
      {children}
    </div>
  );
}

export function KpiCard({ label, value, subtitle, subtitleColor }: { label: string; value: ReactNode; subtitle?: ReactNode; subtitleColor?: string }) {
  return (
    <div className="pf-card p-4">
      <div className="text-xs uppercase tracking-widest text-slate-500 mb-2">{label}</div>
      <div className="text-2xl font-mono font-semibold tabular-nums leading-tight" style={{ color: "var(--pf-text)" }}>{value}</div>
      {subtitle != null && <div className="text-xs mt-1 font-mono tabular-nums" style={{ color: subtitleColor ?? MUTED }}>{subtitle}</div>}
    </div>
  );
}

export const fmtSigned = (n: number) => `${n >= 0 ? "+" : ""}${fmtCurrency(n)}`;

type TipItem = { color?: string; name?: string; value?: number };
export function ChartTooltip({ active, payload, label, kind = "currency", name }: { active?: boolean; payload?: TipItem[]; label?: string | number; kind?: "currency" | "percent" | "number"; name?: string }) {
  const { hidden } = usePrivacy();
  if (!active || !payload?.length) return null;
  const parsed = new Date(String(label));
  const shown = !Number.isNaN(parsed.getTime()) && String(label).length >= 8 ? parsed.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : label;
  return (
    <div className="rounded-lg p-3 text-xs" style={{ background: "var(--pf-raised)", border: "1px solid var(--pf-border-strong)", boxShadow: "var(--pf-shadow)" }}>
      <p className="text-slate-500 mb-2">{shown}</p>
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2 mb-1">
          <span className="h-2 w-2 rounded-full shrink-0" style={{ background: p.color }} />
          <span className="text-slate-400">{name ?? p.name}:</span>
          <span className="font-mono font-medium" style={{ color: "var(--pf-text)" }}>
            {p.value == null ? "—" : kind === "currency" ? (hidden ? "••••••" : fmtCurrency(p.value)) : kind === "percent" ? `${p.value.toFixed(2)}%` : p.value}
          </span>
        </div>
      ))}
    </div>
  );
}
export const tooltipCursorLine = { stroke: GREEN, strokeWidth: 1, strokeDasharray: "4 4" };
export const tooltipCursorBar = { fill: tint("green", 0.06) };
export const axisTick = { fill: "var(--pf-muted)", fontSize: 11 };

export function downloadCsv(filename: string, rows: Record<string, unknown>[]) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const esc = (v: unknown) => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const blob = new Blob([[headers.join(","), ...rows.map((r) => headers.map((h) => esc(r[h])).join(","))].join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename.endsWith(".csv") ? filename : `${filename}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** Click-to-sort for a table: sort key, direction, and a header renderer. */
export function useSort<T>(rows: T[], initial: keyof T, initialDesc = true) {
  const [key, setKey] = useState<keyof T>(initial);
  const [desc, setDesc] = useState(initialDesc);
  const sorted = useMemo(() => [...rows].sort((a, b) => {
    const x = a[key] as unknown, y = b[key] as unknown;
    const cmp = typeof x === "number" && typeof y === "number" ? x - y : String(x ?? "").localeCompare(String(y ?? ""));
    return desc ? -cmp : cmp;
  }), [rows, key, desc]);
  const header = (k: keyof T, label: string, align: "left" | "right" = "right") => (
    <button type="button" onClick={() => (k === key ? setDesc(!desc) : (setKey(k), setDesc(true)))}
            className={`inline-flex items-center gap-1 transition-colors ${align === "right" ? "justify-end w-full" : ""}`}
            style={{ color: k === key ? GREEN : undefined }} aria-sort={k === key ? (desc ? "descending" : "ascending") : "none"}>
      {label}<span className="text-[9px]">{k === key ? (desc ? "▼" : "▲") : "↕"}</span>
    </button>
  );
  return { sorted, header };
}
