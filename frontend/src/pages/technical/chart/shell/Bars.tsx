// The panels (once the right icon strip; on the Daylight page they open from the More menu and slide over the right
// column) and the chart's bottom row: date ranges, go to date, the Layouts and Replay pills, and Adjusted / % / Log / Auto.
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { ScaleState } from "../chartApi";
import { ToolIcon } from "../../../../daylight/icons";
import { Icon } from "./icons";
import { box } from "./Menus";

export type SideId = "research" | "plan" | "mtf" | "sector" | "patterns" | "elliott" | "objects" | "data" | "tester" | "alerts" | "watchlist" | "hotlists" | "calendar" | "news" | "notifications" | "ai" | "details" | "help";
export const SIDES: { id: SideId; label: string; name: string; icon: () => JSX.Element }[] = [
  { id: "watchlist", name: "Watchlist", label: "Watchlist", icon: Icon.watchlist },
  { id: "research", name: "Research", label: "Research: key figures, 52-week range, every page's reading, vs Nifty, worth knowing now", icon: Icon.research },
  { id: "details", name: "Details", label: "Details: price, key stats, earnings, performance", icon: Icon.details },
  { id: "plan", name: "Plan a trade", label: "Plan a trade: capital, risk, entry and stop give the quantity (a plan, never an order)", icon: Icon.plan },
  { id: "hotlists", name: "Hotlists", label: "Hotlists: gainers, losers, most active, 52-week highs and lows", icon: Icon.hot },
  { id: "mtf", name: "Timeframes", label: "Timeframes (multi-timeframe matrix)", icon: Icon.timeframes },
  { id: "sector", name: "Sector and peers", label: "Sector, index and peers", icon: Icon.sector },
  { id: "patterns", name: "Patterns", label: "Candlestick and chart patterns", icon: Icon.patterns },
  { id: "elliott", name: "Elliott Wave", label: "Elliott Wave: the count, its Fibonacci zone and where it fails (one reading, not a fact)", icon: Icon.elliott },
  { id: "objects", name: "Object tree", label: "Object tree: drawings and indicators", icon: Icon.tree },
  { id: "data", name: "Data window", label: "Data window: every value under the crosshair", icon: Icon.dataWindow },
  { id: "alerts", name: "Alerts", label: "Alerts manager and log", icon: Icon.alert },
  { id: "ai", name: "AI range", label: "AI range: facts for a date range, written up by a free model", icon: Icon.ai },
  { id: "calendar", name: "Calendar", label: "Calendar: results dates", icon: Icon.calendar },
  { id: "news", name: "News", label: "News", icon: Icon.news },
  { id: "notifications", name: "Notifications", label: "Notifications", icon: Icon.bell },
  { id: "tester", name: "Strategy tester", label: "Strategy tester: past results of a strategy on this chart", icon: Icon.tester },
  { id: "help", name: "Help", label: "Keyboard shortcuts and help", icon: Icon.help },
];

export const RANGES: { id: string; label: string; tf: string; indexTf: string; nav: { sessions?: number; days?: number; ytd?: boolean; all?: boolean } }[] = [
  { id: "1D", label: "1D", tf: "5m", indexTf: "1D", nav: { sessions: 1 } },
  { id: "5D", label: "5D", tf: "15m", indexTf: "1D", nav: { sessions: 5 } },
  { id: "1M", label: "1M", tf: "1H", indexTf: "1D", nav: { days: 31 } },
  { id: "3M", label: "3M", tf: "1D", indexTf: "1D", nav: { days: 92 } },
  { id: "6M", label: "6M", tf: "1D", indexTf: "1D", nav: { days: 183 } },
  { id: "YTD", label: "YTD", tf: "1D", indexTf: "1D", nav: { ytd: true } },
  { id: "1Y", label: "1Y", tf: "1D", indexTf: "1D", nav: { days: 366 } },
  { id: "5Y", label: "5Y", tf: "1W", indexTf: "1W", nav: { days: 1827 } },
  { id: "All", label: "All", tf: "1M", indexTf: "1M", nav: { all: true } },
];

/** The time in India, every second (shown in the stock pill's popover). */
export function Clock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => { const t = window.setInterval(() => setNow(new Date()), 1000); return () => window.clearInterval(t); }, []);
  return <span className="tabular-nums" title="India Standard Time">{now.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })} IST</span>;
}

function GoToDate({ onGoTo }: { onGoTo: (iso: string) => void }) {
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState("");
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div className="relative ml" ref={ref}>
      <button className="dl-pill" style={{ height: 42 }} aria-label="Go to date" aria-pressed={open} aria-haspopup="dialog" onClick={() => setOpen(!open)}><ToolIcon.calendar />Go to date</button>
      {open && (
        <div className="dl-pop flex gap-2" role="dialog" aria-label="Go to date" style={{ bottom: 52, left: 0 }}>
          <input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Date to go to" className="px-3 py-1 rounded-full" style={box} />
          <button className="stage-pill" disabled={!date} onClick={() => { onGoTo(date); setOpen(false); }}>Go</button>
        </div>
      )}
    </div>
  );
}

export function BottomBar({ range, onRange, onGoTo, adj, setAdj, adjAllowed, scale, onScale, children }: {
  range: string | null; onRange: (r: (typeof RANGES)[number]) => void; onGoTo: (iso: string) => void; adj: boolean; setAdj: (v: boolean) => void; adjAllowed: boolean;
  scale: ScaleState; onScale: (p: Partial<ScaleState>) => void; children?: ReactNode;
}) {
  return (
    <div className="dl-bottom r" role="toolbar" aria-label="Range and scale">
      <div className="dl-pill ranges">
        <div className="dl-seg blue" role="group" aria-label="Date range">
          {RANGES.map((r) => <button key={r.id} aria-pressed={range === r.id} onClick={() => onRange(r)} title={`Show ${r.label}`}>{r.label}</button>)}
        </div>
      </div>
      <GoToDate onGoTo={onGoTo} />
      {children}
      <span className="scale">
        <button aria-pressed={adj} disabled={!adjAllowed} onClick={() => setAdj(!adj)}
                title="Adjust for dividends: prices before each ex-date reduced by the dividend (NSE amounts). Off by default; splits and bonuses are always adjusted.">Adjusted</button>
        <span className="gap" />
        <button aria-pressed={scale.mode === 2} onClick={() => onScale({ mode: scale.mode === 2 ? 0 : 2 })} title="Percent scale">%</button>
        <span className="gap" />
        <button aria-pressed={scale.mode === 1} onClick={() => onScale({ mode: scale.mode === 1 ? 0 : 1 })} title="Logarithmic scale">Log</button>
        <span className="gap" />
        <button aria-pressed={scale.auto} onClick={() => onScale({ auto: true, lockRatio: false })} title="Auto-fit prices">Auto</button>
      </span>
    </div>
  );
}
