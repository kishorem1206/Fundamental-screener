// The Elliott Wave tab (backend app/technical/elliott, stored scan; plan E3). One row per stock with its five
// timeframes; filters, views and sorting run in the browser, as on the RSI/MACD tabs. Layout like OscillatorScreen:
// counters and presets above the table, every filter in the right column's Filters card.
// Every count is one reading of the swings, not a fact; zones and projections are reference levels, not targets or stops.
import { useCallback, useEffect, useMemo, useState } from "react";
import { ElliottDetail } from "./ElliottDetail";
import { names, useExplain } from "../../../insights/useExplain";
import { EW_TFS, getElliottBaseline, getElliottMatrix, type EwBaseline, type EwMatrix, type EwTf } from "../elliottApi";
import { ElliottHistory } from "./ElliottHistory";
import {
  arrow, atrs, cellTitle, chipClass, decodeMatrix, DISCLAIMER, inr, NO_FILTERS, PART_INFO, passes, patternLabel, pct, scenario, SETUP_INFO, SETUPS,
  setupLabel, setupShort, STATE_INFO, stateLabel, STATES, STATUS_LABEL, VIEWS, zoneText, type EwCell, type EwFilters, type EwItem,
} from "../elliottView";
import { Slot } from "../../../daylight/AppFrame";
import { Button, Card, Note, Pager, StatStrip } from "../../../daylight/components";
import { NavIcon } from "../../../daylight/icons";
import { TableScroll } from "../../../daylight/TableScroll";
import { Applied, setOnes, SortTh, StockCell, TfChoice } from "../../../daylight/ListParts";
import { rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../../app/pageState";

const UNIVERSES = [
  { id: "ALL", label: "All stocks" },
  { id: "nifty-50", label: "Nifty 50" }, { id: "nifty-100", label: "Nifty 100" }, { id: "nifty-200", label: "Nifty 200" },
  { id: "nifty-500", label: "Nifty 500" }, { id: "nifty-total-market", label: "Total Market" },
] as const;
const MCAPS = ["LARGE_CAP", "MID_CAP", "SMALL_CAP"];
const PAGE = 100;
type SortKey = "sym" | "price" | "chg" | "total" | "setup" | "zone" | "inval" | "state";

function Parts({ c }: { c?: EwCell }) {
  if (!c?.parts) return null;
  return (
    <span className="r" style={{ gap: 2, marginTop: 5 }} title={PART_INFO.map((d, i) => `${d.label} ${c.parts?.[i] ?? "—"}/${d.max}`).join(" · ")}>
      {PART_INFO.map((d, i) => (
        <span key={d.key} className="dl-bar neutral" style={{ width: Math.round(d.max * 0.9), display: "inline-block" }}>
          <b style={{ width: `${Math.max(0, Math.min(1, (c.parts?.[i] ?? 0) / d.max)) * 100}%` }} /></span>))}
    </span>
  );
}

export function ElliottPage() {
  const [matrix, setMatrix] = useState<EwMatrix | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tf, setTf] = useKept<EwTf>(`elliott:tf`, "1D");
  const [past, setPast] = useState<EwBaseline | null>(null);
  useEffect(() => { getElliottBaseline().then(setPast).catch(() => setPast(null)); }, []);
  const [view, setView] = useKept(`elliott:view`, "all");
  const [f, setF] = useKept<EwFilters>(`elliott:f`, { ...NO_FILTERS, universe: "nifty-500" });
  const [minValue, setMinValue] = useKept(`elliott:minValue`, ""), [maxInval, setMaxInval] = useKept(`elliott:maxInval`, "");
  const [sort, setSort] = useKept<{ key: SortKey; dir: 1 | -1 }>(`elliott:sort`, { key: "total", dir: -1 });
  const [page, setPage] = useKept(`elliott:page`, 0);
  const [open, setOpen] = useDetail<string>("elliott", (x) => x);
  const close = useCallback(() => setOpen(null), [setOpen]);
  useKeepScroll("elliott", !!matrix);
  const set = <K extends keyof EwFilters>(k: K, v: EwFilters[K]) => setF((x) => ({ ...x, [k]: v }));

  const load = () => {
    setLoading(true); setError(null);
    getElliottMatrix().then(setMatrix).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  };
  useEffect(load, []);
  useChanged(() => setPage(0), [tf, view, f]);
  useChanged(() => {
    const num = (s: string) => (s.trim() === "" || Number.isNaN(Number(s)) ? null : Number(s));
    setF((x) => ({ ...x, minValueCr: num(minValue), maxInvalPct: num(maxInval) }));
  }, [minValue, maxInval]);

  const items = useMemo(() => (matrix ? decodeMatrix(matrix) : []), [matrix]);
  const sectors = useMemo(() => [...new Set(items.map((x) => x.row.sector).filter(Boolean) as string[])].sort(), [items]);
  const base = useMemo(() => items.filter((x) => passes(x, tf, f)), [items, tf, f]);
  const activeView = VIEWS.find((v) => v.id === view) ?? VIEWS[0];
  const rows = useMemo(() => {
    const picked = base.filter((x) => activeView.test(x.cells[tf]));
    const val = (x: EwItem): number | string => {
      const c = x.cells[tf];
      switch (sort.key) {
        case "sym": return x.row.sym;
        case "price": return x.row.price ?? -Infinity;
        case "chg": return x.row.chg ?? -Infinity;
        case "setup": return `${c?.setup ?? "~"}${c?.direction ?? ""}`;
        case "state": return c?.state ?? "~";
        case "zone": return c?.zone_n ?? -1;
        case "inval": return c?.inval_pct ?? Infinity;
        default: return c?.total ?? -1;
      }
    };
    return [...picked].sort((a, b) => {
      const p = val(a), q = val(b);
      const d = typeof p === "string" ? p.localeCompare(String(q)) : (p as number) - (q as number);
      return d * sort.dir || a.row.sym.localeCompare(b.row.sym);
    });
  }, [base, activeView, tf, sort]);

  const symbols = useMemo(() => names(rows.map((x) => x.row.sym)), [rows]);
  useExplain(open ? null : "list.elliott", matrix ? { timeframe: tf, shown: symbols, universe: f.universe, by_sector: !!f.sector } : null);

  const cards = VIEWS.map((v) => ({ id: v.id, label: v.label, value: base.filter((x) => v.test(x.cells[tf])).length, note: v.id === "all" ? `stocks with a ${tf} count` : `on ${tf}` }));
  const by = (key: SortKey) => setSort((x) => ({ key, dir: x.key === key ? (x.dir === 1 ? -1 : 1) : key === "inval" || key === "sym" ? 1 : -1 }));
  const head = (key: SortKey, label: string, right = false, title?: string) => <SortTh key={key} k={key} sort={sort} onSort={by} right={right} title={title} id={key === "sym"}>{label}</SortTh>;
  const pages = Math.ceil(rows.length / PAGE);
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const toggle = (list: string[], v: string) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);
  const clear = () => { setF({ ...NO_FILTERS, universe: f.universe }); setMinValue(""); setMaxInval(""); setView("all"); };
  const applied = setOnes([
    ["universe", f.universe !== "nifty-500", UNIVERSES.find((u) => u.id === f.universe)?.label, () => set("universe", "nifty-500")], ["search", f.search.trim(), `“${f.search.trim()}”`, () => set("search", "")], ["sector", f.sector, f.sector, () => set("sector", "")],
    ...f.setups.map((s): [string, unknown, string, () => void] => [s, true, SETUP_INFO[s]?.label ?? s, () => set("setups", toggle(f.setups, s))]), ...f.mcaps.map((m): [string, unknown, string, () => void] => [m, true, `${m.replace("_CAP", "").toLowerCase()} cap`, () => set("mcaps", toggle(f.mcaps, m))]),
    ["direction", f.direction, f.direction === "up" ? "Rising structure ↑" : "Falling structure ↓", () => set("direction", "")], ["state", f.state, STATE_INFO[f.state]?.label, () => set("state", "")], ["rel", f.minRelations, `Fibonacci relationships ≥ ${f.minRelations}`, () => set("minRelations", 0)],
    ["agree", f.minAgreement != null, `Higher timeframes agreeing ≥ ${Math.round((f.minAgreement ?? 0) * 100)}%`, () => set("minAgreement", null)], ["inval", maxInval.trim(), `To invalidation ≤ ${maxInval}%`, () => setMaxInval("")], ["value", minValue.trim(), `Traded value ≥ ₹${minValue} Cr`, () => setMinValue("")],
    ["limited", f.hideLimited !== NO_FILTERS.hideLimited, f.hideLimited ? "Short history hidden" : "Short history shown", () => set("hideLimited", NO_FILTERS.hideLimited)],
  ]);
  const clearAll = () => { clear(); set("universe", "nifty-500"); };
  const total = base.filter((x) => x.cells[tf]?.status === "OK").length, watching = base.filter((x) => x.cells[tf]?.status === "DEVELOPING").length;


  return (
    <>
      <Slot name="top">{matrix?.scanned_at && <span className="mut" title={`Scanned ${new Date(matrix.scanned_at).toLocaleString("en-IN")}`} style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Scanned {new Date(matrix.scanned_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</span>}</Slot>
      <Slot name="tabs"><Button className="tall" style={{ order: 1 }} onClick={load} disabled={loading}>{loading ? "Loading…" : "↻ Reload"}</Button></Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>{DISCLAIMER} Sum of parts: structure 30, Fibonacci confluence 25, confirmation 20, timeframe agreement 15, room to invalidation 10. It ranks the list; it forecasts nothing.</p></Slot>
      <Slot name="right" label="Filters" count={applied.length}>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={clear}>Clear filters</button>}>
          <div className="dl-label">Count on {tf}</div>
          <div className="dl-chips-wrap">{SETUPS.map((s) => (
            <button key={s} className="dl-toggle" aria-pressed={f.setups.includes(s)} title={SETUP_INFO[s].label} onClick={() => set("setups", toggle(f.setups, s))}>{SETUP_INFO[s].label}</button>))}</div>
          <div className="row2">
            <div><div className="dl-label">Direction</div>
              <select className="dl-field" aria-label="Direction" value={f.direction} onChange={(e) => set("direction", e.target.value as EwFilters["direction"])}>
                <option value="">Both</option><option value="up">Rising structure ↑</option><option value="down">Falling structure ↓</option></select></div>
            <div><div className="dl-label">Status</div>
              <select className="dl-field" aria-label="Status" value={f.state} onChange={(e) => set("state", e.target.value)}>
                <option value="">Any</option>{STATES.map((s) => <option key={s} value={s}>{STATE_INFO[s].label}</option>)}</select></div>
          </div>
          <div className="row2">
            <div><div className="dl-label">Fibonacci relationships ≥</div>
              <select className="dl-field" aria-label="Fibonacci relationships at least" value={f.minRelations} onChange={(e) => set("minRelations", Number(e.target.value))}>
                <option value={0}>Any</option><option value={2}>2</option><option value={3}>3</option><option value={4}>4</option></select></div>
            <div><div className="dl-label">To invalidation ≤ %</div>
              <input className="dl-field" aria-label="Distance to invalidation at most, percent" value={maxInval} onChange={(e) => setMaxInval(e.target.value)} inputMode="decimal" placeholder="e.g. 8" /></div>
          </div>
          <div className="dl-label">Higher timeframes agreeing</div>
          <select className="dl-field" aria-label="Higher timeframes agreeing" value={f.minAgreement ?? ""} onChange={(e) => set("minAgreement", e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Any</option><option value={0.5}>At least half</option><option value={0.8}>Most (80%+)</option><option value={1}>All</option></select>
          <div className="row2">
            <div><div className="dl-label">Stock universe</div>
              <select className="dl-field" aria-label="Stock universe" value={f.universe} onChange={(e) => set("universe", e.target.value)}>{UNIVERSES.map((u) => <option key={u.id} value={u.id}>{u.label}</option>)}</select></div>
            <div><div className="dl-label">Sector</div>
              <select className="dl-field" aria-label="Sector" value={f.sector} onChange={(e) => set("sector", e.target.value)}><option value="">All sectors</option>{sectors.map((x) => <option key={x}>{x}</option>)}</select></div>
          </div>
          <Note style={{ marginTop: 6 }}>1H and 4H cover Nifty 500, the shortlisted smaller stocks and any stock you open.</Note>
          <div className="dl-label">Market cap</div>
          <div className="dl-chips-wrap" style={{ alignItems: "center" }}>
            {MCAPS.map((m) => <button key={m} className="dl-toggle" aria-pressed={f.mcaps.includes(m)} onClick={() => set("mcaps", toggle(f.mcaps, m))}>{m.replace("_CAP", "").replace(/^(.)(.*)$/, (_, a: string, b: string) => a + b.toLowerCase())}</button>)}
            <label className="r" style={{ gap: 6, fontSize: 12, cursor: "pointer" }} title="Stocks with too little daily history for a count">
              <input type="checkbox" checked={f.hideLimited} onChange={(e) => set("hideLimited", e.target.checked)} style={{ accentColor: "var(--blue)" }} /> Hide short history</label>
          </div>
          <div className="dl-label">Min traded value ₹ Cr (1D)</div>
          <input className="dl-field" aria-label="Min traded value in crore" placeholder="—" value={minValue} onChange={(e) => setMinValue(e.target.value)} inputMode="decimal" />
        </Card>
      </Slot>

      {error && <div className="dl-card" role="alert" style={{ color: "var(--dn-t)", background: "var(--dn-soft)" }}>{error}</div>}
      {loading && !matrix && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Loading the scan…</div>}

      {matrix && (<>
        <StatStrip label="Counters" selected={cards.find((c) => c.id === view)?.label ?? null} onPick={(label) => { const c = cards.find((x) => x.label === label); if (c) setView(c.id); }}
                   stats={cards.map((c) => ({ id: c.label, label: c.label, value: c.value.toLocaleString("en-IN"), sub: c.note }))} />
        <div className="dl-presets" role="group" aria-label="Presets">
          {VIEWS.map((v) => <button key={v.id} title={v.hint} aria-pressed={view === v.id} onClick={() => setView(v.id)}>{v.label}</button>)}
        </div>

        <section className="dl-tbl" aria-label="Elliott Wave counts">
          <div className="head">
            <div style={{ minWidth: 0, flex: "1 1 260px" }}>
              <div className="ttl">Strict Elliott Wave · {tf}</div>
              <div className="dl-note">{activeView.hint}. Counts on <b>{tf}</b>, from completed candles.</div>
              <div className="dl-note" style={{ marginTop: 2 }}>{DISCLAIMER}</div>
            </div>
            <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
              <label className="dl-field" style={{ width: 170 }}><NavIcon.search /><input value={f.search} onChange={(e) => set("search", e.target.value)} placeholder="Symbol or name" aria-label="Symbol or name" /></label>
              <Pager page={page} pages={pages} onPage={setPage} />
            </div>
          </div>
          <TfChoice tfs={EW_TFS} value={tf} onPick={setTf} label="Timeframe" />
          <Applied items={applied} onClear={clearAll} />
          <TableScroll label="Elliott Wave counts">
            <table>
              <thead>
                <tr>
                  {head("sym", "Stock")}
                  {head("total", "Sum of parts", false, "Structure 30 · confluence 25 · confirmation 20 · agreement 15 · room 10")}
                  {head("setup", `Count (${tf})`)}
                  {head("zone", "Fibonacci zone · status", false, "The zone, how many independent relationships meet in it, and where the price stands against it")}
                  {head("inval", "To invalidation", true, "Where the count fails and how far that is from the close")}
                  <th title="Each timeframe's count, in the order shown">{EW_TFS.map((t) => <span key={t} style={{ display: "inline-block", width: 46, textAlign: "center", whiteSpace: "nowrap", color: t === tf ? "var(--sel-fg)" : undefined }}>{t}</span>)}</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(({ row: r, cells }) => {
                  const c = cells[tf];
                  const counted = c?.status === "OK";
                  return (
                    <tr key={r.id} {...rowProps(r.sym, () => setOpen(r.sym))} style={{ cursor: "pointer" }}>
                      <StockCell sym={r.sym} name={r.name} more={r.sector} />
                      <td style={{ whiteSpace: "nowrap" }}><span className="dl-hc qb">{counted && c?.total != null ? c.total.toFixed(0) : "—"}</span>
                        {r.limited && <span className="mut" style={{ marginLeft: 4, fontSize: 12 }} title="Too little daily history for a count">SH</span>}
                        <Parts c={counted ? c : undefined} /></td>
                      <td style={{ whiteSpace: "nowrap" }} title={counted ? `${setupLabel(c?.setup)} ${arrow(c?.direction)} · ${patternLabel(c?.pattern)}${c?.close_call ? " · close call: an alternate scores within 10 points" : ""}` : undefined}>
                        {counted ? <>
                          <span style={{ fontWeight: 600 }}>{setupLabel(c!.setup)} </span><span style={{ color: c!.direction === "up" ? "var(--up-t)" : "var(--dn-t)" }}>{arrow(c!.direction)}</span>
                          <span className="dl-nm" style={{ display: "block" }}>{patternLabel(c!.pattern)}{c!.alt_setup ? ` · alt ${setupShort(c!.alt_setup)} ${arrow(c!.alt_direction)}` : ""}{c!.close_call ? " · close call" : ""}</span>
                        </> : <span className="mut">{c ? STATUS_LABEL[c.status] : "—"}</span>}</td>
                      <td style={{ whiteSpace: "nowrap" }} title={counted ? `${c!.zone_n === 1 ? "A single relationship" : `${c!.zone_n ?? 0} independent relationships`} · ${STATE_INFO[c!.state ?? ""]?.hint ?? ""}` : STATE_INFO[c?.state ?? ""]?.hint}>
                        {counted ? <>{zoneText(c)}<span className="mut"> · {c!.zone_n ?? 0}</span></> : c?.state === "INVALIDATED" ? null : "—"}
                        {counted || c?.state === "INVALIDATED" ? <span className="dl-nm" style={{ display: "block", maxWidth: "none", color: c?.state === "INVALIDATED" ? "var(--dn-t)" : undefined }}>{stateLabel(c!.state)}{c!.zone_pct != null && c!.state !== "TESTING" && c!.state !== "NEAR_PROJECTION" ? ` · ${pct(Math.abs(c!.zone_pct))} ${c!.zone_pct > 0 ? "away" : "past"}` : ""}</span> : null}</td>
                      <td className="dl-r" style={{ whiteSpace: "nowrap" }}>{counted && c!.invalidation != null ? <>₹{inr(c!.invalidation)}<span className="dl-nm" style={{ display: "block" }}>{pct(c!.inval_pct)} · {atrs(c!.inval_atr)}</span></> : "—"}</td>
                      <td style={{ whiteSpace: "nowrap" }}>{EW_TFS.map((t) => {
                        const x = cells[t];
                        return <span key={t} style={{ display: "inline-block", width: 46, textAlign: "center", whiteSpace: "nowrap" }}>
                          {x ? <span className={`dl-hc ${chipClass(x)}`} style={{ padding: "2px 4px", fontSize: 11, outline: t === tf ? "1px solid var(--sel-fg)" : undefined }} title={cellTitle(t, x)}>{x.status === "OK" ? scenario(x) : x.status === "DEVELOPING" ? "Watch" : "Review"}</span>
                            : <span className="mut" title={cellTitle(t)}>—</span>}
                        </span>;
                      })}</td>
                    </tr>
                  );
                })}
                {shown.length === 0 && <tr><td colSpan={6} className="mut" style={{ textAlign: "center", height: 80 }}>{!matrix.scanned_at ? "No strict scan yet. Run the Elliott scan to check this universe."
                  : <div className="tr-none"><b>No stocks match these filters.</b>
                      {view === "all" && !applied.length && total === 0 && <span>The scan finished. On {tf}, no stock in this universe has a count that passes every rule.</span>}
                      <span className="r" style={{ gap: 10, justifyContent: "center", flexWrap: "wrap" }}>{applied.length > 0 && <button className="dl-btn panel" onClick={clearAll}>Clear the filters</button>}
                        {watching > 0 && activeView.id !== "watch" && VIEWS.some((v) => /watch/i.test(v.label)) && <button className="dl-btn panel" onClick={() => setView(VIEWS.find((v) => /watch/i.test(v.label))!.id)}>Open the Watchlist · {watching}</button>}</span></div>}</td></tr>}
              </tbody>
            </table>
          </TableScroll>
          <div className="foot">
            <span>Chips: each timeframe's count ({SETUPS.map((s) => `${setupShort(s)} ${SETUP_INFO[s].label.toLowerCase()}`).join(" · ")}), ↑ rising and ↓ falling structure;
              a grey pill is a count at its zone. "—": timeframe not scanned for this stock; n/a: too little history or no count passes the rules. SH: short history.
              Sum of parts ranks the list and forecasts nothing. Completed candles only. A research screen, not buy or sell calls.</span>
            <span style={{ whiteSpace: "nowrap" }}>{rows.length.toLocaleString("en-IN")} stocks</span>
          </div>
        </section>
        <ElliottHistory data={past} />
      </>)}
      {open && <ElliottDetail symbol={open} initialTf={tf} past={past} onClose={close} />}
    </>
  );
}
