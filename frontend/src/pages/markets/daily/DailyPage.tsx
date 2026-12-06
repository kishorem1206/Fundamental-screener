// Daily Market Intelligence (Markets menu): a daily discovery layer. Market overview, sector heatmap,
// the daily movers (phase 1), and unusual volume, price-volume expansion, 52-week highs and lows and
// closing strength (phase 2), accumulation signs and delivery trends (phase 3), and a research shortlist
// that checks them against the other engines (phase 4), on the last completed session from NSE's bhavcopy. The session's whole table comes once;
// filters, sorting and ranking run here without reloads. Display only: it feeds no score.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../../../api";
import MoverTable, { pct, plain, signTone, type Col } from "./MoverTable";
import { C } from "./columns";
import { Accumulation, Closing, Delivery, Expansion, HighsLows, ResearchShortlist, SectorRotation, UnusualVolume } from "./sections";
import { openGlance } from "../../../shared/components/StockGlance";
import type { DailyRow, DailySession, Research, SectorIndex } from "./types";

const DIM = "var(--text-dim)", INK = "var(--text-secondary)", TEXT = "var(--text-primary)";
const UNIVERSES: [string, string][] = [["all", "All NSE"], ["nifty-50", "Nifty 50"], ["nifty-100", "Nifty 100"], ["nifty-200", "Nifty 200"], ["nifty-500", "Nifty 500"], ["watch", "Watchlist"]];
const MCAP = ["Large Cap", "Mid Cap", "Small Cap", "Micro Cap"];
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
  const [on, setOn] = useState<string | undefined>(undefined);
  const [data, setData] = useState<DailySession | null>(null);
  const [rows, setRows] = useState<DailyRow[]>([]);
  const [sessions, setSessions] = useState<string[]>([]);
  const [err, setErr] = useState("");
  const [f, setF] = useState<Filters>(START);
  const [tab, setTab] = useState("gainers");
  const [part, setPart] = useState("movers");
  const [research, setResearch] = useState<Research | null>(null);
  useEffect(() => { if ((part === "research" || part === "sectors") && !research) api.dailyResearch().then(setResearch).catch((e: unknown) => setErr(e instanceof Error ? e.message : "Could not load")); }, [part, research]);

  useEffect(() => { api.dailySessions().then((s) => setSessions(s.sessions)).catch(() => undefined); }, []);
  useEffect(() => {
    setData(null); setErr("");
    api.dailySession(on).then((d) => { setData(d); setRows(d.rows); }).catch((e: unknown) => setErr(e instanceof Error ? e.message : "Could not load"));
  }, [on]);
  // live: while today's session comes from NSE's minute feed, reload every minute (keeping the watch flags as set)
  useEffect(() => {
    if (on || !data?.provisional) return;
    const t = window.setInterval(() => {
      api.dailySession().then((d) => { setData(d); setRows((old) => { const w = new Map(old.map((r) => [r.symbol, r.watch])); return d.rows.map((r) => ({ ...r, watch: w.get(r.symbol) ?? r.watch })); }); })
        .catch(() => undefined);
    }, 60_000);
    return () => window.clearInterval(t);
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
  const field = { background: "var(--bg-input, var(--glass))", border: "1px solid var(--border-subtle)", color: TEXT };

  return (
    <div className="max-w-[1500px] mx-auto px-4 md:px-8 py-8 space-y-5 fade-in">
      <div className="card-rich p-6">
        <p className="eyebrow">Markets · Daily Market Intelligence</p>
        <h1 className="text-xl font-semibold mb-1" style={{ color: TEXT }}>What moved, and who took part</h1>
        <p className="text-sm max-w-4xl" style={{ color: INK }}>
          Each completed session from NSE's own bhavcopy: prices, volume, turnover and delivery for every share. A daily discovery layer: it ranks
          and points, and feeds no score. Click a stock for its readings on every page.</p>
        <div className="flex flex-wrap items-center gap-3 mt-3 text-xs" style={{ color: DIM }}>
          <span>Session <b style={{ color: TEXT }}>{day(data?.session)}</b>
            {data?.provisional
              ? <b style={{ color: "var(--accent-green)" }}> · live{data.market_open ? "" : " (market closed)"}, as of {data.live_as_of ? new Date(data.live_as_of).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : "—"} · provisional</b>
              : data?.session ? " · completed" : ""}</span>
          {sessions.length > 0 && (
            <select value={on ?? ""} onChange={(e) => setOn(e.target.value || undefined)} aria-label="Session" className="rounded-md px-2 py-1" style={field}>
              <option value="">Latest</option>
              {sessions.slice(0, 120).map((s) => <option key={s} value={s}>{day(s)}</option>)}
            </select>)}
          <span>{data?.sessions_stored ? `${data.sessions_stored} sessions stored from ${day(data.first_session)}` : ""}</span>
          <span>{data?.provisional
            ? "Today from NSE's minute feed, refreshed every minute: prices, volume and value so far; delivery figures come with NSE's evening file, which replaces this automatically."
            : "During market hours the page shows today live; after NSE's evening file it shows the completed session."}</span>
        </div>
      </div>

      {err && <div className="text-sm" style={{ color: "var(--accent-red)" }}>{err}</div>}
      {data && !data.session && <div className="card-rich p-6 text-sm" style={{ color: INK }}>{data.reason}</div>}
      {!data && !err && <Skeleton />}

      {data?.session && <>
        <div className="flex flex-wrap items-center gap-2">
          {UNIVERSES.map(([id, label]) => <button key={id} className="stage-pill" aria-pressed={f.universe === id} onClick={() => setF({ ...f, universe: id })}>{label}</button>)}
        </div>
        <Overview data={data} rows={f.etfs ? universe : universe.filter((r) => !r.etf)} universe={f.universe} etfs={f.etfs} />
        <SectorHeatmap rows={unsectored} indices={data.sector_indices ?? {}} active={f.sector} onPick={(s) => setF({ ...f, sector: f.sector === s ? "" : s })} />

        <div className="card-rich p-4 flex flex-wrap items-center gap-2 text-xs">
          <input value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Search symbol or company" className="rounded-md px-3 py-1.5 w-52" style={field} />
          <select value={f.sector} onChange={(e) => setF({ ...f, sector: e.target.value })} aria-label="Sector" className="rounded-md px-2 py-1.5" style={field}>
            <option value="">All sectors</option>{sectors.map((s) => <option key={s} value={s}>{s}</option>)}</select>
          <select value={f.mcap} onChange={(e) => setF({ ...f, mcap: e.target.value })} aria-label="Market cap" className="rounded-md px-2 py-1.5" style={field}>
            <option value="">All sizes</option>{MCAP.map((m) => <option key={m} value={m}>{m}</option>)}</select>
          <label className="flex items-center gap-1" style={{ color: DIM }}>Price ₹
            <input value={f.minPrice} onChange={(e) => setF({ ...f, minPrice: e.target.value })} placeholder="min" className="rounded-md px-2 py-1.5 w-16" style={field} />–
            <input value={f.maxPrice} onChange={(e) => setF({ ...f, maxPrice: e.target.value })} placeholder="max" className="rounded-md px-2 py-1.5 w-16" style={field} /></label>
          <label className="flex items-center gap-1" style={{ color: DIM }} title="Average traded value over the 20 sessions before. Illiquid stocks fall below it. 0 shows every stock.">
            Min avg turnover ₹ cr
            <input value={f.minTurnover} onChange={(e) => setF({ ...f, minTurnover: e.target.value })} className="rounded-md px-2 py-1.5 w-14" style={field} /></label>
          <button className="stage-pill" aria-pressed={f.minTurnover === "0"} onClick={() => setF({ ...f, minTurnover: f.minTurnover === "0" ? "1" : "0" })}>
            {f.minTurnover === "0" ? "Including illiquid" : "Excluding illiquid"}</button>
          <button className="stage-pill" aria-pressed={f.etfs} onClick={() => setF({ ...f, etfs: !f.etfs })} title="NSE's ETF list. ETF volume is market makers and fund flows">
            {f.etfs ? "Including ETFs" : "Shares only"}</button>
          <button className="underline ml-auto" style={{ color: DIM }} onClick={() => setF({ ...START, universe: f.universe })}>Reset</button>
          <span className="w-full" style={{ color: DIM }}>{filtered.length.toLocaleString("en-IN")} of {universe.length.toLocaleString("en-IN")} stocks after filters</span>
        </div>

        <div className="flex flex-wrap gap-1 p-1 rounded-xl w-fit" style={{ border: "1px solid var(--border-subtle)" }} role="tablist">
          {PARTS.map(([id, label]) => (
            <button key={id} role="tab" aria-selected={part === id} onClick={() => setPart(id)} className="px-3 py-1.5 rounded-lg text-xs font-semibold"
                    style={{ background: part === id ? "rgba(var(--accent-gold-rgb),0.16)" : "transparent", color: part === id ? "var(--accent-gold-bright)" : INK }}>{label}</button>))}
        </div>
        {part === "movers" && <>
          <div className="flex flex-wrap gap-2">
            {TABS.map((t) => <button key={t.id} className="stage-pill" aria-pressed={tab === t.id} onClick={() => setTab(t.id)}>{t.label}</button>)}
          </div>
          <MoverTable key={current.id} title={current.label} note={current.note} rows={filtered} cols={current.cols} rank={current.rank} desc={current.desc ?? true}
                      filter={current.filter} onWatch={watch} />
        </>}
        {part === "unusual" && <UnusualVolume rows={filtered} onWatch={watch} />}
        {part === "expansion" && <Expansion rows={filtered} onWatch={watch} />}
        {part === "highs" && <HighsLows rows={filtered} onWatch={watch} />}
        {part === "closing" && <Closing rows={filtered} onWatch={watch} />}
        {part === "accumulation" && <Accumulation rows={filtered} onWatch={watch} />}
        {part === "delivery" && <Delivery rows={filtered} onWatch={watch} />}
        {part === "sectors" && <SectorRotation rows={unsectored} indices={data.sector_indices ?? {}} research={research} onPick={(s) => { setF({ ...f, sector: s }); setPart("movers"); }} />}
        {part === "research" && <ResearchShortlist rows={filtered} research={research} onWatch={watch} onOpen={(r) => r.stock_id && openGlance(r.stock_id)} />}
        <p className="text-[11px]" style={{ color: DIM }}>{data.source}. Averages leave the session itself out and are adjusted for splits and bonuses. RVOL is
          blank where fewer than 15 of the 20 sessions before have a trade. Delivery is reported by NSE for each session; it is not evidence of institutional buying.</p>
      </>}
    </div>
  );
}

function Stat({ label, value, sub, tone, title }: { label: string; value: string; sub?: string; tone?: string; title?: string }) {
  return (
    <div className="card-rich p-3" title={title}>
      <div className="text-[10px] uppercase tracking-widest" style={{ color: DIM }}>{label}</div>
      <div className="text-lg font-semibold tabular-nums" style={{ color: tone ?? TEXT }}>{value}</div>
      {sub && <div className="text-[11px]" style={{ color: DIM }}>{sub}</div>}
    </div>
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
  const idx = (name: string) => {
    const m = data.indices[name];
    return m?.available ? <Stat label={name} value={pct(m.change_pct)} tone={signTone(m.change_pct)} sub={`${plain(m.close)}${m.provisional ? " · provisional" : ""} · 20d ${pct(m.ret20)}`} />
      : <Stat label={name} value="—" sub={m?.note ?? "not stored"} />;
  };
  const breadthNote = "From Market Structure's breadth (simple moving averages on adjusted closes)";
  return (
    <div className="grid gap-3 grid-cols-2 md:grid-cols-4 xl:grid-cols-8">
      {idx("Nifty 50")}{idx("Nifty 500")}
      <Stat label="Advance / decline" value={dec ? (adv / dec).toFixed(2) : "—"} sub={`${adv} up · ${dec} down · ${unch} unchanged`} tone={adv >= dec ? "var(--accent-green)" : "var(--accent-red)"} />
      <Stat label="52-week highs / lows" value={`${highs} / ${lows}`} sub="see Highs & lows" title="Market Structure's rule, on NSE's official session" />
      <Stat label="Above 20 / 50 / 200 DMA" value={b ? `${Math.round(b.above_20 ?? 0)}/${Math.round(b.above_50 ?? 0)}/${Math.round(b.above_200 ?? 0)}%` : "—"}
            sub={!b ? "not computed for this list" : partial ? `incomplete: ${b.stocks.toLocaleString("en-IN")} stocks read` : "simple averages"}
            tone={partial ? "var(--text-dim)" : undefined} title={partial ? `${breadthNote}. That day it read only ${b!.stocks} of about ${inApp} stocks (the nightly price job has not run), so treat it as provisional.` : breadthNote} />
      <Stat label="Unusual volume" value={`${unusual}`} sub="RVOL 2x or more" tone={unusual ? "var(--accent-gold-bright)" : undefined} />
      <Stat label="Beat Nifty 500 (20d)" value={withRs.length ? `${posRs}` : "—"} sub={withRs.length ? `of ${withRs.length} · ${Math.round((posRs / withRs.length) * 100)}%` : "Nifty 500 not stored"} />
      <Stat label={etfs ? "Shares and ETFs" : "Shares in session"} value={rows.length.toLocaleString("en-IN")}
            sub={`${universe === "all" ? "every NSE share series" : "in this list"}${etfs ? "" : ", ETFs left out"}`} />
    </div>
  );
}

// Each sector's move is its official NSE index (user, 20 Nov 2026: "use only the official Nifty index for all"), not
// an average of its stocks; a sector with no NSE index says so. The up/down counts are the stocks' own, for context.
function SectorHeatmap({ rows, indices, active, onPick }: { rows: DailyRow[]; indices: Record<string, SectorIndex>; active: string; onPick: (s: string) => void }) {
  const sectors = useMemo(() => {
    const by = new Map<string, DailyRow[]>();
    rows.forEach((r) => { if (r.sector && r.change_pct != null) by.set(r.sector, [...(by.get(r.sector) ?? []), r]); });
    return [...by.entries()].map(([sector, list]) => ({
      sector, n: list.length, adv: list.filter((r) => (r.change_pct ?? 0) > 0).length, dec: list.filter((r) => (r.change_pct ?? 0) < 0).length,
      idx: indices[sector] ?? null, chg: indices[sector]?.change_pct ?? null, turnover: list.reduce((s, r) => s + (r.turnover_cr ?? 0), 0),
    })).sort((a, b) => (a.chg == null ? 1 : 0) - (b.chg == null ? 1 : 0) || (b.chg ?? 0) - (a.chg ?? 0));
  }, [rows, indices]);
  if (!sectors.length) return null;
  const shade = (v: number) => {
    const a = Math.min(Math.abs(v) / 3, 1) * 0.55 + 0.08;
    return v >= 0 ? `rgba(var(--accent-green-rgb), ${a})` : `rgba(var(--accent-red-rgb), ${a})`;
  };
  return (
    <div className="card-rich p-4">
      <div className="flex items-baseline justify-between mb-3">
        <div className="text-sm font-semibold" style={{ color: TEXT }}>Sectors today</div>
        <div className="text-[11px]" style={{ color: DIM }}>Each sector's official NSE index, best first (* an index covering most of the sector). Counts are the sector's stocks up and down. Click one to filter the tables.</div>
      </div>
      <div className="grid gap-2 grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-7">
        {sectors.map((s) => (
          <button key={s.sector} onClick={() => onPick(s.sector)} className="rounded-lg p-2.5 text-left"
                  style={{ background: s.chg == null ? "var(--glass, transparent)" : shade(s.chg), border: `1px solid ${active === s.sector ? "var(--accent-gold-bright)" : "var(--border-subtle)"}` }}
                  title={`${s.sector}: ${s.idx ? `${s.idx.index}${s.idx.kind === "closest" ? " (covers most of the sector)" : ""}${s.idx.provisional ? ", live" : ""}` : "no NSE index for this sector"} · ${s.n} stocks, ${s.adv} up, ${s.dec} down, turnover ₹${Math.round(s.turnover).toLocaleString("en-IN")} cr`}>
            <div className="text-[11px] font-semibold truncate" style={{ color: TEXT }}>{s.sector}</div>
            <div className="text-sm font-bold tabular-nums" style={{ color: s.chg == null ? DIM : TEXT }}>{s.chg == null ? "no NSE index" : pct(s.chg)}</div>
            <div className="text-[10px] truncate" style={{ color: INK }}>{s.idx ? `${s.idx.index}${s.idx.kind === "closest" ? "*" : ""}` : ""}</div>
            <div className="text-[10px]" style={{ color: DIM }}>{s.adv}↑ {s.dec}↓ · {s.n}</div>
          </button>))}
      </div>
    </div>
  );
}

function Skeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Loading">
      <div className="grid gap-3 grid-cols-2 md:grid-cols-4 xl:grid-cols-8">{Array.from({ length: 8 }, (_, i) => <div key={i} className="card-rich h-[78px] animate-pulse" />)}</div>
      <div className="card-rich h-40 animate-pulse" />
      <div className="card-rich h-80 animate-pulse" />
    </div>
  );
}
