// Multi-timeframe screener page shared by RSI and MACD (backend app/technical/mtf, stored scan). One row per stock with all ten
// timeframes; filters, views and sorting run in the browser, like the Bollinger page. What differs per indicator
// (signal colours, views, cards, columns, the value filter, the chart pane) comes from mtfConfigs.ts.
import { useEffect, useMemo, useState } from "react";
import { MtfChip, MtfDetail } from "./MtfDetail";
import { cellDirection, cellDivergences, cellSignal, type IndicatorConfig } from "../mtfConfigs";
import { getMtfMatrix, MTF_READINESS, MTF_STATUS_COLOR, TIMEFRAMES, type MtfMatrix, type MtfRow, type Timeframe } from "../mtfApi";

const UNIVERSES = [
  { id: "ALL", label: "All stocks" },
  { id: "nifty-50", label: "Nifty 50" }, { id: "nifty-100", label: "Nifty 100" }, { id: "nifty-200", label: "Nifty 200" },
  { id: "nifty-500", label: "Nifty 500" }, { id: "nifty-total-market", label: "Total Market" },
] as const;
const MCAPS = ["LARGE_CAP", "MID_CAP", "SMALL_CAP"];
const PAGE = 100;
const DIV_TYPES: [string, string][] = [["REGULAR_BULLISH", "Bullish (regular)"], ["HIDDEN_BULLISH", "Hidden bullish"], ["REGULAR_BEARISH", "Bearish (regular)"], ["HIDDEN_BEARISH", "Hidden bearish"]];

type SortKey = "sym" | "price" | "chg" | "vol" | "rvol" | "htf" | "setup" | "score" | `col${number}`;

export function MtfPage({ config: cfg }: { config: IndicatorConfig }) {
  const [matrix, setMatrix] = useState<MtfMatrix | null>(null);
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
  const [valMin, setValMin] = useState(""), [valMax, setValMax] = useState("");
  const [divType, setDivType] = useState("");
  const [htfMin, setHtfMin] = useState(0);
  const [scoreMin, setScoreMin] = useState("");
  const [readiness, setReadiness] = useState("");
  const [hideLimited, setHideLimited] = useState(true);
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "score", dir: -1 });
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);

  const load = () => {
    setLoading(true); setError(null);
    getMtfMatrix(cfg.id).then(setMatrix).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, [cfg.id]);
  useEffect(() => setPage(0), [tf, view, universe, search, sector, mcaps, priceMin, priceMax, minValueCr, signals, direction, valMin, valMax, divType, htfMin, scoreMin, readiness, hideLimited]);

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
  const head = (key: SortKey, label: string, right = true, title?: string) => (
    <th key={key} title={title} onClick={() => setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : -1 }))}
      className={`px-2 py-2 font-medium cursor-pointer select-none whitespace-nowrap hover:text-gray-300 ${right ? "text-right" : "text-left"}`}>
      {label}{sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : ""}
    </th>
  );
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const fmt = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const input = "w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-xs text-gray-200 focus:border-blue-500 focus:outline-none";
  const label = "block text-[10px] font-semibold uppercase tracking-widest text-gray-500 mb-1";
  const signalKeys = Object.keys(cfg.looks).filter((k) => k !== "INSUFFICIENT_DATA");

  return (
    <div className="flex flex-1 min-h-0">
      <aside className="w-64 shrink-0 tech-side overflow-y-auto">
        <div className="p-4 space-y-4 text-xs">
          <div>
            <span className={label}>Entry readiness</span>
            <select value={readiness} onChange={(e) => setReadiness(e.target.value)} className={input}>
              <option value="">Any</option>{MTF_READINESS.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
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
            <div className="space-y-0.5">{signalKeys.map((s) => (
              <label key={s} className="flex items-center gap-2 cursor-pointer py-0.5">
                <input type="checkbox" checked={signals.includes(s)} onChange={() => toggle(signals, setSignals, s)} />
                <span style={{ color: cfg.looks[s].color }}>{cfg.looks[s].label}</span>
              </label>))}</div>
          </div>
          <div><span className={label}>Direction</span>
            <select value={direction} onChange={(e) => setDirection(e.target.value)} className={input}>
              <option value="">Any</option><option value="bullish">Bullish</option><option value="bearish">Bearish</option><option value="neutral">Neutral</option>
            </select></div>
          <div className="grid grid-cols-2 gap-2">
            <div><span className={label}>{cfg.valueFilter.label} ≥</span><input value={valMin} onChange={(e) => setValMin(e.target.value)} className={input} inputMode="decimal" /></div>
            <div><span className={label}>{cfg.valueFilter.label} ≤</span><input value={valMax} onChange={(e) => setValMax(e.target.value)} className={input} inputMode="decimal" /></div>
          </div>
          {cfg.divergenceFilter && (
            <div><span className={label}>Divergence on {tf}</span>
              <select value={divType} onChange={(e) => setDivType(e.target.value)} className={input}>
                <option value="">Any or none</option>{DIV_TYPES.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <p className="text-[10px] text-gray-600 mt-1">Any divergence found in the last 20 candles, whatever the headline signal.</p></div>
          )}
          <div><span className={label}>Higher timeframes bullish (1M/1W/1D)</span>
            <select value={htfMin} onChange={(e) => setHtfMin(Number(e.target.value))} className={input}>
              <option value={0}>Any</option><option value={1}>At least 1</option><option value={2}>At least 2</option><option value={3}>All 3</option>
            </select>
            <p className="text-[10px] text-gray-600 mt-1">{cfg.pane === "rsi" ? "RSI 50 or more, not falling, no bearish signal." : "MACD above its signal line, no bearish signal."}</p></div>
          <button onClick={() => { setSignals([]); setDirection(""); setValMin(""); setValMax(""); setDivType(""); setHtfMin(0);
            setSector(""); setMcaps([]); setPriceMin(""); setPriceMax(""); setMinValueCr(""); setSearch(""); setView("all");
            setScoreMin(""); setReadiness(""); setHideLimited(true); }}
            className="w-full rounded border border-gray-700 px-3 py-1.5 text-gray-400 hover:text-gray-200">Clear filters</button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1">
            {cfg.views.map((v) => (
              <button key={v.id} title={v.hint} onClick={() => setView(v.id)}
                className="stage-pill" aria-pressed={view === v.id}>{v.label}</button>
            ))}
          </div>
          <div className="text-[11px] text-gray-500">
            {matrix?.scanned_at ? `Scanned ${new Date(matrix.scanned_at).toLocaleString("en-IN")}` : ""}
            <button onClick={load} className="ml-2 text-blue-400 hover:text-blue-300">Reload</button>
          </div>
        </div>
        <p className="text-[11px] text-gray-500 -mt-2">{activeView.hint}. Signals on <b className="text-gray-300">{tf}</b>; completed candles only. <span className="text-gray-600">{cfg.settings}.</span></p>

        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {loading && !matrix && <div className="py-16 text-center text-gray-500 text-sm animate-pulse">Loading the scan…</div>}

        {matrix && (<>
          <div className="grid grid-cols-2 md:grid-cols-5 xl:grid-cols-9 gap-2">
            {cards.map((c) => (
              <button key={c.label} onClick={() => clickCard(c)} className="tech-tile px-3 py-2.5 text-left">
                <div className="text-[11px] text-gray-400">{c.label}</div>
                <div className="text-2xl font-bold text-gray-100 tabular-nums" style={{ letterSpacing: "-0.03em" }}>{c.value.toLocaleString("en-IN")}</div>
                <div className="text-[10px] text-gray-600">{c.note}</div>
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
                  {head("setup", `Setup (${tf})`, false)}
                  {cfg.columns.map((col, i) => head(`col${i}`, col.label, i === 0, col.title))}
                  {head("htf", "HTF ↑")}
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => {
                  const c = r.tf[tf];
                  const look = c ? cfg.looks[cellSignal(c)] : undefined;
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
                        <span style={{ color: MTF_STATUS_COLOR[r.status ?? "NEUTRAL"] }}>{r.status_label ?? "—"}</span>
                        {r.stage && <div className="text-[10px] text-gray-600">{r.stage}</div>}
                      </td>
                      <td className="px-2 py-1.5 text-right text-gray-200">{fmt(r.price)}</td>
                      <td className="px-2 py-1.5 text-right" style={{ color: (r.chg ?? 0) >= 0 ? "rgb(var(--tw-green-400))" : "rgb(var(--tw-red-400))" }}>{r.chg != null ? `${r.chg > 0 ? "+" : ""}${r.chg.toFixed(2)}` : "—"}</td>
                      <td className="px-2 py-1.5 text-right">{r.price && r.vol ? fmt((r.price * r.vol) / 1e7, 1) : "—"}</td>
                      <td className="px-2 py-1.5 text-right">{fmt(r.rvol)}</td>
                      {TIMEFRAMES.map((t) => {
                        const x = r.tf[t];
                        return <td key={t} className={`px-0.5 py-1.5 text-center ${t === tf ? "bg-blue-600/5" : ""}`}>
                          {x ? <MtfChip small cfg={cfg} signal={cellSignal(x)} text={cellSignal(x) === "INSUFFICIENT_DATA" ? "n/a" : cfg.chip(x)} marker={cfg.marker?.(x)} />
                            : <span className="text-gray-700" title="Not scanned on this timeframe">—</span>}
                        </td>;
                      })}
                      <td className="px-2 py-1.5 text-left whitespace-nowrap">
                        {c ? <><span style={{ color: look?.color }}>{look?.label ?? cellSignal(c)}</span>
                          {c[2] && <span className="text-gray-500"> · {String(c[2])}</span>}</> : "—"}
                      </td>
                      {cfg.columns.map((col, i) => <td key={col.label} className={`px-2 py-1.5 whitespace-nowrap ${i === 0 ? "text-right" : "text-left"}`}>{col.value(c)}</td>)}
                      <td className="px-2 py-1.5 text-right">{htfBull(r)}/3</td>
                    </tr>
                  );
                })}
                {shown.length === 0 && <tr><td colSpan={20 + cfg.columns.length} className="py-10 text-center text-gray-600">No stocks match these filters.</td></tr>}
              </tbody>
            </table>
          </div>
          <p className="text-[10px] text-gray-600">
            Chips show {cfg.pane === "rsi" ? "the RSI on each timeframe, coloured by its signal; ◆ a bullish divergence, ◇ another divergence" : "each timeframe's signal code with the histogram direction (↑ rising, ↓ falling), coloured by its signal; + MACD above zero"}.
            Colours: {Object.entries(cfg.looks).filter(([k]) => k !== "INSUFFICIENT_DATA").map(([, v]) => `${v.short} ${v.label}`).join(" · ")}. "—": timeframe not scanned for this stock.
            HTF ↑: how many of 1M/1W/1D read bullish. Score: 0–100 technical alignment (open a stock for the breakdown); SH short history, D daily-only
            (no intraday candles). A high score is alignment, not a forecast. A research screen, not buy or sell calls.
          </p>
        </>)}
      </main>
      {open && <MtfDetail cfg={cfg} symbol={open} initialTf={tf} onClose={() => setOpen(null)} />}
    </div>
  );
}
