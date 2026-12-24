// The portfolio area: the earlier Zerodha dashboard's sidebar, top bar and pages, each person's
// own data, merged with this app's review of what is owned (Review, Allocation).
import { useEffect, useRef, useState, type ComponentType } from "react";
import {
  Activity, AlertTriangle, BarChart2, BookOpen, BrainCircuit, Briefcase, Calculator, CalendarDays, Check, ChevronDown, ChevronLeft,
  ChevronRight, ClipboardCheck, Eye, EyeOff, FileText, FileUp, Globe, History, LayoutDashboard, LayoutGrid, LineChart, ListChecks, PieChart, Receipt, Scale,
  Search, Settings, TestTube, TrendingUp, Zap,
} from "lucide-react";
import "./pf.css";
import { Slot } from "../../daylight/AppFrame";
import { MoreMenu } from "../../daylight/components";
import type { HoldingsResponse } from "./types";
import { veil, type PageId } from "../../insights/store";
import { useExplain } from "../../insights/useExplain";
import { useLiveTick } from "../../shared/hooks/useLive";
import {
  DateRangeProvider, customRange, datePresets, rangeDates, PrivacyProvider, SymbolProvider, invalidatePortfolio, tint, useDateRange, usePf, usePrivacy, useSymbolFilter,
} from "./shared";
import Overview from "./pages/Overview";
import Holdings from "./pages/Holdings";
import HoldingAnalytics from "./pages/HoldingAnalytics";
import Heatmap from "./pages/Heatmap";
import Review from "./pages/Review";
import Allocation from "./pages/Allocation";
import Global from "./pages/Global";
import Positions from "./pages/Positions";
import Performance from "./pages/Performance";
import Journal from "./pages/Journal";
import PnlReport from "./pages/PnlReport";
import Intraday from "./pages/Intraday";
import StockAnalytics from "./pages/StockAnalytics";
import Alpha from "./pages/Alpha";
import Benchmarks from "./pages/Benchmarks";
import Projections from "./pages/Projections";
import DailyLog from "./pages/DailyLog";
import Tax from "./pages/Tax";
import Anomalies from "./pages/Anomalies";
import Behaviour from "./pages/Behaviour";
import Strategy from "./pages/Strategy";
import Brokers from "./pages/Brokers";
import Tradebook from "./pages/Tradebook";
import Reconciliation from "./pages/Reconciliation";

type Page = { id: string; label: string; icon: ComponentType<{ className?: string }>; component: ComponentType };
const GROUPS: { title: string | null; pages: Page[] }[] = [
  { title: null, pages: [{ id: "overview", label: "Overview", icon: LayoutDashboard, component: Overview }] },
  { title: "Investments", pages: [
    { id: "holdings", label: "Holdings", icon: Briefcase, component: Holdings },
    { id: "holding-analytics", label: "Holding Analytics", icon: LineChart, component: HoldingAnalytics },
    { id: "heatmap", label: "Heatmap", icon: LayoutGrid, component: Heatmap },
    { id: "review", label: "Review", icon: ClipboardCheck, component: Review },
    { id: "allocation", label: "Allocation", icon: Scale, component: Allocation },
    { id: "global", label: "US & Crypto", icon: Globe, component: Global },
  ] },
  { title: "Trading", pages: [
    { id: "positions", label: "Positions", icon: Activity, component: Positions },
    { id: "performance", label: "Performance", icon: TrendingUp, component: Performance },
    { id: "journal", label: "Trade Journal", icon: BookOpen, component: Journal },
    { id: "pnl", label: "P&L Report", icon: FileText, component: PnlReport },
    { id: "intraday", label: "Intraday", icon: Zap, component: Intraday },
    { id: "tradebook", label: "Tradebook", icon: FileUp, component: Tradebook },
    { id: "reconciliation", label: "Reconciliation", icon: ListChecks, component: Reconciliation },
  ] },
  { title: "Analysis", pages: [
    { id: "stocks", label: "Stock Analytics", icon: BarChart2, component: StockAnalytics },
    { id: "alpha", label: "Alpha Analysis", icon: PieChart, component: Alpha },
    { id: "benchmarks", label: "Benchmarks", icon: TrendingUp, component: Benchmarks },
    { id: "projections", label: "Projections", icon: Calculator, component: Projections },
    { id: "daily", label: "Daily Log", icon: History, component: DailyLog },
    { id: "tax", label: "Tax Center", icon: Receipt, component: Tax },
    { id: "anomalies", label: "Anomalies", icon: AlertTriangle, component: Anomalies },
    { id: "behaviour", label: "Behaviour", icon: BrainCircuit, component: Behaviour },
    { id: "strategy", label: "Strategy Lab", icon: TestTube, component: Strategy },
  ] },
  { title: null, pages: [{ id: "brokers", label: "Broker settings", icon: Settings, component: Brokers }] },
];
const PAGES = GROUPS.flatMap((g) => g.pages);
const KEY = "pf-page";

function initialPage(): string {
  if (new URLSearchParams(window.location.search).get("broker")) return "brokers";   // back from Zerodha's login
  try { const saved = localStorage.getItem(KEY); if (saved && PAGES.some((p) => p.id === saved)) return saved; } catch { /* private window */ }
  return "overview";
}

export default function PortfolioApp() {
  return (
    <DateRangeProvider><SymbolProvider><PrivacyProvider><Shell /></PrivacyProvider></SymbolProvider></DateRangeProvider>
  );
}

// Daylight (phase 10, 8 Dec 2026): the old 220px sidebar is gone as a sidebar only. Its pages are the frame's tabs row: the
// Investments pages as tabs, Trading and Analysis as two menus, then Broker settings. The old top bar (period, symbol, trade count,
// Hide values) sits in the frame's top bar, and the two notices are compact cards above the page.
const TAB_PAGES = ["overview", "holdings", "holding-analytics", "heatmap", "review", "allocation", "global"];
// What a page is explained with: the period and the stock, only where it follows them. Tax Center and Projections have choices of their
// own and say so themselves; Broker settings has nothing to explain.
const BY_RANGE = ["overview", "performance", "journal", "pnl", "daily"], BY_SYMBOL = ["overview", "holdings", "performance", "journal", "pnl", "stocks"];
const OWN_CHOICES = ["tax", "projections", "brokers"];
const MENU_GROUPS = GROUPS.filter((g) => g.title === "Trading" || g.title === "Analysis");

function Shell() {
  const [page, setPage] = useState(initialPage);
  const prices = useLiveTick("prices");
  const { range } = useDateRange(), { symbol } = useSymbolFilter(), { hidden } = usePrivacy();
  const period = BY_RANGE.includes(page) && range.label !== "All Time" ? { start: range.from, end: range.to } : {};
  useExplain(OWN_CHOICES.includes(page) ? null : (`pf.${page}` as PageId), { ...period, ...(symbol && BY_SYMBOL.includes(page) ? { symbol } : {}) });
  useEffect(() => { veil(hidden); return () => veil(false); }, [hidden]);
  useEffect(() => { try { localStorage.setItem(KEY, page); } catch { /* private window */ } }, [page]);
  useEffect(() => { if (prices) invalidatePortfolio(); }, [prices]);   // today's live candle moved: reload values
  const kite = useKiteFresh();
  useEffect(() => {   // other pages can open a page (openPfPage)
    const go = (e: Event) => { const id = (e as CustomEvent<string>).detail; if (PAGES.some((p) => p.id === id)) setPage(id); };
    window.addEventListener("pf-open-page", go);
    return () => window.removeEventListener("pf-open-page", go);
  }, []);
  const Current = (PAGES.find((p) => p.id === page) ?? PAGES[0]).component;
  return (
    <>
      <Slot name="top"><TopBar /></Slot>
      <Slot name="tabs">
        <nav className="dl-presets" aria-label="Portfolio pages" style={{ height: 44 }}>
          {TAB_PAGES.map((id) => { const pg = PAGES.find((p) => p.id === id)!; return (
            <button key={id} aria-pressed={page === id} aria-current={page === id ? "page" : undefined} onClick={() => setPage(id)}>{pg.label}</button>); })}
          {MENU_GROUPS.map((g) => (
            <MoreMenu key={g.title} label={g.title!} value={g.pages.some((p) => p.id === page) ? page : ""} onChange={setPage}
                      options={g.pages.map((p) => ({ id: p.id, label: p.label }))} />))}
          <button aria-pressed={page === "brokers"} onClick={() => setPage("brokers")}>Broker settings</button>
        </nav>
      </Slot>
      <Notices kite={!!kite?.login_needed} onFix={() => setPage("tradebook")} />
      <div className="min-w-0">
        <div className="pf-root" key={page} style={{ flex: "1 0 auto" }}>
          <Current />
        </div>
      </div>
    </>
  );
}

const TRIGGER = "dl-pill";
const MENU = { background: "var(--card)", border: 0, borderRadius: 18, boxShadow: "var(--pop)", padding: 6, minWidth: 220, zIndex: 70, color: "var(--text)" };

function useOutside(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const h = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) close(); };
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, [open, close]);
  return ref;
}

function TopBar() {
  const { hidden, toggle } = usePrivacy();
  const { data } = usePf<{ trades: number; last: string | null }>("/tradebook");
  return (
    <span className="r" style={{ gap: 10 }}>
      <RangeSelect />
      <SymbolSelect />
      {data?.last && <span className="mut dl-wide-only" style={{ fontSize: 12.5, whiteSpace: "nowrap" }} title="The latest trade stored">{data.trades.toLocaleString("en-IN")} trades · last {data.last}</span>}
      <button onClick={toggle} title={hidden ? "Show values" : "Hide values"} aria-pressed={hidden} className="dl-pill" style={{ height: 44, fontSize: 12.5, ...(hidden ? { background: "var(--sel-bg)", color: "var(--sel-fg)" } : {}) }}>
        {hidden ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}{hidden ? "Show values" : "Hide values"}
      </button>
    </span>
  );
}

function RangeSelect() {
  const { range, setRange } = useDateRange();
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const ref = useOutside(open, () => setOpen(false));
  const field = { background: "var(--panel)", border: 0, color: "var(--text)" };
  const presets = open ? datePresets() : [];
  const toggle = () => {
    if (!open) { setFrom(range.label === "All Time" ? "" : range.from); setTo(range.label === "All Time" ? "" : range.to); }   // start from what is shown
    setOpen(!open);
  };
  return (
    <div className="relative" ref={ref}>
      <button onClick={toggle} className={TRIGGER} style={{ height: 44, fontSize: 12.5 }} aria-haspopup="menu" aria-expanded={open} title={rangeDates(range)}>
        <CalendarDays className="h-3 w-3 shrink-0 text-slate-500" /><span>{range.label}</span>
        <ChevronDown className={`h-3 w-3 shrink-0 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div role="menu" className="absolute left-0 top-full mt-2" style={{ ...MENU, minWidth: 300 }}>
          {presets.map((p) => {
            const on = range.label === p.label;
            return (
              <button key={p.label} role="menuitemradio" aria-checked={on} onClick={() => { setRange(p); setOpen(false); }}
                      className={`w-full flex items-center justify-between gap-3 px-2.5 py-1.5 rounded-md text-xs text-left transition-colors ${on ? "" : "text-slate-400 hover:bg-white/[0.07] hover:text-slate-100"}`}
                      style={on ? { background: "var(--sel-bg)", color: "var(--sel-fg)" } : undefined}>
                <span>{p.label}</span>
                <span className="flex items-center gap-1.5 text-[10.5px] opacity-70 tabular-nums">{rangeDates(p)}{on && <Check className="h-3 w-3" />}</span>
              </button>
            );
          })}
          <div className="p-2.5 space-y-2 mt-1" style={{ borderTop: "1px solid var(--pf-border)" }}>
            <p className="text-[10px] uppercase tracking-widest text-slate-600 font-medium">Custom range</p>
            <div className="flex items-center gap-1.5">
              <input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} aria-label="From" className="flex-1 min-w-0 rounded-md px-2 py-1 text-xs outline-none" style={field} />
              <span className="text-slate-500 text-xs">to</span>
              <input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} aria-label="To" className="flex-1 min-w-0 rounded-md px-2 py-1 text-xs outline-none" style={field} />
            </div>
            <button disabled={!from || !to || from > to} onClick={() => { setRange(customRange(from, to)); setOpen(false); }}
                    className="w-full py-1.5 rounded-md text-xs font-medium transition-colors disabled:opacity-30"
                    style={{ background: "var(--active-bg)", color: "var(--active-fg)" }}>Apply</button>
          </div>
        </div>
      )}
    </div>
  );
}

function SymbolSelect() {
  const { symbol, setSymbol } = useSymbolFilter();
  const { data } = usePf<{ stocks: { symbol: string }[] }>("/analytics/stocks?sort=turnover");
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const ref = useOutside(open, () => setOpen(false));
  const symbols = (data?.stocks ?? []).map((s) => s.symbol).sort().filter((s) => s.includes(q.toUpperCase()));
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} className={TRIGGER} aria-haspopup="listbox" aria-expanded={open}
              style={{ height: 44, fontSize: 12.5, ...(symbol ? { background: "var(--sel-bg)", color: "var(--sel-fg)" } : {}) }}>
        <Search className="h-3 w-3 shrink-0 text-slate-500" /><span>{symbol ?? "All symbols"}</span><ChevronDown className="h-3 w-3 shrink-0 text-slate-500" />
      </button>
      {open && (
        <div className="absolute left-0 top-full mt-2" style={MENU}>
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a symbol" aria-label="Find a symbol"
                 className="w-full mb-1 rounded-md px-2 py-1 text-xs outline-none" style={{ background: "var(--panel)", border: 0, color: "var(--text)", height: 34, borderRadius: 10 }} />
          <div role="listbox" className="max-h-72 overflow-y-auto pf-scroll">
            {[null, ...symbols].map((s) => (
              <button key={s ?? "__all"} role="option" aria-selected={symbol === s} onClick={() => { setSymbol(s); setOpen(false); setQ(""); }}
                      className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs text-left ${symbol === s ? "" : "text-slate-400 hover:bg-white/[0.07] hover:text-slate-100"}`}
                      style={symbol === s ? { background: "var(--sel-bg)", color: "var(--sel-fg)" } : undefined}>
                {s ?? "All symbols"}{symbol === s && <Check className="h-3 w-3" />}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// The trade-based pages (P&L, journal, tax, daily log) can only be as complete as the stored trades.
// When the broker's holdings are newer than the last stored trade by more than a few days, say so.
type KiteFresh = { keys_saved: boolean; session_live: boolean; login_needed: boolean; imported: boolean; trades_added?: number; last_import_at: string | null };

// Kite's API gives only the current day's trades. While the portfolio is open and the person is logged
// in to Kite, ask the server every 10 minutes; it imports again when the last import is over 30 minutes
// old, so the day's trades are kept even if the nightly run is missed.
function useKiteFresh(): KiteFresh | null {
  const [state, setState] = useState<KiteFresh | null>(null);
  useEffect(() => {
    let live = true;
    const check = () => fetch("/api/portfolio/broker/kite/refresh", { method: "POST" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d: KiteFresh | null) => { if (!live || !d) return; setState(d); if (d.imported) invalidatePortfolio(); })
      .catch(() => undefined);
    check();
    const t = window.setInterval(check, 10 * 60_000);
    return () => { live = false; window.clearInterval(t); };
  }, []);
  return state;
}

// The two notices, as compact cards side by side; each shows only when it applies, with its full text in the tooltip.
function Notices({ kite, onFix }: { kite: boolean; onFix: () => void }) {
  const { data: book } = usePf<{ trades: number; missing?: { count: number; days: string[]; first: string | null; last: string | null } }>("/tradebook");
  const m = book?.missing;
  const gap = !!(book?.trades && m?.count);
  if (!kite && !gap) return null;
  const fmt = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  const which = gap ? (m!.count <= 4 ? m!.days.map(fmt).join(", ") : `${fmt(m!.first!)} to ${fmt(m!.last!)}`) : "";
  const kiteText = "Kite gives each day's trades only on that day, so log in once on any day you trade (Zerodha asks for a login every day).";
  const gapText = `${which}: not logged in to Kite then, and no tradebook uploaded. P&L, journal, tax and the daily log leave them out. Kite cannot send past days: download Console → Reports → Tradebook (Equity) for those dates and upload it.`;
  return (
    <div className="r" style={{ gap: 12, alignItems: "stretch", flex: "none" }}>
      {kite && (
        <div className="dl-card dl-banner" role="status" title={kiteText}>
          <span className="ic" aria-hidden><svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" /><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" /></svg></span>
          <span style={{ minWidth: 0, flex: 1 }}><div className="t">Not logged in to Kite today</div><div className="d">{kiteText}</div></span>
          <a href="/api/portfolio/broker/kite/login" className="dl-btn dark">Log in with Kite</a>
        </div>)}
      {gap && (
        <div className="dl-card dl-banner" role="status" title={gapText}>
          <span className="ic" aria-hidden><svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}><path d="M12 3 2 20h20L12 3z" /><path d="M12 10v4M12 17h.01" /></svg></span>
          <span style={{ minWidth: 0, flex: 1 }}><div className="t">Trades missing for {m!.count} trading day{m!.count === 1 ? "" : "s"}</div><div className="d">{gapText}</div></span>
          <button onClick={onFix} className="dl-btn panel">Import tradebook</button>
        </div>)}
    </div>
  );
}
