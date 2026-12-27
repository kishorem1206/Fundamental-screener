// The right-hand market panels (W9): watchlists, hotlists, the results calendar, news and notifications. Read from
// what the app already stores (NSE's daily file and today's live rows, the results calendar, company and market news,
// alert events); only the watchlists themselves are saved (per user).
import { useEffect, useMemo, useState } from "react";
import { alertEvents, deleteWatchlist, getCalendar, getHotlists, getNews, getQuotes, getQuotesMany, getWatchGroup, getWatchGroups, listWatchlists, markAlertsSeen, saveWatchlist,
  type AlertEvent, type HotItem, type Hotlists, type NewsItem, type Quote, type WatchGroups, type Watchlist } from "../chartApi";
import { SymbolSearch } from "../shell/SymbolSearch";
import { SidePanel } from "./SidePanel";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const FLAGS = ["", "red", "orange", "yellow", "green", "blue", "purple"];
const FLAG_COLOR: Record<string, string> = { red: "#ef4444", orange: "#fb923c", yellow: "#facc15", green: "#22c55e", blue: "#38bdf8", purple: "#a78bfa" };
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const tone = (v: number | null | undefined) => (v === null || v === undefined ? "var(--text-dim)" : v >= 0 ? "var(--up-t)" : "var(--dn-t)");

function Panel({ title, sub, label, onClose, pinned, children }: { title: string; sub?: string; label: string; onClose: () => void; pinned?: React.ReactNode; children: React.ReactNode }) {
  return (
    <SidePanel label={label} title={title} sub={sub} onClose={onClose} pinned={pinned}>
      {children}
    </SidePanel>
  );
}

export function WatchlistPanel({ symbol, onOpen, onClose }: { symbol: string; onOpen: (s: string) => void; onClose: () => void }) {
  // R8: "mine" (the user's own lists, editable) or a read-only group: the portfolio, all indices, or an index's members
  const [group, setGroup] = useState<string>(() => localStorage.getItem("chart.watch.group") ?? "mine");
  const [groups, setGroups] = useState<WatchGroups | null>(null);
  useEffect(() => { getWatchGroups().then(setGroups).catch(() => {}); }, []);
  useEffect(() => { localStorage.setItem("chart.watch.group", group); }, [group]);
  const [lists, setLists] = useState<Watchlist[]>([]);
  const [cur, setCur] = useState<number | null>(null);
  const [quotes, setQuotes] = useState<Record<string, Quote>>({});
  const [sort, setSort] = useState<{ k: "symbol" | "last" | "chg" | "chg_pct" | null; dir: 1 | -1 }>({ k: null, dir: 1 });
  const [err, setErr] = useState<string | null>(null);
  const load = () => listWatchlists().then((r) => {
    setLists(r.watchlists);
    setCur((c) => (c && r.watchlists.some((w) => w.id === c) ? c : r.watchlists[0]?.id ?? null));
  }).catch(() => {});
  useEffect(() => { load(); }, []);
  const list = lists.find((w) => w.id === cur) ?? null;
  const syms = useMemo(() => list?.items.map((x) => x.symbol) ?? [], [list]);
  useEffect(() => {
    if (!syms.length) { setQuotes({}); return; }
    const get = () => getQuotes(syms).then((r) => setQuotes(r.quotes)).catch(() => {});
    get();
    const t = window.setInterval(get, 60000);                 // the live feed writes today's row every minute
    return () => window.clearInterval(t);
  }, [syms]);
  const save = (w: Partial<Watchlist> & { name: string; items: Watchlist["items"] }) =>
    saveWatchlist({ id: w.id, name: w.name, items: w.items }).then((n) => { setErr(null); setCur(n.id); load(); }).catch((e: Error) => setErr(e.message));
  const create = () => { const name = window.prompt("Name of the new watchlist", `List ${lists.length + 1}`); if (name) save({ name, items: [] }); };
  const rename = () => { if (!list) return; const name = window.prompt("Rename the watchlist", list.name); if (name) save({ ...list, name }); };
  const add = (s: string) => { if (list && !list.items.some((x) => x.symbol === s)) save({ ...list, items: [...list.items, { symbol: s, flag: "" }] }); };
  const key = (s: string) => (s.startsWith("IDX:") ? s : s.replace(/^NSE:/, ""));
  const rows = useMemo(() => {
    const xs = list?.items.map((x) => ({ ...x, q: quotes[key(x.symbol)] })) ?? [];
    if (!sort.k) return xs;
    const k = sort.k;
    return [...xs].sort((a, b) => (k === "symbol" ? a.symbol.localeCompare(b.symbol) : ((a.q?.[k] ?? -1e18) as number) - ((b.q?.[k] ?? -1e18) as number)) * sort.dir);
  }, [list, quotes, sort]);
  const th = (k: typeof sort.k, label: string, right = false) => (
    <th className={`cursor-pointer ${right ? "text-right" : "text-left"}`} onClick={() => setSort((s) => ({ k, dir: s.k === k ? (-s.dir as 1 | -1) : 1 }))}>{label}{sort.k === k ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</th>
  );
  const groupPicker = (
    <select aria-label="Watchlist group" value={group} onChange={(e) => setGroup(e.target.value)} className="w-full mb-2 px-2 rounded" style={box}>
      <option value="mine">My lists</option>
      <option value="portfolio">My portfolio{groups ? ` (${groups.portfolio})` : ""} · read-only</option>
      <option value="indices">All NSE indices{groups ? ` (${groups.indices})` : ""}</option>
      {!!groups?.index_lists.length && <optgroup label="Index members">
        {groups.index_lists.map((g) => <option key={g.code} value={`index:${g.code}`}>{g.name} ({g.members})</option>)}
      </optgroup>}
    </select>
  );
  if (group !== "mine") {
    return (
      <Panel title="Watchlist" label="Watchlist" onClose={onClose} pinned={groupPicker}>
        <GroupList group={group} symbol={symbol} onOpen={onOpen} onSaved={() => { setGroup("mine"); load(); }} />
      </Panel>
    );
  }
  return (
    <Panel title="Watchlist" label="Watchlist" onClose={onClose} pinned={<>
      {groupPicker}
      <div className="flex gap-1 items-center">
        <select aria-label="Watchlist" value={cur ?? ""} onChange={(e) => setCur(Number(e.target.value))} className="flex-1 px-1 py-0.5 rounded" style={box}>
          {!lists.length && <option value="">No lists yet</option>}
          {lists.map((w) => <option key={w.id} value={w.id}>{w.name} ({w.items.length})</option>)}
        </select>
        <button className="stage-pill px-2" onClick={create} title="New watchlist">New</button>
        {list && <button className="stage-pill px-2" onClick={rename}>Rename</button>}
        {list && <button className="stage-pill px-2" style={{ color: "var(--accent-red)" }} onClick={() => { if (window.confirm(`Delete “${list.name}”?`)) deleteWatchlist(list.id).then(load); }}>Delete</button>}
      </div>
      {list && (
        <div className="flex gap-1 mt-2">
          <SymbolSearch value="" onPick={add} placeholder="Add a symbol" className="flex-1" />
          <button className="stage-pill px-2" onClick={() => add(symbol)} title="Add the chart's symbol">+ {symbol.replace(/^IDX:/, "")}</button>
        </div>
      )}
      </>}>
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {list && (
        <table className="w-full" aria-label="Watchlist rows">
          <thead><tr style={{ color: "var(--text-dim)" }}><th><span className="sr-only">Flag</span></th>{th("symbol", "Symbol")}{th("last", "Last", true)}{th("chg", "Chg", true)}{th("chg_pct", "Chg%", true)}<th /></tr></thead>
          <tbody>
            {rows.map((x) => (
              <tr key={x.symbol} aria-current={x.symbol === symbol || undefined} style={row}>
                <td><button aria-label={`Flag ${x.symbol}`} title="Flag colour" onClick={() => save({ ...list, items: list.items.map((y) => (y.symbol === x.symbol ? { ...y, flag: FLAGS[(FLAGS.indexOf(y.flag) + 1) % FLAGS.length] } : y)) })}
                            className="w-2.5 h-2.5 rounded-sm inline-block" style={{ background: FLAG_COLOR[x.flag] ?? "transparent", border: "1px solid var(--border-subtle)" }} /></td>
                <td><button className="py-0.5 text-left" onClick={() => onOpen(x.symbol)}>{x.symbol.replace(/^IDX:/, "")}</button></td>
                <td className="text-right tabular-nums">{x.q ? x.q.last.toLocaleString("en-IN") : "—"}</td>
                <td className="text-right tabular-nums" style={{ color: tone(x.q?.chg) }}>{x.q?.chg ?? "—"}</td>
                <td className="text-right tabular-nums" style={{ color: tone(x.q?.chg_pct) }}>{pct(x.q?.chg_pct)}</td>
                <td className="text-right"><button aria-label={`Remove ${x.symbol}`} style={{ color: "var(--text-dim)" }} onClick={() => save({ ...list, items: list.items.filter((y) => y.symbol !== x.symbol) })}>✕</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="mt-2" style={{ color: "var(--text-dim)" }}>Prices from NSE's daily file and, while NSE is open, the live feed (refreshed every minute). The Stage page keeps its own list.</p>
    </Panel>
  );
}

/** A read-only group: filter, sort, click to open in the active chart; "Save as my list" copies it. */
function GroupList({ group, symbol, onOpen, onSaved }: { group: string; symbol: string; onOpen: (s: string) => void; onSaved: () => void }) {
  const [data, setData] = useState<{ name: string | null; items: string[]; note: string } | null>(null);
  const [quotes, setQuotes] = useState<Record<string, Quote>>({});
  const [filter, setFilter] = useState("");
  const [sort, setSort] = useState<{ k: "symbol" | "last" | "chg_pct" | null; dir: 1 | -1 }>({ k: null, dir: 1 });
  useEffect(() => {
    setData(null); setQuotes({}); setFilter(""); setSort({ k: null, dir: 1 });     // a new group starts unfiltered
    const [kind, code] = group.startsWith("index:") ? ["index", group.slice(6)] : [group, undefined];
    getWatchGroup(kind, code).then(setData).catch(() => setData({ name: null, items: [], note: "Could not read this group." }));
  }, [group]);
  useEffect(() => {
    if (!data?.items.length) return;
    const get = () => getQuotesMany(data.items).then((r) => setQuotes(r.quotes)).catch(() => {});
    get();
    const t = window.setInterval(get, 60000);
    return () => window.clearInterval(t);
  }, [data]);
  const key = (s: string) => (s.startsWith("IDX:") ? s : s.replace(/^NSE:/, ""));
  const rows = useMemo(() => {
    const f = filter.trim().toUpperCase();
    const xs = (data?.items ?? []).filter((s) => !f || s.toUpperCase().includes(f)).map((s) => ({ symbol: s, q: quotes[key(s)] }));
    if (!sort.k) return xs;
    const k = sort.k;
    return [...xs].sort((a, b) => (k === "symbol" ? a.symbol.localeCompare(b.symbol) : ((a.q?.[k] ?? -1e18) as number) - ((b.q?.[k] ?? -1e18) as number)) * sort.dir);
  }, [data, quotes, filter, sort]);
  const th = (k: typeof sort.k, label: string, right = false) => (
    <th className={`cursor-pointer ${right ? "text-right" : "text-left"}`} onClick={() => setSort((s) => ({ k, dir: s.k === k ? (-s.dir as 1 | -1) : 1 }))}>{label}{sort.k === k ? (sort.dir > 0 ? " ▲" : " ▼") : ""}</th>
  );
  const copy = () => {
    if (!data?.items.length) return;
    const name = window.prompt("Save as a list of your own, named", data.name ?? "List");
    if (!name) return;
    if (data.items.length > 500) window.alert(`A list holds up to 500 symbols: the first 500 of ${data.items.length} are kept.`);
    saveWatchlist({ name, items: data.items.slice(0, 500).map((s) => ({ symbol: s, flag: "" })) }).then(onSaved).catch(() => {});
  };
  if (!data) return <p style={{ color: "var(--text-dim)" }}>Reading the group…</p>;
  return (
    <>
      <div className="flex gap-1 mb-2">
        <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={`Filter ${data.items.length} symbols`} aria-label="Filter symbols" className="flex-1 px-1 py-0.5 rounded" style={box} />
        <button className="stage-pill px-2" onClick={copy} title="Copy into a list of your own (up to 500)">Save as my list</button>
      </div>
      {!data.items.length ? <p style={{ color: "var(--text-dim)" }}>Nothing in this group.</p> : (
        <table className="w-full" aria-label="Group rows">
          <thead><tr style={{ color: "var(--text-dim)" }}>{th("symbol", "Symbol")}{th("last", "Last", true)}{th("chg_pct", "Chg%", true)}</tr></thead>
          <tbody>{rows.map((x) => (
            <tr key={x.symbol} aria-current={x.symbol === symbol || `NSE:${x.symbol}` === symbol || undefined} style={row}>
              <td><button className="py-0.5 text-left" onClick={() => onOpen(x.symbol)} title={x.q?.date ? `Close of ${x.q.date}` : undefined}>{x.symbol.replace(/^IDX:/, "")}</button></td>
              <td className="text-right tabular-nums" title={x.q?.date ? `As of ${x.q.date}` : undefined}>{x.q ? x.q.last.toLocaleString("en-IN") : "—"}</td>
              <td className="text-right tabular-nums" style={{ color: tone(x.q?.chg_pct) }}>{pct(x.q?.chg_pct)}</td>
            </tr>))}</tbody>
        </table>
      )}
      <p className="mt-2" style={{ color: "var(--text-dim)" }}>{data.note} Click a symbol to open it in the active chart. Prices: NSE's daily file and, while NSE is open, the live feed.</p>
    </>
  );
}

export function HotlistsPanel({ onOpen, onClose }: { onOpen: (s: string) => void; onClose: () => void }) {
  const [h, setH] = useState<Hotlists | null>(null);
  const [tab, setTab] = useState<"gainers" | "losers" | "active" | "highs" | "lows">("gainers");
  useEffect(() => { getHotlists().then(setH).catch(() => {}); }, []);
  const items: HotItem[] = h ? h[tab] ?? [] : [];
  const T = { gainers: "Gainers", losers: "Losers", active: "Most active", highs: "52-week highs", lows: "52-week lows" } as const;
  return (
    <Panel title="Hotlists" sub={h?.date ? `${T[tab]} · session of ${h.date} · every NSE stock` : undefined} label="Hotlists" onClose={onClose} pinned={
      <div className="flex flex-wrap gap-1" role="tablist" aria-label="Ranking">
        {(Object.keys(T) as (keyof typeof T)[]).map((k) => <button key={k} role="tab" aria-selected={tab === k} className="stage-pill px-2" onClick={() => setTab(k)}>{T[k]}</button>)}
      </div>}>
      <table className="w-full"><thead><tr><th>#</th><th>Stock</th><th className="text-right">Last</th><th className="text-right">Change</th><th className="text-right">Traded</th></tr></thead><tbody>
        {items.map((x, i) => (
          <tr key={x.symbol} style={row}>
            <td style={{ color: "var(--text-dim)" }}>{i + 1}</td>
            <td><button className="py-0.5" onClick={() => onOpen(x.symbol)}>{x.symbol}</button></td>
            <td className="text-right tabular-nums">{x.last.toLocaleString("en-IN")}</td>
            <td className="text-right tabular-nums" style={{ color: tone(x.chg_pct) }}>{pct(x.chg_pct)}</td>
            <td className="text-right tabular-nums" style={{ color: "var(--text-dim)" }}>₹{x.value_cr.toLocaleString("en-IN")} Cr</td>
          </tr>
        ))}
      </tbody></table>
      {h && !items.length && <p style={{ color: "var(--text-dim)" }}>None on this day.</p>}
      {h?.note && <p className="mt-2" style={{ color: "var(--text-dim)" }}>{h.note}</p>}
    </Panel>
  );
}

export function CalendarPanel({ symbol, onOpen, onClose }: { symbol: string; onOpen: (s: string) => void; onClose: () => void }) {
  const [c, setC] = useState<Awaited<ReturnType<typeof getCalendar>> | null>(null);
  useEffect(() => { getCalendar(symbol).then(setC).catch(() => {}); }, [symbol]);
  const byDay = useMemo(() => {
    const m = new Map<string, typeof c extends null ? never : NonNullable<typeof c>["results"]>();
    for (const r of c?.results ?? []) m.set(r.date, [...(m.get(r.date) ?? []), r]);
    return [...m.entries()];
  }, [c]);
  return (
    <Panel title="Calendar" label="Calendar" onClose={onClose}>
      <p className="mb-2">{symbol.replace(/^IDX:/, "")}: {c?.next_for_symbol ? `next results ${c.next_for_symbol.date} (${c.next_for_symbol.purpose})` : "no results date announced"}</p>
      <p className="eyebrow mb-1">Results, next two weeks</p>
      {byDay.map(([d, rs]) => (
        <div key={d} className="mb-1.5">
          <p style={{ fontWeight: 600, color: d === c?.today ? "var(--sel-fg)" : undefined }}>{d}{d === c?.today ? " · today" : ""} · {rs.length}</p>
          <p className="flex flex-wrap gap-1">{rs.slice(0, 60).map((r) => <button key={r.symbol} className="tag" onClick={() => onOpen(r.symbol)} title={r.purpose}>{r.symbol}</button>)}</p>
        </div>
      ))}
      {c && !byDay.length && <p style={{ color: "var(--text-dim)" }}>No results dates in the next two weeks.</p>}
      {c && <p className="mt-2" style={{ color: "var(--text-dim)" }}>Economic calendar: {c.economic_note}</p>}
    </Panel>
  );
}

function NewsList({ items }: { items: NewsItem[] }) {
  return <>{items.map((n, i) => (
    <div key={i} className="py-1" style={row}>
      {n.url ? <a href={n.url} target="_blank" rel="noreferrer noopener" className="hover:underline font-medium">{n.headline}</a> : <p className="font-medium">{n.headline}</p>}
      <p style={{ color: "var(--text-dim)" }}>{n.published_at?.slice(0, 16).replace("T", " ")} · {n.source}</p>
    </div>
  ))}</>;
}

export function NewsPanel({ symbol, onClose }: { symbol: string; onClose: () => void }) {
  const [n, setN] = useState<{ company: NewsItem[]; market: NewsItem[] } | null>(null);
  useEffect(() => { getNews(symbol).then(setN).catch(() => {}); }, [symbol]);
  return (
    <Panel title="News" label="News" onClose={onClose}>
      <p className="eyebrow mb-1">{symbol.replace(/^IDX:/, "")}</p>
      {n && !n.company.length && <p style={{ color: "var(--text-dim)" }}>No stored news for this stock.</p>}
      <NewsList items={n?.company ?? []} />
      <p className="eyebrow mt-3 mb-1">Market</p>
      <NewsList items={n?.market ?? []} />
    </Panel>
  );
}

export function NotificationsPanel({ onClose }: { onClose: () => void }) {
  const [ev, setEv] = useState<AlertEvent[]>([]);
  useEffect(() => { alertEvents(0).then((r) => setEv(r.events)).catch(() => {}); markAlertsSeen().catch(() => {}); }, []);
  return (
    <Panel title="Notifications" label="Notifications" onClose={onClose}>
      {!ev.length && <p style={{ color: "var(--text-dim)" }}>No alerts have fired yet.</p>}
      {ev.map((e) => (
        <div key={e.id} className={`py-2 note${e.seen ? "" : " unread"}`} style={row}>
          <p style={{ color: "var(--text-dim)" }}>{!e.seen && <b className="new">New</b>}{e.fired_at.slice(0, 16).replace("T", " ")} UTC</p>
          <p>{e.text}</p>
        </div>
      ))}
    </Panel>
  );
}
