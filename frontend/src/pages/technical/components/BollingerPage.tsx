// Multi-timeframe Bollinger Bands screener (brief: docs/specs/Bollinger band.md §9, §11). One row per stock with
// all ten timeframes from the stored scan (backend app/technical/bollinger/scan.py); filters, views and sorting run in the browser.
// Phase 4 adds the confluence score (0–100, five parts, backend app/technical/bollinger/confluence.py) and entry readiness.
import { useEffect, useMemo, useState } from "react";
import { Slot } from "../../../daylight/AppFrame";
import { names, useExplain } from "../../../insights/useExplain";
import { Button, Card, DotText } from "../../../daylight/components";
import { BollingerDetail, SignalChip } from "./BollingerDetail";
import { getBollingerMatrix, SIGNAL_LOOK, TIMEFRAMES, type Cell, type Matrix, type MatrixRow, type Timeframe } from "../bollingerApi";

const UNIVERSES = [
  { id: "ALL", label: "All stocks" },
  { id: "nifty-50", label: "Nifty 50" }, { id: "nifty-100", label: "Nifty 100" }, { id: "nifty-200", label: "Nifty 200" },
  { id: "nifty-500", label: "Nifty 500" }, { id: "nifty-total-market", label: "Total Market" },
] as const;
const MCAPS = ["LARGE_CAP", "MID_CAP", "SMALL_CAP"];
const SIGNALS = Object.keys(SIGNAL_LOOK);
const PAGE = 100;

// cell fields (bollingerApi Cell)
const SIG = 0, DIR = 1, DET = 2, BW = 3, PCT = 4, PB = 5, MIDDIR = 6, EXT = 7, RVOL = 9;

type View = { id: string; label: string; hint: string; test: (c: Cell | undefined, r: MatrixRow) => boolean; sort?: (a: MatrixRow, b: MatrixRow, tf: Timeframe) => number };
const READINESS = [
  ["ENTRY_TRIGGER_CONFIRMED", "Entry trigger confirmed"], ["BREAKOUT_CONFIRMED", "Breakout confirmed"], ["ENTRY_TRIGGER_DEVELOPING", "Entry trigger developing"],
  ["STRONG_CONFLUENCE", "Strong confluence"], ["PULLBACK_ENTRY_WATCH", "Pullback entry watch"], ["BREAKOUT_WATCH", "Breakout watch"],
  ["SQUEEZE_WATCH", "Squeeze watch"], ["SETUP_DEVELOPING", "Setup developing"], ["EXTENDED", "Extended / chase risk"], ["WEAK_ALIGNMENT", "Weak alignment"],
  ["BEARISH", "Bearish"], ["NEUTRAL", "Neutral"],
] as const;
const CONFLUENCE_STATUSES = new Set(["STRONG_CONFLUENCE", "ENTRY_TRIGGER_DEVELOPING", "ENTRY_TRIGGER_CONFIRMED", "SETUP_DEVELOPING", "PULLBACK_ENTRY_WATCH", "BREAKOUT_WATCH"]);
const midRising = (r: MatrixRow, tfs: Timeframe[]) => tfs.filter((t) => r.tf[t]?.[MIDDIR] === "Rising" && (r.tf[t]?.[PB] ?? 0) >= 0.5).length;
const htfBull = (r: MatrixRow) => (["1M", "1W", "1D"] as Timeframe[]).filter((t) => r.tf[t]?.[MIDDIR] === "Rising" && (r.tf[t]?.[PB] ?? 0) >= 0.5).length;
const VIEWS: View[] = [
  { id: "all", label: "All signals", hint: "Every scanned stock, highest confluence score first", test: () => true },
  { id: "confluence", label: "MTF bullish confluence",
    hint: "Monthly, weekly and daily all bullish, at least two of 4H/2H/1H rising, and a constructive readiness status; highest score first",
    test: (_c, r) => htfBull(r) === 3 && midRising(r, ["4H", "2H", "1H"]) >= 2 && CONFLUENCE_STATUSES.has(r.status ?? "") },
  { id: "squeeze", label: "Squeeze", hint: "Bandwidth in the lowest 20% of its range, not expanding; tightest first", test: (c) => c?.[SIG] === "SQUEEZE",
    sort: (a, b, tf) => (a.tf[tf]?.[PCT] ?? 999) - (b.tf[tf]?.[PCT] ?? 999) },
  { id: "bull_squeeze", label: "Bullish squeeze", hint: "Squeeze, price at or above the middle band, and a rising middle band on 1M/1W/1D for at least two",
    test: (c, r) => c?.[SIG] === "SQUEEZE" && (c?.[PB] ?? 0) >= 0.5 && htfBull(r) >= 2 },
  { id: "breakout_watch", label: "Breakout watch", hint: "Bullish squeeze release, or a squeeze with price in the top 20% of the bands",
    test: (c) => (c?.[SIG] === "SQUEEZE_RELEASE" && c?.[DIR] === "bullish") || (c?.[SIG] === "SQUEEZE" && (c?.[PB] ?? 0) >= 0.8) },
  { id: "breakouts", label: "Confirmed breakouts", hint: "Close above the upper band with expansion, confirmed (strong volume first)",
    test: (c) => c?.[SIG] === "BULLISH_BREAKOUT" && !!c?.[DET]?.startsWith("confirmed"),
    sort: (a, b, tf) => (b.tf[tf]?.[RVOL] ?? 0) - (a.tf[tf]?.[RVOL] ?? 0) },
  { id: "pullbacks", label: "Pullback entries", hint: "Middle band pullback in a rising band, recovering first",
    test: (c) => c?.[SIG] === "MIDDLE_BAND_PULLBACK", sort: (a, b, tf) => Number(b.tf[tf]?.[DET] === "recovering") - Number(a.tf[tf]?.[DET] === "recovering") },
  { id: "ride", label: "Upper band riding", hint: "Five or more of the last ten closes in the top 20% of the bands, middle band rising", test: (c) => c?.[SIG] === "UPPER_BAND_RIDE" },
  { id: "refine", label: "Entry refinement",
    hint: "Higher timeframes bullish (2+ of 1M/1W/1D), a constructive daily or weekly setup, 4H/2H momentum rising, 1H/30M at or above the middle band, and 15M/10M/5M approaching or confirming a trigger; highest score first",
    test: (_c, r) => {
      const constructive = ["SQUEEZE", "SQUEEZE_BUILDING", "SQUEEZE_RELEASE", "BULLISH_BREAKOUT", "UPPER_BAND_RIDE", "MIDDLE_BAND_PULLBACK"];
      const setup = (["1D", "1W"] as Timeframe[]).some((t) => constructive.includes(r.tf[t]?.[SIG] ?? "") && r.tf[t]?.[DIR] !== "bearish" && !r.tf[t]?.[EXT]);
      const lowerReady = (["15M", "10M", "5M"] as Timeframe[]).some((t) => {
        const c = r.tf[t];
        return !!c && !c[EXT] && (["SQUEEZE", "SQUEEZE_BUILDING", "MIDDLE_BAND_PULLBACK"].includes(c[SIG])
          || (["BULLISH_BREAKOUT", "SQUEEZE_RELEASE"].includes(c[SIG]) && c[DIR] === "bullish"));
      });
      return htfBull(r) >= 2 && setup && midRising(r, ["4H", "2H"]) >= 1 && midRising(r, ["1H", "30M"]) >= 1 && lowerReady && r.status !== "EXTENDED";
    } },
  { id: "reversal", label: "Lower band reversal watch", hint: "At the lower band with two or more signs of recovery (a watch, not a buy)", test: (c) => c?.[SIG] === "LOWER_BAND_REVERSAL_WATCH" },
];

type SortKey = "sym" | "price" | "chg" | "vol" | "rvol" | "bw" | "pct" | "pb" | "htf" | "setup" | "score";

export function BollingerPage() {
  const [matrix, setMatrix] = useState<Matrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tf, setTf] = useState<Timeframe>("1D");
  const [view, setView] = useState("all");
  const [universe, setUniverse] = useState("nifty-500");
  const [search, setSearch] = useState("");
  const [sector, setSector] = useState("");
  const [mcaps, setMcaps] = useState<string[]>([]);
  const [priceMin, setPriceMin] = useState(""), [priceMax, setPriceMax] = useState("");
  const [minValueCr, setMinValueCr] = useState("");
  const [signals, setSignals] = useState<string[]>([]);
  const [direction, setDirection] = useState("");
  const [pctMax, setPctMax] = useState("");
  const [rvolMin, setRvolMin] = useState("");
  const [zone, setZone] = useState("");
  const [breakout, setBreakout] = useState("");
  const [midDir, setMidDir] = useState("");
  const [htfMin, setHtfMin] = useState(0);
  const [scoreMin, setScoreMin] = useState("");
  const [readiness, setReadiness] = useState("");
  const [hideLimited, setHideLimited] = useState(true);
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "score", dir: -1 });
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);

  const load = () => {
    setLoading(true); setError(null);
    getBollingerMatrix().then(setMatrix).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  useEffect(() => setPage(0), [tf, view, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, pctMax, rvolMin, zone, breakout, midDir, htfMin, scoreMin, readiness, hideLimited]);

  const sectors = useMemo(() => [...new Set((matrix?.rows ?? []).map((r) => r.sector).filter(Boolean) as string[])].sort(), [matrix]);

  // the universe and stock filters (before the view), so the summary cards count within them
  const base = useMemo(() => {
    const num = (s: string) => (s.trim() === "" ? null : Number(s));
    const q = search.trim().toUpperCase();
    return (matrix?.rows ?? []).filter((r) => {
      if (universe !== "ALL" && !r.idx.includes(universe)) return false;
      if (q && !r.sym.includes(q) && !r.name.toUpperCase().includes(q)) return false;
      if (sector && r.sector !== sector) return false;
      if (mcaps.length && !mcaps.includes(r.mcap_cat ?? "")) return false;
      if (num(priceMin) !== null && (r.price ?? 0) < num(priceMin)!) return false;
      if (num(priceMax) !== null && (r.price ?? Infinity) > num(priceMax)!) return false;
      if (num(minValueCr) !== null && ((r.price ?? 0) * (r.vol ?? 0)) / 1e7 < num(minValueCr)!) return false;
      const c = r.tf[tf];
      if (signals.length && !signals.includes(c?.[SIG] ?? "")) return false;
      if (direction && c?.[DIR] !== direction) return false;
      if (num(pctMax) !== null && ((c?.[PCT] ?? 999) > num(pctMax)!)) return false;
      if (num(rvolMin) !== null && ((c?.[RVOL] ?? 0) < num(rvolMin)!)) return false;
      const pb = c?.[PB];
      if (zone === "above" && !(pb != null && pb > 1)) return false;
      if (zone === "upper" && !(pb != null && pb >= 0.8)) return false;
      if (zone === "middle" && !(pb != null && pb > 0.35 && pb < 0.65)) return false;
      if (zone === "lower" && !(pb != null && pb <= 0.2)) return false;
      if (zone === "below" && !(pb != null && pb < 0)) return false;
      if (breakout && !(c?.[SIG] === "BULLISH_BREAKOUT" && c?.[DET]?.startsWith(breakout))) return false;
      if (midDir && c?.[MIDDIR] !== midDir) return false;
      if (htfMin && htfBull(r) < htfMin) return false;
      if (num(scoreMin) !== null && (r.score ?? -1) < num(scoreMin)!) return false;
      if (readiness && r.status !== readiness) return false;
      if (hideLimited && r.limited) return false;
      return true;
    });
  }, [matrix, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, pctMax, rvolMin, zone, breakout, midDir, htfMin, tf, scoreMin, readiness, hideLimited]);

  const activeView = VIEWS.find((v) => v.id === view)!;
  const rows = useMemo(() => {
    const picked = base.filter((r) => activeView.test(r.tf[tf], r));
    const val = (r: MatrixRow): number | string => {
      const c = r.tf[tf];
      switch (sort.key) {
        case "sym": return r.sym;
        case "price": return r.price ?? -Infinity;
        case "chg": return r.chg ?? -Infinity;
        case "vol": return (r.price ?? 0) * (r.vol ?? 0);
        case "rvol": return c?.[RVOL] ?? -Infinity;
        case "bw": return c?.[BW] ?? Infinity;
        case "pct": return c?.[PCT] ?? Infinity;
        case "pb": return c?.[PB] ?? -Infinity;
        case "setup": return c?.[SIG] ?? "";
        case "htf": return htfBull(r);
        default: return r.score ?? -1;
      }
    };
    return [...picked].sort((a, b) => {
      if (activeView.sort && sort.key === "score" && sort.dir === -1) return activeView.sort(a, b, tf) || (b.score ?? -1) - (a.score ?? -1);
      const x = val(a), y = val(b);
      const d = typeof x === "string" ? x.localeCompare(y as string) : (x as number) - (y as number);
      return d * sort.dir || a.sym.localeCompare(b.sym);
    });
  }, [base, activeView, tf, sort]);

  const symbols = useMemo(() => names(rows.map((r) => r.sym)), [rows]);
  useExplain(open ? null : "list.bollinger", matrix ? { timeframe: tf, shown: symbols, universe, by_sector: !!sector } : null);

  const count = (pred: (c: Cell | undefined) => boolean) => base.filter((r) => pred(r.tf[tf])).length;
  const cards = [
    { label: "Stocks scanned", value: base.length, view: "all" },
    { label: "Squeeze", value: count((c) => c?.[SIG] === "SQUEEZE"), view: "squeeze" },
    { label: "Squeeze building", value: count((c) => c?.[SIG] === "SQUEEZE_BUILDING"), signal: "SQUEEZE_BUILDING" },
    { label: "Breakout watch", value: base.filter((r) => VIEWS.find((v) => v.id === "breakout_watch")!.test(r.tf[tf], r)).length, view: "breakout_watch" },
    { label: "Breakouts confirmed", value: count((c) => c?.[SIG] === "BULLISH_BREAKOUT" && !!c?.[DET]?.startsWith("confirmed")), view: "breakouts" },
    { label: "Bullish confluence", value: base.filter((r) => VIEWS[1].test(r.tf[tf], r)).length, view: "confluence" },
    { label: "Pullbacks", value: count((c) => c?.[SIG] === "MIDDLE_BAND_PULLBACK"), view: "pullbacks" },
    { label: "Volatility expansion", value: count((c) => c?.[SIG] === "BAND_EXPANSION" || c?.[SIG] === "SQUEEZE_RELEASE"), signals: ["BAND_EXPANSION", "SQUEEZE_RELEASE"] },
    { label: "Extended", value: count((c) => !!c?.[EXT]), breakout: "extended" },
  ];

  function clickCard(card: (typeof cards)[number]) {
    setView(card.view ?? "all");
    setSignals(card.signal ? [card.signal] : card.signals ?? []);
    setBreakout(card.breakout ?? "");
  }
  const toggle = (list: string[], set: (v: string[]) => void, v: string) => set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const head = (key: SortKey, label: string, right = true) => (
    <th onClick={() => setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : -1 }))}
      className={`px-2 py-2 font-medium cursor-pointer select-none whitespace-nowrap hover:text-gray-300 ${right ? "text-right" : "text-left"}`}>
      {label}{sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : ""}
    </th>
  );
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const fmt = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const input = "w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200 focus:border-blue-500 focus:outline-none";
  const label = "block text-[10px] font-semibold uppercase tracking-widest text-gray-500 mb-1";

  // Daylight (phase 11): the filter column is the right column's Filters card; counters, presets and the table fill the main area
  return (
    <>
      <Slot name="tabs"><Button className="tall" style={{ order: 1 }} onClick={load}>↻ Reload</Button></Slot>
      <Slot name="top">{matrix?.scanned_at && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Scanned {new Date(matrix.scanned_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</span>}</Slot>
      <Slot name="right"><Card className="dl-filters" title="Filters">
        <div className="space-y-4 text-xs">
          <div>
            <span className={label}>Entry readiness</span>
            <select value={readiness} onChange={(e) => setReadiness(e.target.value)} className={input}>
              <option value="">Any</option>{READINESS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2 items-end">
            <div><span className={label}>Score ≥</span><input value={scoreMin} onChange={(e) => setScoreMin(e.target.value)} className={input} inputMode="decimal" placeholder="e.g. 70" /></div>
            <label className="flex items-center gap-1.5 text-[11px] text-gray-400 pb-1 cursor-pointer" title="Recent listings with too few monthly/weekly candles: their score rests on the daily chart alone">
              <input type="checkbox" checked={hideLimited} onChange={(e) => setHideLimited(e.target.checked)} /> Hide short history</label>
          </div>
          <div className="border-t border-gray-800" />
          <div>
            <span className={label}>Timeframe for filters and setup</span>
            <div className="grid grid-cols-5 gap-1">
              {TIMEFRAMES.map((t) => (
                <button key={t} onClick={() => setTf(t)}
                  className={`rounded px-1 py-1 text-[11px] ${t === tf ? "bg-blue-600/20 text-blue-300 border border-blue-700/50" : "text-gray-400 hover:bg-gray-800 border border-transparent"}`}>{t}</button>
              ))}
            </div>
          </div>
          <div>
            <span className={label}>Stock universe</span>
            <select value={universe} onChange={(e) => setUniverse(e.target.value)} className={input}>
              {UNIVERSES.map((u) => <option key={u.id} value={u.id}>{u.label}</option>)}
            </select>
            <p className="text-[10px] text-gray-600 mt-1">Intraday timeframes cover Nifty 500, the shortlisted smaller stocks and any stock you open.</p>
          </div>
          <div>
            <span className={label}>Search</span>
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Symbol or name" className={input} />
          </div>
          <div>
            <span className={label}>Sector</span>
            <select value={sector} onChange={(e) => setSector(e.target.value)} className={input}>
              <option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}
            </select>
          </div>
          <div>
            <span className={label}>Market cap</span>
            <div className="flex gap-1">{MCAPS.map((m) => (
              <button key={m} onClick={() => toggle(mcaps, setMcaps, m)}
                className={`flex-1 rounded px-1 py-1 text-[10px] border ${mcaps.includes(m) ? "border-blue-700/60 text-blue-300 bg-blue-600/15" : "border-gray-800 text-gray-400"}`}>
                {m.replace("_CAP", "").toLowerCase()}</button>))}</div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div><span className={label}>Price ≥</span><input value={priceMin} onChange={(e) => setPriceMin(e.target.value)} className={input} inputMode="decimal" /></div>
            <div><span className={label}>Price ≤</span><input value={priceMax} onChange={(e) => setPriceMax(e.target.value)} className={input} inputMode="decimal" /></div>
          </div>
          <div><span className={label}>Min traded value, ₹ Cr (1D)</span><input value={minValueCr} onChange={(e) => setMinValueCr(e.target.value)} className={input} inputMode="decimal" /></div>
          <div className="border-t border-gray-800" />
          <div>
            <span className={label}>Signal on {tf}</span>
            <div className="space-y-0.5">{SIGNALS.map((s) => (
              <label key={s} className="flex items-center gap-2 cursor-pointer py-0.5">
                <input type="checkbox" checked={signals.includes(s)} onChange={() => toggle(signals, setSignals, s)} />
                <span>{SIGNAL_LOOK[s].label}</span>
              </label>))}</div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div><span className={label}>Direction</span>
              <select value={direction} onChange={(e) => setDirection(e.target.value)} className={input}>
                <option value="">Any</option><option value="bullish">Bullish</option><option value="bearish">Bearish</option><option value="neutral">Neutral</option>
              </select></div>
            <div><span className={label}>Middle band</span>
              <select value={midDir} onChange={(e) => setMidDir(e.target.value)} className={input}>
                <option value="">Any</option><option>Rising</option><option>Flat</option><option>Falling</option>
              </select></div>
            <div><span className={label}>BW pctl ≤</span><input value={pctMax} onChange={(e) => setPctMax(e.target.value)} className={input} inputMode="decimal" placeholder="e.g. 20" /></div>
            <div><span className={label}>Rel vol ≥</span><input value={rvolMin} onChange={(e) => setRvolMin(e.target.value)} className={input} inputMode="decimal" placeholder="e.g. 1.5" /></div>
          </div>
          <div><span className={label}>Price within the bands (%B)</span>
            <select value={zone} onChange={(e) => setZone(e.target.value)} className={input}>
              <option value="">Anywhere</option><option value="above">Above the upper band</option><option value="upper">Near the upper band (≥ 0.8)</option>
              <option value="middle">Near the middle band</option><option value="lower">Near the lower band (≤ 0.2)</option><option value="below">Below the lower band</option>
            </select></div>
          <div><span className={label}>Breakout status</span>
            <select value={breakout} onChange={(e) => setBreakout(e.target.value)} className={input}>
              <option value="">Any</option><option value="developing">Developing</option><option value="confirmed">Confirmed</option><option value="extended">Extended (chase risk)</option>
            </select></div>
          <div><span className={label}>Higher timeframes rising (1M/1W/1D)</span>
            <select value={htfMin} onChange={(e) => setHtfMin(Number(e.target.value))} className={input}>
              <option value={0}>Any</option><option value={1}>At least 1</option><option value={2}>At least 2</option><option value={3}>All 3</option>
            </select>
            <p className="text-[10px] text-gray-600 mt-1">Rising middle band with price at or above it.</p></div>
          <button onClick={() => { setSignals([]); setDirection(""); setPctMax(""); setRvolMin(""); setZone(""); setBreakout(""); setMidDir(""); setHtfMin(0);
            setSector(""); setMcaps([]); setPriceMin(""); setPriceMax(""); setMinValueCr(""); setSearch(""); setView("all");
            setScoreMin(""); setReadiness(""); setHideLimited(true); }}
            className="dl-btn panel" style={{ width: "100%", justifyContent: "center" }}>Clear filters</button>
        </div>
      </Card></Slot>

      <div className="tech-panel space-y-4" style={{ padding: 20, flex: "1 0 auto" }}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1">
            {VIEWS.map((v) => (
              <button key={v.id} title={v.hint} onClick={() => setView(v.id)}
                className="stage-pill" aria-pressed={view === v.id}>{v.label}</button>
            ))}
          </div>
          <div className="text-[11px] text-gray-500">
            {matrix?.scanned_at ? `Scanned ${new Date(matrix.scanned_at).toLocaleString("en-IN")}` : ""}
            <button onClick={load} className="ml-2 text-blue-400 hover:text-blue-300">Reload</button>
          </div>
        </div>
        <p className="text-[11px] text-gray-500 -mt-2">{activeView.hint}. Signals on <b className="text-gray-300">{tf}</b>; completed candles only.</p>

        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {loading && !matrix && <div className="py-16 text-center text-gray-500 text-sm animate-pulse">Loading the scan…</div>}

        {matrix && (<>
          <div className="grid grid-cols-2 md:grid-cols-5 xl:grid-cols-9 gap-2">
            {cards.map((c) => (
              <button key={c.label} onClick={() => clickCard(c)} className="tech-tile px-3 py-2.5 text-left">
                <div className="text-[11px] text-gray-400">{c.label}</div>
                <div className="text-2xl font-bold text-gray-100 tabular-nums" style={{ letterSpacing: "-0.03em" }}>{c.value.toLocaleString("en-IN")}</div>
                <div className="text-[10px] text-gray-600">{c.label === "Stocks scanned" ? "in this universe" : c.label === "Bullish confluence" ? "all timeframes" : `on ${tf}`}</div>
              </button>
            ))}
          </div>

          <div className="flex items-center justify-between text-xs text-gray-500">
            <span><b className="text-gray-300">{rows.length.toLocaleString("en-IN")}</b> stocks</span>
            <span className="flex items-center gap-2">
              <button disabled={page === 0} onClick={() => setPage((p) => p - 1)} className="px-2 disabled:opacity-30 hover:text-gray-200">‹ Prev</button>
              {page + 1} / {Math.max(1, Math.ceil(rows.length / PAGE))}
              <button disabled={(page + 1) * PAGE >= rows.length} onClick={() => setPage((p) => p + 1)} className="px-2 disabled:opacity-30 hover:text-gray-200">Next ›</button>
            </span>
          </div>

          <div className="tech-panel overflow-x-auto">
            <table className="w-full text-xs tabular-nums">
              <thead className="text-gray-500 border-b border-gray-800">
                <tr>
                  {head("sym", "Stock", false)}
                  {head("score", "Score")}
                  <th className="px-2 py-2 text-left font-medium whitespace-nowrap">Entry readiness</th>
                  {head("price", "Price")}{head("chg", "Chg %")}{head("vol", "Value ₹Cr")}{head("rvol", "Rel vol")}
                  {TIMEFRAMES.map((t) => <th key={t} className={`px-1 py-2 text-center font-medium ${t === tf ? "text-blue-300" : ""}`}>{t}</th>)}
                  {head("setup", `Setup (${tf})`, false)}{head("bw", "BW %")}{head("pct", "Pctl")}{head("pb", "%B")}
                  <th className="px-2 py-2 text-left font-medium">Middle</th>
                  {head("htf", "HTF ↑")}
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => {
                  const c = r.tf[tf];
                  return (
                    <tr key={r.id} onClick={() => setOpen(r.sym)} className="border-b border-gray-900 hover:bg-gray-800/40 cursor-pointer">
                      <td className="px-2 py-1.5 text-left">
                        <div className="font-mono font-semibold text-gray-100">{r.sym}</div>
                        <div className="text-[10px] text-gray-500 truncate max-w-[180px]">{r.name}{r.sector ? ` · ${r.sector}` : ""}</div>
                      </td>
                      <td className="px-2 py-1.5 text-right">
                        <span className="font-semibold text-gray-100">{r.score != null ? r.score.toFixed(0) : "—"}</span>
                        {r.limited && <span className="ml-1 text-[9px] text-amber-400" title="Short history: score rests on the daily chart alone">SH</span>}
                        {r.intraday === false && <span className="ml-1 text-[9px] text-gray-600" title="No intraday candles: scored on 1M/1W/1D only">D</span>}
                      </td>
                      <td className="px-2 py-1.5 text-left whitespace-nowrap">
                        <DotText text={r.status_label ?? "—"} />
                        {r.stage && <div className="text-[10px] text-gray-600">{r.stage}</div>}
                      </td>
                      <td className="px-2 py-1.5 text-right text-gray-200">{fmt(r.price)}</td>
                      <td className="px-2 py-1.5 text-right" style={{ color: (r.chg ?? 0) >= 0 ? "rgb(var(--tw-green-400))" : "rgb(var(--tw-red-400))" }}>{r.chg != null ? `${r.chg > 0 ? "+" : ""}${r.chg.toFixed(2)}` : "—"}</td>
                      <td className="px-2 py-1.5 text-right">{r.price && r.vol ? fmt((r.price * r.vol) / 1e7, 1) : "—"}</td>
                      <td className="px-2 py-1.5 text-right">{fmt(r.rvol)}</td>
                      {TIMEFRAMES.map((t) => {
                        const x = r.tf[t];
                        return <td key={t} className={`px-0.5 py-1.5 text-center ${t === tf ? "bg-blue-600/5" : ""}`}>
                          {x ? <SignalChip small signal={x[SIG]} direction={x[DIR]} detail={x[DET]} /> : <span className="text-gray-700" title="Not scanned on this timeframe">—</span>}
                        </td>;
                      })}
                      <td className="px-2 py-1.5 text-left whitespace-nowrap">
                        {c ? <><span>{SIGNAL_LOOK[c[SIG]]?.label ?? c[SIG]}</span>
                          {c[DET] && <span className="text-gray-500"> · {c[DET]}</span>}</> : "—"}
                      </td>
                      <td className="px-2 py-1.5 text-right">{fmt(c?.[BW])}</td>
                      <td className="px-2 py-1.5 text-right">{fmt(c?.[PCT], 0)}</td>
                      <td className="px-2 py-1.5 text-right">{fmt(c?.[PB])}</td>
                      <td className="px-2 py-1.5 text-left">{c?.[MIDDIR] ?? "—"}</td>
                      <td className="px-2 py-1.5 text-right">{htfBull(r)}/3</td>
                    </tr>
                  );
                })}
                {shown.length === 0 && <tr><td colSpan={23} className="py-10 text-center text-gray-600">No stocks match these filters.</td></tr>}
              </tbody>
            </table>
          </div>
          <p className="text-[10px] text-gray-600">
            Chips: {Object.entries(SIGNAL_LOOK).map(([k, v]) => `${v.short} ${v.label}`).join(" · ")}. ↑/↓ direction; ! extended. "—": timeframe not scanned for this stock.
            HTF ↑: how many of 1M/1W/1D have a rising middle band with price at or above it. Score: 0–100 technical alignment (open a stock for the
            breakdown); SH short history, D daily-only (no intraday candles). A high score is alignment, not a forecast. A research screen, not buy or sell calls.
          </p>
        </>)}
      </div>
      {open && <BollingerDetail symbol={open} initialTf={tf} onClose={() => setOpen(null)} />}
    </>
  );
}
