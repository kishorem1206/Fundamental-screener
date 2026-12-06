// The portfolio area: the earlier Zerodha dashboard's sidebar, top bar and pages, each person's
// own data, merged with this app's review of what is owned (Review, Allocation).
import { useEffect, useRef, useState, type ComponentType } from "react";
import {
  Activity, AlertTriangle, BarChart2, BookOpen, BrainCircuit, Briefcase, Calculator, CalendarDays, Check, ChevronDown, ChevronLeft,
  ChevronRight, ClipboardCheck, Eye, EyeOff, FileText, FileUp, Globe, History, LayoutDashboard, LayoutGrid, LineChart, ListChecks, PieChart, Receipt, Scale,
  Search, Settings, TestTube, TrendingUp, Zap,
} from "lucide-react";
import "./pf.css";
import type { HoldingsResponse } from "./types";
import { useLiveTick } from "../../shared/hooks/useLive";
import {
  DATE_PRESETS, DateRangeProvider, PrivacyProvider, SymbolProvider, invalidatePortfolio, tint, useDateRange, usePf, usePrivacy, useSymbolFilter,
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

function Shell() {
  const [page, setPage] = useState(initialPage);
  const [collapsed, setCollapsed] = useState(false);
  const prices = useLiveTick("prices");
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
    <div className="pf-root flex overflow-hidden" style={{ height: "calc(100vh - var(--header-h, 65px))" }}>
      <aside className="flex h-full flex-col shrink-0 transition-all duration-300" style={{ width: collapsed ? 60 : 220, background: "var(--pf-sidebar)", borderRight: "1px solid var(--pf-border)" }}>
        <div className="flex items-center justify-between px-3 py-4" style={{ borderBottom: "1px solid var(--pf-border)" }}>
          {!collapsed && (
            <div className="flex items-center gap-2 min-w-0">
              <div className="h-8 w-8 rounded-lg flex items-center justify-center text-xs font-bold shrink-0" style={{ background: tint("green", 0.2), color: "var(--pf-green)" }}>P</div>
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate" style={{ color: "var(--pf-text)" }}>Portfolio</div>
                <div className="text-[10px] text-slate-500">Only you can see this</div>
              </div>
            </div>
          )}
          <button onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand the menu" : "Collapse the menu"}
                  className="h-7 w-7 flex items-center justify-center rounded-md text-slate-500 hover:text-slate-300 hover:bg-white/[0.05] transition-colors shrink-0">
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto py-2 px-2 pf-scroll" aria-label="Portfolio pages">
          {GROUPS.map((g, gi) => (
            <div key={gi} className={gi ? "mt-3" : ""}>
              {g.title && !collapsed && <div className="px-2 pb-1 text-[10px] uppercase tracking-widest text-slate-600">{g.title}</div>}
              {g.pages.map(({ id, label, icon: Icon }) => {
                const active = id === page;
                return (
                  <button key={id} onClick={() => setPage(id)} title={collapsed ? label : undefined} aria-current={active ? "page" : undefined}
                          className={`w-full flex items-center gap-3 rounded-lg px-2 py-2 text-sm transition-colors ${collapsed ? "justify-center" : ""} ${active ? "" : "text-slate-500 hover:text-slate-200 hover:bg-white/[0.04]"}`}
                          style={active ? { background: tint("green", 0.1), color: "var(--pf-green)" } : undefined}>
                    <Icon className="h-4 w-4 shrink-0" />
                    {!collapsed && <span className="truncate">{label}</span>}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>
      </aside>
      <div className="flex-1 flex flex-col h-full min-w-0">
        <TopBar />
        {kite?.login_needed && <KiteLoginReminder />}
        <TradeGap onFix={() => setPage("tradebook")} />
        <main className="flex-1 overflow-y-auto px-5 py-5 pf-scroll" key={page}>
          <Current />
        </main>
      </div>
    </div>
  );
}

const TRIGGER = "flex items-center gap-1.5 h-7 px-2.5 rounded-md text-xs font-medium bg-white/[0.05] border border-white/[0.08] text-slate-300 hover:bg-white/[0.09] hover:border-white/[0.14] hover:text-slate-100 transition-all cursor-pointer whitespace-nowrap";
const MENU = { background: "var(--pf-card-2)", border: "1px solid var(--pf-border-strong)", borderRadius: 10, boxShadow: "var(--pf-shadow)", padding: 4, minWidth: 200, zIndex: 60 };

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
    <header className="sticky top-0 z-30 px-5 shrink-0" style={{ height: 44, background: "var(--pf-sidebar)", borderBottom: "1px solid var(--pf-border)" }}>
      <div className="flex items-center justify-between h-full gap-4">
        <div className="flex items-center gap-2">
          <RangeSelect />
          <div className="h-4 w-px bg-white/[0.07]" />
          <SymbolSelect />
          {data?.last && <span className="hidden md:flex items-center gap-1.5 text-[10px] text-slate-600 ml-1" title="The latest trade stored">
            {data.trades.toLocaleString("en-IN")} trades · last {data.last}</span>}
        </div>
        <button onClick={toggle} title={hidden ? "Show values" : "Hide values"} aria-pressed={hidden}
                className={`flex items-center gap-1.5 h-7 px-2.5 rounded-md text-xs font-medium transition-all ${hidden ? "" : "bg-white/[0.05] border border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.09]"}`}
                style={hidden ? { background: tint("green", 0.1), border: `1px solid ${tint("green", 0.3)}`, color: "var(--pf-green)" } : undefined}>
          {hidden ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
          {hidden ? "Show" : "Hide"}
        </button>
      </div>
    </header>
  );
}

function RangeSelect() {
  const { range, setRange } = useDateRange();
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const ref = useOutside(open, () => setOpen(false));
  const field = { background: "rgb(255 255 255 / 0.05)", border: "1px solid var(--pf-border-strong)", color: "var(--pf-text)" };
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} className={TRIGGER} aria-haspopup="menu" aria-expanded={open}>
        <CalendarDays className="h-3 w-3 shrink-0 text-slate-500" /><span>{range.label}</span>
        <ChevronDown className={`h-3 w-3 shrink-0 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div role="menu" className="absolute left-0 top-full mt-1" style={{ ...MENU, minWidth: 230 }}>
          {DATE_PRESETS.map((p) => (
            <button key={p.label} role="menuitemradio" aria-checked={range.label === p.label} onClick={() => { setRange(p); setOpen(false); }}
                    className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs text-left transition-colors ${range.label === p.label ? "" : "text-slate-400 hover:bg-white/[0.07] hover:text-slate-100"}`}
                    style={range.label === p.label ? { background: tint("green", 0.08), color: "var(--pf-green)" } : undefined}>
              {p.label}{range.label === p.label && <Check className="h-3 w-3" />}
            </button>
          ))}
          <div className="p-2.5 space-y-2 mt-1" style={{ borderTop: "1px solid var(--pf-border)" }}>
            <p className="text-[10px] uppercase tracking-widest text-slate-600 font-medium">Custom range</p>
            <div className="flex gap-1.5">
              <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} aria-label="From" className="flex-1 min-w-0 rounded-md px-2 py-1 text-xs outline-none" style={field} />
              <input type="date" value={to} onChange={(e) => setTo(e.target.value)} aria-label="To" className="flex-1 min-w-0 rounded-md px-2 py-1 text-xs outline-none" style={field} />
            </div>
            <button disabled={!from || !to || from > to} onClick={() => { setRange({ from, to, label: `${from} → ${to}` }); setOpen(false); }}
                    className="w-full py-1.5 rounded-md text-xs font-medium transition-colors disabled:opacity-30"
                    style={{ background: tint("green", 0.15), color: "var(--pf-green)", border: `1px solid ${tint("green", 0.25)}` }}>Apply</button>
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
              style={symbol ? { borderColor: tint("green", 0.5), color: "var(--pf-green)" } : undefined}>
        <Search className="h-3 w-3 shrink-0 text-slate-500" /><span>{symbol ?? "All symbols"}</span><ChevronDown className="h-3 w-3 shrink-0 text-slate-500" />
      </button>
      {open && (
        <div className="absolute left-0 top-full mt-1" style={MENU}>
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a symbol" aria-label="Find a symbol"
                 className="w-full mb-1 rounded-md px-2 py-1 text-xs outline-none" style={{ background: "rgb(255 255 255 / 0.05)", border: "1px solid var(--pf-border-strong)", color: "var(--pf-text)" }} />
          <div role="listbox" className="max-h-72 overflow-y-auto pf-scroll">
            {[null, ...symbols].map((s) => (
              <button key={s ?? "__all"} role="option" aria-selected={symbol === s} onClick={() => { setSymbol(s); setOpen(false); setQ(""); }}
                      className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs text-left ${symbol === s ? "" : "text-slate-400 hover:bg-white/[0.07] hover:text-slate-100"}`}
                      style={symbol === s ? { background: tint("green", 0.08), color: "var(--pf-green)" } : undefined}>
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

function KiteLoginReminder() {
  return (
    <div className="px-5 py-2 text-xs flex items-center gap-2 shrink-0" role="status" style={{ background: tint("blue", 0.08), borderBottom: `1px solid ${tint("blue", 0.2)}`, color: "var(--pf-blue)" }}>
      Not logged in to Kite today. Kite gives each day's trades only on that day, so log in once on any day you trade (Zerodha asks for a login every day).
      <a href="/api/portfolio/broker/kite/login" className="underline font-medium">Log in with Kite</a>
    </div>
  );
}

function TradeGap({ onFix }: { onFix: () => void }) {
  const { data: book } = usePf<{ trades: number; missing?: { count: number; days: string[]; first: string | null; last: string | null } }>("/tradebook");
  const m = book?.missing;
  if (!book?.trades || !m?.count) return null;
  const fmt = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  const which = m.count <= 4 ? m.days.map(fmt).join(", ") : `${fmt(m.first!)} to ${fmt(m.last!)}`;
  return (
    <div className="px-5 py-2 text-xs flex flex-wrap items-center gap-x-2 gap-y-1 shrink-0" role="status" style={{ background: tint("amber", 0.08), borderBottom: `1px solid ${tint("amber", 0.2)}`, color: "var(--pf-amber)" }}>
      Trades missing for {m.count} trading day{m.count === 1 ? "" : "s"} ({which}): not logged in to Kite then, and no tradebook uploaded. P&amp;L, journal, tax and
      the daily log leave them out. Kite cannot send past days: download Console → Reports → Tradebook (Equity) for those dates and upload it.
      <button onClick={onFix} className="underline font-medium">Import on the Tradebook page</button>
    </div>
  );
}
