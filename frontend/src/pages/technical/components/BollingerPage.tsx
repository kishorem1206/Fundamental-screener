// Multi-timeframe Bollinger Bands screener (brief: docs/specs/Bollinger band.md §9, §11). One row per stock with
// all ten timeframes from the stored scan (backend app/technical/bollinger/scan.py); filters, views and sorting run in the browser.
// Phase 4 adds the confluence score (0–100, five parts, backend app/technical/bollinger/confluence.py) and entry readiness.
import { useCallback, useEffect, useMemo, useState } from "react";
import { Slot } from "../../../daylight/AppFrame";
import { names, useExplain } from "../../../insights/useExplain";
import { Button, Card, DotText, Note, Pager, StatStrip } from "../../../daylight/components";
import { NavIcon } from "../../../daylight/icons";
import { TableScroll } from "../../../daylight/TableScroll";
import { Applied, setOnes, SortTh, StockCell, TfChoice } from "../../../daylight/ListParts";
import { rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../../app/pageState";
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

const ZONES = [["", "Anywhere"], ["above", "Above the upper band"], ["upper", "Near the upper band (≥ 0.8)"], ["middle", "Near the middle band"], ["lower", "Near the lower band (≤ 0.2)"], ["below", "Below the lower band"]] as const;

type SortKey = "sym" | "price" | "chg" | "vol" | "rvol" | "bw" | "pct" | "pb" | "htf" | "setup" | "score";

export function BollingerPage() {
  const [matrix, setMatrix] = useState<Matrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tf, setTf] = useKept<Timeframe>(`bollinger:tf`, "1D");
  const [view, setView] = useKept(`bollinger:view`, "all");
  const [universe, setUniverse] = useKept(`bollinger:universe`, "nifty-500");
  const [search, setSearch] = useKept(`bollinger:search`, "");
  const [sector, setSector] = useKept(`bollinger:sector`, "");
  const [mcaps, setMcaps] = useKept<string[]>(`bollinger:mcaps`, []);
  const [priceMin, setPriceMin] = useKept(`bollinger:priceMin`, ""), [priceMax, setPriceMax] = useKept(`bollinger:priceMax`, "");
  const [minValueCr, setMinValueCr] = useKept(`bollinger:minValueCr`, "");
  const [signals, setSignals] = useKept<string[]>(`bollinger:signals`, []);
  const [direction, setDirection] = useKept(`bollinger:direction`, "");
  const [pctMax, setPctMax] = useKept(`bollinger:pctMax`, "");
  const [rvolMin, setRvolMin] = useKept(`bollinger:rvolMin`, "");
  const [zone, setZone] = useKept(`bollinger:zone`, "");
  const [breakout, setBreakout] = useKept(`bollinger:breakout`, "");
  const [midDir, setMidDir] = useKept(`bollinger:midDir`, "");
  const [htfMin, setHtfMin] = useKept(`bollinger:htfMin`, 0);
  const [scoreMin, setScoreMin] = useKept(`bollinger:scoreMin`, "");
  const [readiness, setReadiness] = useKept(`bollinger:readiness`, "");
  const [hideLimited, setHideLimited] = useKept(`bollinger:hideLimited`, true);
  const [sort, setSort] = useKept<{ key: SortKey; dir: 1 | -1 }>(`bollinger:sort`, { key: "score", dir: -1 });
  const [page, setPage] = useKept(`bollinger:page`, 0);
  const [open, setOpen] = useDetail<string>("bollinger", (x) => x);
  const close = useCallback(() => setOpen(null), [setOpen]);
  useKeepScroll("bollinger", !!matrix);

  const load = () => {
    setLoading(true); setError(null);
    getBollingerMatrix().then(setMatrix).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  useChanged(() => setPage(0), [tf, view, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, pctMax, rvolMin, zone, breakout, midDir, htfMin, scoreMin, readiness, hideLimited]);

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
  const by = (key: SortKey) => setSort((x) => ({ key, dir: x.key === key ? (x.dir === 1 ? -1 : 1) : -1 }));
  const head = (key: SortKey, label: string, right = true) => <SortTh key={key} k={key} sort={sort} onSort={by} right={right} id={key === "sym"}>{label}</SortTh>;
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const fmt = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const clear = () => { setSignals([]); setDirection(""); setPctMax(""); setRvolMin(""); setZone(""); setBreakout(""); setMidDir(""); setHtfMin(0);
    setSector(""); setMcaps([]); setPriceMin(""); setPriceMax(""); setMinValueCr(""); setSearch(""); setView("all"); setScoreMin(""); setReadiness(""); setHideLimited(true); };
  const clearAll = () => { clear(); setUniverse("nifty-500"); };
  const cap = (m: string) => m.replace("_CAP", "").toLowerCase();
  const applied = setOnes([
    ["universe", universe !== "nifty-500", UNIVERSES.find((u) => u.id === universe)?.label, () => setUniverse("nifty-500")], ["search", search.trim(), `“${search.trim()}”`, () => setSearch("")], ["sector", sector, sector, () => setSector("")],
    ...mcaps.map((m): [string, unknown, string, () => void] => [m, true, `${cap(m)} cap`, () => toggle(mcaps, setMcaps, m)]), ...signals.map((x): [string, unknown, string, () => void] => [x, true, SIGNAL_LOOK[x]?.label ?? x, () => toggle(signals, setSignals, x)]),
    ["direction", direction, `Direction: ${direction}`, () => setDirection("")], ["mid", midDir, `Middle band ${midDir.toLowerCase()}`, () => setMidDir("")], ["pct", pctMax.trim(), `BW pctl ≤ ${pctMax}`, () => setPctMax("")], ["rvol", rvolMin.trim(), `Rel vol ≥ ${rvolMin}`, () => setRvolMin("")],
    ["zone", zone, ZONES.find(([k]) => k === zone)?.[1], () => setZone("")], ["breakout", breakout, `Breakout: ${breakout}`, () => setBreakout("")], ["htf", htfMin, `Higher timeframes ≥ ${htfMin}`, () => setHtfMin(0)], ["score", scoreMin.trim(), `Score ≥ ${scoreMin}`, () => setScoreMin("")],
    ["ready", readiness, READINESS.find(([k]) => k === readiness)?.[1], () => setReadiness("")], ["limited", !hideLimited, "Short history shown", () => setHideLimited(true)],
    ["priceMin", priceMin.trim(), `Price ≥ ${priceMin}`, () => setPriceMin("")], ["priceMax", priceMax.trim(), `Price ≤ ${priceMax}`, () => setPriceMax("")], ["value", minValueCr.trim(), `Traded value ≥ ₹${minValueCr} Cr`, () => setMinValueCr("")],
  ]);
  const card = cards.find((c) => (c.view ?? "all") === view && (c.breakout ?? "") === breakout && (c.signal ? [c.signal] : c.signals ?? []).join() === signals.join())?.label ?? null;
  const select = (name: string, value: string | number, set: (v: string) => void, options: readonly (readonly [string | number, string])[], shownLabel = name) => (
    <div><div className="dl-label">{shownLabel}</div><select className="dl-field" aria-label={name} value={value} onChange={(e) => set(e.target.value)}>{options.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>);
  const box = (name: string, value: string, set: (v: string) => void, placeholder = "—", shownLabel = name) => (
    <div><div className="dl-label">{shownLabel}</div><input className="dl-field" aria-label={name} value={value} onChange={(e) => set(e.target.value)} inputMode="decimal" placeholder={placeholder} /></div>);
  const title = "Bollinger Bands, every timeframe";

  return (
    <>
      <Slot name="tabs"><Button className="tall" style={{ order: 1 }} onClick={load} disabled={loading}>{loading ? "Loading…" : "↻ Reload"}</Button></Slot>
      <Slot name="top">{matrix?.scanned_at && <span className="mut" title={`Scanned ${new Date(matrix.scanned_at).toLocaleString("en-IN")}`} style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Scanned {new Date(matrix.scanned_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</span>}</Slot>
      <Slot name="right" label="Filters" count={applied.length}>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={clear}>Clear filters</button>}>
          <div className="row2">{select("Entry readiness", readiness, setReadiness, [["", "Any"], ...READINESS])}{box("Score at least", scoreMin, setScoreMin, "e.g. 70", "Score ≥")}</div>
          <div className="row2">{select("Stock universe", universe, setUniverse, UNIVERSES.map((u) => [u.id, u.label] as const))}{select("Sector", sector, setSector, [["", "All sectors"], ...sectors.map((x) => [x, x] as const)])}</div>
          <Note style={{ marginTop: 6 }}>Intraday timeframes cover Nifty 500, the shortlisted smaller stocks and any stock you open.</Note>
          <div className="dl-label">Market cap</div>
          <div className="dl-chips-wrap" style={{ alignItems: "center" }}>
            {MCAPS.map((m) => <button key={m} className="dl-toggle" aria-pressed={mcaps.includes(m)} onClick={() => toggle(mcaps, setMcaps, m)}>{cap(m).replace(/^./, (x) => x.toUpperCase())}</button>)}
            <label className="r" style={{ gap: 6, fontSize: 12, cursor: "pointer" }} title="Recent listings with too few monthly/weekly candles: their score rests on the daily chart alone">
              <input type="checkbox" checked={hideLimited} onChange={(e) => setHideLimited(e.target.checked)} style={{ accentColor: "var(--blue)" }} /> Hide short history</label>
          </div>
          <div className="dl-label">Signal on {tf}</div>
          <div className="dl-chips-wrap">{SIGNALS.map((x) => <button key={x} className="dl-toggle" aria-pressed={signals.includes(x)} onClick={() => toggle(signals, setSignals, x)}>{SIGNAL_LOOK[x].label}</button>)}</div>
          <div className="row2">{select("Direction", direction, setDirection, [["", "Any"], ["bullish", "Bullish"], ["bearish", "Bearish"], ["neutral", "Neutral"]])}{select("Middle band", midDir, setMidDir, [["", "Any"], ["Rising", "Rising"], ["Flat", "Flat"], ["Falling", "Falling"]])}</div>
          <div className="row2">{box("Bandwidth percentile at most", pctMax, setPctMax, "e.g. 20", "BW pctl ≤")}{box("Relative volume at least", rvolMin, setRvolMin, "e.g. 1.5", "Rel vol ≥")}</div>
          {select("Price within the bands (%B)", zone, setZone, ZONES)}
          {select("Breakout status", breakout, setBreakout, [["", "Any"], ["developing", "Developing"], ["confirmed", "Confirmed"], ["extended", "Extended (chase risk)"]])}
          {select("Higher timeframes rising (1M/1W/1D)", htfMin, (v) => setHtfMin(Number(v)), [[0, "Any"], [1, "At least 1"], [2, "At least 2"], [3, "All 3"]])}
          <Note style={{ marginTop: 4 }}>Rising middle band with price at or above it.</Note>
          <div className="row3">{box("Price at least", priceMin, setPriceMin, "—", "Price ≥")}{box("Price at most", priceMax, setPriceMax, "—", "Price ≤")}{box("Min traded value, ₹ Cr (1D)", minValueCr, setMinValueCr, "—", "Min ₹ Cr (1D)")}</div>
        </Card>
      </Slot>

      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)", background: "var(--dn-soft)" }}>{error}</div>}
      {loading && !matrix && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Loading the scan…</div>}

      {matrix && (<>
        <StatStrip label="Counters" selected={card} onPick={(x) => { const c = cards.find((y) => y.label === x); if (c) clickCard(c); }}
          stats={cards.map((c) => ({ id: c.label, label: c.label, value: c.value.toLocaleString("en-IN"), sub: c.label === "Stocks scanned" ? "in this universe" : c.label === "Bullish confluence" ? "all timeframes" : `on ${tf}` }))} />
        <div className="dl-presets" role="group" aria-label="Presets">
          {VIEWS.map((v) => <button key={v.id} title={v.hint} aria-pressed={view === v.id} onClick={() => setView(v.id)}>{v.label}</button>)}
        </div>

        <section className="dl-tbl" aria-label={title}>
          <div className="head">
            <div style={{ minWidth: 0, flex: "1 1 260px" }}>
              <div className="ttl">{title}</div>
              <div className="dl-note">{activeView.hint}. Signals on <b>{tf}</b>; completed candles only.</div>
            </div>
            <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
              <label className="dl-field" style={{ width: 170 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Symbol or name" aria-label="Symbol or name" /></label>
              <Pager page={page} pages={Math.ceil(rows.length / PAGE)} onPage={setPage} />
            </div>
          </div>
          <TfChoice tfs={TIMEFRAMES} value={tf} onPick={setTf} />
          <Applied items={applied} onClear={clearAll} />
          <TableScroll label={title}>
            <table className="tr-matrix">
              <thead>
                <tr>
                  {head("sym", "Stock", false)}{head("score", "Score", false)}
                  <th>Entry readiness</th>
                  {head("price", "Price")}{head("chg", "Chg %")}
                  {TIMEFRAMES.map((t) => <th key={t} className={`dl-tf${t === tf ? " cur" : ""}`} style={t === tf ? { color: "var(--sel-fg)" } : undefined}>{t}</th>)}
                  {head("setup", `Setup (${tf})`, false)}{head("bw", "BW %")}{head("pct", "Pctl")}{head("pb", "%B")}
                  <th>Middle</th>
                  {head("vol", "Value ₹Cr")}{head("rvol", "Rel vol")}{head("htf", "HTF ↑")}
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => {
                  const c = r.tf[tf];
                  return (
                    <tr key={r.id} {...rowProps(r.sym, () => setOpen(r.sym))} style={{ cursor: "pointer" }}>
                      <StockCell sym={r.sym} name={r.name} more={r.sector} />
                      <td style={{ whiteSpace: "nowrap" }}><span className="dl-hc qb">{r.score != null ? r.score.toFixed(0) : "—"}</span>
                        {r.limited && <span className="mut" style={{ marginLeft: 4, fontSize: 12 }} title="Short history: score rests on the daily chart alone">SH</span>}
                        {r.intraday === false && <span className="mut" style={{ marginLeft: 4, fontSize: 12 }} title="No intraday candles: scored on 1M/1W/1D only">D</span>}</td>
                      <td><DotText text={r.status_label ?? "—"} sub={r.stage ?? undefined} /></td>
                      <td className="dl-r">{fmt(r.price)}</td>
                      <td className="dl-r" style={{ color: r.chg == null || r.chg === 0 ? undefined : r.chg > 0 ? "var(--up-t)" : "var(--dn-t)" }}>{r.chg != null ? `${r.chg > 0 ? "+" : ""}${r.chg.toFixed(2)}` : "—"}</td>
                      {TIMEFRAMES.map((t) => {
                        const x = r.tf[t];
                        return <td key={t} className={`dl-tf${t === tf ? " cur" : ""}`}>{x ? <SignalChip small signal={x[SIG]} direction={x[DIR]} detail={x[DET]} /> : <span className="mut" title="Not scanned on this timeframe">—</span>}</td>;
                      })}
                      <td style={{ whiteSpace: "nowrap" }}>{c ? <>{SIGNAL_LOOK[c[SIG]]?.label ?? c[SIG]}{c[DET] && <span className="mut"> · {c[DET]}</span>}</> : "—"}</td>
                      <td className="dl-r">{fmt(c?.[BW])}</td>
                      <td className="dl-r">{fmt(c?.[PCT], 0)}</td>
                      <td className="dl-r">{fmt(c?.[PB])}</td>
                      <td>{c?.[MIDDIR] ?? "—"}</td>
                      <td className="dl-r">{r.price && r.vol ? fmt((r.price * r.vol) / 1e7, 1) : "—"}</td>
                      <td className="dl-r">{fmt(r.rvol)}</td>
                      <td className="dl-r">{htfBull(r)}/3</td>
                    </tr>
                  );
                })}
                {shown.length === 0 && <tr><td colSpan={23} className="mut"><div className="tr-none">No stocks match these filters. {applied.length > 0 && <button className="dl-link" onClick={clearAll}>Clear them</button>}</div></td></tr>}
              </tbody>
            </table>
          </TableScroll>
          <div className="foot">
            <span>Chips: {Object.entries(SIGNAL_LOOK).map(([, v]) => `${v.short} ${v.label}`).join(" · ")}. ↑/↓ direction; ! extended. "—": timeframe not scanned for this stock.
              HTF ↑: how many of 1M/1W/1D have a rising middle band with price at or above it. Score: 0–100 technical alignment (open a stock for the
              breakdown); SH short history, D daily-only (no intraday candles). A high score is alignment, not a forecast. A research screen, not buy or sell calls.</span>
            <span style={{ whiteSpace: "nowrap" }}>{rows.length.toLocaleString("en-IN")} stocks</span>
          </div>
        </section>
      </>)}
      {open && <BollingerDetail symbol={open} initialTf={tf} onClose={close} />}
    </>
  );
}
