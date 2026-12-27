// One stock across every page: Combined Score, Quick Screener, CANSLIM, Stage, Trendline, the
// technical indicators, sector rotation and the full analysis, side by side (GET /api/stocks/glance).
// Shown inside each page's opened stock (that page's own card left out), and in a side drawer that
// any page opens with openGlance(). Display only: every number is the page's own stored reading.
import { FnoLink } from "./FnoLink";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { X } from "lucide-react";
import { api } from "../../api";
import { ExplainButton } from "../../insights/Explain";
import { cover, uncover } from "../../insights/store";
import { ChangeText } from "../../daylight/components";
import { useSide } from "../../daylight/WorkspaceSwitch";
import { getQuotes, type Quote } from "../../pages/technical/chart/chartApi";
import { SETUP_INFO } from "../../pages/technical/elliottView";
import { METHOD_NAME } from "../../pages/setups/methods";
import { levelText, STATUS_INFO } from "../../pages/setups/setupsView";
import type { ChartTf } from "../../pages/technical/chart/chartApi";
import type { SideId } from "../../pages/technical/chart/shell/Bars";
import type { SetupId, SetupStatus } from "../../pages/setups/setupsApi";

export type Glance = {
  stock_id: string; symbol: string; company_name: string; sector: string | null; basic_industry: string | null;
  combined: { quality: number | null; fundamental: number | null; technical: number | null; relative_strength: number | null; valuation: number | null; valuation_view: string | null;
    classification: string | null; action: string | null; quality_direction: string | null; as_of: string | null; combined: number | null; research_class: string | null;
    confidence: string | null; risk_reward: number | null } | null;
  quick: { overall: number | null; rating: string | null; growth: number | null; profitability: number | null; cash_flow: number | null; balance_sheet: number | null;
    valuation: number | null; valuation_view: string | null; red_flags: number | null; latest_fy: string | null; as_of: string | null } | null;
  canslim: { canslim: number | null; combined: number | null; peer_quality: number | null; letters: Record<string, number | null>; as_of: string | null } | null;
  stages: { stage: number | null; sub_stage: string | null; weeks_in_stage: number | null; confidence: number | null; next_stage: string | null; rs: number | null;
    near_breakout: boolean | null; high_distance_pct: number | null; as_of: string | null; provisional: boolean | null } | null;
  trendlines: { timeframe: string; status: string | null; pressure: number | null; quality: number | null; touches: number | null; resistance: number | null;
    distance_pct: number | null; vcp: boolean | null; as_of: string | null }[] | null;
  market: { index_name: string; quadrant: string | null; price_state: string | null; rank: number | null } | null;
  analysis: { id: string; status: string; score: number | null; rating: string | null; on: string } | null;
  elliott?: { best_tf: string | null; setup: string | null; direction: string | null; state: string | null; total: number | null; as_of: string | null;
    timeframes: { timeframe: string; setup: string | null; direction: string | null; state: string | null; zone_low: number | null; zone_high: number | null;
      zone_n: number | null; invalidation: number | null; invalidation_side: string | null; inval_pct: number | null; total: number | null }[] } | null;
  setups?: { setup: SetupId; status: SetupStatus | "NONE" | "LEFT_OUT"; eligible: boolean; as_of: string; reason: string | null; score: number | null; level: number | null; to_level_pct: number | null;
    move_pct: number | null; sessions: number | null; passed: number | null; of: number | null }[] | null;
  technical: { as_of: string; close: number | null; rsi?: { value?: number; signal?: string }; macd?: { signal?: string; macd?: number; signal_line?: number; histogram?: number;
    bullish_crossover?: number; bearish_crossover?: number }; bollinger?: { signal?: string; percent_b?: number; bandwidth?: number; upper?: number; lower?: number };
    volume_strength?: { signal?: string; volume_ratio?: number } } | null;
};
export type GlancePart = "combined" | "quick" | "canslim" | "stages" | "trendlines" | "technical" | "market" | "analysis" | "elliott" | "setups";
const EW_SETUP: Record<string, string> = Object.fromEntries(Object.entries(SETUP_INFO).map(([k, v]) => [k, v.label]));
const EW_SHORT: Record<string, string> = Object.fromEntries(Object.entries(SETUP_INFO).map(([k, v]) => [k, v.short]));

const DIM = "var(--text-dim)", INK = "var(--text-secondary)", TEXT = "var(--text-primary)";
const tone = (v: number | null | undefined) => (v == null ? DIM : v >= 70 ? "var(--accent-green)" : v >= 50 ? "var(--accent-gold)" : "var(--accent-red)");
const n = (v: number | null | undefined, d = 0) => (v == null ? "—" : v.toFixed(d));
const words = (s: string | null | undefined) => (s ? s.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) : "—");
const signalTone = (s?: string) => (!s ? DIM : /BULL|OVERSOLD|ABOVE|STRONG|HIGH/.test(s) ? "var(--accent-green)" : /BEAR|OVERBOUGHT|BELOW|WEAK|LOW/.test(s) ? "var(--accent-red)" : INK);
const STAGE_TONE: Record<number, string> = { 1: "var(--accent-gold)", 2: "var(--accent-green)", 3: "var(--accent-gold)", 4: "var(--accent-red)" };

const cache = new Map<string, { at: number; data: Glance }>();
export function useGlance(stockId: string | null) {
  const [state, setState] = useState<{ id: string | null; data: Glance | null; error: string | null }>({ id: null, data: null, error: null });
  useEffect(() => {
    if (!stockId) return;
    const hit = cache.get(stockId);
    if (hit && Date.now() - hit.at < 120_000) { setState({ id: stockId, data: hit.data, error: null }); return; }
    let live = true;
    setState({ id: stockId, data: null, error: null });
    api.stockGlance(stockId).then((d) => { cache.set(stockId, { at: Date.now(), data: d }); if (live) setState({ id: stockId, data: d, error: null }); })
      .catch((e: unknown) => live && setState({ id: stockId, data: null, error: e instanceof Error ? e.message : "Could not load" }));
    return () => { live = false; };
  }, [stockId]);
  return state.id === stockId ? state : { id: stockId, data: null, error: null };
}

function Tile({ title, as_of, children }: { title: string; as_of?: string | null; children: ReactNode }) {
  return (
    <div className="gl-tile rounded-lg p-3 min-w-0" style={{ border: "1px solid var(--border-subtle)", background: "var(--glass)" }}>
      <div className="hd flex items-baseline justify-between gap-2 mb-1.5">
        <span className="text-[10px] uppercase tracking-widest font-semibold" style={{ color: DIM }}>{title}</span>
        {as_of && <span className="text-[10px]" style={{ color: DIM }}>{as_of}</span>}
      </div>
      <div className="bd text-xs space-y-0.5" style={{ color: INK }}>{children}</div>
    </div>
  );
}
const Big = ({ v, label, d = 1 }: { v: number | null | undefined; label?: string; d?: number }) => (
  <div className="flex items-baseline gap-1.5"><span className="text-lg font-semibold tabular-nums" style={{ color: tone(v) }}>{n(v, d)}</span>{label && <span style={{ color: DIM }}>{label}</span>}</div>
);
const None = ({ text }: { text: string }) => <div style={{ color: DIM }}>{text}</div>;

/** The readings of every page except `hide` (the page it sits on). */
export function StockGlance({ stockId, hide = [], onAnalyse, narrow = false }: { stockId: string; hide?: GlancePart[]; onAnalyse?: (stockId: string) => void; narrow?: boolean }) {
  const { data: g, error } = useGlance(stockId);
  if (error) return <div className="text-xs" style={{ color: "var(--accent-red)" }}>{error}</div>;
  if (!g) return <div className="text-xs" style={{ color: DIM }}>Reading the other pages…</div>;
  const show = (p: GlancePart) => !hide.includes(p);
  const t = g.technical;
  return (
    <div>
      <div className="gl-note text-[10px] uppercase tracking-widest font-semibold mb-2" style={{ color: DIM }}>Across the app · each page's own reading, nothing combined</div>
      <div className={`gl-grid grid gap-2 grid-cols-1 sm:grid-cols-2 ${narrow ? "" : "xl:grid-cols-4"}`}>
        {show("combined") && <Tile title="Combined Score" as_of={g.combined?.as_of}>
          {g.combined ? <>
            <Big v={g.combined.combined} label={g.combined.research_class ?? undefined} />
            <div>Quality <b style={{ color: tone(g.combined.quality) }}>{n(g.combined.quality, 1)}</b> · {g.combined.classification ?? "—"}</div>
            <div>Action <b style={{ color: TEXT }}>{g.combined.action ?? "—"}</b>{g.combined.confidence ? ` · ${g.combined.confidence} confidence` : ""}</div>
          </> : <None text="Not scored" />}
        </Tile>}
        {show("quick") && <Tile title="Quick Screener" as_of={g.quick?.latest_fy}>
          {g.quick ? <>
            <Big v={g.quick.overall} label={words(g.quick.rating)} />
            <div>Growth {n(g.quick.growth)} · Profit {n(g.quick.profitability)} · Cash {n(g.quick.cash_flow)}</div>
            <div>Valuation {words(g.quick.valuation_view)}{g.quick.red_flags ? <span style={{ color: "var(--accent-red)" }}> · {g.quick.red_flags} red flag{g.quick.red_flags > 1 ? "s" : ""}</span> : ""}</div>
          </> : <None text="Not scored" />}
        </Tile>}
        {show("canslim") && <Tile title="CANSLIM" as_of={g.canslim?.as_of}>
          {g.canslim ? <>
            <Big v={g.canslim.canslim} label={`combined ${n(g.canslim.combined, 1)}`} />
            <div className="flex gap-1.5 font-mono tabular-nums">{"canslim".split("").map((k) => (
              <span key={k} title={k.toUpperCase()} style={{ color: tone(g.canslim!.letters[k]) }}>{k.toUpperCase()}{g.canslim!.letters[k] == null ? "—" : n(g.canslim!.letters[k])}</span>))}</div>
            <div>Peer quality {n(g.canslim.peer_quality)}</div>
          </> : <None text="Not scored" />}
        </Tile>}
        {show("stages") && <Tile title="Stage" as_of={g.stages?.as_of}>
          {g.stages?.stage ? <>
            <div className="text-lg font-semibold" style={{ color: STAGE_TONE[g.stages.stage] ?? TEXT }}>Stage {g.stages.stage}</div>
            <div>{[g.stages.sub_stage, g.stages.weeks_in_stage != null ? `${g.stages.weeks_in_stage} weeks` : null, g.stages.provisional ? "this week so far" : null].filter(Boolean).join(" · ")}</div>
            <div>{g.stages.near_breakout ? <span style={{ color: "var(--accent-green)" }}>Near breakout · </span> : ""}{n(g.stages.high_distance_pct, 1)}% from the 52-week high</div>
          </> : <None text="No stage yet" />}
        </Tile>}
        {show("trendlines") && <Tile title="Trendline Pressure" as_of={g.trendlines?.[0]?.as_of}>
          {g.trendlines?.length ? g.trendlines.map((r) => (
            <div key={r.timeframe}><b style={{ color: TEXT }}>{r.timeframe === "1W" ? "Weekly" : "Daily"}</b> {words(r.status)}
              {r.pressure != null ? <> · pressure <b style={{ color: tone(r.pressure) }}>{n(r.pressure)}</b></> : ""}
              {r.distance_pct != null ? ` · ${r.distance_pct > 0 ? `${n(r.distance_pct, 1)}% below the line` : `${n(-r.distance_pct, 1)}% above the line`}` : ""}{r.vcp ? " · VCP" : ""}</div>))
            : <None text="No falling line" />}
        </Tile>}
        {show("technical") && <Tile title="Technical (daily)" as_of={t?.as_of}>
          {t ? <>
            <div>RSI <b style={{ color: signalTone(t.rsi?.signal) }}>{n(t.rsi?.value, 1)}</b> <span style={{ color: DIM }}>{words(t.rsi?.signal)}</span></div>
            <div>MACD <b style={{ color: signalTone(t.macd?.signal) }}>{words(t.macd?.signal)}</b> <span style={{ color: DIM }}>hist {n(t.macd?.histogram, 2)}
              {t.macd?.bullish_crossover ? " · crossed up today" : t.macd?.bearish_crossover ? " · crossed down today" : ""}</span></div>
            <div>Bollinger %B <b style={{ color: TEXT }}>{n(t.bollinger?.percent_b, 2)}</b> <span style={{ color: DIM }}>width {n(t.bollinger?.bandwidth, 2)}</span></div>
            <div>Volume <b style={{ color: signalTone(t.volume_strength?.signal) }}>{n(t.volume_strength?.volume_ratio)}%</b> <span style={{ color: DIM }}>of its 30-day average</span></div>
          </> : <None text="Not enough stored prices" />}
        </Tile>}
        {show("elliott") && <Tile title="Elliott Wave" as_of={g.elliott?.as_of?.slice(0, 10)}>
          {g.elliott?.timeframes?.length ? (() => {
            const d = g.elliott.timeframes.find((r) => r.timeframe === "1D") ?? g.elliott.timeframes[0];
            const arrow = (x: string | null) => (x === "up" ? "↑" : x === "down" ? "↓" : "");
            return <>
              <div className="text-sm font-semibold" style={{ color: TEXT }}>{d.timeframe} · {EW_SETUP[d.setup ?? ""] ?? d.setup} {arrow(d.direction)}</div>
              <div>{d.zone_low != null ? `zone ₹${n(d.zone_low, 2)}–${n(d.zone_high, 2)} · ${d.zone_n ?? 0} relationships` : "no zone"}</div>
              <div>{d.invalidation != null ? `fails ${d.invalidation_side ?? "beyond"} ₹${n(d.invalidation, 2)} (${n(d.inval_pct, 1)}%)` : ""}</div>
              <div className="font-mono" style={{ color: DIM }}>{g.elliott.timeframes.map((r) => `${r.timeframe} ${EW_SHORT[r.setup ?? ""] ?? "—"}${arrow(r.direction)}`).join(" · ")}</div>
              <div style={{ color: DIM }}>One reading of the swings, not a fact.</div>
            </>;
          })() : <None text="No count" />}
        </Tile>}
        {show("setups") && <Tile title="Setups" as_of={g.setups?.[0]?.as_of}>
          {g.setups?.length ? g.setups.map((s) => (
            <div key={s.setup} className={`gl-way space-y-0.5${s.status === "NONE" ? " none" : ""}`}>
              <div className="text-sm font-semibold" style={{ color: TEXT }}>{METHOD_NAME[s.setup] ?? s.setup}</div>
              {s.status === "LEFT_OUT" ? <None text={s.reason ?? "Not read"} />
                : s.status === "NONE" ? <None text="No setup now" />
                : <>
                  <div><b style={{ color: s.status === "BREAKOUT" ? "var(--accent-green)" : s.status === "FAILED" ? "var(--accent-red)" : TEXT }}>{STATUS_INFO[s.status].label}</b> · score {n(s.score)} · {s.passed} of {s.of} checks</div>
                  <div>{levelText({ to_level_pct: s.to_level_pct })}{s.level != null ? ` of ₹${s.level.toLocaleString("en-IN")}` : ""}</div>
                  <div style={{ color: DIM }}>Rose {n(s.move_pct)}%, rested {s.sessions} sessions{s.eligible ? "" : ". Under the limits for price, range or trading, so not in the list"}</div>
                </>}
            </div>)) : <None text="Not read" />}
        </Tile>}
        {show("market") && <Tile title="Sector rotation">
          {g.market ? <>
            <div className="text-sm font-semibold" style={{ color: TEXT }}>{g.market.index_name}</div>
            <div>{words(g.market.quadrant)}{g.market.rank ? ` · rank ${g.market.rank}` : ""}</div>
            <div style={{ color: DIM }}>{g.market.price_state ?? ""}</div>
          </> : <None text="No sector index" />}
        </Tile>}
        {show("analysis") && <Tile title="Full analysis" as_of={g.analysis?.on}>
          {g.analysis?.status === "COMPLETED" ? <><Big v={g.analysis.score} label={words(g.analysis.rating)} /></>
            : g.analysis ? <div>{words(g.analysis.status)}</div> : <None text="Not run" />}
          {onAnalyse && g.analysis?.status !== "RUNNING" && g.analysis?.status !== "QUEUED" && (
            <button onClick={() => onAnalyse(g.stock_id)} className="underline mt-1" style={{ color: "var(--accent-gold-bright)" }}>{g.analysis ? "Run again" : "Run full analysis"}</button>)}
        </Tile>}
      </div>
    </div>
  );
}

// ── The side drawer, for pages whose rows have no detail of their own ───────
/** What the list the stock was opened from says about it, so the drawer shows the same session's figures. */
export type Seen = { close: number | null; chg_pct: number | null; date: string | null };
type Listener = (id: string | null, seen?: Seen) => void;
const listeners = new Set<Listener>();
export function openGlance(stockId: string, seen?: Seen) { listeners.forEach((l) => l(stockId, seen)); }

// Open a stock on its own page (App listens and switches the page): Stage Screener's or Trendline Pressure's detail.
export type PageFocus = { section: "stages" | "trendlines" | "technical"; stock_id: string; symbol: string; company_name: string; sector: string | null; n: number;
  /** technical: the chart's timeframe, and a panel to open with it */ tf?: ChartTf; side?: SideId };
const pageListeners = new Set<(f: PageFocus) => void>();
let opened = 0;
export function openOnPage(f: Omit<PageFocus, "n">) { opened += 1; pageListeners.forEach((l) => l({ ...f, n: opened })); }
export function useOpenOnPage(handler: (f: PageFocus) => void) {
  useEffect(() => { pageListeners.add(handler); return () => { pageListeners.delete(handler); }; }, [handler]);
}

const day = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" });
const mine = () => { const d = (window.history.state as { detail?: string } | null)?.detail; return d === "glance" || !!d?.endsWith(".glance"); };

/** Trading: the drawer is a step for Back, takes the keyboard while it is open and gives it back to the row it was opened from. */
function useDrawerStep(on: boolean, id: string | null, setId: (v: string | null) => void) {
  const last = useRef<string | null>(null), from = useRef<Element | null>(null), box = useRef<HTMLDivElement>(null);
  if (id) last.current = id;
  const open = useCallback((v: string | null) => {
    if (on && v && !mine()) {
      from.current = document.activeElement;
      const under = (window.history.state as { detail?: string } | null)?.detail;
      window.history.pushState({ detail: under ? `${under}.glance` : "glance" }, "", window.location.href);
    }
    setId(v);
  }, [on, setId]);
  const close = useCallback(() => { setId(null); if (on && mine()) window.history.back(); }, [on, setId]);
  useEffect(() => {
    if (!on) return;
    const pop = () => setId(mine() ? last.current : null);
    window.addEventListener("popstate", pop);
    return () => window.removeEventListener("popstate", pop);
  }, [on, setId]);
  const shown = !!id;
  useEffect(() => {
    if (!on || !shown) return;
    box.current?.focus({ preventScroll: true });
    const tab = (e: KeyboardEvent) => {
      const el = box.current;
      if (e.key !== "Tab" || !el || document.querySelector(".ex-panel")) return;
      const all = [...el.querySelectorAll<HTMLElement>("button, a[href], summary, [tabindex='0']")].filter((x) => x.offsetParent && !x.hasAttribute("disabled"));
      const at = all.indexOf(document.activeElement as HTMLElement), first = all[0], end = all[all.length - 1];
      if (!first) return;
      if (e.shiftKey ? at <= 0 : at === all.length - 1 || at < 0) { e.preventDefault(); (e.shiftKey ? end : first).focus(); }
    };
    window.addEventListener("keydown", tab);
    return () => { window.removeEventListener("keydown", tab); const f = from.current; window.setTimeout(() => { if (!mine() && f instanceof HTMLElement && f.isConnected) f.focus({ preventScroll: true }); }, 0); };
  }, [on, shown]);
  return { open, close, box };
}

/** Close, the day's change and the session: the list's own figures where it has them, else the app's last stored price. */
function LastPrice({ symbol, close, on, seen }: { symbol: string; close: number | null; on: string | null; seen?: Seen }) {
  const [quote, setQuote] = useState<Quote | null>(null);
  useEffect(() => {
    if (seen) return;
    let live = true; setQuote(null);
    getQuotes([symbol]).then((q) => { if (live) setQuote(q.quotes[symbol] ?? null); }).catch(() => undefined);
    return () => { live = false; };
  }, [symbol, seen]);
  const p = seen ?? (quote ? { close: quote.last, chg_pct: quote.chg_pct, date: quote.date } : { close, chg_pct: null, date: on });
  return (
    <div className="gl-price"><b>{p.close == null ? "No price" : `₹${p.close.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}</b>
      {p.chg_pct != null && <ChangeText value={p.chg_pct} />}<span className="mut">{p.date ? `Price of ${day(p.date)}` : "Date not known"}</span></div>
  );
}

export function GlanceDrawer({ onAnalyse }: { onAnalyse?: (stockId: string) => void }) {
  const trading = useSide().side === "trading";
  const [id, setId] = useState<string | null>(null);
  const [seen, setSeen] = useState<Seen | undefined>();
  const { data } = useGlance(id);
  const symbol = data?.symbol;
  const { open, close, box } = useDrawerStep(trading, id, setId);
  useEffect(() => { if (id) cover("gl.stock", symbol ? { symbol } : null); else uncover(); }, [id, symbol]);
  useEffect(() => uncover, []);
  useEffect(() => { const l: Listener = (v, s) => { setSeen(s); open(v); }; listeners.add(l); return () => { listeners.delete(l); }; }, [open]);
  useEffect(() => {
    if (!id) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !document.querySelector(".ex-panel")) { if (trading) e.preventDefault(); close(); } };
    window.addEventListener("keydown", esc, trading);      // Trading: before the view under it, so one Escape closes one thing
    return () => window.removeEventListener("keydown", esc, trading);
  }, [id, close, trading]);
  if (!id) return null;
  // Another page is opened from here: in Trading that is a further step, so Back returns to this drawer.
  const leave = () => setId(null);
  const pages = ([["technical", "chart"], ["stages", "Stage chart"], ["trendlines", "Trendline chart"]] as const);
  return (
    <div className="gl-drawer fixed inset-0 z-[60] flex justify-end" role="dialog" aria-modal="true" aria-label="Stock across the app">
      <button aria-label="Close" tabIndex={trading ? -1 : undefined} className="gl-shade absolute inset-0 cursor-default" style={{ background: "rgba(0,0,0,0.35)" }} onClick={close} />
      <div ref={box} tabIndex={trading ? -1 : undefined} className="gl-box relative h-full w-full max-w-[560px] overflow-y-auto p-5 fade-in" style={{ background: "var(--bg-card)", borderLeft: "1px solid var(--border-subtle)", boxShadow: "-12px 0 32px rgba(0,0,0,0.3)" }}>
        <div className="gl-top">
        <div className="gl-hd flex items-start justify-between gap-3 mb-4">
          {trading ? (
            <div className="min-w-0">
              <h2>{data?.symbol ?? id.replace(/^NSE:/, "")}</h2>
              <p>{data ? `${data.company_name}${data.basic_industry ?? data.sector ? ` · ${data.basic_industry ?? data.sector}` : ""}` : "Reading…"}</p>
              {data && <LastPrice symbol={data.symbol} close={data.technical?.close ?? null} on={data.technical?.as_of ?? null} seen={seen} />}
            </div>
          ) : (
          <div className="min-w-0">
            <div className="text-lg font-semibold truncate" style={{ color: TEXT }}>{data?.company_name ?? id}</div>
            <div className="text-xs" style={{ color: DIM }}>{data ? `${data.symbol}${data.basic_industry ? ` · ${data.basic_industry}` : data.sector ? ` · ${data.sector}` : ""}` : ""}
              {data?.technical?.close != null ? ` · close ₹${data.technical.close.toLocaleString("en-IN")}` : ""}</div>
          </div>)}
          <div className="gl-do flex items-center gap-2 shrink-0"><ExplainButton />
            <button onClick={close} aria-label="Close" className="gl-x p-1.5 rounded-lg" style={{ border: "1px solid var(--border-subtle)", color: INK }}><X className="h-4 w-4" /></button></div>
        </div>
        {data && (
          <div className="gl-go flex flex-wrap gap-2 mb-4 text-xs">
            {pages.map(([section, label]) => (
              <button key={section} className="px-3 py-1.5 rounded-lg" style={{ border: "1px solid var(--border-subtle)", color: "var(--accent-gold-bright)" }}
                      onClick={() => { leave(); openOnPage({ section, stock_id: data.stock_id, symbol: data.symbol, company_name: data.company_name, sector: data.sector }); }}>
                Open {label}</button>))}
            <FnoLink symbol={data.symbol} className="px-3 py-1.5 rounded-lg" style={{ border: "1px solid var(--border-subtle)", color: "var(--accent-gold-bright)" }} onOpen={leave} />
          </div>)}
        </div>
        <StockGlance stockId={id} narrow onAnalyse={onAnalyse ? (s) => { leave(); onAnalyse(s); } : undefined} />
      </div>
    </div>
  );
}

/** A stock name that opens the drawer. */
export function GlanceName({ stockId, children, className = "" }: { stockId: string; children: ReactNode; className?: string }) {
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); openGlance(stockId); }} title="See this stock on every page"
            className={`text-left hover:underline ${className}`}>{children}</button>
  );
}
