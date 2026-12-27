// The Setups page (backend app/technical/setups, stored scan): named swing-trading setups, one sub-page a method. Today: a
// small chart for each stock at or near its level. Full table: everything with a rise behind it. How it works: the rules
// and how past breakouts went. Changing a limit asks the server for a new list; the other filters run in the browser.
import { useCallback, useEffect, useMemo, useState } from "react";
import { Slot } from "../../daylight/AppFrame";
import { Button, Card, Note, Pager, ScoreCell, Segmented, StatStrip, Tag } from "../../daylight/components";
import { Applied, setOnes, SortTh, StockCell } from "../../daylight/ListParts";
import { TableScroll } from "../../daylight/TableScroll";
import { onReturn, pushView, rowProps, useChanged, useDetail, useKeepScroll, useKept } from "../../app/pageState";
import { NavIcon } from "../../daylight/icons";
import { names, useExplain } from "../../insights/useExplain";
import { readParam, writeParams } from "../../app/urlState";
import { getPastResults, getSetups, getSetupStock, SETUPS, STATUSES, type Limits, type PastResults, type Phase, type SetupId, type SetupList, type SetupRow, type SetupStatus, type SetupStock } from "./setupsApi";
import { hintOf, METHOD_NAME, METHODS, PHASE_NAME } from "./methods";
import { PHASE_INFO } from "./CycleMap";
import { count, day, inr, levelText, marketText, n1, NO_FILTERS, passes, readLimits, readText, sorted, STATUS_INFO, signed, tradedText, type Editable, type SetupFilters, type SortKey } from "./setupsView";
import { CycleMap } from "./CycleMap";
import { SetupChart } from "./SetupChart";
import { SetupDetail } from "./SetupDetail";
import { SetupsGuide } from "./SetupsGuide";

const VIEWS = ["today", "table", "guide"] as const;
type View = (typeof VIEWS)[number];
const UNIVERSES = [["ALL", "All stocks"], ["nifty-50", "Nifty 50"], ["nifty-100", "Nifty 100"], ["nifty-200", "Nifty 200"], ["nifty-500", "Nifty 500"], ["nifty-total-market", "Total Market"]] as const;
const CAPS = [["LARGE_CAP", "Large"], ["MID_CAP", "Mid"], ["SMALL_CAP", "Small"]] as const;
const PAGE = 100, CARDS = 12;

function SetupCard({ row, setup, limits, asOf, onOpen }: { row: SetupRow; setup: SetupId; limits: Limits; asOf: string; onOpen: () => void }) {
  const [d, setD] = useState<SetupStock | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let off = false;
    setFailed(false);
    getSetupStock(setup, row.symbol, limits).then((x) => { if (!off) setD(x); }).catch(() => { if (!off) setFailed(true); });
    return () => { off = true; };
  }, [setup, row.symbol, limits]);
  const s = STATUS_INFO[row.status], own = METHODS[setup].card(row), under = METHODS[setup].cardNote?.(row);
  const rise: [string, string] = ["Rise before", signed(row.base.move_pct, 0)], rest: [string, string] = [METHODS[setup].fall ? "Since high" : "Rest", `${row.base.sessions} session${row.base.sessions === 1 ? "" : "s"}`];
  const facts = own.length ? own : [rise, rest];              // Qullamaggie's own evidence is the rise and the rest
  return (
    <button className="dl-card su-card" onClick={onOpen} data-row={row.symbol} aria-label={`${row.symbol}, ${s.label}, ${levelText(row)}`}>
      <span className="who">
        <span><span className="dl-sym">{row.symbol}</span><span className="dl-nm">{row.name}</span>{row.as_of !== asOf && <span className="dl-nm">Last traded {day(row.as_of)}</span>}</span>
        <Tag tone={s.tone} title={hintOf(setup, row.status)}>{s.label}</Tag>
      </span>
      <span className="plot">{d ? <SetupChart setup={setup} mini bars={d.bars} reading={d.reading} /> : <span className="dl-note">{failed ? "The chart could not be read." : "Loading…"}</span>}</span>
      <span className="own">{facts.map(([k, v]) => <span key={k}><span className="mut">{k} </span><b>{v}</b></span>)}{under && <span className="mut wide">{under}</span>}</span>
      <span className="rest">
        <span><span className="mut">Level </span><b>₹{inr(row.level)}</b></span><span><b>{levelText(row)}</b></span>
        {own.length > 0 && [rise, rest].map(([k, v]) => <span key={k}><span className="mut">{k} </span><b>{v}</b></span>)}
        <span><span className="mut">Score </span><b>{n1(row.score, 0)}</b><span className="mut"> · {row.passed} of {row.of} checks</span></span><span><span className="mut">Ref. stop </span><b>{n1(row.risk_pct)}% away</b></span>
        <span title="A middle day of the last 20"><span className="mut">Traded a day </span><b>{tradedText(row.value_cr)}</b></span><span><span className="mut">Daily range </span><b>{n1(row.adr_pct)}%</b></span>
      </span>
    </button>
  );
}

/** The page: a sub-page for each method in the tabs row. Both choices live in the address bar, so a reload comes back to them. */
export function SetupsPage() {
  const theMethod = () => SETUPS.find((x) => x === readParam("setup")) ?? "qullamaggie", theView = () => VIEWS.find((x) => x === readParam("setup_view")) ?? "today";
  const [method, putMethod] = useState<SetupId>(theMethod);
  const [view, putView] = useState<View>(theView);
  useEffect(() => { writeParams({ setup: method, setup_view: view === "today" ? null : view }); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  // a method and a view are steps for the browser's Back; the view stays when the method changes
  const go = (m: SetupId, v: View) => { if (m !== method || v !== view) pushView({ setup: m, setup_view: v === "today" ? null : v }); putMethod(m); putView(v); };
  useEffect(() => onReturn(() => { if (readParam("section") === "setups") { putMethod(theMethod()); putView(theView()); } }), []);
  return (<>
    <Slot name="tabs">
      <div role="tablist" aria-label="Setups" className="dl-seg dl-seg-card">
        {SETUPS.map((id) => <button key={id} role="tab" aria-selected={method === id} title={METHODS[id].about} onClick={() => go(id, view)}>{METHOD_NAME[id]}</button>)}
      </div>
    </Slot>
    <Method key={method} method={method} view={view} setView={(v) => go(method, v)} />
  </>);
}

function Method({ method, view, setView }: { method: SetupId; view: View; setView: (v: View) => void }) {
  const m = METHODS[method], editable = m.editable;
  const [list, setList] = useState<SetupList | null>(null);
  const [past, setPast] = useState<PastResults | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [limits, setLimits] = useKept<Limits>(`su:${method}:limits`, {});
  const [typed, setTyped] = useKept<Record<string, string>>(`su:${method}:typed`, {});
  const [wrong, setWrong] = useState<string | null>(null);
  const [f, setF] = useKept<SetupFilters>(`su:${method}:filters`, NO_FILTERS);
  const [sort, setSort] = useKept<{ key: string; dir: 1 | -1 }>(`su:${method}:sort`, { key: "status", dir: 1 });
  const [phase, setPhase] = useKept<Phase | "">(`su:${method}:phase`, "");             // Kell: a point of the cycle, which brings in the stocks without a setup
  const [page, setPage] = useKept(`su:${method}:page`, 0);
  const [open, setOpen] = useDetail<string>(`setup:${method}`, (x) => x);
  const close = useCallback(() => setOpen(null), [setOpen]);
  useKeepScroll(`su:${method}:${view}`, !!list);
  const [tries, setTries] = useState(0);
  const set = <K extends keyof SetupFilters>(k: K, v: SetupFilters[K]) => setF((x) => ({ ...x, [k]: v }));

  useEffect(() => {
    let off = false;
    setLoading(true); setError(null);
    getSetups(method, limits).then((x) => { if (!off) setList(x); }).catch((e: Error) => { if (!off) setError(e.message); }).finally(() => { if (!off) setLoading(false); });
    return () => { off = true; };
  }, [method, limits, tries]);
  useEffect(() => { getPastResults(method).then(setPast).catch(() => setPast(null)); }, [method]);
  useChanged(() => setPage(0), [f, sort, limits, phase]);

  const sectors = useMemo(() => [...new Set((list?.rows ?? []).map((r) => r.sector).filter(Boolean) as string[])].sort(), [list]);
  const base = useMemo(() => (phase ? [...(list?.rows ?? []), ...((list?.others ?? []) as unknown as SetupRow[])].filter((r) => r.phase === phase) : list?.rows ?? []).filter((r) => passes(r, f, true)), [list, f, phase]);
  const rows = useMemo(() => sorted(base.filter((r) => passes(r, f)), METHODS[method].columns.find((c) => c.key === sort.key)?.sort ?? (sort.key as SortKey), sort.dir), [base, f, sort, method]);
  const near = useMemo(() => (f.status ? [f.status] : (["READY", "BREAKOUT"] as SetupStatus[])).map((s) => ({ status: s, rows: base.filter((r) => r.status === s) })), [base, f.status]);
  const pages = Math.ceil(rows.length / PAGE);
  useExplain(open ? null : "su.list", list?.as_of && !loading ? { setup: method, limits, shown: names(rows.map((r) => r.symbol)), universe: f.universe, by_sector: !!f.sector } : null);

  const apply = () => {
    if (!list) return;
    const got = readLimits(editable, typed, list.defaults, list.bounds);
    setWrong(got.error);
    if (!got.error && JSON.stringify(got.limits) !== JSON.stringify(limits)) setLimits(got.limits);
  };
  const standard = () => { setTyped({}); setWrong(null); if (Object.keys(limits).length) setLimits({}); };
  const th = (key: string, label: string, title?: string, right = true, up = ["symbol", "status", "to_level", "risk"].includes(key)) => (
    <SortTh key={key} k={key} title={title} right={right} id={key === "symbol"} sort={sort} onSort={() => setSort((x) => ({ key, dir: x.key === key ? (x.dir === 1 ? -1 : 1) : up ? 1 : -1 }))}>{label}</SortTh>);
  const lift = (key: string) => { const { [key]: _, ...rest } = limits; setLimits(rest); setTyped(({ [key]: __, ...t }) => t); };
  const only = setOnes([
    ["phase", phase, phase && `Point: ${PHASE_NAME[phase]}`, () => setPhase("")], ["status", f.status, f.status && STATUS_INFO[f.status].label, () => set("status", "")],
    ["universe", f.universe !== "ALL", UNIVERSES.find(([id]) => id === f.universe)?.[1], () => set("universe", "ALL")], ["sector", f.sector, f.sector, () => set("sector", "")],
    ...CAPS.filter(([id]) => f.caps.includes(id)).map(([id, l]): [string, unknown, string, () => void] => [id, true, `${l} cap`, () => set("caps", f.caps.filter((x) => x !== id))]), ["search", f.search.trim(), `“${f.search.trim()}”`, () => set("search", "")],
    ...editable.filter((e) => e.key in limits).map((e): [string, unknown, string, () => void] => [e.key, true, `Your limit: ${e.label} ${limits[e.key]} ${e.unit}`, () => lift(e.key)]),
  ]);
  const clearAll = () => { setF(NO_FILTERS); setPhase(""); standard(); };
  const all = past?.groups?.all && Object.values(past.groups.all)[0];
  const field = (e: Editable) => (
    <label key={e.key} style={{ display: "block", marginTop: 10 }}><span className="dl-label" style={{ display: "block", marginTop: 0 }}>{e.label} ({e.unit})</span>
      <input className="dl-field" inputMode="decimal" value={typed[e.key] ?? ""} placeholder={list ? String(list.defaults[e.key]) : ""} onChange={(x) => setTyped((t) => ({ ...t, [e.key]: x.target.value }))}
             onKeyDown={(x) => { if (x.key === "Enter") apply(); }} /></label>);

  return (
    <>
      <Slot name="top">{list?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>At the close of {day(list.as_of)}</span>}</Slot>
      <Slot name="info"><p style={{ fontWeight: 600 }}>{m.name}: {m.about[0].toLowerCase() + m.about.slice(1)}.</p><p className="mut" style={{ marginTop: 4 }}>Every stock is read each evening against the rules of the method. Past results are shown, failures included. {list?.disclaimer} Completed days only. It feeds no score.</p></Slot>
      <Slot name="right" label="Filters and limits" count={only.length}>
        <Card className="dl-filters" title="Limits" right={<button className="mut" style={{ fontSize: 12 }} onClick={standard}>Standard limits</button>}>
          {editable.filter((e) => e.main).map(field)}
          <details style={{ marginTop: 8 }}><summary style={{ cursor: "pointer", fontSize: 12.5 }}>More limits</summary>{editable.filter((e) => !e.main).map(field)}</details>
          {wrong && <div role="alert" style={{ color: "var(--dn-t)", fontSize: 12, marginTop: 8 }}>{wrong}</div>}
          <Button variant="dark" style={{ marginTop: 10, width: "100%", justifyContent: "center" }} onClick={apply} disabled={loading || !list}>{loading && list ? "Reading every stock…" : "Apply limits"}</Button>
          <Note style={{ marginTop: 8 }}>{list?.changed.length ? "You are seeing your own limits. " : ""}A new list takes about six seconds.</Note>
        </Card>
        <Card className="dl-filters" title="Filters" right={<button className="mut" style={{ fontSize: 12 }} onClick={() => { setF(NO_FILTERS); setPhase(""); }}>Clear filters</button>}>
          <div className="dl-label">Stocks</div>
          <select className="dl-field" aria-label="Stocks" value={f.universe} onChange={(e) => set("universe", e.target.value)}>{UNIVERSES.map(([id, l]) => <option key={id} value={id}>{l}</option>)}</select>
          <div className="dl-label">Sector</div>
          <select className="dl-field" aria-label="Sector" value={f.sector} onChange={(e) => set("sector", e.target.value)}><option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}</select>
          <div className="dl-label">Size</div>
          <div className="dl-chips-wrap">{CAPS.map(([id, l]) => <button key={id} className="dl-toggle" aria-pressed={f.caps.includes(id)} onClick={() => set("caps", f.caps.includes(id) ? f.caps.filter((x) => x !== id) : [...f.caps, id])}>{l}</button>)}</div>
        </Card>
      </Slot>

      <div className="r" style={{ gap: 10, flexWrap: "wrap" }}>
        <Segmented<View> className="su-views" label="View" value={view} onChange={setView} options={[{ id: "today", label: "Today" }, { id: "table", label: "Full table" }, { id: "guide", label: "How it works" }]} />
        <span className="dl-note">{m.about}.</span>
      </div>

      {error && <div className="dl-card r" role="alert" style={{ color: "var(--dn-t)", justifyContent: "space-between" }}><span>{error}</span><Button onClick={() => setTries((x) => x + 1)}>Try again</Button></div>}
      {!list && loading && <div className="dl-card mut" style={{ textAlign: "center", padding: 48 }}>Loading the scan…</div>}
      {list && !list.as_of && <Card title="Nothing scanned yet"><Note>The scan runs after each trading day.</Note></Card>}

      {list?.as_of && view !== "guide" && (<>
        <StatStrip label="Statuses" selected={f.status || null} onPick={(id) => set("status", f.status === id ? "" : (id as SetupStatus))}
                   stats={STATUSES.map((s) => ({ id: s, label: STATUS_INFO[s].label, value: base.filter((r) => r.status === s).length, title: hintOf(method, s) }))} />
        <Note>
          {readText(list, list.changed.length > 0)}
          {list.above_200_pct != null && ` ${n1(list.above_200_pct, 0)}% of all stocks are above their 200-day average.`}{list.market && ` ${marketText(list.market)}`}
          {all?.n ? ` In our test, ${n1(all.won_pct, 0)}% of past breakouts made money.` : ""} <button style={{ color: "var(--accent)", font: "inherit" }} onClick={() => setView("guide")}>How it works</button>
        </Note>
      </>)}

      {list?.as_of && view !== "guide" && list.cycle && <CycleMap cycle={list.cycle} picked={phase} onPick={(p) => { setPhase(p); if (p) { set("status", ""); setView("table"); } }} />}

      {list?.as_of && view === "today" && only.length > 0 && <div className="su-applied"><Applied items={only} onClear={clearAll} /></div>}
      {list?.as_of && view === "today" && near.map(({ status, rows: r }) => (
        <section key={status} className="su-near" aria-label={STATUS_INFO[status].label}>
          <div className="hd">
            <div><h2>{STATUS_INFO[status].label}</h2><span className="mut"> {r.length}</span><span className="dl-note"> · {hintOf(method, status)}</span></div>
            {r.length > CARDS && <button className="dl-link" onClick={() => { set("status", status); setView("table"); }}>All {r.length} in the table</button>}
          </div>
          {r.length === 0 ? <Card><Note>None today with these limits and filters. {only.length > 0 && <button className="dl-link" onClick={clearAll}>Clear them</button>}</Note></Card> : (
            <div className="su-cards">
              {r.slice(0, CARDS).map((x) => <SetupCard key={x.symbol} row={x} setup={method} limits={limits} asOf={list.as_of!} onOpen={() => setOpen(x.symbol)} />)}</div>)}
        </section>))}

      {list?.as_of && view === "table" && (
        <section className="dl-tbl" aria-label="Every stock on the list">
          <div className="head">
            <div style={{ minWidth: 0, flex: "1 1 260px" }}><div className="ttl">{phase ? `${PHASE_NAME[phase]}${f.status ? `, ${STATUS_INFO[f.status].label.toLowerCase()}` : ""}` : f.status ? STATUS_INFO[f.status].label : m.table}</div>
              <div className="dl-note">{phase ? PHASE_INFO[phase].hint : f.status ? hintOf(method, f.status) : "By status, then by score. Pick a status above to narrow it"}.</div></div>
            <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
              <label className="dl-field" style={{ width: 170 }}><NavIcon.search /><input value={f.search} onChange={(e) => set("search", e.target.value)} placeholder="Symbol or name" aria-label="Symbol or name" /></label>
              <Pager page={page} pages={pages} onPage={setPage} />
            </div>
          </div>
          <Applied items={only} onClear={clearAll} />
          <TableScroll label="Every stock on the list"><table>
            <thead><tr>
              {th("symbol", "Stock", undefined, false)}{th("status", "Status", undefined, false)}
              {m.columns.map((c) => th(c.key, c.label, c.title, true, c.up))}
              {th("score", "Score", "Up to 70 for the checks passed and up to 30 for a longer rest. It orders the list and forecasts nothing")}{th("checks", "Checks", "Checks passed of those that could be made")}{th("close", "Close ₹")}
              {th("to_level", "To level", "How far the close is below (or past) the level; sorted by distance either way")}
              {th("move", "Rise before", m.rise)}
              {m.fall ? th("rest", "Pullback", "Sessions since the high, and how far price fell") : th("rest", "Rest", "Sessions in the rest, and how deep it went")}
              {th("risk", "Ref. stop", "How far the reference stop is")}{th("value", "Traded ₹ Cr", "A middle day of the last 20")}
            </tr></thead>
            <tbody>
              {rows.slice(page * PAGE, page * PAGE + PAGE).map((r) => { const s = STATUS_INFO[r.status]; return (
                <tr key={r.symbol} {...rowProps(r.symbol, () => setOpen(r.symbol))} style={{ cursor: "pointer" }}>
                  <StockCell sym={r.symbol} name={r.name} more={r.as_of !== list.as_of ? `Last traded ${day(r.as_of)}` : null} />
                  <td><Tag tone={s.tone} title={hintOf(method, r.status)}>{s.label}</Tag>{r.breakout?.fell_back && <span className="dl-nm" style={{ display: "block" }}>fell back {day(r.breakout.fell_back.date)}</span>}</td>
                  {m.columns.map((c) => { const more = c.under?.(r); return <td key={c.key} className="dl-r" title={c.tip?.(r)} style={{ whiteSpace: "nowrap" }}>{c.cell(r)}{more && <span className="dl-nm" style={{ display: "block" }}>{more}</span>}</td>; })}
                  <td className="dl-r"><ScoreCell main value={r.score} title={r.points && `Checks ${r.points.checks} of 70 · length of rest ${r.points.length} of 30`} /></td>
                  <td className="dl-r" style={{ whiteSpace: "nowrap" }}>{r.passed} of {r.of}</td>
                  <td className="dl-r">{inr(r.close)}</td>
                  <td className="dl-r" title={`Level ₹${inr(r.level)}`} style={{ whiteSpace: "nowrap" }}>{r.to_level_pct == null ? "—" : r.to_level_pct >= 0 ? `${n1(r.to_level_pct)}%` : <span className="dl-up">past by {n1(-r.to_level_pct)}%</span>}</td>
                  <td className="dl-r">{n1(r.base.move_pct, 0)}%</td>
                  <td className="dl-r" style={{ whiteSpace: "nowrap" }}>{r.base.sessions}<span className="mut"> · {n1(r.base.depth_pct, 0)}% deep</span></td>
                  <td className="dl-r">{r.risk_pct < 0 ? "reached" : `${n1(r.risk_pct)}%`}</td><td className="dl-r">{n1(r.value_cr, r.value_cr < 1 ? 2 : r.value_cr < 10 ? 1 : 0)}</td>
                </tr>); })}
              {rows.length === 0 && <tr><td colSpan={10 + m.columns.length} className="mut"><div className="tr-none">No stocks match these filters. {only.length > 0 && <button className="dl-link" onClick={clearAll}>Clear them</button>}</div></td></tr>}
            </tbody>
          </table></TableScroll>
          <div className="foot"><span>{list.disclaimer}</span><span style={{ whiteSpace: "nowrap" }}>{count(rows.length, "stock")}</span></div>
        </section>)}

      {list?.as_of && view === "guide" && <SetupsGuide setup={method} list={list} past={past} />}
      {open && <SetupDetail setup={method} symbol={open} limits={limits} onClose={close} />}
    </>
  );
}
