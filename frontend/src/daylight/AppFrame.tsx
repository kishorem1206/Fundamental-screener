// The Daylight frame for every page except the chart (which draws its own; pages/technical/chart/ChartTab.tsx):
// the left menu, the top bar (page pill with its info button, the page's own status or controls, search, notifications,
// account), the tabs row, the main area and the 340px right column. A page puts its pieces where the design wants them
// with <Slot name="top" | "tabs" | "right" | "info">: they render in the frame through portals, so the page keeps its
// own state, data calls and handlers. A page that fills no right column gets the full width.
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { AccountMenu, LiveBadge, type Section } from "../app/TopBar";
import { findStocks } from "../app/stockSearch";
import type { Stock } from "../types";
import { NotificationsPanel } from "../pages/technical/chart/panels/MarketPanels";
import { DlNav, useNarrow, useOutside } from "./Shell";
import { WorkspaceSwitch, useSide } from "./WorkspaceSwitch";
import { NavIcon, ToolIcon } from "./icons";
import { endWidth, tabKeys } from "./scrollStop";
import { Column, ExplainButton } from "../insights/Explain";
import "./daylight.css";
import "./trading.css";

type SlotName = "top" | "tabs" | "right" | "info";
/** What the right column holds, for the button that opens and closes it: "Filters", and how many are set. */
type About = { label: string; count: number };
const SlotCtx = createContext<Partial<Record<SlotName, HTMLElement | null>> & { about?: (a: About) => void }>({});

/** Puts its children in one of the frame's places (nothing when the page is not inside the frame). `label` and `count` name the
 *  right column on its button. */
export function Slot({ name, children, label = "Summary", count = 0 }: { name: SlotName; children: ReactNode; label?: string; count?: number }) {
  const ctx = useContext(SlotCtx), el = ctx[name], about = name === "right" ? ctx.about : undefined;
  useEffect(() => { about?.({ label, count }); }, [about, label, count]);
  return el ? createPortal(children, el) : null;
}

/** The page pill for each section: icon, name and one line (from the user's mockups). */
export const PAGES: Record<string, { title: string; sub: string; icon: () => JSX.Element }> = {
  combined: { title: "Combined score", sub: "Where quality, trend, strength, price and risk line up", icon: NavIcon.score },
  explore: { title: "Full analysis", sub: "One company, every reading, with sources", icon: NavIcon.analysis },
  quick: { title: "Quick screener", sub: "Fast scores for the whole market, Screener first", icon: NavIcon.quick },
  canslim: { title: "CANSLIM", sub: "Growth leaders, on William O'Neil's seven letters", icon: NavIcon.canslim },
  stages: { title: "Stage screener", sub: "Know the stage before the stock · weekly close", icon: NavIcon.stage },
  trendlines: { title: "Trendline pressure", sub: "Stocks pressing a falling line", icon: NavIcon.trendline },
  opportunities: { title: "Opportunities", sub: "Today's technical shortlists, each ranked its own way", icon: NavIcon.opportunities },
  technical: { title: "Technical screener", sub: "India · NSE · a research screen, not buy or sell calls", icon: NavIcon.technical },
  setups: { title: "Setups", sub: "Known swing-trading setups, rule by rule", icon: NavIcon.setups },
  assistant: { title: "AI assistant", sub: "Answers from the app's own readings", icon: NavIcon.ai },
  portfolio: { title: "Portfolio", sub: "Only you can see this", icon: NavIcon.portfolio },
  daily: { title: "Markets · Daily", sub: "What moved, and who took part · NSE bhavcopy", icon: NavIcon.markets },
  market: { title: "Markets · Structure", sub: "Sector rotation and market breadth", icon: NavIcon.markets },
  macro: { title: "Markets · Macro", sub: "The market, rates, flows and the economy", icon: NavIcon.markets },
  fno: { title: "F&O", sub: "Futures and options · analysis only", icon: NavIcon.technical },      // draws its own frame
  assumptions: { title: "Assumptions", sub: "The settings behind every score", icon: NavIcon.assumptions },
  jobs: { title: "Background jobs", sub: "What the app does by itself, and how far it is", icon: NavIcon.jobs },
  admin: { title: "Accounts and access", sub: "Who can sign in, and what they can use", icon: NavIcon.assumptions },
};

/** The app-wide stock search (as the old header's): picking a stock starts its full analysis. ⌘K focuses it. */
function GlobalSearch({ allStocks, onPick }: { allStocks: Stock[]; onPick: (s: Stock) => void }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const ref = useRef<HTMLInputElement>(null);
  const results = useMemo(() => findStocks(allStocks, q), [allStocks, q]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.code === "KeyK") { e.preventDefault(); ref.current?.focus(); } };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  const pick = (s: Stock) => { onPick(s); setQ(""); setOpen(false); ref.current?.blur(); };
  const [wide, setWide] = useState(false);                // on a phone the search is a button until it is used
  return (
    <div className={`dl-pill dl-search${wide ? " wide" : ""}`}>
      <button type="button" className="dl-search-go" aria-label="Search a stock" onClick={() => { setWide(true); window.setTimeout(() => ref.current?.focus(), 0); }}><NavIcon.search /></button>
      <NavIcon.search />
      <input ref={ref} value={q} placeholder="Search any stock by name or symbol" aria-label="Search any stock by name or symbol"
             onChange={(e) => { setQ(e.target.value); setOpen(true); setHi(0); }} onFocus={() => setOpen(true)} onBlur={() => window.setTimeout(() => { setOpen(false); setWide(false); }, 150)}
             onKeyDown={(e) => {
               if (e.key === "ArrowDown") { e.preventDefault(); setHi((h) => Math.min(results.length - 1, h + 1)); }
               else if (e.key === "ArrowUp") { e.preventDefault(); setHi((h) => Math.max(0, h - 1)); }
               else if (e.key === "Enter" && results[hi]) pick(results[hi]);
               else if (e.key === "Escape") { setQ(""); ref.current?.blur(); }
             }} />
      <span className="kbd" aria-hidden>⌘K</span>
      {open && q.trim() && (
        <div className="dl-results" role="listbox">
          {!results.length && <p className="mut" style={{ padding: "8px 12px" }}>No stock matches “{q.trim()}”</p>}
          {results.map((s, i) => (
            <button key={s.id} role="option" aria-selected={i === hi} onMouseDown={(e) => { e.preventDefault(); pick(s); }} title="Run its full analysis">
              <b>{s.symbol}</b> · {s.company_name}<span className="mut"> · {s.sector || "—"}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Something in the right column was picked that the page now shows: over a narrow page the column gets out of its way. */
const PICKED = "trading-column:picked";
export const showPicked = () => window.dispatchEvent(new Event(PICKED));

const SHUT = "trading-columns-shut";
const readShut = (): Record<string, boolean> => { try { return JSON.parse(localStorage.getItem(SHUT) ?? "{}") as Record<string, boolean>; } catch { return {}; } };

export function AppFrame({ section, onSection, allStocks, onPick, onBack, showBack, bare = false, children }: {
  section: Section; onSection: (s: Section) => void; allStocks: Stock[]; onPick: (s: Stock) => void;
  onBack: () => void; showBack: boolean; children: ReactNode;
  /** the page draws its own frame (the chart): only the children show; the tree keeps its shape so nothing remounts */
  bare?: boolean;
}) {
  const [top, setTop] = useState<HTMLDivElement | null>(null);
  const [tabs, setTabs] = useState<HTMLDivElement | null>(null);
  const [right, setRight] = useState<HTMLElement | null>(null);
  const [info, setInfo] = useState<HTMLDivElement | null>(null);
  const [infoOpen, setInfoOpen] = useState(false);
  const [bell, setBell] = useState(false);
  const [rightOpen, setRightOpen] = useState(false);       // under 1280px the right column is a slide-over
  const { side } = useSide(), trading = side === "trading", over = useNarrow(1280);
  const [about, setAbout] = useState<About>({ label: "Summary", count: 0 });
  const [shut, setShut] = useState<Record<string, boolean>>(readShut);      // Trading: the column closed on a wide screen, page by page
  const opener = useRef<HTMLButtonElement | null>(null), column = useRef<HTMLDivElement>(null);
  const infoRef = useOutside<HTMLDivElement>(infoOpen, () => setInfoOpen(false));
  const bellRef = useOutside<HTMLDivElement>(bell, () => setBell(false));
  const page = showBack ? PAGES.explore : PAGES[section] ?? PAGES.explore;
  const slots = useMemo(() => ({ top, tabs, right, info, about: setAbout }), [top, tabs, right, info]);
  const columnOpen = over ? rightOpen : !shut[section];
  const toggleColumn = () => {
    if (over) { setRightOpen(!rightOpen); return; }
    const next = { ...shut, [section]: !shut[section] };
    setShut(next); try { localStorage.setItem(SHUT, JSON.stringify(next)); } catch { /* lasts until the page closes */ }
  };
  const closeColumn = () => { setRightOpen(false); opener.current?.focus(); };
  // the slide-over takes the keyboard while it is open, and Escape closes it
  useEffect(() => {
    if (!trading || !over || !rightOpen) return;
    column.current?.focus({ preventScroll: true });
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); closeColumn(); } };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [trading, over, rightOpen]);
  useEffect(() => { if (!trading) return; window.addEventListener("keydown", tabKeys, true); return () => window.removeEventListener("keydown", tabKeys, true); }, [trading]);
  useEffect(() => { setRightOpen(false); }, [section]);
  useEffect(() => { const shut = () => setRightOpen(false); window.addEventListener(PICKED, shut); return () => window.removeEventListener(PICKED, shut); }, []);
  // whether the page put anything in the right column or the tabs row (classes, not CSS :has, so every browser lays it out the same)
  const [hasRight, setHasRight] = useState(false);
  const [hasTabs, setHasTabs] = useState(false);
  useEffect(() => {
    const watch = (el: HTMLElement | null, set: (v: boolean) => void) => {
      if (!el) return () => undefined;
      const check = () => set(el.childElementCount > 0);
      check();
      const mo = new MutationObserver(check); mo.observe(el, { childList: true });
      return () => mo.disconnect();
    };
    const a = watch(right, setHasRight), b = watch(tabs, setHasTabs);
    return () => { a(); b(); };
  }, [right, tabs]);
  // the chosen tab is brought into view where the row is narrower than its tabs
  useEffect(() => {
    if (!tabs) return;
    const show = () => {
      const on = tabs.querySelector<HTMLElement>("[role=tab][aria-selected=true]");
      let row = on?.parentElement;
      while (row && row !== tabs && row.scrollWidth <= row.clientWidth + 1) row = row.parentElement;
      if (!on || !row || row.scrollWidth <= row.clientWidth + 1) return;
      const a = on.getBoundingClientRect(), b = row.getBoundingClientRect();
      if (a.left < b.left || a.right > b.right) row.scrollLeft += a.left - b.left - (b.width - a.width) / 2;
    };
    show();
    const mo = new MutationObserver(show); mo.observe(tabs, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-selected"] });
    const ro = new ResizeObserver(show); ro.observe(tabs);
    return () => { mo.disconnect(); ro.disconnect(); };
  }, [tabs]);
  // the frame fills the window and its main area scrolls, not the page (the chart page fills it too); set again after the chart's
  // own cleanup removes it
  useEffect(() => { document.documentElement.classList.add("dl-fixed"); }, [bare]);
  return (
    <SlotCtx.Provider value={bare ? {} : slots}>
      <div className={bare ? "dl-bare" : `dl dl-app${rightOpen ? " rc-open" : ""} ${hasRight ? "has-rc" : "no-rc"}${hasTabs ? "" : " no-tabs"}${trading && hasRight && !over && shut[section] ? " rc-shut" : ""}`} data-page={section}>
        {!bare && <>
        <DlNav onSection={onSection} active={showBack ? "explore" : section} />
        <div className="dl-top r" role={trading ? "banner" : undefined}>
          <div className="dl-top-l">
          <div className="relative" ref={infoRef}>
            <div className="dl-pill dl-page">
              <b aria-hidden><page.icon /></b>
              <div style={{ minWidth: 0 }}><div className="nm">{page.title}</div><div className="mut sub" title={trading ? page.sub : undefined}>{page.sub}</div></div>
              <button className="dl-ic info" aria-label="About this page" aria-expanded={infoOpen} title="About this page" onClick={() => setInfoOpen(!infoOpen)}>
                <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden><circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" /></svg>
              </button>
              <ExplainButton />
            </div>
            <div className="dl-pop dl-info" role="dialog" aria-label="About this page" hidden={!infoOpen} style={{ top: 60, left: 0, width: "min(440px, calc(100vw - 24px))" }}>
              <p style={{ fontWeight: 600, marginBottom: 6 }}>{page.title}</p>
              <div ref={setInfo} className="dl-info-body" />
              <p className="mut" style={{ marginTop: 8 }}>India · NSE · a research screen, not buy or sell calls.</p>
              <div style={{ marginTop: 8 }}><LiveBadge /></div>
            </div>
          </div>
          {showBack && <button className="dl-pill" style={{ height: 44 }} onClick={onBack}>← Back</button>}
          <div ref={setTop} className="r dl-top-extra" style={{ gap: 10, minWidth: 0 }} />
          </div>
          <WorkspaceSwitch />
          <div className="dl-top-r">
          <GlobalSearch allStocks={allStocks} onPick={onPick} />
          <div className="relative" ref={bellRef}>
            <button className="dl-pill dl-round" aria-label="Notifications" aria-pressed={bell} title="Notifications" onClick={() => setBell(!bell)}><ToolIcon.bell /></button>
            {bell && <div className="dl-pop dl-bell" style={{ top: 56, right: 0, width: 360, padding: 0, overflow: "hidden" }}><NotificationsPanel onClose={() => setBell(false)} /></div>}
          </div>
          <AccountMenu onAdmin={() => onSection("admin")} buttonClassName="dl-pill dl-round dl-account" buttonStyle={{}} />
          </div>
        </div>
        <div ref={setTabs} className="dl-tabs-row r" role={trading && hasTabs ? "region" : undefined} aria-label={trading && hasTabs ? "Views and filters" : undefined} />
        </>}
        <main className={bare ? "dl-main-bare" : "dl-main"}>{children}</main>
        {!bare && <>
        {trading && over && rightOpen && <button className="dl-rc-shade" aria-label={`Close ${about.label.toLowerCase()}`} tabIndex={-1} onClick={closeColumn} />}
        <div className="dl-rc-box" ref={column} tabIndex={-1} role={trading && over && rightOpen ? "dialog" : undefined} aria-label={trading && over && rightOpen ? about.label : undefined}>
          {trading && <div className="dl-rc-head"><b>{about.label}</b><button className="dl-btn panel" onClick={closeColumn}>Close</button></div>}
          <aside ref={setRight} className="dl-rc" aria-label={trading ? about.label : "Page summary"} />
          {trading && <div className="dl-rc-foot"><button className="dl-btn dark" onClick={closeColumn}>Show results</button></div>}
        </div>
        {trading ? <button ref={(el) => { opener.current = el; endWidth(el); }} className="dl-btn dl-rc-toggle" onClick={toggleColumn} aria-expanded={columnOpen} title={columnOpen ? `Close ${about.label.toLowerCase()}` : `Open ${about.label.toLowerCase()}`}>
            <NavIcon.assumptions />{about.label}{about.count > 0 && <span className="n" aria-label={`${about.count} set`}>{about.count}</span>}<i aria-hidden>{columnOpen ? "✕" : "‹"}</i></button>
          : <button className="dl-pill dl-rc-toggle" onClick={() => setRightOpen(!rightOpen)} aria-expanded={rightOpen}>{rightOpen ? "Close panel" : "Panel"}</button>}
        <Column spare />
        </>}
      </div>
    </SlotCtx.Provider>
  );
}
