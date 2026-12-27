// The oscillator screen shared by RSI and MACD (backend app/technical/mtf, stored scan; Daylight "OscillatorScreen", phases 2–3,
// 8 Dec 2026). One row per stock with all ten timeframes; filters, views and sorting run in the browser, like the Bollinger page.
// What differs per indicator (signals, views, cards, columns, the value filter, the chart pane) comes from mtfConfigs.ts.
// Layout: counters and presets above the table, every filter in the right column's Filters card, the extra columns under Columns.
import { useCallback, useEffect, useMemo, useState } from "react";
import { MtfDetail } from "./MtfDetail";
import { names, useExplain } from "../../../insights/useExplain";
import { cellDirection, cellDivergences, cellSignal, type IndicatorConfig } from "../mtfConfigs";
import { getMtfMatrix, MTF_READINESS, TIMEFRAMES, type MtfCell, type MtfMatrix, type MtfRow, type Timeframe } from "../mtfApi";
import { Slot } from "../../../daylight/AppFrame";
import { Button, Card, ColumnsPicker, DotText, MoreMenu, Note, Pager, StatStrip } from "../../../daylight/components";
import { NavIcon } from "../../../daylight/icons";
import { TableScroll } from "../../../daylight/TableScroll";
import { Applied, setOnes, SortTh, StockCell, TfChoice } from "../../../daylight/ListParts";
import { rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../../app/pageState";

export { MtfPage as OscillatorScreen };

const UNIVERSES = [
  { id: "ALL", label: "All stocks" },
  { id: "nifty-50", label: "Nifty 50" }, { id: "nifty-100", label: "Nifty 100" }, { id: "nifty-200", label: "Nifty 200" },
  { id: "nifty-500", label: "Nifty 500" }, { id: "nifty-total-market", label: "Total Market" },
] as const;
const MCAPS = ["LARGE_CAP", "MID_CAP", "SMALL_CAP"];
const PAGE = 100;
const DIV_TYPES: [string, string][] = [ // the divergence engine does not look for hidden bearish ones
  ["REGULAR_BULLISH", "Bullish (regular)"], ["HIDDEN_BULLISH", "Hidden bullish"], ["REGULAR_BEARISH", "Bearish (regular)"]];

type SortKey = "sym" | "price" | "chg" | "vol" | "rvol" | "htf" | "setup" | "score" | `col${number}`;

export function MtfPage({ config: cfg }: { config: IndicatorConfig }) {
  const [matrix, setMatrix] = useState<MtfMatrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tf, setTf] = useKept<Timeframe>(`${cfg.id}:tf`, "1D");
  const [view, setView] = useKept(`${cfg.id}:view`, "all");
  const [universe, setUniverse] = useKept(`${cfg.id}:universe`, "nifty-500");
  const [search, setSearch] = useKept(`${cfg.id}:search`, "");
  const [sector, setSector] = useKept(`${cfg.id}:sector`, "");
  const [mcaps, setMcaps] = useKept<string[]>(`${cfg.id}:mcaps`, []);
  const [priceMin, setPriceMin] = useKept(`${cfg.id}:priceMin`, ""), [priceMax, setPriceMax] = useKept(`${cfg.id}:priceMax`, "");
  const [minValueCr, setMinValueCr] = useKept(`${cfg.id}:minValueCr`, "");
  const [signals, setSignals] = useKept<string[]>(`${cfg.id}:signals`, []);
  const [direction, setDirection] = useKept(`${cfg.id}:direction`, "");
  const [valMin, setValMin] = useKept(`${cfg.id}:valMin`, ""), [valMax, setValMax] = useKept(`${cfg.id}:valMax`, "");
  const [divType, setDivType] = useKept(`${cfg.id}:divType`, "");
  const [htfMin, setHtfMin] = useKept(`${cfg.id}:htfMin`, 0);
  const [scoreMin, setScoreMin] = useKept(`${cfg.id}:scoreMin`, "");
  const [readiness, setReadiness] = useKept(`${cfg.id}:readiness`, "");
  const [hideLimited, setHideLimited] = useKept(`${cfg.id}:hideLimited`, true);
  const [sort, setSort] = useKept<{ key: SortKey; dir: 1 | -1 }>(`${cfg.id}:sort`, { key: "score", dir: -1 });
  const [page, setPage] = useKept(`${cfg.id}:page`, 0);
  const [open, setOpen] = useDetail<string>(cfg.id, (x) => x);
  const close = useCallback(() => setOpen(null), [setOpen]);
  useKeepScroll(cfg.id, !!matrix);
  // the columns that do not fit go under Columns (on by default on a screen wider than 1700px)
  const extraCols = useMemo(() => [{ id: "vol", label: "Value ₹Cr" }, { id: "rvol", label: "Rel vol" },
    ...cfg.columns.map((col, i) => ({ id: `col${i}`, label: col.label })), { id: "htf", label: "HTF ↑" }], [cfg]);
  const [shownCols, setShownCols] = useKept<string[]>(`${cfg.id}:cols`, () => (window.innerWidth > 1700 ? extraCols.map((c) => c.id) : []));
  const on = (id: string) => shownCols.includes(id);

  const load = () => {
    setLoading(true); setError(null);
    getMtfMatrix(cfg.id).then(setMatrix).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [cfg.id]);
  useChanged(() => setPage(0), [tf, view, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, valMin, valMax, divType, htfMin, scoreMin, readiness, hideLimited]);

  const sectors = useMemo(() => [...new Set((matrix?.rows ?? []).map((r) => r.sector).filter(Boolean) as string[])].sort(), [matrix]);
  const htfBull = (r: MtfRow) => (["1M", "1W", "1D"] as Timeframe[]).filter((t) => cfg.bullishTf(r.tf[t])).length;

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
      if (signals.length && !signals.includes(cellSignal(c))) return false;
      if (direction && cellDirection(c) !== direction) return false;
      const v = cfg.valueFilter.read(c);
      if (num(valMin) !== null && (v == null || v < num(valMin)!)) return false;
      if (num(valMax) !== null && (v == null || v > num(valMax)!)) return false;
      if (divType && !cellDivergences(c).includes(divType)) return false;
      if (htfMin && htfBull(r) < htfMin) return false;
      if (num(scoreMin) !== null && (r.score ?? -1) < num(scoreMin)!) return false;
      if (readiness && r.status !== readiness) return false;
      if (hideLimited && r.limited) return false;
      return true;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matrix, cfg, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, valMin, valMax, divType, htfMin, tf, scoreMin, readiness, hideLimited]);

  const activeView = cfg.views.find((v) => v.id === view) ?? cfg.views[0];
  const rows = useMemo(() => {
    const picked = base.filter((r) => activeView.test(r.tf[tf], r));
    const val = (r: MtfRow): number | string => {
      const c = r.tf[tf];
      if (sort.key.startsWith("col")) return cfg.columns[Number(sort.key.slice(3))].sort(c);
      switch (sort.key) {
        case "sym": return r.sym;
        case "price": return r.price ?? -Infinity;
        case "chg": return r.chg ?? -Infinity;
        case "vol": return (r.price ?? 0) * (r.vol ?? 0);
        case "rvol": return r.rvol ?? -Infinity;
        case "setup": return cellSignal(c);
        case "htf": return htfBull(r);
        default: return r.score ?? -1;
      }
    };
    return [...picked].sort((a, b) => {
      if (activeView.sort && sort.key === "score" && sort.dir === -1) return activeView.sort(a, b, tf) || (b.score ?? -1) - (a.score ?? -1);
      const x = val(a), y = val(b);
      const d = typeof x === "string" ? x.localeCompare(String(y)) : (x as number) - (y as number);
      return d * sort.dir || a.sym.localeCompare(b.sym);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [base, activeView, tf, sort, cfg]);

  const symbols = useMemo(() => names(rows.map((r) => r.sym)), [rows]);
  useExplain(open ? null : cfg.id === "rsi" ? "list.rsi" : "list.macd", matrix ? { timeframe: tf, shown: symbols, universe, by_sector: !!sector } : null);

  const confluenceView = cfg.views.find((v) => v.id === "confluence");
  const cards = [
    { label: "Stocks scanned", value: base.length, note: "in this universe", view: "all" as string | undefined, signals: undefined as string[] | undefined },
    ...cfg.cards.map((c) => ({ label: c.label, value: base.filter((r) => c.count(r.tf[tf], r)).length, note: c.note ?? `on ${tf}`, view: c.view, signals: c.signals })),
    ...(confluenceView ? [{ label: "Bullish confluence", value: base.filter((r) => confluenceView.test(r.tf[tf], r)).length, note: "all timeframes", view: "confluence", signals: undefined }] : []),
  ];
  function clickCard(card: (typeof cards)[number]) {
    setView(card.view ?? "all");
    setSignals(card.signals ?? []);
  }
  const toggle = (list: string[], set: (v: string[]) => void, v: string) => set(list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const by = (key: SortKey) => setSort((x) => ({ key, dir: x.key === key ? (x.dir === 1 ? -1 : 1) : -1 }));
  const head = (key: SortKey, label: string, right = true, title?: string) => <SortTh key={key} k={key} sort={sort} onSort={by} right={right} title={title} id={key === "sym"}>{label}</SortTh>;
  const pages = Math.ceil(rows.length / PAGE);
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const fmt = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const signalKeys = Object.keys(cfg.looks).filter((k) => k !== "INSUFFICIENT_DATA");
  // a timeframe cell: RSI grey pill at or above 60, plain 45–59, muted below; MACD grey pill for a bullish cross, strong or zero code,
  // plain for the other bullish codes, muted for bearish and neutral
  const cellClass = (x: MtfCell) => {
    const sig = cellSignal(x);
    if (sig === "INSUFFICIENT_DATA") return "qx";
    if (cfg.pane === "rsi") { const v = cfg.valueFilter.read(x); return v == null ? "qx" : v >= 60 ? "q4" : v >= 45 ? "q2" : "q1"; }
    if (["BULLISH_CROSS", "STRONG_BULLISH", "ZERO_CROSS_UP"].includes(sig)) return "q4";
    return cellDirection(x) === "bullish" ? "q2" : "q1";
  };
  const legend = `Chips show ${cfg.pane === "rsi" ? "the RSI on each timeframe; ◆ a bullish divergence, ◇ another divergence" : "each timeframe's signal code with the histogram direction (↑ rising, ↓ falling); + MACD above zero"}. `
    + `Codes: ${Object.entries(cfg.looks).filter(([k]) => k !== "INSUFFICIENT_DATA").map(([, v]) => `${v.short} ${v.label}`).join(" · ")}. "—": timeframe not scanned for this stock.`;
  const clear = () => { setSignals([]); setDirection(""); setValMin(""); setValMax(""); setDivType(""); setHtfMin(0);
    setSector(""); setMcaps([]); setPriceMin(""); setPriceMax(""); setMinValueCr(""); setSearch(""); setView("all");
    setScoreMin(""); setReadiness(""); setHideLimited(true); };
  const set = setOnes([
    ["universe", universe !== "nifty-500", UNIVERSES.find((u) => u.id === universe)?.label, () => setUniverse("nifty-500")], ["search", search.trim(), `“${search.trim()}”`, () => setSearch("")], ["sector", sector, sector, () => setSector("")],
    ...mcaps.map((m): [string, unknown, string, () => void] => [m, true, `${m.replace("_CAP", "").toLowerCase()} cap`, () => toggle(mcaps, setMcaps, m)]), ...signals.map((x): [string, unknown, string, () => void] => [x, true, cfg.looks[x]?.label ?? x, () => toggle(signals, setSignals, x)]),
    ["direction", direction, `Direction: ${direction}`, () => setDirection("")], ["valMin", valMin.trim(), `${cfg.valueFilter.label} ≥ ${valMin}`, () => setValMin("")], ["valMax", valMax.trim(), `${cfg.valueFilter.label} ≤ ${valMax}`, () => setValMax("")],
    ["div", divType, `Divergence: ${DIV_TYPES.find(([k]) => k === divType)?.[1]}`, () => setDivType("")], ["htf", htfMin, `Higher timeframes ≥ ${htfMin}`, () => setHtfMin(0)], ["score", scoreMin.trim(), `Score ≥ ${scoreMin}`, () => setScoreMin("")],
    ["ready", readiness, MTF_READINESS.find(([k]) => k === readiness)?.[1], () => setReadiness("")], ["limited", !hideLimited, "Short history shown", () => setHideLimited(true)],
    ["priceMin", priceMin.trim(), `Price ≥ ${priceMin}`, () => setPriceMin("")], ["priceMax", priceMax.trim(), `Price ≤ ${priceMax}`, () => setPriceMax("")], ["value", minValueCr.trim(), `Traded value ≥ ₹${minValueCr} Cr`, () => setMinValueCr("")],
  ]);
  const clearAll = () => { clear(); setUniverse("nifty-500"); };
  const mainViews = cfg.views.slice(0, -2), moreViews = cfg.views.slice(-2);
  const selectedCard = cards.find((c) => (c.view ?? "all") === view && (view !== "all" || !signals.length))?.label ?? null;
  const title = cfg.pane === "rsi" ? "RSI momentum and divergence, every timeframe" : "MACD crosses and momentum, every timeframe";

  return (
    <>
      <Slot name="top">{matrix?.scanned_at && <span className="mut" title={`Scanned ${new Date(matrix.scanned_at).toLocaleString("en-IN")}`} style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Scanned {new Date(matrix.scanned_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</span>}</Slot>
      <Slot name="tabs"><Button className="tall" style={{ order: 1 }} onClick={load} disabled={loading}>{loading ? "Loading…" : "↻ Reload"}</Button></Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>{cfg.hint}. {cfg.settings}. Score: 0–100 technical alignment (open a stock for the breakdown); a high score is alignment, not a forecast.</p></Slot>
      <Slot name="right" label="Filters" count={set.length}>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={clear}>Clear filters</button>}>
          <div className="row2">
            <div><div className="dl-label">Entry readiness</div>
              <select className="dl-field" aria-label="Entry readiness" value={readiness} onChange={(e) => setReadiness(e.target.value)}>
                <option value="">Any</option>{MTF_READINESS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
            <div><div className="dl-label">Score ≥</div><input className="dl-field" aria-label="Score at least" value={scoreMin} onChange={(e) => setScoreMin(e.target.value)} inputMode="decimal" placeholder="e.g. 70" /></div>
          </div>
          <div className="row2">
            <div><div className="dl-label">Stock universe</div>
              <select className="dl-field" aria-label="Stock universe" value={universe} onChange={(e) => setUniverse(e.target.value)}>{UNIVERSES.map((u) => <option key={u.id} value={u.id}>{u.label}</option>)}</select></div>
            <div><div className="dl-label">Sector</div>
              <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}><option value="">All sectors</option>{sectors.map((x) => <option key={x}>{x}</option>)}</select></div>
          </div>
          <Note style={{ marginTop: 6 }}>Intraday timeframes cover Nifty 500, the shortlisted smaller stocks and any stock you open.</Note>
          <div className="dl-label">Market cap</div>
          <div className="dl-chips-wrap" style={{ alignItems: "center" }}>
            {MCAPS.map((m) => <button key={m} className="dl-toggle" aria-pressed={mcaps.includes(m)} onClick={() => toggle(mcaps, setMcaps, m)}>{m.replace("_CAP", "").replace(/^(.)(.*)$/, (_, a: string, b: string) => a + b.toLowerCase())}</button>)}
            <label className="r" style={{ gap: 6, fontSize: 12, cursor: "pointer" }} title="Recent listings with too few monthly/weekly candles: their score rests on the daily chart alone">
              <input type="checkbox" checked={hideLimited} onChange={(e) => setHideLimited(e.target.checked)} style={{ accentColor: "var(--blue)" }} /> Hide short history</label>
          </div>
          <div className="dl-label">Signal on {tf}</div>
          <div className="dl-chips-wrap">{signalKeys.map((x) => (
            <button key={x} className="dl-toggle" aria-pressed={signals.includes(x)} onClick={() => toggle(signals, setSignals, x)}>{cfg.looks[x].label}</button>))}</div>
          <div className="row2">
            <div><div className="dl-label">Direction</div>
              <select className="dl-field" aria-label="Direction" value={direction} onChange={(e) => setDirection(e.target.value)}>
                <option value="">Any</option><option value="bullish">Bullish</option><option value="bearish">Bearish</option><option value="neutral">Neutral</option></select></div>
            <div><div className="dl-label">{cfg.valueFilter.label} ≥ / ≤</div>
              <div className="row2" style={{ gap: 4 }}>
                <input className="dl-field" aria-label={`${cfg.valueFilter.label} at least`} placeholder="min" value={valMin} onChange={(e) => setValMin(e.target.value)} inputMode="decimal" />
                <input className="dl-field" aria-label={`${cfg.valueFilter.label} at most`} placeholder="max" value={valMax} onChange={(e) => setValMax(e.target.value)} inputMode="decimal" /></div></div>
          </div>
          {cfg.divergenceFilter && (<>
            <div className="dl-label">Divergence on {tf}</div>
            <select className="dl-field" aria-label={`Divergence on ${tf}`} value={divType} onChange={(e) => setDivType(e.target.value)}>
              <option value="">Any or none</option>{DIV_TYPES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <Note style={{ marginTop: 4 }}>Any divergence found in the last 20 candles, whatever the headline signal.</Note></>)}
          <div className="dl-label">Higher timeframes bullish (1M/1W/1D)</div>
          <select className="dl-field" aria-label="Higher timeframes bullish" value={htfMin} onChange={(e) => setHtfMin(Number(e.target.value))}>
            <option value={0}>Any</option><option value={1}>At least 1</option><option value={2}>At least 2</option><option value={3}>All 3</option></select>
          <Note style={{ marginTop: 4 }}>{cfg.pane === "rsi" ? "RSI 50 or more, not falling, no bearish signal." : "MACD above its signal line, no bearish signal."}</Note>
          <div className="dl-label">Price ≥ / ≤ · Min traded value ₹ Cr (1D)</div>
          <div className="row3">
            <input className="dl-field" aria-label="Price at least" placeholder="—" value={priceMin} onChange={(e) => setPriceMin(e.target.value)} inputMode="decimal" />
            <input className="dl-field" aria-label="Price at most" placeholder="—" value={priceMax} onChange={(e) => setPriceMax(e.target.value)} inputMode="decimal" />
            <input className="dl-field" aria-label="Min traded value in crore" placeholder="—" value={minValueCr} onChange={(e) => setMinValueCr(e.target.value)} inputMode="decimal" />
          </div>
        </Card>
      </Slot>

      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)", background: "var(--dn-soft)" }}>{error}</div>}
      {loading && !matrix && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Loading the scan…</div>}

      {matrix && (<>
        <StatStrip label="Counters" selected={selectedCard} onPick={(label) => { const c = cards.find((x) => x.label === label); if (c) clickCard(c); }}
                   stats={cards.map((c) => ({ id: c.label, label: c.label, value: c.value.toLocaleString("en-IN"), sub: c.note }))} />
        <div className="dl-presets" role="group" aria-label="Presets">
          {mainViews.map((v) => <button key={v.id} title={v.hint} aria-pressed={view === v.id} onClick={() => setView(v.id)}>{v.label}</button>)}
          <MoreMenu options={moreViews.map((v) => ({ id: v.id, label: v.label, title: v.hint }))} value={view} onChange={setView} />
        </div>

        <section className="dl-tbl" aria-label={title}>
          <div className="head">
            <div style={{ minWidth: 0, flex: "1 1 260px" }}>
              <div className="ttl">{title}</div>
              <div className="dl-note">{cfg.settings}</div>
              <div className="dl-note" style={{ marginTop: 2 }}>{activeView.hint}. Signals on <b>{tf}</b>; completed candles only.</div>
            </div>
            <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
              <label className="dl-field" style={{ width: 170 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Symbol or name" aria-label="Symbol or name" /></label>
              <ColumnsPicker columns={extraCols} shown={shownCols} onChange={setShownCols} />
              <Pager page={page} pages={pages} onPage={setPage} />
            </div>
          </div>
          <TfChoice tfs={TIMEFRAMES} value={tf} onPick={setTf} />
          <Applied items={set} onClear={clearAll} />
          <TableScroll label={title}>
            <table className="tr-matrix">
              <thead>
                <tr>
                  {head("sym", "Stock", false)}
                  {head("score", "Score", false)}
                  <th>Entry readiness</th>
                  {head("price", "Price")}{head("chg", "Chg %")}
                  {on("vol") && head("vol", "Value ₹Cr")}{on("rvol") && head("rvol", "Rel vol")}
                  {TIMEFRAMES.map((t) => <th key={t} className={`dl-tf${t === tf ? " cur" : ""}`} title={legend} style={t === tf ? { color: "var(--sel-fg)" } : undefined}>{t}</th>)}
                  {head("setup", `Setup (${tf})`, false)}
                  {cfg.columns.map((col, i) => on(`col${i}`) && head(`col${i}`, col.label, i === 0, col.title))}
                  {on("htf") && head("htf", "HTF ↑")}
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => {
                  const c = r.tf[tf];
                  const look = c ? cfg.looks[cellSignal(c)] : undefined;
                  return (
                    <tr key={r.id} {...rowProps(r.sym, () => setOpen(r.sym))} style={{ cursor: "pointer" }}>
                      <StockCell sym={r.sym} name={r.name} more={r.sector} />
                      <td style={{ whiteSpace: "nowrap" }}>
                        <span className="dl-hc qb">{r.score != null ? r.score.toFixed(0) : "—"}</span>
                        {r.limited && <span className="mut" style={{ marginLeft: 4, fontSize: 12 }} title="Short history: score rests on the daily chart alone">SH</span>}
                        {r.intraday === false && <span className="mut" style={{ marginLeft: 4, fontSize: 12 }} title="No intraday candles: scored on 1M/1W/1D only">D</span>}
                      </td>
                      <td><DotText text={r.status_label ?? "—"} sub={r.stage ?? undefined} /></td>
                      <td className="dl-r">{fmt(r.price)}</td>
                      <td className="dl-r" style={{ color: r.chg == null || r.chg === 0 ? undefined : r.chg > 0 ? "var(--up-t)" : "var(--dn-t)" }}>{r.chg != null ? `${r.chg > 0 ? "+" : ""}${r.chg.toFixed(2)}%` : "—"}</td>
                      {on("vol") && <td className="dl-r">{r.price && r.vol ? fmt((r.price * r.vol) / 1e7, 1) : "—"}</td>}
                      {on("rvol") && <td className="dl-r">{fmt(r.rvol)}</td>}
                      {TIMEFRAMES.map((t) => {
                        const x = r.tf[t];
                        return <td key={t} className={`dl-tf${t === tf ? " cur" : ""}`}>
                          {x ? <span className={`dl-hc ${cellClass(x)}`} title={`${t}: ${cfg.looks[cellSignal(x)]?.label ?? cellSignal(x)}`}>
                                 {cellSignal(x) === "INSUFFICIENT_DATA" ? "n/a" : cfg.chip(x)}{cfg.marker?.(x) ?? ""}</span>
                            : <span className="mut" title="Not scanned on this timeframe">—</span>}
                        </td>;
                      })}
                      <td style={{ minWidth: 150, maxWidth: 190, lineHeight: 1.3 }} title={c ? `${look?.label ?? cellSignal(c)}${c[2] ? ` · ${String(c[2])}` : ""}` : undefined}>
                        {c ? <>{look?.label ?? cellSignal(c)}{c[2] && <span className="mut"> · {String(c[2])}</span>}</> : "—"}
                      </td>
                      {cfg.columns.map((col, i) => on(`col${i}`) && <td key={col.label} className={i === 0 ? "dl-r" : ""} style={{ whiteSpace: "nowrap" }}>{col.value(c)}</td>)}
                      {on("htf") && <td className="dl-r">{htfBull(r)}/3</td>}
                    </tr>
                  );
                })}
                {shown.length === 0 && <tr><td colSpan={20 + cfg.columns.length} className="mut"><div className="tr-none">No stocks match these filters. {set.length > 0 && <button className="dl-link" onClick={clearAll}>Clear them</button>}</div></td></tr>}
              </tbody>
            </table>
          </TableScroll>
          <div className="foot">
            <span>{legend} HTF ↑: how many of 1M/1W/1D read bullish. Score: 0–100 technical alignment (open a stock for the breakdown); SH short history,
              D daily-only (no intraday candles). A high score is alignment, not a forecast. Completed candles only. A research screen, not buy or sell calls.</span>
            <span style={{ whiteSpace: "nowrap" }}>{rows.length.toLocaleString("en-IN")} stocks</span>
          </div>
        </section>
      </>)}
      {open && <MtfDetail cfg={cfg} symbol={open} initialTf={tf} onClose={close} />}
    </>
  );
}
