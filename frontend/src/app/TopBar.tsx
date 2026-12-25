import { useState, useMemo, useRef, useEffect } from "react";
import { Search, ArrowLeft, LayoutGrid, Zap, SlidersHorizontal, Layers, CandlestickChart, Briefcase, Globe, TrendingUp, Activity, ChevronDown, Moon, Sparkles, Spline, Sun, LogOut, ShieldCheck, KeyRound } from "lucide-react";
import { authCall, useAuth } from "./auth";
import { useTheme } from "./theme";
import { liveTime, useLive } from "../shared/hooks/useLive";
import { findStocks } from "./stockSearch";
import type { Stock } from "../types";

export type Section = "combined" | "explore" | "quick" | "canslim" | "stages" | "trendlines" | "opportunities" | "technical" | "setups" | "assistant" | "portfolio" | "market" | "macro" | "daily" | "fno" | "assumptions" | "admin" | "jobs";

interface Props {
  allStocks: Stock[];
  showBack: boolean;
  onBack: () => void;
  onPick: (stock: Stock) => void;
  section: Section;
  onSection: (section: Section) => void;
}

export default function TopBar({ allStocks, showBack, onBack, onPick, section, onSection }: Props) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const barRef = useRef<HTMLElement>(null);
  const marketsRef = useRef<HTMLDivElement>(null);
  const [markets, setMarkets] = useState(false);
  const [theme, toggleTheme] = useTheme();

  // The nav wraps onto a second row on laptop screens; full-height pages size themselves from this.
  useEffect(() => {
    if (!barRef.current) return;
    const watch = new ResizeObserver(([e]) => document.documentElement.style.setProperty("--header-h", `${(e.target as HTMLElement).offsetHeight}px`));
    watch.observe(barRef.current);
    return () => watch.disconnect();
  }, []);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
      if (marketsRef.current && !marketsRef.current.contains(e.target as Node)) setMarkets(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const results = useMemo(() => {
    return findStocks(allStocks, query);
  }, [query, allStocks]);

  const handlePick = (s: Stock) => {
    onPick(s);
    setQuery("");
    setOpen(false);
  };

  return (
    <header
      ref={barRef}
      className="px-6 py-3 flex flex-wrap items-center gap-x-4 gap-y-2 sticky top-0 z-50"
      style={{
        borderBottom: "1px solid var(--border-subtle)",
        background: "var(--bar-bg)",
        backdropFilter: "blur(12px)",
      }}
    >
      <button onClick={onBack} className="flex items-center gap-3 text-left flex-shrink-0">
        <div className="w-7 h-7 rounded-lg flex items-center justify-center"
             style={{ background: "rgba(var(--accent-gold-rgb),0.15)", border: "1px solid rgba(var(--accent-gold-rgb),0.3)" }}>
          <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="var(--accent-gold)" strokeWidth="2">
            <path d="M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z"/>
          </svg>
        </div>
        <div className="hidden sm:block">
          <div className="text-base font-semibold" style={{ color: "var(--text-primary)", fontFamily: "var(--font-display)" }}>
            Kishore Stock Screener
          </div>
          <div className="text-xs" style={{ color: "var(--text-dim)" }}>India · NSE / BSE · <span className="font-mono">v0.2</span></div>
        </div>
      </button>

      <div ref={boxRef} className="relative flex-1 min-w-[220px] max-w-md">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5" style={{ color: "var(--text-dim)" }} />
          <input
            type="text"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setOpen(true); }}
            onFocus={() => setOpen(true)}
            placeholder="Search any stock by name or symbol…"
            className="w-full rounded-lg pl-9 pr-3 py-2 text-sm"
            style={{
              background: "var(--bg-card)", border: "1px solid var(--border-subtle)",
              color: "var(--text-primary)", outline: "none",
            }}
          />
        </div>
        {open && query.trim() !== "" && results.length === 0 && (
          <div role="status" className="absolute top-full mt-1.5 left-0 right-0 rounded-lg px-3 py-2.5 text-xs z-50"
               style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-secondary)", boxShadow: "0 12px 32px rgba(0,0,0,0.4)" }}>
            {`No stock matches “${query.trim()}”`}
          </div>
        )}
        {open && results.length > 0 && (
          <div className="absolute top-full mt-1.5 left-0 right-0 rounded-lg overflow-hidden z-50"
               style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", boxShadow: "0 12px 32px rgba(0,0,0,0.4)" }}>
            {results.map((s) => (
              <button
                key={s.id}
                onClick={() => handlePick(s)}
                className="w-full text-left px-3 py-2.5 flex items-center justify-between gap-3 transition-colors"
                style={{ borderBottom: "1px solid var(--border-subtle)" }}
                onMouseDown={(e) => e.preventDefault()}
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate" style={{ color: "var(--text-primary)" }}>
                    {s.company_name}
                  </div>
                  <div className="text-xs" style={{ color: "var(--text-dim)" }}>
                    {s.exchange}: {s.symbol} · {s.sector || "—"}
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {showBack && (
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg flex-shrink-0"
          style={{ color: "var(--text-muted)", border: "1px solid var(--border-subtle)" }}
        >
          <ArrowLeft className="h-3 w-3" /> Back
        </button>
      )}
      <LiveBadge />
      <button onClick={toggleTheme} aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} title={theme === "dark" ? "Light theme" : "Dark theme"}
              className="flex items-center justify-center w-7 h-7 rounded-lg flex-shrink-0" style={{ color: "var(--text-secondary)", border: "1px solid var(--border-subtle)" }}>
        {theme === "dark" ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
      </button>
      <AccountMenu onAdmin={() => onSection("admin")} />
      <nav className="hidden md:flex flex-wrap items-center gap-1 w-full">
        {([
          { key: "combined" as const, label: "Combined Score", Icon: Layers },
          { key: "explore" as const, label: "Full Analysis", Icon: LayoutGrid },
          { key: "quick" as const, label: "Quick Screener", Icon: Zap },
          { key: "canslim" as const, label: "CANSLIM", Icon: TrendingUp },
          { key: "stages" as const, label: "Stage Screener", Icon: Activity },
          { key: "trendlines" as const, label: "Trendline Pressure", Icon: Spline },
          { key: "technical" as const, label: "Technical Screener", Icon: CandlestickChart },
          { key: "assistant" as const, label: "AI Assistant", Icon: Sparkles },
          { key: "portfolio" as const, label: "Portfolio", Icon: Briefcase },
          { key: "macro" as const, label: "Market & Macro", Icon: Globe },
          { key: "assumptions" as const, label: "Assumptions", Icon: SlidersHorizontal },
        ]).map(({ key, label, Icon }) => {
          const active = !showBack && section === key;
          if (key === "macro") {
            const inside = !showBack && (section === "macro" || section === "market" || section === "daily");
            return (
              <div key={key} ref={marketsRef} className="relative">
                <button onClick={() => setMarkets(!markets)} aria-haspopup="menu" aria-expanded={markets} className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg"
                        style={{ color: inside ? "var(--accent-gold-bright)" : "var(--text-dim)", background: inside ? "rgba(var(--accent-gold-rgb),0.14)" : "transparent", border: `1px solid ${inside ? "rgba(var(--accent-gold-rgb),0.35)" : "transparent"}` }}>
                  <Icon className="h-3 w-3" /> Markets <ChevronDown className="h-3 w-3" />
                </button>
                {markets && (
                  <div role="menu" className="absolute top-full left-0 mt-1 rounded-lg overflow-hidden z-50 min-w-[200px]" style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", boxShadow: "0 12px 32px rgba(0,0,0,0.4)" }}>
                    {([["daily", "Daily Market Intelligence"], ["market", "Market Structure & Breadth"], ["macro", "Market & Macro"]] as [Section, string][]).map(([k, name]) => (
                      <button key={k} role="menuitem" onClick={() => { setMarkets(false); onSection(k); }} className="w-full text-left px-3 py-2 text-xs" style={{ color: section === k && !showBack ? "var(--accent-gold-bright)" : "var(--text-secondary)" }}>{name}</button>
                    ))}
                  </div>
                )}
              </div>
            );
          }
          return (
            <button key={key} onClick={() => onSection(key)}
                    className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg"
                    style={{
                      color: active ? "var(--accent-gold-bright)" : "var(--text-dim)",
                      background: active ? "rgba(var(--accent-gold-rgb),0.14)" : "transparent",
                      border: `1px solid ${active ? "rgba(var(--accent-gold-rgb),0.35)" : "transparent"}`,
                    }}>
              <Icon className="h-3 w-3" /> {label}
            </button>
          );
        })}
      </nav>
    </header>
  );
}

// Where today's live candle stands (backend app/prices/live.py). Shown only on a trading day.
export function LiveBadge() {
  const live = useLive();
  const today = live?.updated_at?.slice(0, 10) === live?.day;
  if (!live || (!live.market_open && !today)) return <span className="ml-auto" />;
  const paused = !!live.error;
  const color = paused ? "var(--accent-gold)" : live.market_open ? "var(--accent-green)" : "var(--text-dim)";
  const at = live.updated_at ? ` · ${liveTime(live.updated_at)}` : "";
  const label = paused ? "Live paused" : live.market_open ? `Live${at}` : `Closed${at}`;
  const screens = live.recalculating ? "Screens are recalculating now." : live.recalculated_at ? `Screens recalculated at ${liveTime(live.recalculated_at)}.` : "Screens not recalculated yet.";
  const title = paused ? `Live prices stopped: ${live.error}` : `Today's prices from ${live.source} for ${live.stocks} stocks and ${live.indices} indices, updated at ${liveTime(live.updated_at)}. ${screens}`
    + `${live.mismatched ? ` ${live.mismatched} stocks went ex a split, bonus or dividend today and wait for the nightly prices.` : ""} Today's candle is provisional; the nightly run replaces it with the final figures.`;
  return (
    <span className="ml-auto flex items-center gap-1.5 px-2 py-1 text-[11px] rounded-lg flex-shrink-0 tabular-nums" title={title}
          style={{ color: "var(--text-secondary)", border: "1px solid var(--border-subtle)" }}>
      <span className={`inline-block w-1.5 h-1.5 rounded-full${live.market_open && !paused ? " animate-pulse" : ""}`} style={{ background: color }} />
      {label}
    </span>
  );
}

// The signed-in person: the admin page for admins, a password change, and sign out. The Daylight chart page passes its own
// round button style.
export function AccountMenu({ onAdmin, buttonClassName, buttonStyle }: { onAdmin: () => void; buttonClassName?: string; buttonStyle?: React.CSSProperties }) {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const [changing, setChanging] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) { setOpen(false); setChanging(false); } };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  const initials = (user.name || user.email).split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");
  const item = "w-full flex items-center gap-2 text-left px-3 py-2 text-xs";
  return (
    <div ref={ref} className="relative flex-shrink-0">
      <button onClick={() => setOpen(!open)} aria-haspopup="menu" aria-expanded={open} title={user.email} aria-label="Account"
              className={buttonClassName ?? "w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-semibold overflow-hidden"}
              style={buttonStyle ?? { background: "rgba(var(--accent-gold-rgb),0.15)", color: "var(--accent-gold)", border: "1px solid rgba(var(--accent-gold-rgb),0.3)" }}>
        {user.avatar_url ? <img src={user.avatar_url} alt="" referrerPolicy="no-referrer" className="w-full h-full rounded-full" /> : buttonClassName ? initials.slice(0, 1) : initials}
      </button>
      {open && (
        <div role="menu" className="absolute top-full right-0 mt-1 rounded-lg overflow-hidden z-50 w-64" style={{ background: "var(--bg-card)", border: "1px solid var(--border-subtle)", boxShadow: "0 12px 32px rgba(0,0,0,0.4)" }}>
          <div className="px-3 py-2.5" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
            <div className="text-sm truncate" style={{ color: "var(--text-primary)" }}>{user.name || user.email}</div>
            <div className="text-[11px] truncate" style={{ color: "var(--text-dim)" }}>{user.email} · {user.role === "admin" ? "Admin" : "Member"}</div>
          </div>
          {user.role === "admin" && (
            <button role="menuitem" className={item} style={{ color: "var(--text-secondary)" }} onClick={() => { setOpen(false); onAdmin(); }}>
              <ShieldCheck className="h-3.5 w-3.5" /> Accounts and access
            </button>
          )}
          {changing ? <PasswordForm onDone={() => { setChanging(false); setOpen(false); }} /> : (
            <button role="menuitem" className={item} style={{ color: "var(--text-secondary)" }} onClick={() => setChanging(true)}>
              <KeyRound className="h-3.5 w-3.5" /> Change password
            </button>
          )}
          <button role="menuitem" className={item} style={{ color: "var(--text-secondary)", borderTop: "1px solid var(--border-subtle)" }} onClick={signOut}>
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

function PasswordForm({ onDone }: { onDone: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [msg, setMsg] = useState("");
  const field = { background: "var(--bg-input)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" };
  const save = async () => {
    setMsg("");
    try {
      const r = await authCall<{ other_sessions_ended: number }>("/password", { current, new: next });
      setMsg(r.other_sessions_ended ? `Saved. ${r.other_sessions_ended} other browser(s) signed out.` : "Saved.");
      setTimeout(onDone, 1500);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not save");
    }
  };
  return (
    <div className="px-3 py-2 space-y-2">
      <input type="password" placeholder="Current password" value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" className="w-full rounded px-2 py-1.5 text-xs" style={field} />
      <input type="password" placeholder="New password (10+ characters)" value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" className="w-full rounded px-2 py-1.5 text-xs" style={field} />
      <button disabled={next.length < 10} onClick={save} className="w-full py-1.5 rounded text-xs font-medium disabled:opacity-50" style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}>Save</button>
      {msg && <div className="text-[11px]" style={{ color: "var(--text-secondary)" }}>{msg}</div>}
    </div>
  );
}
