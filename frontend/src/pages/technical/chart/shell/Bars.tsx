// The right icon strip (side panels) and the bottom bar (ranges, go to date, IST clock, ADJ, % / log / auto).
import { useEffect, useState } from "react";
import type { ScaleState } from "../chartApi";
import { Icon } from "./icons";
import { box } from "./Menus";

export type SideId = "mtf" | "sector" | "patterns" | "objects" | "data" | "tester" | "alerts" | "watchlist" | "hotlists" | "calendar" | "news" | "notifications" | "ai" | "details" | "help";
const SIDES: { id: SideId; label: string; icon: () => JSX.Element }[] = [
  { id: "watchlist", label: "Watchlist", icon: Icon.watchlist },
  { id: "details", label: "Details: price, key stats, earnings, performance", icon: Icon.details },
  { id: "hotlists", label: "Hotlists: gainers, losers, most active, 52-week highs and lows", icon: Icon.hot },
  { id: "mtf", label: "Timeframes (multi-timeframe matrix)", icon: Icon.timeframes },
  { id: "sector", label: "Sector, index and peers", icon: Icon.sector },
  { id: "patterns", label: "Candlestick and chart patterns", icon: Icon.patterns },
  { id: "objects", label: "Object tree: drawings and indicators", icon: Icon.tree },
  { id: "data", label: "Data window: every value under the crosshair", icon: Icon.dataWindow },
  { id: "alerts", label: "Alerts manager and log", icon: Icon.alert },
  { id: "ai", label: "AI range: facts for a date range, written up by a free model", icon: Icon.ai },
  { id: "calendar", label: "Calendar: results dates", icon: Icon.calendar },
  { id: "news", label: "News", icon: Icon.news },
  { id: "notifications", label: "Notifications", icon: Icon.bell },
  { id: "tester", label: "Strategy tester: past results of a strategy on this chart", icon: Icon.tester },
  { id: "help", label: "Keyboard shortcuts and help", icon: Icon.help },
];

export function RightStrip({ side, setSide }: { side: SideId | null; setSide: (s: SideId | null) => void }) {
  return (
    <nav role="toolbar" aria-label="Panels" className="flex flex-col items-center gap-1 py-2 px-1 shrink-0 overflow-y-auto" style={{ borderLeft: "1px solid var(--border-subtle)" }}>
      {SIDES.map((s) => (
        <button key={s.id} title={s.label} aria-label={s.label} aria-pressed={side === s.id} onClick={() => setSide(side === s.id ? null : s.id)}
                className="p-1.5 rounded" style={{ color: side === s.id ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: side === s.id ? "rgba(var(--accent-gold-rgb),0.15)" : undefined }}>
          <s.icon />
        </button>
      ))}
    </nav>
  );
}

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

function Clock() {
  const [now, setNow] = useState(new Date());
  useEffect(() => { const t = window.setInterval(() => setNow(new Date()), 1000); return () => window.clearInterval(t); }, []);
  return <span className="tabular-nums" title="India Standard Time">{now.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })} IST</span>;
}

export function BottomBar({ onRange, onGoTo, adj, setAdj, adjAllowed, scale, onScale }: {
  onRange: (r: (typeof RANGES)[number]) => void; onGoTo: (iso: string) => void; adj: boolean; setAdj: (v: boolean) => void; adjAllowed: boolean;
  scale: ScaleState; onScale: (p: Partial<ScaleState>) => void;
}) {
  const [goOpen, setGoOpen] = useState(false);
  const [date, setDate] = useState("");
  const pill = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)" });
  return (
    <div className="flex flex-wrap items-center gap-1 px-3 py-1 text-xs shrink-0" style={{ borderTop: "1px solid var(--border-subtle)" }} role="toolbar" aria-label="Range and scale">
      {RANGES.map((r) => <button key={r.id} className="px-2 py-1 rounded hover:opacity-80" style={pill(false)} onClick={() => onRange(r)} title={`Show ${r.label}`}>{r.label}</button>)}
      <div className="relative">
        <button className="px-2 py-1 rounded" title="Go to date" aria-label="Go to date" onClick={() => setGoOpen(!goOpen)} style={pill(goOpen)}><Icon.calendar /></button>
        {goOpen && (
          <div className="absolute bottom-8 left-0 z-50 rounded-lg p-2 shadow-xl flex gap-2" style={box}>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Date to go to" className="px-2 py-1 rounded" style={box} />
            <button className="stage-pill" disabled={!date} onClick={() => { onGoTo(date); setGoOpen(false); }}>Go</button>
          </div>
        )}
      </div>
      <span className="ml-auto flex items-center gap-2" style={{ color: "var(--text-secondary)" }}>
        <Clock />
        <button className="px-2 py-1 rounded font-semibold" aria-pressed={adj} disabled={!adjAllowed} onClick={() => setAdj(!adj)} style={pill(adj)}
                title="Adjust for dividends: prices before each ex-date reduced by the dividend (NSE amounts). Off by default; splits and bonuses are always adjusted.">ADJ</button>
        <button className="px-2 py-1 rounded" aria-pressed={scale.mode === 2} onClick={() => onScale({ mode: scale.mode === 2 ? 0 : 2 })} style={pill(scale.mode === 2)} title="Percent scale">%</button>
        <button className="px-2 py-1 rounded" aria-pressed={scale.mode === 1} onClick={() => onScale({ mode: scale.mode === 1 ? 0 : 1 })} style={pill(scale.mode === 1)} title="Logarithmic scale">log</button>
        <button className="px-2 py-1 rounded" aria-pressed={scale.auto} onClick={() => onScale({ auto: true, lockRatio: false })} style={pill(scale.auto)} title="Auto-fit prices">auto</button>
      </span>
    </div>
  );
}
