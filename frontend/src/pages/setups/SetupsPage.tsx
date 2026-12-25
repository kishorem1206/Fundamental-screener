// The Setups page (backend app/technical/setups, stored scan): named swing-trading setups, one sub-page a method. Today: a
// small chart for each stock at or near its level. Full table: everything with a rise behind it. How it works: the rules
// and how past breakouts went. Changing a limit asks the server for a new list; the other filters run in the browser.
import { useEffect, useMemo, useState } from "react";
import { Slot } from "../../daylight/AppFrame";
import { Button, Card, Note, Pager, ScoreCell, Segmented, StatStrip, Tag } from "../../daylight/components";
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
  const s = STATUS_INFO[row.status];
  return (
    <button className="dl-card" onClick={onOpen} aria-label={`${row.symbol}, ${s.label}, ${levelText(row)}`} style={{ textAlign: "left", display: "flex", flexDirection: "column", alignItems: "stretch", minWidth: 0, cursor: "pointer" }}>
      <span className="r" style={{ justifyContent: "space-between", gap: 8, marginBottom: 8 }}>
        <span style={{ minWidth: 0 }}><span className="dl-sym" style={{ display: "block" }}>{row.symbol}</span><span className="dl-nm" style={{ display: "block" }}>{row.name}</span>{row.as_of !== asOf && <span className="dl-nm" style={{ display: "block" }}>Last traded {day(row.as_of)}</span>}</span>
        <Tag tone={s.tone} title={hintOf(setup, row.status)}>{s.label}</Tag>
      </span>
      <span style={{ display: "block", minHeight: 118 }}>{d ? <SetupChart setup={setup} mini bars={d.bars} reading={d.reading} /> : <span className="dl-note">{failed ? "The chart could not be read." : "Loading…"}</span>}</span>
      <span style={{ display: "grid", gridTemplateColumns: "auto auto", gap: "6px 14px", marginTop: 10, fontSize: 12 }}>
        <span><span className="mut">Level </span><b>₹{inr(row.level)}</b></span><span style={{ textAlign: "right" }}><b>{levelText(row)}</b></span>
        {METHODS[setup].card(row).map(([k, v], i) => <span key={k} style={{ textAlign: i % 2 ? "right" : undefined }}><span className="mut">{k} </span><b>{v}</b></span>)}
        <span><span className="mut">Rise before </span><b>{signed(row.base.move_pct, 0)}</b></span><span style={{ textAlign: "right" }}><span className="mut">{METHODS[setup].fall ? "Since high" : "Rest"} </span><b>{row.base.sessions} session{row.base.sessions === 1 ? "" : "s"}</b></span>
        <span><span className="mut">Score </span><b>{n1(row.score, 0)}</b><span className="mut"> · {row.passed} of {row.of} checks</span></span><span style={{ textAlign: "right" }}><span className="mut">Ref. stop </span><b>{n1(row.risk_pct)}% away</b></span>
        <span title="A middle day of the last 20"><span className="mut">Traded a day </span><b>{tradedText(row.value_cr)}</b></span><span style={{ textAlign: "right" }}><span className="mut">Daily range </span><b>{n1(row.adr_pct)}%</b></span>
      </span>
    </button>
  );
}

/** The page: a sub-page for each method in the tabs row. Both choices live in the address bar, so a reload comes back to them. */
export function SetupsPage() {
  const [method, setMethod] = useState<SetupId>(() => SETUPS.find((x) => x === readParam("setup")) ?? "qullamaggie");
  const [view, setView] = useState<View>(() => VIEWS.find((x) => x === readParam("setup_view")) ?? "today");
  useEffect(() => { writeParams({ setup: method, setup_view: view === "today" ? null : view }); }, [method, view]);
  return (<>
    <Slot name="tabs">
      <div role="tablist" aria-label="Setups" className="dl-seg dl-seg-card">
        {SETUPS.map((id) => <button key={id} role="tab" aria-selected={method === id} aria-pressed={method === id} title={METHODS[id].about} onClick={() => setMethod(id)}>{METHOD_NAME[id]}</button>)}
      </div>
    </Slot>
    <Method key={method} method={method} view={view} setView={setView} />
  </>);
}

function Method({ method, view, setView }: { method: SetupId; view: View; setView: (v: View) => void }) {
  const m = METHODS[method], editable = m.editable;
  const [list, setList] = useState<SetupList | null>(null);
  const [past, setPast] = useState<PastResults | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [limits, setLimits] = useState<Limits>({});
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [wrong, setWrong] = useState<string | null>(null);
  const [f, setF] = useState<SetupFilters>(NO_FILTERS);
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 }>({ key: "status", dir: 1 });
  const [phase, setPhase] = useState<Phase | "">("");             // Kell: a point of the cycle, which brings in the stocks without a setup
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [tries, setTries] = useState(0);
  const set = <K extends keyof SetupFilters>(k: K, v: SetupFilters[K]) => setF((x) => ({ ...x, [k]: v }));

  useEffect(() => {
    let off = false;
    setLoading(true); setError(null);
    getSetups(method, limits).then((x) => { if (!off) setList(x); }).catch((e: Error) => { if (!off) setError(e.message); }).finally(() => { if (!off) setLoading(false); });
    return () => { off = true; };
  }, [method, limits, tries]);
  useEffect(() => { getPastResults(method).then(setPast).catch(() => setPast(null)); }, [method]);
  useEffect(() => setPage(0), [f, sort, list, phase]);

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
    <th key={key} title={title} className={right ? "dl-r" : ""} aria-sort={sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
      <button style={{ color: "inherit", font: "inherit" }} onClick={() => setSort((x) => ({ key, dir: x.key === key ? (x.dir === 1 ? -1 : 1) : up ? 1 : -1 }))}>
        {label}{sort.key === key ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button></th>);
  const all = past?.groups?.all && Object.values(past.groups.all)[0];
  const field = (e: Editable) => (
    <label key={e.key} style={{ display: "block", marginTop: 10 }}><span className="dl-label" style={{ display: "block", marginTop: 0 }}>{e.label} ({e.unit})</span>
      <input className="dl-field" inputMode="decimal" value={typed[e.key] ?? ""} placeholder={list ? String(list.defaults[e.key]) : ""} onChange={(x) => setTyped((t) => ({ ...t, [e.key]: x.target.value }))}
             onKeyDown={(x) => { if (x.key === "Enter") apply(); }} /></label>);

  return (
    <>
      <Slot name="top">{list?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>At the close of {day(list.as_of)}</span>}</Slot>
      <Slot name="info"><p style={{ fontWeight: 600 }}>{m.name}: {m.about[0].toLowerCase() + m.about.slice(1)}.</p><p className="mut" style={{ marginTop: 4 }}>Every stock is read each evening against the rules of the method. Past results are shown, failures included. {list?.disclaimer} Completed days only. It feeds no score.</p></Slot>
      <Slot name="right">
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
        <Segmented<View> label="View" value={view} onChange={setView} options={[{ id: "today", label: "Today" }, { id: "table", label: "Full table" }, { id: "guide", label: "How it works" }]} />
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

      {list?.as_of && view === "today" && near.map(({ status, rows: r }) => (
        <section key={status} aria-label={STATUS_INFO[status].label} style={{ display: "grid", gap: 10 }}>
          <div className="r" style={{ justifyContent: "space-between", gap: 10, padding: "0 6px" }}>
            <div><span style={{ fontWeight: 600, fontSize: 15 }}>{STATUS_INFO[status].label}</span><span className="dl-note"> · {hintOf(method, status)}</span></div>
            {r.length > CARDS && <button className="dl-note" style={{ color: "var(--accent)" }} onClick={() => { set("status", status); setView("table"); }}>All {r.length} in the table</button>}
          </div>
          {r.length === 0 ? <Card><Note>None today with these limits and filters.</Note></Card> : (
            <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 290px), 1fr))" }}>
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
          <div style={{ overflowX: "auto" }}><table>
            <thead><tr>
              {th("symbol", "Stock", undefined, false)}{th("status", "Status", undefined, false)}
              {th("score", "Score", "Up to 70 for the checks passed and up to 30 for a longer rest. It orders the list and forecasts nothing")}{th("checks", "Checks", "Checks passed of those that could be made")}{th("close", "Close ₹")}
              {th("to_level", "To level", "How far the close is below (or past) the level; sorted by distance either way")}
              {m.columns.map((c) => th(c.key, c.label, c.title, true, c.up))}
              {th("move", "Rise before", m.rise)}
              {m.fall ? th("rest", "Pullback", "Sessions since the high, and how far price fell") : th("rest", "Rest", "Sessions in the rest, and how deep it went")}
              {th("risk", "Ref. stop", "How far the reference stop is")}{th("value", "Traded ₹ Cr", "A middle day of the last 20")}
            </tr></thead>
            <tbody>
              {rows.slice(page * PAGE, page * PAGE + PAGE).map((r) => { const s = STATUS_INFO[r.status]; return (
                <tr key={r.symbol} onClick={() => setOpen(r.symbol)} style={{ cursor: "pointer" }}>
                  <td><button onClick={(e) => { e.stopPropagation(); setOpen(r.symbol); }} style={{ textAlign: "left" }}><span className="dl-sym" style={{ display: "block" }}>{r.symbol}</span><span className="dl-nm" style={{ display: "block" }}>{r.name}</span>{r.as_of !== list.as_of && <span className="dl-nm" style={{ display: "block" }}>Last traded {day(r.as_of)}</span>}</button></td>
                  <td><Tag tone={s.tone} title={hintOf(method, r.status)}>{s.label}</Tag>{r.breakout?.fell_back && <span className="dl-nm" style={{ display: "block" }}>fell back {day(r.breakout.fell_back.date)}</span>}</td>
                  <td className="dl-r"><ScoreCell main value={r.score} title={r.points && `Checks ${r.points.checks} of 70 · length of rest ${r.points.length} of 30`} /></td>
                  <td className="dl-r" style={{ whiteSpace: "nowrap" }}>{r.passed} of {r.of}</td>
                  <td className="dl-r">{inr(r.close)}</td>
                  <td className="dl-r" title={`Level ₹${inr(r.level)}`} style={{ whiteSpace: "nowrap" }}>{r.to_level_pct == null ? "—" : r.to_level_pct >= 0 ? `${n1(r.to_level_pct)}%` : <span className="dl-up">past by {n1(-r.to_level_pct)}%</span>}</td>
                  {m.columns.map((c) => <td key={c.key} className="dl-r" title={c.tip?.(r)} style={{ whiteSpace: "nowrap" }}>{c.cell(r)}</td>)}
                  <td className="dl-r">{n1(r.base.move_pct, 0)}%</td>
                  <td className="dl-r" style={{ whiteSpace: "nowrap" }}>{r.base.sessions}<span className="mut"> · {n1(r.base.depth_pct, 0)}% deep</span></td>
                  <td className="dl-r">{r.risk_pct < 0 ? "reached" : `${n1(r.risk_pct)}%`}</td><td className="dl-r">{n1(r.value_cr, r.value_cr < 1 ? 2 : r.value_cr < 10 ? 1 : 0)}</td>
                </tr>); })}
              {rows.length === 0 && <tr><td colSpan={10 + m.columns.length} className="mut" style={{ textAlign: "center", height: 80 }}>No stocks match these filters.</td></tr>}
            </tbody>
          </table></div>
          <div className="foot"><span>{list.disclaimer}</span><span style={{ whiteSpace: "nowrap" }}>{count(rows.length, "stock")}</span></div>
        </section>)}

      {list?.as_of && view === "guide" && <SetupsGuide setup={method} list={list} past={past} />}
      {open && <SetupDetail setup={method} symbol={open} limits={limits} onClose={() => setOpen(null)} />}
    </>
  );
}
