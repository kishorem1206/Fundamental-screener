// Daily Market Intelligence (Markets menu): a daily discovery layer. Market overview, sector heatmap,
// the daily movers (phase 1), and unusual volume, price-volume expansion, 52-week highs and lows and
// closing strength (phase 2), accumulation signs and delivery trends (phase 3), and a research shortlist
// that checks them against the other engines (phase 4), on the last completed session from NSE's bhavcopy. The session's whole table comes once;
// filters, sorting and ranking run here without reloads. Display only: it feeds no score.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../../../api";
import MoverTable, { pct, plain, seenOn, SessionDay, signTone, type Col } from "./MoverTable";
import { C } from "./columns";
import { Accumulation, Closing, Delivery, Expansion, HighsLows, ResearchShortlist, SectorRotation, UnusualVolume } from "./sections";
import { openGlance } from "../../../shared/components/StockGlance";
import type { DailyRow, DailySession, ListChoice, Research, SectorIndex } from "./types";
import { useExplain } from "../../../insights/useExplain";
import { Slot } from "../../../daylight/AppFrame";
import { Card, Segmented, StatStrip, type Stat } from "../../../daylight/components";
import { useOutside } from "../../../daylight/Shell";
import { NavIcon } from "../../../daylight/icons";
import { Applied, setOnes } from "../../../daylight/ListParts";
import { onReturn, pushView, useKept, useKeepScroll } from "../../../app/pageState";
import { readParam, writeParams } from "../../../app/urlState";

const UNIVERSES: [string, string][] = [["all", "All NSE"], ["nifty-50", "Nifty 50"], ["nifty-100", "Nifty 100"], ["nifty-200", "Nifty 200"], ["nifty-500", "Nifty 500"], ["watch", "Watchlist"]];
const MCAP = ["Large Cap", "Mid Cap", "Small Cap", "Micro Cap"];
const short = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
const todayIST = () => new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
const day = (iso: string | null | undefined) => (iso ? new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" }) : "—");

const TABS: { id: string; label: string; note: string; rank: keyof DailyRow; desc?: boolean; cols: Col[]; filter?: (r: DailyRow) => boolean }[] = [
  { id: "gainers", label: "Gainers", rank: "change_pct", note: "Highest change against NSE's previous close.", cols: [C.close, C.change_pct, C.volume, C.avg_vol20, C.rvol, C.turnover_cr, C.rsi] },
  { id: "losers", label: "Losers", rank: "change_pct", desc: false, note: "Lowest change against NSE's previous close.", cols: [C.close, C.change_pct, C.volume, C.avg_vol20, C.rvol, C.turnover_cr, C.rsi] },
  { id: "volume", label: "Volume", rank: "volume", note: "Most shares traded.", cols: [C.close, C.change_pct, C.volume, C.avg_vol20, C.rvol, C.turnover_cr, C.deliv_pct] },
  { id: "turnover", label: "Turnover", rank: "turnover_cr", note: "Highest traded value, ₹ crore.", cols: [C.close, C.change_pct, C.turnover_cr, C.avg_turnover20_cr, C.volume, C.rvol, C.deliv_pct] },
  { id: "delivery", label: "Delivery", rank: "deliv_qty", note: "Most shares taken for delivery. Delivery is not proof of institutional buying: NSE does not say who took it.",
    cols: [C.close, C.change_pct, C.deliv_qty, C.deliv_pct, C.deliv_change_pp, C.volume_change_pct, C.turnover_cr] },
  { id: "value-up", label: "Turnover ↑ · price up", rank: "turnover_cr", note: "Turnover above its 20-session average while the price rose.",
    cols: [C.close, C.change_pct, C.turnover_cr, C.avg_turnover20_cr, C.rvol, C.deliv_pct, C.rsi], filter: (r) => (r.change_pct ?? 0) > 0 && r.avg_turnover20_cr != null && (r.turnover_cr ?? 0) > r.avg_turnover20_cr },
  { id: "value-down", label: "Turnover ↑ · price down", rank: "turnover_cr", note: "Turnover above its 20-session average while the price fell.",
    cols: [C.close, C.change_pct, C.turnover_cr, C.avg_turnover20_cr, C.rvol, C.deliv_pct, C.rsi], filter: (r) => (r.change_pct ?? 0) < 0 && r.avg_turnover20_cr != null && (r.turnover_cr ?? 0) > r.avg_turnover20_cr },
];

const PARTS: [string, string][] = [["movers", "Daily movers"], ["unusual", "Unusual volume"], ["expansion", "Price & volume expansion"], ["highs", "Highs & lows"], ["closing", "Closing strength"], ["accumulation", "Accumulation"], ["delivery", "Delivery activity"], ["sectors", "Sector rotation"], ["research", "Research shortlist"]];

type Filters = { universe: string; q: string; sector: string; mcap: string; minPrice: string; maxPrice: string; minTurnover: string; etfs: boolean };
const START: Filters = { universe: "all", q: "", sector: "", mcap: "", minPrice: "", maxPrice: "", minTurnover: "1", etfs: false };

function inUniverse(r: DailyRow, u: string) { return u === "all" ? true : u === "watch" ? r.watch : r.universes.includes(u); }

export default function DailyPage() {
  // the view, the movers' list and the day are in the address bar; a view and a list are steps for the browser's Back, and the day stays through them
  const theView = () => PARTS.find(([id]) => id === readParam("daily_view"))?.[0], theList = () => TABS.find((t) => t.id === readParam("daily_list"))?.id;
  const [on, putOn] = useKept<string | undefined>("da:on", () => { const d = readParam("daily_on"); return d && /^\d{4}-\d\d-\d\d$/.test(d) ? d : undefined; });
  const [tab, putTab] = useKept("da:tab", () => theList() ?? "gainers");
  const [part, putPart] = useKept("da:part", () => theView() ?? "movers");
  const said = (p: string, t: string, d: string | undefined) => ({ daily_view: p === "movers" ? null : p, daily_list: p === "movers" && t !== "gainers" ? t : null, daily_on: d ?? null });
  const go = (p: string, t = tab) => { if (p !== part || t !== tab) pushView(said(p, t, on)); putPart(p); putTab(t); };
  const setOn = (d: string | undefined) => { writeParams(said(part, tab, d)); putOn(d); };
  const day0 = useRef(on); day0.current = on;
  useEffect(() => { if (theView() || theList()) { putPart(theView() ?? "movers"); putTab(theList() ?? "gainers"); } else writeParams(said(part, tab, on)); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => onReturn(() => { if (readParam("section") !== "daily") return; putPart(theView() ?? "movers"); putTab(theList() ?? "gainers"); writeParams({ daily_on: day0.current ?? null }); }), []);      // eslint-disable-line react-hooks/exhaustive-deps
  const [data, setData] = useState<DailySession | null>(null);
  const [rows, setRows] = useState<DailyRow[]>([]);
  const [sessions, setSessions] = useState<string[]>([]);
  const [err, setErr] = useState("");
  const [f, setF] = useKept<Filters>("da:filters", START);
  const [read, setRead] = useState<{ on: string | undefined; value: Research } | null>(null);
  const research = read && read.on === on ? read.value : null;      // one day's checks never stand under another day's name
  // the shortlist's checks belong to one session, so they are read again when it changes; the sector table needs the readings only
  const made = part === "research" ? data?.computed_at : part === "sectors" ? "any" : undefined;
  useEffect(() => {
    if (!made) return;
    let off = false;
    api.dailyResearch(on).then((value) => { if (!off) setRead({ on, value }); }).catch((e: unknown) => { if (!off) setErr(e instanceof Error ? e.message : "Could not load"); });
    return () => { off = true; };
  }, [made, on]);
  const [chosen, setChosen] = useState<{ part: string; list: ListChoice } | null>(null);
  const onChosen = useCallback((list: ListChoice) => setChosen({ part, list }), [part]);

  useEffect(() => { api.dailySessions().then((s) => setSessions(s.sessions)).catch(() => undefined); }, []);
  const [again, setAgain] = useState(0);
  useEffect(() => {
    let off = false;      // the answer for a day that is no longer chosen is left alone
    setData(null); setErr("");
    api.dailySession(on).then((d) => { if (!off) { setData(d); setRows(d.rows); } }).catch((e: unknown) => { if (!off) setErr(e instanceof Error ? e.message : "Could not load"); });
    return () => { off = true; };
  }, [on, again]);
  // live: while today's session comes from NSE's minute feed, reload every minute (keeping the watch flags as set)
  useEffect(() => {
    if (on || !data?.provisional) return;
    let off = false;
    const t = window.setInterval(() => {
      api.dailySession().then((d) => { if (off) return; setData(d); setRows((old) => { const w = new Map(old.map((r) => [r.symbol, r.watch])); return d.rows.map((r) => ({ ...r, watch: w.get(r.symbol) ?? r.watch })); }); })
        .catch(() => undefined);
    }, 60_000);
    return () => { off = true; window.clearInterval(t); };
  }, [on, data?.provisional]);

  const universe = useMemo(() => rows.filter((r) => inUniverse(r, f.universe)), [rows, f.universe]);
  // every filter but the sector: the heatmap uses this, so a sector clicked there keeps the others in view
  const unsectored = useMemo(() => {
    const q = f.q.trim().toLowerCase(), min = Number(f.minPrice) || 0, max = Number(f.maxPrice) || Infinity, turn = Number(f.minTurnover) || 0;
    return universe.filter((r) => (f.etfs || !r.etf) && (!q || r.symbol.toLowerCase().includes(q) || r.name.toLowerCase().includes(q))
      && (!f.mcap || r.mcap_class === f.mcap) && (r.close ?? 0) >= min && (r.close ?? 0) <= max && (turn === 0 || (r.avg_turnover20_cr ?? 0) >= turn));
  }, [universe, f.q, f.mcap, f.minPrice, f.maxPrice, f.minTurnover, f.etfs]);
  const filtered = useMemo(() => unsectored.filter((r) => !f.sector || r.sector === f.sector), [unsectored, f.sector]);
  const sectors = useMemo(() => [...new Set(rows.map((r) => r.sector).filter(Boolean) as string[])].sort(), [rows]);

  const watch = useCallback((r: DailyRow) => {
    if (!r.stock_id) return;
    api.stageWatch(r.stock_id, !r.watch).then((w) => setRows((all) => all.map((x) => (x.symbol === r.symbol ? { ...x, watch: w.watched } : x)))).catch(() => undefined);
  }, []);

  const current = TABS.find((t) => t.id === tab)!;
  const own = part === "movers" ? (current.filter ? { id: current.id } : {}) : part === "sectors" ? {} : chosen?.part === part ? chosen.list : null;
  const least = (v: string) => Math.max(0, Number(v) || 0);
  useExplain("mk.daily", !data?.session || !own ? null : { ...(on ? { on } : {}), universe: f.universe, q: f.q.trim(), sector: f.sector, mcap: f.mcap, min_price: least(f.minPrice), ...(Number(f.maxPrice) > 0 ? { max_price: Number(f.maxPrice) } : {}),
    min_turnover: least(f.minTurnover), etfs: f.etfs, part, list: own });
  useKeepScroll("daily", !!data?.session);
  const isToday = data?.session === todayIST(), latest = sessions[0], past = !!data?.session && !!latest && data.session < latest;
  const clear = () => setF({ ...START, universe: f.universe });
  const set = setOnes([
    ["q", f.q.trim(), `“${f.q.trim()}”`, () => setF({ ...f, q: "" })], ["sector", f.sector, f.sector, () => setF({ ...f, sector: "" })], ["mcap", f.mcap, f.mcap, () => setF({ ...f, mcap: "" })],
    ["min", f.minPrice, `Price from ₹${f.minPrice}`, () => setF({ ...f, minPrice: "" })], ["max", f.maxPrice, `Price to ₹${f.maxPrice}`, () => setF({ ...f, maxPrice: "" })],
    ["turn", f.minTurnover !== "1", Number(f.minTurnover) > 0 ? `Avg turnover ₹${f.minTurnover} cr or more` : "Including illiquid", () => setF({ ...f, minTurnover: "1" })], ["etfs", f.etfs, "Including ETFs", () => setF({ ...f, etfs: false })],
  ]);
  const onClear = set.length ? clear : undefined;
  const [filtersOpen, setFiltersOpen] = useState(false);
  const filtersRef = useOutside<HTMLDivElement>(filtersOpen, () => setFiltersOpen(false));
  const nFilters = [f.sector, f.mcap, f.minPrice, f.maxPrice, f.minTurnover !== "1" ? "t" : "", f.etfs ? "e" : ""].filter(Boolean).length;
  const sessionLabel = data?.session ? `Session ${day(data.session)}${data.provisional ? ` · live${data.market_open ? "" : " (market closed)"}, ${data.live_as_of ? new Date(data.live_as_of).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : "—"} · provisional` : " · completed"}` : on ? `Session ${day(on)}` : "Session —";

  return (
    <>
      <Slot name="top">
        <label className="dl-pill" style={{ height: 44, gap: 8, fontSize: 12.5, position: "relative" }} title="Pick a stored session; Latest shows today live during market hours">
          <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} aria-hidden><rect x="3" y="4" width="18" height="17" rx="3" /><path d="M8 2v4M16 2v4M3 10h18" /></svg>
          <span style={{ color: data?.provisional ? "var(--up-t)" : undefined }}>{sessionLabel}</span>
          {sessions.length > 0 && <span aria-hidden>▾</span>}
          {sessions.length > 0 && (
            <select value={on ?? ""} onChange={(e) => setOn(e.target.value || undefined)} aria-label="Session" style={{ position: "absolute", inset: 0, opacity: 0, cursor: "pointer" }}>
              <option value="">Latest</option>
              {sessions.slice(0, 120).map((x) => <option key={x} value={x}>{day(x)}</option>)}
            </select>)}
        </label>
      </Slot>
      <Slot name="tabs">
        <div role="tablist" aria-label="Lists" className="dl-seg dl-seg-card">
          {PARTS.map(([id, label]) => <button key={id} role="tab" aria-selected={part === id} onClick={() => go(id)}>{label}</button>)}
        </div>
      </Slot>
      <Slot name="info">
        <p className="mut" style={{ marginTop: 8 }}>Each completed session from NSE's own bhavcopy: prices, volume, turnover and delivery for every share. A daily discovery layer: it ranks
          and points, and feeds no score. Click a stock for its readings on every page.</p>
        <p className="mut" style={{ marginTop: 6 }}>{data?.sessions_stored ? `${data.sessions_stored} sessions stored from ${day(data.first_session)}. ` : ""}{data?.provisional
          ? "Today from NSE's minute feed, refreshed every minute: prices, volume and value so far; delivery figures come with NSE's evening file, which replaces this automatically."
          : "During market hours the page shows today live; after NSE's evening file it shows the completed session."}</p>
      </Slot>
      {data?.session && part !== "sectors" && <Slot name="right" label="Sectors" count={f.sector ? 1 : 0}>
        <SectorList title={isToday ? "Sectors today" : `Sectors, ${short(data.session)}`} rows={unsectored} indices={data.sector_indices ?? {}} active={f.sector} onPick={(x) => setF({ ...f, sector: f.sector === x ? "" : x })} />
      </Slot>}

      {err && <div className="dl-card tr-none" role="alert"><b>{on ? `The session of ${short(on)} could not be read` : "The session could not be read"}</b><span>{err}</span>
        <span className="r" style={{ gap: 14 }}><button className="dl-link" onClick={() => { setErr(""); setAgain(again + 1); }}>Try again</button>{on && <button className="dl-link" onClick={() => setOn(undefined)}>Open the latest session</button>}</span></div>}
      {data && !data.session && <div className="dl-card tr-none"><b>No session to show</b><span>{data.reason}</span>{on && <button className="dl-link" onClick={() => setOn(undefined)}>Open the latest session</button>}</div>}
      {!data && !err && <div className="dl-card tr-none" aria-busy="true"><span className="mut">Loading {on ? `the session of ${short(on)}` : "the session"}…</span></div>}

      {data?.session && <SessionDay.Provider value={data.session}>
        <div className="da-ctx">
          <Segmented blue label="Universe" value={f.universe} onChange={(u) => setF({ ...f, universe: u })} options={UNIVERSES.map(([id, label]) => ({ id, label }))} />
          <p>{data.provisional ? <><b>Today so far.</b> Prices, volume and value are provisional; delivery comes with NSE's evening file.</>
            : past ? <><b>An earlier session, {short(data.session)}.</b> The last one stored is {short(latest)}. <button className="dl-link" onClick={() => setOn(undefined)}>Open it</button></>
            : <><b>{isToday ? "Today's session, completed." : `The last completed session, ${short(data.session)}.`}</b> Every figure on this page is from that day.</>}</p>
        </div>
        <Overview data={data} rows={f.etfs ? universe : universe.filter((r) => !r.etf)} universe={f.universe} etfs={f.etfs} />

        <div className="dl-card dl-daily">
          <div className="da-head">
            {part === "movers" && <Segmented blue label="Daily movers" value={tab} onChange={(t) => go("movers", t)} options={TABS.map((t) => ({ id: t.id, label: t.label.replace(" · ", " ") }))} />}
          <div className="dl-note da-count">
            {filtered.length.toLocaleString("en-IN")} of {universe.length.toLocaleString("en-IN")} stocks after filters
            {` (${f.minTurnover === "0" ? "including illiquid" : "excluding illiquid"}, ${f.etfs ? "with ETFs" : "shares only"}${nFilters ? `, ${nFilters} filter${nFilters === 1 ? "" : "s"} set` : ""})`}</div>
            <div className="da-tools">
            <label className="dl-field"><NavIcon.search /><input value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Symbol or company" aria-label="Search symbol or company" /></label>
            <div className="relative" ref={filtersRef}>
              <button className="dl-btn panel" aria-expanded={filtersOpen} aria-pressed={nFilters > 0} onClick={() => setFiltersOpen(!filtersOpen)}>
                <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} aria-hidden><path d="M4 6h16M7 12h10M10 18h4" /></svg>Filters{nFilters ? ` · ${nFilters}` : ""}</button>
              {filtersOpen && (
                <div className="dl-pop dl-filters" role="dialog" aria-label="Filters" style={{ top: 46, right: 0, width: 320 }} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); setFiltersOpen(false); filtersRef.current?.querySelector("button")?.focus(); } }}>
                  <div className="dl-label">Sector</div>
                  <select className="dl-field" value={f.sector} onChange={(e) => setF({ ...f, sector: e.target.value })} aria-label="Sector"><option value="">All sectors</option>{sectors.map((x) => <option key={x} value={x}>{x}</option>)}</select>
                  <div className="dl-label">Size</div>
                  <select className="dl-field" value={f.mcap} onChange={(e) => setF({ ...f, mcap: e.target.value })} aria-label="Market cap"><option value="">All sizes</option>{MCAP.map((m) => <option key={m} value={m}>{m}</option>)}</select>
                  <div className="dl-label">Price ₹ min / max</div>
                  <div className="row2"><input className="dl-field" value={f.minPrice} onChange={(e) => setF({ ...f, minPrice: e.target.value })} placeholder="min" aria-label="Minimum price" />
                    <input className="dl-field" value={f.maxPrice} onChange={(e) => setF({ ...f, maxPrice: e.target.value })} placeholder="max" aria-label="Maximum price" /></div>
                  <div className="dl-label" title="Average traded value over the 20 sessions before. Illiquid stocks fall below it. 0 shows every stock.">Min avg turnover ₹ cr</div>
                  <input className="dl-field" value={f.minTurnover} onChange={(e) => setF({ ...f, minTurnover: e.target.value })} aria-label="Minimum average turnover in crore" />
                  <div className="dl-chips-wrap" style={{ marginTop: 12 }}>
                    <button className="dl-toggle" aria-pressed={f.minTurnover !== "0"} onClick={() => setF({ ...f, minTurnover: f.minTurnover === "0" ? "1" : "0" })}>{f.minTurnover === "0" ? "Including illiquid" : "Excluding illiquid"}</button>
                    <button className="dl-toggle" aria-pressed={!f.etfs} onClick={() => setF({ ...f, etfs: !f.etfs })} title="NSE's ETF list. ETF volume is market makers and fund flows">{f.etfs ? "Including ETFs" : "Shares only"}</button>
                  </div>
                  <button className="mut" style={{ marginTop: 12, textDecoration: "underline", fontSize: 12 }} onClick={clear}>Reset</button>
                </div>)}
            </div></div>
          </div>
          <Applied items={set} onClear={clear} />
          {part === "movers" && <MoverTable key={current.id} title={current.label} note={current.note} rows={filtered} cols={current.cols} rank={current.rank} desc={current.desc ?? true}
                      filter={current.filter} onWatch={watch} onClear={onClear} />}
          {part === "unusual" && <UnusualVolume rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "expansion" && <Expansion rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "highs" && <HighsLows rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "closing" && <Closing rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "accumulation" && <Accumulation rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "delivery" && <Delivery rows={filtered} onChosen={onChosen} onWatch={watch} onClear={onClear} />}
          {part === "sectors" && <SectorRotation rows={unsectored} indices={data.sector_indices ?? {}} research={research} today={isToday} active={f.sector} onPick={(x) => { setF({ ...f, sector: x }); go("movers"); }} />}
          {part === "research" && <ResearchShortlist rows={filtered} onChosen={onChosen} research={research} onWatch={watch} onClear={onClear} onOpen={(r) => r.stock_id && openGlance(r.stock_id, seenOn(r, data.session))} />}
          <p className="dl-note da-foot">{data.source}. Averages leave the session itself out and are adjusted for splits and bonuses. RVOL is
            blank where fewer than 15 of the 20 sessions before have a trade. Delivery is reported by NSE for each session; it is not evidence of institutional buying.</p>
        </div>
      </SessionDay.Provider>}
    </>
  );
}

function Overview({ data, rows, universe, etfs }: { data: DailySession; rows: DailyRow[]; universe: string; etfs: boolean }) {
  const adv = rows.filter((r) => (r.change_pct ?? 0) > 0).length, dec = rows.filter((r) => (r.change_pct ?? 0) < 0).length;
  const unch = rows.filter((r) => r.change_pct === 0).length;
  const unusual = rows.filter((r) => (r.rvol ?? 0) >= 2).length;
  const withRs = rows.filter((r) => r.rs20 != null), posRs = withRs.filter((r) => (r.rs20 ?? 0) > 0).length;
  const b = data.breadth[universe === "watch" ? "" : universe];
  const inApp = rows.filter((r) => r.stock_id).length;
  const partial = b ? b.stocks < 0.9 * inApp : false;
  const highs = rows.filter((r) => r.new_high52).length, lows = rows.filter((r) => r.new_low52).length;
  const idx = (name: string): Stat => {
    const m = data.indices[name];
    return m?.available
      ? { id: name, label: name, value: <span style={{ color: signTone(m.change_pct) }}>{pct(m.change_pct)}</span>, sub: `${plain(m.close)}${m.provisional ? " · provisional" : ""} · 20d ${pct(m.ret20)}`, title: `${name} ${plain(m.close)}, 20 sessions ${pct(m.ret20)}` }
      : { id: name, label: name, value: "—", sub: m?.note ?? "not stored" };
  };
  const breadthNote = "From Market Structure's breadth (simple moving averages on adjusted closes)";
  return (
    <StatStrip label="The session" stats={[
      idx("Nifty 50"), idx("Nifty 500"),
      { id: "ad", label: "Advance / decline", value: dec ? (adv / dec).toFixed(2) : "—", sub: `${adv} up · ${dec} down · ${unch} unchanged`, title: `${adv} up · ${dec} down · ${unch} unchanged` },
      { id: "hl", label: "52-week highs / lows", value: `${highs} / ${lows}`, sub: "see Highs & lows", title: "Market Structure's rule, on NSE's official session" },
      { id: "dma", label: "Above 20/50/200 DMA", value: b ? `${Math.round(b.above_20 ?? 0)}/${Math.round(b.above_50 ?? 0)}/${Math.round(b.above_200 ?? 0)}%` : "—",
        sub: !b ? "not computed for this list" : partial ? `incomplete: ${b.stocks.toLocaleString("en-IN")} read` : "simple averages",
        title: partial ? `${breadthNote}. That day it read only ${b!.stocks} of about ${inApp} stocks (the nightly price job has not run), so treat it as provisional.` : breadthNote },
      { id: "uv", label: "Unusual volume", value: `${unusual}`, sub: "RVOL 2x or more" },
      { id: "rs", label: "Beat Nifty 500 (20d)", value: withRs.length ? `${posRs}` : "—", sub: withRs.length ? `of ${withRs.length} · ${Math.round((posRs / withRs.length) * 100)}%` : "Nifty 500 not stored" },
      { id: "n", label: etfs ? "Shares and ETFs" : "Shares in session", value: rows.length.toLocaleString("en-IN"), sub: `${universe === "all" ? "every NSE share series" : "in this list"}${etfs ? "" : ", ETFs left out"}` },
    ]} />
  );
}

// Each sector's move is its official NSE index (user, 20 Nov 2026: "use only the official Nifty index for all"), not
// an average of its stocks; a sector with no NSE index says so. The up/down counts are the stocks' own, for context.
function SectorList({ title, rows, indices, active, onPick }: { title: string; rows: DailyRow[]; indices: Record<string, SectorIndex>; active: string; onPick: (s: string) => void }) {
  const sectors = useMemo(() => {
    const by = new Map<string, DailyRow[]>();
    rows.forEach((r) => { if (r.sector && r.change_pct != null) by.set(r.sector, [...(by.get(r.sector) ?? []), r]); });
    return [...by.entries()].map(([sector, list]) => ({
      sector, n: list.length, adv: list.filter((r) => (r.change_pct ?? 0) > 0).length, dec: list.filter((r) => (r.change_pct ?? 0) < 0).length,
      idx: indices[sector] ?? null, chg: indices[sector]?.change_pct ?? null, turnover: list.reduce((t, r) => t + (r.turnover_cr ?? 0), 0),
    })).sort((a, b) => (a.chg == null ? 1 : 0) - (b.chg == null ? 1 : 0) || (b.chg ?? 0) - (a.chg ?? 0));
  }, [rows, indices]);
  if (!sectors.length) return null;
  const max = Math.max(0.5, ...sectors.map((x) => Math.abs(x.chg ?? 0)));
  return (
    <Card title={title} right={<span className="mut" style={{ fontSize: 11.5 }}>Official NSE index</span>}>
      <div className="dl-note" style={{ marginTop: -6, marginBottom: 8 }}>Best first (* an index covering most of the sector). Click one to filter the tables.</div>
      {sectors.map((x) => (
        <button key={x.sector} className="dl-sector-row" aria-pressed={active === x.sector} onClick={() => onPick(x.sector)}
                title={`${x.sector}: ${x.idx ? `${x.idx.index}${x.idx.kind === "closest" ? " (covers most of the sector)" : ""}${x.idx.provisional ? ", live" : ""}` : "no NSE index for this sector"} · ${x.n} stocks, ${x.adv} up, ${x.dec} down, turnover ₹${Math.round(x.turnover).toLocaleString("en-IN")} cr`}>
          <span>{x.sector}{x.idx?.kind === "closest" ? "*" : ""}</span>
          {x.chg == null ? <span className="mut" style={{ gridColumn: "2 / 4", textAlign: "right", fontSize: 11.5 }}>no NSE index</span> : <>
            <span className="dl-bar neutral"><b style={{ width: `${(Math.abs(x.chg) / max) * 100}%`, background: x.chg < 0 ? "var(--dn-bar)" : undefined }} /></span>
            <span style={{ textAlign: "right", fontWeight: 600, color: signTone(x.chg) }}>{pct(x.chg)}</span></>}
        </button>))}
    </Card>
  );
}
