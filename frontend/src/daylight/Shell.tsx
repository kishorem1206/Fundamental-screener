// The Daylight page's frame (user's design "Option 1 - Daylight", 8 Dec 2026): the left menu, the top bar, the More menu
// and the four cards of the right column. Styling: daylight.css. Data: the chart's own candles and quotes, the research
// snapshot (app/technical/chart/research.py) and every page's stored reading (GET /stocks/glance). Nothing is computed here.
import "./daylight.css";
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { AccountMenu, LiveBadge, type Section } from "../app/TopBar";
import { scrollStop } from "./scrollStop";
import { useAuth } from "../app/auth";
import { useTheme } from "../app/theme";
import { useGlance } from "../shared/components/StockGlance";
import { getScreenX } from "../pages/technical/chart/chartApi";
import { Clock } from "../pages/technical/chart/shell/Bars";
import { NavIcon, ToolIcon } from "./icons";
import { ExplainButton } from "../insights/Explain";
import { WorkspaceSwitch, sideOf, useSide } from "./WorkspaceSwitch";

/** While the page is open, <html> carries the class "daylight": its tokens then reach portals on <body> too. */
export function useDaylightRoot() {
  // set during the first render, before the chart reads its colours (it re-reads when the class changes, but the class
  // must already be there when it first looks)
  // the theme class is on <html> from the first paint (index.html); the chart page also stops the page scrolling
  useState(() => { document.documentElement.classList.add("daylight", "dl-fixed"); return true; });
  useLayoutEffect(() => {
    document.documentElement.classList.add("daylight", "dl-fixed");
    return () => document.documentElement.classList.remove("dl-fixed");
  }, []);
}

/** The page is wide enough for every tab (below 1500px the extra stock tabs go under More). */
export function useWide(min = 1500) {
  const [wide, setWide] = useState(() => window.innerWidth >= min);
  useEffect(() => { const f = () => setWide(window.innerWidth >= min); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, [min]);
  return wide;
}

/** The window is narrower than `px` (kept up to date). */
export function useNarrow(px: number) {
  const [narrow, setNarrow] = useState(() => window.innerWidth < px);
  useEffect(() => { const m = matchMedia(`(max-width: ${px - 0.02}px)`), f = () => setNarrow(m.matches); f(); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, [px]);
  return narrow;
}

/** Closes on an outside click or Escape. */
export function useOutside<T extends HTMLElement>(open: boolean, close: () => void) {
  const ref = useRef<T>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) close(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [open, close]);
  return ref;
}

// ── left menu ────────────────────────────────────────────────────────────────
type Item = { key: Section; label: string; icon: () => JSX.Element; title: string };
const BOTH: Item[] = [
  { key: "portfolio", label: "Portfolio", icon: NavIcon.portfolio, title: "Portfolio" },
  { key: "assistant", label: "AI", icon: NavIcon.ai, title: "AI Assistant" },
  { key: "assumptions", label: "Assumptions", icon: NavIcon.assumptions, title: "Assumptions" },
];
const JOBS: Item = { key: "jobs", label: "Jobs", icon: NavIcon.jobs, title: "Background jobs: what the app does by itself, and how far it is" };      // the admin only
// F&O draws its own menu (pages/fno/FnoApp.tsx)
const NAV: Record<"investing" | "trading", Item[]> = {
  investing: [
    { key: "combined", label: "Score", icon: NavIcon.score, title: "Combined Score" },
    { key: "explore", label: "Analysis", icon: NavIcon.analysis, title: "Full Analysis" },
    { key: "quick", label: "Quick", icon: NavIcon.quick, title: "Quick Screener" },
    { key: "canslim", label: "CANSLIM", icon: NavIcon.canslim, title: "CANSLIM" },
    { key: "macro", label: "Macro", icon: NavIcon.markets, title: "Market & Macro" },
  ],
  trading: [
    { key: "opportunities", label: "Opportunities", icon: NavIcon.opportunities, title: "Opportunities: today's technical shortlists" },
    { key: "technical", label: "Technical", icon: NavIcon.technical, title: "Technical Screener" },
    { key: "setups", label: "Setups", icon: NavIcon.setups, title: "Setups: named swing-trading methods, each with its own rules" },
    { key: "stages", label: "Stage", icon: NavIcon.stage, title: "Stage Screener" },
    { key: "trendlines", label: "Trendline", icon: NavIcon.trendline, title: "Trendline Pressure" },
    { key: "daily", label: "Daily", icon: NavIcon.daily, title: "Daily Market Intelligence" },
    { key: "market", label: "Structure", icon: NavIcon.structure, title: "Market Structure & Breadth" },
  ],
};

export function DlNav({ onSection, active = "technical" }: { onSection: (s: Section) => void; active?: Section }) {
  const [theme, toggleTheme] = useTheme();
  const { side } = useSide();
  const admin = useAuth().user.role === "admin";
  const phone = useNarrow(768), [more, setMore] = useState(false);
  const sheet = useOutside<HTMLElement>(more, () => setMore(false));
  const trading = sideOf(active, side) === "trading";
  useEffect(() => setMore(false), [active]);
  if (trading && phone) {
    // a phone: the first four pages, and everything else one press away with its name in full
    const all = NAV.trading, bar = all.slice(0, 4), rest = [...all.slice(4), ...BOTH, ...(admin ? [JOBS] : [])], other = rest.find((n) => n.key === active);
    const go = (n: Item) => { setMore(false); onSection(n.key); };
    return (
      <nav className="dl-nav phone" aria-label="Pages" ref={sheet}>
        {more && (
          <div className="dl-more" role="dialog" aria-label="All pages">
            <p className="h">Trading</p>
            <div className="all">{all.map((n) => <button key={n.key} className={n.key === active ? "on" : ""} aria-current={n.key === active ? "page" : undefined} onClick={() => go(n)}><n.icon />{n.label}</button>)}</div>
            <p className="h">Shared</p>
            <div className="all">{[...BOTH, ...(admin ? [JOBS] : [])].map((n) => <button key={n.key} className={n.key === active ? "on" : ""} aria-current={n.key === active ? "page" : undefined} onClick={() => go(n)}><n.icon />{n.label}</button>)}
              <button onClick={toggleTheme}>{theme === "dark" ? <NavIcon.sun /> : <NavIcon.moon />}{theme === "dark" ? "Light theme" : "Dark theme"}</button></div>
            <p className="h">Side of the app</p>
            <WorkspaceSwitch />
          </div>)}
        {bar.map((n) => <button key={n.key} className={`it${n.key === active ? " on" : ""}`} aria-current={n.key === active ? "page" : undefined} onClick={() => go(n)}><n.icon /><span>{n.label}</span></button>)}
        <button className={`it${other || more ? " on" : ""}`} aria-expanded={more} aria-haspopup="dialog" aria-label={other ? `More pages, now ${other.label}` : "More pages"} onClick={() => setMore(!more)}>
          {other ? <other.icon /> : <svg width={20} height={20} viewBox="0 0 24 24" fill="currentColor" aria-hidden><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg>}
          <span>{other ? other.label : "More"}</span></button>
      </nav>
    );
  }
  const item = (n: Item) => (
    <button key={n.key} className={`it${n.key === active ? " on" : ""}`} title={n.title} aria-current={n.key === active ? "page" : undefined}
            onClick={() => onSection(n.key)}><n.icon />{n.label}</button>
  );
  return (
    <nav className="dl-nav" aria-label="Pages">
      <div className="k" aria-hidden>K</div>
      {NAV[sideOf(active, side) === "trading" ? "trading" : "investing"].map(item)}
      <hr aria-hidden />
      {BOTH.map(item)}
      {admin && item(JOBS)}
      <button className="it theme" onClick={toggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} title={theme === "dark" ? "Light theme" : "Dark theme"}>
        {theme === "dark" ? <NavIcon.sun /> : <NavIcon.moon />}
      </button>
    </nav>
  );
}

// ── top bar ──────────────────────────────────────────────────────────────────
const inr = (v: number, d = 2) => v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });

export function DlTopBar({ name, sub, price, chg, chgPct, asOf, search, bellOn, onBell, onAdmin, note }: {
  /** the day the price is of */ asOf?: string | null;
  name: string; sub: string; price: number | null; chg: number | null; chgPct: number | null; search: ReactNode;
  bellOn: boolean; onBell: () => void; onAdmin: () => void; note: ReactNode;
}) {
  const [info, setInfo] = useState(false);
  const pop = useOutside<HTMLDivElement>(info, () => setInfo(false));
  const down = (chg ?? 0) < 0;
  const [wide, setWide] = useState(false);                // where there is no room the search is a button until it is used
  const box = useRef<HTMLDivElement>(null);
  return (
    <div className="dl-top r">
      <div className="dl-top-l">
      <div className="relative" ref={pop}>
        <button className="dl-pill dl-stock" aria-haspopup="dialog" aria-expanded={info} onClick={() => setInfo(!info)} title="About this page and its prices">
          <b aria-hidden>{(name || "?").slice(0, 1).toUpperCase()}</b>
          <div><div className="nm">{name}</div><div className="mut sub">{sub}</div></div>
        </button>
        {info && <div className="dl-pop" role="dialog" aria-label="About this page" style={{ top: 60, left: 0, width: 400, fontSize: 12.5, lineHeight: 1.5 }}>{note}</div>}
      </div>
      <ExplainButton className="dl-pill" />
      <div className="r dl-price-row" style={{ gap: 12, marginLeft: 8 }}>
        <span className="dl-price">{price === null ? "—" : `₹${inr(price)}`}</span>
        {chg !== null && chgPct !== null && (
          <span className={`dl-chg ${down ? "dn" : "up"}`}>{chg > 0 ? "+" : ""}{inr(chg)} ({chgPct > 0 ? "+" : ""}{chgPct.toFixed(2)}%)</span>
        )}
        {asOf && price !== null && <span className="mut as-of">{asOf}</span>}
      </div>
      </div>
      <WorkspaceSwitch />
      <div className="dl-top-r">
      <div ref={box} className={`dl-pill dl-search${wide ? " wide" : ""}`} onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) window.setTimeout(() => setWide(false), 150); }}>
        <button type="button" className="dl-search-go" aria-label="Search a stock" onClick={() => { setWide(true); window.setTimeout(() => box.current?.querySelector("input")?.focus(), 0); }}><NavIcon.search /></button>
        {search}</div>
      <button className="dl-pill dl-round" aria-label="Notifications" aria-pressed={bellOn} title="Notifications" onClick={onBell}><ToolIcon.bell /></button>
      <AccountMenu onAdmin={onAdmin} buttonClassName="dl-pill dl-round dl-account" buttonStyle={{}} />
      </div>
    </div>
  );
}

/** The page's note, opened from the stock pill: what the candles are, the house rule, the clock and the live feed. */
export function PageNote() {
  return (
    <>
      <p style={{ fontWeight: 600, fontSize: 14, marginBottom: 6 }}>One stock, every timeframe.</p>
      <p style={{ marginBottom: 8 }}>Candles from NSE (recorded every minute while the market is open) with Yahoo filling older days; each candle shows its source (hover the date above the chart). Prices are adjusted for splits and bonuses only.</p>
      <p className="mut" style={{ marginBottom: 8 }}>India · NSE · a research screen, not buy or sell calls.</p>
      <div className="r" style={{ gap: 10, flexWrap: "wrap", marginBottom: 8 }}><Clock /><LiveBadge /></div>
      <p className="mut" style={{ fontSize: 11.5 }}>Charts drawn with <a href="https://www.tradingview.com/" target="_blank" rel="noreferrer" style={{ textDecoration: "underline" }}>TradingView</a> Lightweight Charts™ (Apache-2.0).</p>
    </>
  );
}

// ── the More menu ────────────────────────────────────────────────────────────
export function MoreMenu({ groups, active, label }: { /** what is open from here, named on the button */ label?: string; groups: { head: string; items: { id: string; label: string; title?: string; on: boolean; run: () => void }[] }[]; active: boolean }) {
  const [open, setOpen] = useState(false);
  const ref = useOutside<HTMLDivElement>(open, () => setOpen(false));
  return (
    <div className="more relative" ref={ref}>
      <button aria-pressed={active || open} aria-haspopup="menu" aria-expanded={open} aria-label={label ? `More, now ${label}` : "More"} onClick={() => setOpen(!open)}>More{label ? <span className="lbl-now"> · {label}</span> : ""} ▾</button>
      {open && (
        <div className="dl-menu" role="menu" aria-label="More">
          {groups.filter((g) => g.items.length).map((g) => (
            <div key={g.head}>
              <p className="h">{g.head}</p>
              {g.items.map((x) => <button key={x.id} role="menuitem" aria-pressed={x.on} title={x.title} onClick={() => { setOpen(false); x.run(); }}>{x.label}</button>)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── the right column's four cards ───────────────────────────────────────────
interface Tile { key: string; label: string; value: number | null; unit: string; source: string; as_of: string | null }
interface Snapshot { name: string | null; is_stock: boolean; tiles: Tile[]; vs_nifty: { period: string; relative_pts: number | null }[] }

const titleCase = (s: string | null | undefined) => (!s ? "" : s.includes("_") || s === s.toUpperCase()
  ? s.toLowerCase().split(/[_\s]+/).map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ") : s);
const sentence = (s: string | null | undefined) => (!s ? "" : s.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()));
const shortDay = (iso: string | null | undefined) => {
  if (!iso) return "";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short" });
};
const tileText = (t: Tile) => (t.value == null ? "—" : t.unit === "₹ Cr" ? `₹${inr(t.value, 0)} Cr` : t.unit === "%" ? `${inr(t.value, 1)}%` : `${inr(t.value)}${t.unit}`);

export function RightCards({ symbol, isIdx }: { symbol: string; isIdx: boolean }) {
  const { data: g } = useGlance(isIdx ? null : `NSE:${symbol}`);
  const [snap, setSnap] = useState<Snapshot | null>(null);
  useEffect(() => {
    let live = true;
    setSnap(null);
    getScreenX<Snapshot>("research", symbol).then((d) => live && setSnap(d)).catch(() => {});
    return () => { live = false; };
  }, [symbol]);

  const c = g?.combined ?? null;
  const score = c?.combined ?? null;
  const C = 2 * Math.PI * 46.5;
  const action = [sentence(c?.action), c?.confidence ? `${c.confidence.toLowerCase()} confidence` : ""].filter(Boolean).join(", ");
  const quality = c?.quality != null ? `Quality ${c.quality.toFixed(1)}${c.classification ? `, ${titleCase(c.classification)}` : ""}` : "";

  // every page's own reading, each with its own date (nothing combined)
  const tl = (tf: string) => g?.trendlines?.find((r) => (tf === "1W" ? r.timeframe === "1W" : r.timeframe !== "1W")) ?? null;
  const rows: { label: string; value: number | null; text: string; color: string; as_of: string | null | undefined; page: string }[] = [
    { label: "Quick screener", value: g?.quick?.overall ?? null, text: g?.quick?.overall != null ? `${g.quick.overall.toFixed(1)}${g.quick.rating ? ` ${titleCase(g.quick.rating)}` : ""}` : "—",
      color: "var(--dl-bar-blue)", as_of: g?.quick?.as_of, page: "Quick Screener" },
    { label: "CANSLIM", value: g?.canslim?.canslim ?? null, text: g?.canslim?.canslim != null ? g.canslim.canslim.toFixed(1) : "—", color: "var(--dl-bar-blue)", as_of: g?.canslim?.as_of, page: "CANSLIM" },
    { label: "RSI", value: g?.technical?.rsi?.value ?? null, text: g?.technical?.rsi?.value != null ? g.technical.rsi.value.toFixed(1) : "—", color: "var(--dl-bar-grey)", as_of: g?.technical?.as_of, page: "Technical, daily RSI 14" },
    { label: "Trend, daily", value: tl("1D")?.pressure ?? null, text: tl("1D")?.pressure != null ? tl("1D")!.pressure!.toFixed(0) : "—", color: "var(--dl-bar-green)", as_of: tl("1D")?.as_of, page: "Trendline Pressure, daily" },
    { label: "Trend, weekly", value: tl("1W")?.pressure ?? null, text: tl("1W")?.pressure != null ? tl("1W")!.pressure!.toFixed(0) : "—", color: "var(--dl-bar-green)", as_of: tl("1W")?.as_of, page: "Trendline Pressure, weekly" },
  ];
  const dates = rows.map((r) => r.as_of?.slice(0, 10)).filter(Boolean) as string[];
  const newest = dates.sort().pop() ?? null;

  const nifty = (snap?.vs_nifty ?? []).filter((r) => r.relative_pts != null);
  const most = Math.max(1, ...nifty.map((r) => Math.abs(r.relative_pts ?? 0)));
  const keys = ["market_cap", "pe", "pb", "roe", "roce", "de", "dy", "promoter"];

  return (
    <div className="dl-cards" ref={scrollStop}>
      <div className="dl-card dl-score" aria-label="Combined score">
        <div className="r" style={{ gap: 20 }}>
          <div style={{ position: "relative" }}>
            <svg width={104} height={104} viewBox="0 0 104 104" style={{ transform: "rotate(-90deg)", display: "block" }} aria-hidden>
              <circle cx={52} cy={52} r={46.5} fill="none" stroke="var(--dl-ring-track)" strokeWidth={11} />
              {score != null && <circle cx={52} cy={52} r={46.5} fill="none" stroke="var(--dl-ring)" strokeWidth={11} strokeLinecap="round" strokeDasharray={`${(Math.max(0, Math.min(100, score)) / 100) * C} ${C}`} />}
            </svg>
            <div className="num">{score != null ? score.toFixed(1) : "—"}</div>
          </div>
          <div style={{ minWidth: 0 }}>
            <div className="lab">Combined score</div>
            <div className="ttl">{isIdx ? "Index" : c?.research_class ? titleCase(c.research_class) : "Not scored"}</div>
            <div className="det" title={c?.as_of ? `Combined Score page, as of ${c.as_of}` : undefined}>
              {isIdx ? "Scores are for stocks" : <>{action}{action && quality ? <br /> : null}{quality}</>}
            </div>
          </div>
        </div>
      </div>

      <div className="dl-card dl-read" aria-label="Every screen's reading">
        <div className="r" style={{ justifyContent: "space-between", marginBottom: 11 }}>
          <b className="t">Every screen's reading</b>
          {newest && <span className="mut" title="The newest reading's date; each row's own date is in its tooltip">{shortDay(newest)}</span>}
        </div>
        {rows.map((r) => {
          const own = r.as_of?.slice(0, 10);
          return (
            <div key={r.label} className="r row" title={`${r.page}${own ? `, as of ${own}` : ""}`}>
              <span className="mut lab">{r.label}</span>
              <span className="bar"><span style={{ width: `${Math.max(0, Math.min(100, r.value ?? 0))}%`, background: r.color }} /></span>
              <span className="val">{r.text}{own && newest && own !== newest ? <span className="mut" style={{ fontSize: 11, marginLeft: 4 }}>{shortDay(own)}</span> : null}</span>
            </div>
          );
        })}
      </div>

      <div className="dl-card" aria-label="Key figures">
        <div className="t" style={{ marginBottom: 12 }}>Key figures</div>
        <div className="dl-keys">
          {keys.map((k) => {
            const t = snap?.tiles.find((x) => x.key === k);
            const label = t?.label ?? { market_cap: "Market cap", pe: "P/E", pb: "P/B", roe: "ROE", roce: "ROCE", de: "Debt / equity", dy: "Dividend yield", promoter: "Promoter holding" }[k];
            return (
              <div key={k} title={t ? `${t.source}${t.as_of ? `, ${t.as_of}` : ""}` : undefined}>
                <div className="mut lab">{label}</div>
                <div className="val">{t ? tileText(t) : "—"}</div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="dl-card dl-nifty" aria-label="Against the Nifty 50">
        <div className="t">Against the Nifty 50</div>
        <div className="mut" style={{ fontSize: 12, marginBottom: 8 }}>Stock return minus index, in points</div>
        {nifty.map((r) => {
          const v = r.relative_pts ?? 0;
          return (
            <div key={r.period} className="r row">
              <span className="lab">{r.period}</span>
              <span className="bars"><span style={{ width: `${(Math.abs(v) / most) * 100}%`, background: v < 0 ? "var(--dl-nifty-behind)" : "var(--dl-nifty-ahead)" }} /></span>
              <span className={`val ${v < 0 ? "dn" : "up"}`}>{v > 0 ? "+" : ""}{v.toFixed(1)}</span>
            </div>
          );
        })}
        {snap && !nifty.length && <p className="mut" style={{ fontSize: 12 }}>Not enough shared history with the Nifty 50.</p>}
      </div>
    </div>
  );
}
