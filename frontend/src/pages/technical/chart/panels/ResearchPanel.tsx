// The Research drawer beside the chart (R1, R2; docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md), in the
// Daylight layout of phase 13 (8 Dec 2026; mockup 19): a 600px drawer over a dimmed page (or docked in the right
// column), the stock's badge and name, dock and close, then the tabs.
//   Snapshot (R1) · Business, Quality, Financials, Events (R2) · History (R12)
// Each tab opens with a few summary tiles, then one visual, then the detail it had before. Opening the drawer never
// starts a deep-report build (read-only research context). Display only: the backend
// (app/technical/chart/research.py) reads stored data; the tiles below only rearrange it.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { getScreenX } from "../chartApi";
import { req } from "../../../../api/client";
import { StockGlance } from "../../../../shared/components/StockGlance";
import { RangeBar } from "../../../../shared/components/metrics/RangeBar";
import { ResearchPanel as ResearchCards } from "../../../full-analysis/research/ResearchCards";
import { LABELS, PartsTable } from "../../../combined-score/CombinedScore";
import type { FrameworkStockDetail, Part } from "../../../combined-score/types";
import { FinancialsScreen } from "../screens/FundamentalScreens";
import { api } from "../../../../api";
import { IndustryStats } from "../../../../shared/components/metrics/IndustryStats";
import { ValuationExtras } from "../../../../shared/components/metrics/ValuationExtras";
import { CapitalQuality } from "../../../../shared/components/metrics/CapitalQuality";
import { ResultsMoves } from "../../../../shared/components/metrics/ResultsMoves";
import { ResultsOdds } from "../../../../shared/components/metrics/ResultsOdds";
import { YourRatios } from "../../../../shared/components/metrics/YourRatios";
import { FactorStrip } from "../../../../shared/components/metrics/FactorStrip";
import { stageRuns } from "../screens/derive";
import { signed, tone, ticks, useWidth } from "../screens/kit";
import "../screens/views.css";

interface Tile { key: string; label: string; value: number | null; unit: string; source: string; as_of: string | null }
export interface Snapshot {
  symbol: string; name: string | null; is_stock: boolean; last: number | null; last_date: string | null;
  tiles: Tile[];
  range_52w: { low: number; high: number; last: number; from_high_pct: number; days: number; source: string } | null;
  vs_nifty: { period: string; stock: number | null; index: number | null; relative_pts: number | null }[];
  now: {
    next_results: { date: string; purpose: string; days: number } | null;
    corporate_actions: { ex_date: string; purpose: string; type: string; upcoming: boolean }[];
    filings_7d: { title: string; type: string; date: string | null; url: string | null }[];
    sebi_orders_1y: { date: string; title: string; url: string; role: string }[];
    sources: string;
  } | null;
}

const TABS = [{ id: "snapshot", label: "Snapshot" }, { id: "business", label: "Business" }, { id: "quality", label: "Quality" },
  { id: "financials", label: "Financials" }, { id: "history", label: "History" }, { id: "events", label: "Events" }] as const;
type TabId = (typeof TABS)[number]["id"];
const DOCK_KEY = "chart.research.docked.v2";     // beside the chart unless it is opened as a drawer over the page
const tops = new Map<string, number>();            // where each section was left, stock by stock
const inr = (v: number, d = 2) => v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
export const tileText = (t: Tile) => (t.value == null ? "—" : t.unit === "₹ Cr" ? `₹${inr(t.value, 0)} Cr` : t.unit === "%" ? `${inr(t.value, 1)}%` : `${inr(t.value)}${t.unit}`);

export const RESEARCH_TABS = TABS;
export function ResearchPanel({ symbol, onClose, initialTab = "snapshot" }: { symbol: string; onClose: () => void; initialTab?: string }) {
  const [tab, setTab] = useState<TabId>(() => (TABS.some((t) => t.id === initialTab) ? initialTab as TabId : "snapshot"));
  useEffect(() => { if (TABS.some((t) => t.id === initialTab)) setTab(initialTab as TabId); }, [initialTab]);
  const [docked, setDocked] = useState(() => localStorage.getItem(DOCK_KEY) !== "0");
  useEffect(() => { localStorage.setItem(DOCK_KEY, docked ? "1" : "0"); }, [docked]);
  const [data, setData] = useState<Snapshot | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null); setErr(null);
    getScreenX<Snapshot>("research", symbol).then((d) => live && setData(d)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [symbol]);
  useEffect(() => {
    if (docked) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [docked, onClose]);
  const short = symbol.replace(/^NSE:/, "");
  const body = useRef<HTMLDivElement>(null), at = `${symbol}|${tab}`;
  useLayoutEffect(() => {
    const el = body.current;
    if (!el || !data) return;
    const top = tops.get(at) ?? 0;
    el.scrollTop = top;
    if (!top) return;
    const grow = new ResizeObserver(() => { if (el.scrollTop < top) el.scrollTop = top; if (el.scrollTop >= top - 1) grow.disconnect(); });      // a section that is still being read grows into its place
    for (const x of el.children) grow.observe(x);
    const stop = window.setTimeout(() => grow.disconnect(), 4000);
    return () => { grow.disconnect(); window.clearTimeout(stop); };
  }, [at, data]);

  const drawer = (
    <aside className={`cv-drawer${docked ? " docked" : ""}`} aria-label="Research" role={docked ? undefined : "dialog"}>
      <div className="top">
        <span className="badge" aria-hidden>{(data?.name ?? short).slice(0, 1)}</span>
        <div style={{ minWidth: 0, flex: 1 }}><div className="mut" style={{ fontSize: 11 }}>Research</div>
          <div style={{ fontWeight: 600, fontSize: 16, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{data?.name ?? short}</div></div>
        <button className="dl-ic" onClick={() => setDocked(!docked)} aria-label={docked ? "Open as a drawer" : "Dock in the right column"} title={docked ? "Open as a drawer over the page" : "Dock in the right column"}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>{docked ? <path d="M20 12H5M11 6l-6 6 6 6M3 4v16" /> : <path d="M4 12h15M13 6l6 6-6 6M21 4v16" />}</svg></button>
        <button className="dl-ic" onClick={onClose} aria-label="Close">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg></button>
      </div>
      <div className="tabs" role="tablist" aria-label="Research sections">
        {TABS.filter((t) => t.id === "snapshot" || data?.is_stock !== false).map((t) => <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)}>{t.label}</button>)}
      </div>
      <div className="body" ref={body} onScroll={(e) => { if (data) tops.set(at, e.currentTarget.scrollTop); }}>
        {err && <p className="mut">{err}</p>}
        {!data && !err && <p className="mut">Reading the stored research…</p>}
        {data && tab === "snapshot" && <SnapshotTab d={data} />}
        {data?.is_stock && tab === "business" && <BusinessDetail d={data} />}
        {data?.is_stock && tab === "quality" && <QualityDetail stockId={data.symbol} />}
        {data?.is_stock && tab === "financials" && <>
          <Section title="Your ratios"><YourRatios stockId={data.symbol} years={6} /></Section>
          <FinancialsScreen symbol={data.symbol} embedded />
        </>}
        {data?.is_stock && tab === "events" && <EventsTab d={data} />}
        {data?.is_stock && tab === "history" && <HistoryView stockId={data.symbol} />}
      </div>
    </aside>
  );
  if (docked) return drawer;
  return createPortal(<div className="dl daylight-portal" style={{ position: "static" }}><div className="cv-drawer-dim" onClick={onClose} aria-hidden />{drawer}</div>, document.body);
}

export function Section({ title, children, note }: { title: string; children: ReactNode; note?: string }) {
  return (
    <section style={{ marginBottom: 16 }}>
      <h4>{title}</h4>
      {children}
      {note && <p className="mut" style={{ fontSize: 11, marginTop: 6, lineHeight: 1.5, whiteSpace: "normal" }}>{note}</p>}
    </section>
  );
}
export const Tiles = ({ items }: { items: { k: string; v: ReactNode; cls?: string; title?: string }[] }) => (
  <div className="cv-tiles">{items.map((t) => <div key={t.k} className="cv-tile" title={t.title}><div className="k">{t.k}</div><div className={`v ${t.cls ?? ""}`}>{t.v}</div></div>)}</div>
);

function SnapshotTab({ d }: { d: Snapshot }) {
  const r = d.range_52w;
  const most = Math.max(1, ...d.vs_nifty.map((p) => Math.abs(p.relative_pts ?? 0)));
  return (
    <>
      <p style={{ fontSize: 22, fontWeight: 600, margin: "6px 0 12px" }}>{d.last != null ? `₹${inr(d.last)}` : "—"} <span className="mut" style={{ fontSize: 11.5 }}>close {d.last_date ?? ""}</span></p>
      {d.is_stock && !!d.tiles.length && <Tiles items={d.tiles.map((t) => ({ k: t.label, v: tileText(t), title: `${t.source}${t.as_of ? ` · as of ${t.as_of}` : ""}` }))} />}
      {r && (
        <Section title={`52-week range · ${signed(r.from_high_pct)} from the high`} note={r.source}>
          <RangeBar lo={r.low} hi={r.high} value={r.last} width={520} loLabel={inr(r.low)} hiLabel={inr(r.high)} title={`Last ${inr(r.last)}`} />
        </Section>
      )}
      <Section title="Against the Nifty 50" note="Price returns from NSE closes; relative = the stock's return minus the index's, in percentage points.">
        <table><thead><tr><th>Period</th><th className="n">Stock</th><th className="n">Nifty 50</th><th style={{ width: "34%" }}><span className="sr-only">Side by side</span></th><th className="n">Relative</th></tr></thead>
          <tbody>{d.vs_nifty.map((p) => { const v = p.relative_pts ?? 0; return (
            <tr key={p.period}><td>{p.period}</td><td className={`n ${tone(p.stock)}`}>{signed(p.stock)}</td><td className={`n ${tone(p.index)}`}>{signed(p.index)}</td>
              <td><span style={{ display: "flex", justifyContent: v < 0 ? "flex-end" : "flex-start", width: "50%", marginLeft: v < 0 ? 0 : "50%" }}>
                <span style={{ width: `${(Math.abs(v) / most) * 100}%`, height: 8, borderRadius: 4, background: v < 0 ? "var(--dn-bar)" : "var(--up)" }} /></span></td>
              <td className={`n ${tone(p.relative_pts)}`} style={{ fontWeight: 600 }}>{signed(p.relative_pts, 1, " pts")}</td></tr>); })}</tbody></table>
      </Section>
      {d.now && <NowBox now={d.now} />}
      {d.is_stock && <Section title="Factor context"><FactorStrip stockId={d.symbol} /></Section>}
      {d.is_stock && <section style={{ marginBottom: 16 }}><StockGlance stockId={d.symbol} narrow /></section>}
    </>
  );
}

export function NowBox({ now }: { now: NonNullable<Snapshot["now"]> }) {
  const items: ReactNode[] = [];
  if (now.next_results) items.push(<li key="r">Results on <b>{now.next_results.date}</b> ({now.next_results.days === 0 ? "today" : `in ${now.next_results.days} day${now.next_results.days === 1 ? "" : "s"}`}) · {now.next_results.purpose}</li>);
  now.corporate_actions.forEach((a) => items.push(<li key={`a${a.ex_date}${a.purpose}`}>{a.upcoming ? "Ex-date" : "Went ex"} <b>{a.ex_date}</b> · {a.purpose}</li>));
  now.filings_7d.forEach((f, i) => items.push(<li key={`f${i}`}>Filed {f.date} · {f.url ? <a href={f.url} target="_blank" rel="noreferrer noopener">{f.title}</a> : f.title}</li>));
  now.sebi_orders_1y.forEach((o) => items.push(<li key={o.url} className="dl-dn">SEBI order {o.date} ({o.role.toLowerCase()}) · <a href={o.url} target="_blank" rel="noreferrer noopener">{o.title}</a></li>));
  return (
    <Section title="Worth knowing now" note={now.sources}>
      {items.length ? <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 6, fontSize: 12.5, whiteSpace: "normal" }}>{items}</ul>
        : <p className="mut">No results date, corporate action, filing in the last 7 days or SEBI order on record right now.</p>}
    </Section>
  );
}

// ── Business ───────────────────────────────────────────────────────────────────────────────────────────────────────
export function BusinessDetail({ d }: { d: Snapshot }) {
  const pick = (k: string) => d.tiles.find((t) => t.key === k);
  const tiles = ["market_cap", "roce", "roe", "promoter", "dy", "pe"].map(pick).filter((t): t is Tile => !!t);
  return (
    <>
      <Tiles items={tiles.map((t) => ({ k: t.label, v: tileText(t), title: `${t.source}${t.as_of ? ` · as of ${t.as_of}` : ""}` }))} />
      <Section title="Moat and margins"><CapitalQuality stockId={d.symbol} parts={["moat", "margin"]} /></Section>
      <ResearchCards stockId={d.symbol} kind="business" variant="panel" readOnly />
    </>
  );
}

// ── Quality: the framework's own parts, as the Combined Score page shows them, then the fair values ───────────────
export function useFramework(stockId: string) {
  const [fw, setFw] = useState<FrameworkStockDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setFw(null); setErr(null);
    api.getFrameworkStock(stockId.split(":").pop() || stockId).then((d) => live && setFw(d)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  return { fw, err };
}
/** One bar per part (score 0–100, its weight beside it): the quality visual. */
export function PartBars({ title, total, parts }: { title: string; total: number | null; parts: Record<string, Part> }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 600, fontSize: 12.5, marginBottom: 6 }}><span>{title}</span><span>{total == null ? "—" : total.toFixed(1)}</span></div>
      {Object.entries(parts).map(([k, p]) => (
        <div key={k} style={{ display: "grid", gridTemplateColumns: "minmax(0, 150px) 1fr 40px 36px", gap: "0 8px", alignItems: "center", fontSize: 12, minHeight: 24 }} className={p.score == null ? "cv-part-none" : undefined} title={p.reason ?? p.note ?? undefined}>
          <span className="mut" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{LABELS[k] ?? k}</span>
          <span className="dl-bar" style={{ height: 7 }}><b style={{ width: `${Math.max(0, Math.min(100, p.score ?? 0))}%`, background: p.score == null ? "var(--track)" : "var(--blue)" }} /></span>
          <span style={{ textAlign: "right", fontWeight: 600 }}>{p.score == null ? "—" : p.score.toFixed(0)}</span>
          <span className="mut" style={{ textAlign: "right" }}>{p.weight !== undefined ? `${Math.round(p.weight * 100)}%` : ""}</span>
          {p.score == null && <span className="mut why">Not measured{p.reason ?? p.note ? `: ${p.reason ?? p.note}` : ""}</span>}
        </div>))}
    </div>
  );
}
export function QualityDetail({ stockId, noTiles = false }: { stockId: string; noTiles?: boolean }) {
  const { fw, err } = useFramework(stockId);
  const d = fw?.detail;
  return (
    <>
      {!noTiles && fw && <Tiles items={[{ k: "Quality", v: fw.quality?.toFixed(1) ?? "—" }, { k: "Fundamental", v: fw.fundamental?.toFixed(1) ?? "—" }, { k: "Business quality", v: fw.business_quality?.toFixed(1) ?? "—" },
        { k: "Valuation", v: fw.valuation?.toFixed(1) ?? "—" }, { k: "Valuation view", v: fw.valuation_view ?? "—" }, { k: "Classification", v: fw.classification ?? "—" }]} />}
      {!noTiles && d && <Section title="Quality, part by part" note="Each part's score (0–100) and weight in its pillar, as stored by the Combined Score page.">
        {d.fundamental && <PartBars title="Fundamental" total={d.fundamental.score} parts={d.fundamental.components} />}
        {d.business_quality && <PartBars title="Business quality" total={d.business_quality.score} parts={d.business_quality.components} />}
      </Section>}
      <Section title="Against the whole industry"><IndustryStats stockId={stockId} compact /></Section>
      <Section title="Valuation views"><ValuationExtras stockId={stockId} narrow /></Section>
      <Section title="Capital and cash"><CapitalQuality stockId={stockId} parts={["roiic", "capex", "gap"]} /></Section>
      <Section title="Framework scores, part by part" note="Each part's weight, score and the figures behind it, as stored by the Combined Score page. Display only.">
        {err && <p className="mut">{err}</p>}
        {!fw && !err && <p className="mut">Reading the stored scores…</p>}
        {d && <div style={{ display: "grid", gap: 12 }}>
          {d.fundamental && <PartsTable title="Fundamental" total={d.fundamental.score} parts={d.fundamental.components} />}
          {d.business_quality && <PartsTable title="Business quality" total={d.business_quality.score} parts={d.business_quality.components} />}
          {d.valuation && <PartsTable title={`Valuation${d.valuation.view ? ` · ${d.valuation.view.toLowerCase()}` : ""}`} total={d.valuation.score} parts={d.valuation.components} />}
        </div>}
      </Section>
      <ResearchCards stockId={stockId} kind="quality" variant="panel" readOnly />
    </>
  );
}

// ── Events: what is coming and what was filed or reported ──────────────────────────────────────────────────────────
type Filing = { title: string; kind: string; category: string; date: string | null; period: string | null; url: string | null };
type NewsItem = { headline: string; url: string | null; published_at: string | null; source: string | null };
function EventsTab({ d }: { d: Snapshot }) {
  const [filings, setFilings] = useState<Filing[] | null>(null);
  const [news, setNews] = useState<NewsItem[] | null>(null);
  useEffect(() => {
    let live = true;
    setFilings(null); setNews(null);
    getScreenX<{ items: Filing[] }>("filings", d.symbol).then((x) => live && setFilings(x.items.slice(0, 15))).catch(() => live && setFilings([]));
    getScreenX<{ company: NewsItem[] }>("news", d.symbol).then((x) => live && setNews(x.company.slice(0, 12))).catch(() => live && setNews([]));
    return () => { live = false; };
  }, [d.symbol]);
  const link = (title: string, url: string | null) => (url ? <a href={url} target="_blank" rel="noreferrer noopener">{title}</a> : title);
  const now = d.now;
  const events = [...(filings ?? []).map((f) => ({ t: f.date, k: "filing" })), ...(news ?? []).map((n) => ({ t: n.published_at?.slice(0, 10) ?? null, k: "news" }))].filter((e) => e.t) as { t: string; k: string }[];
  return (
    <>
      <Tiles items={[{ k: "Next results", v: now?.next_results ? now.next_results.date : "not announced" }, { k: "Corporate actions", v: String(now?.corporate_actions.length ?? 0) },
        { k: "Filed in 7 days", v: String(now?.filings_7d.length ?? 0) }]} />
      {events.length > 1 && <Section title="Filings and news over time"><EventStrip events={events} /></Section>}
      {now && <NowBox now={now} />}
      <Section title="Results days"><ResultsMoves stockId={d.symbol} /></Section>
      <Section title="Results-day odds"><ResultsOdds stockId={d.symbol} /></Section>
      <Section title="Latest filings" note="Filings the app has read from NSE and company sources; links open the original.">
        {filings === null ? <p className="mut">Reading…</p> : !filings.length ? <p className="mut">None on record.</p> :
          <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 6, fontSize: 12, whiteSpace: "normal" }}>{filings.map((f, i) => (
            <li key={i}><span className="mut">{f.date ?? "—"}</span> · {link(f.title, f.url)}{f.period ? <span className="mut"> · {f.period}</span> : null}</li>))}</ul>}
      </Section>
      <Section title="In the news" note="Headlines the app has stored for this company, newest first.">
        {news === null ? <p className="mut">Reading…</p> : !news.length ? <p className="mut">No stored headlines.</p> :
          <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 6, fontSize: 12, whiteSpace: "normal" }}>{news.map((n, i) => (
            <li key={i}>{link(n.headline, n.url)} <span className="mut">· {n.source ?? ""}{n.published_at ? ` · ${n.published_at.slice(0, 10)}` : ""}</span></li>))}</ul>}
      </Section>
    </>
  );
}
function EventStrip({ events }: { events: { t: string; k: string }[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(540);
  const ts = events.map((e) => Date.parse(`${e.t}T00:00:00Z`)), a = Math.min(...ts), b = Math.max(...ts);
  const x = (t: number) => 70 + ((t - a) / Math.max(1, b - a)) * (w - 90);
  return (
    <div ref={ref}><svg width={w} height={70} viewBox={`0 0 ${w} 70`} role="img" aria-label="Filings and news over time">
      {(["filing", "news"] as const).map((k, i) => <g key={k}><text x={0} y={20 + i * 22} fontSize="11" fill="var(--muted)">{k === "filing" ? "Filings" : "News"}</text>
        <line x1={66} x2={w - 10} y1={16 + i * 22} y2={16 + i * 22} stroke="var(--line)" />
        {events.filter((e) => e.k === k).map((e, j) => <circle key={j} cx={x(Date.parse(`${e.t}T00:00:00Z`))} cy={16 + i * 22} r={3.5} fill={k === "filing" ? "var(--blue)" : "var(--text)"} opacity={0.85} />)}</g>)}
      <text x={70} y={66} fontSize="10" fill="var(--muted)">{new Date(a).toISOString().slice(0, 10)}</text>
      <text x={w - 10} y={66} fontSize="10" fill="var(--muted)" textAnchor="end">{new Date(b).toISOString().slice(0, 10)}</text>
    </svg></div>
  );
}

// ── History (R12): how the app's reading changed month by month, on what was known at the time ────────────────────
interface HRow { month: string; quality: number | null; fundamental: number | null; business_quality: number | null; pe_z: number | null; pb_z: number | null; stage: number | null; close: number | null }
interface HChange { from: string; quality: number | null; pe_z: number | null; pb_z: number | null; price_pct: number | null }
interface HData { rows: HRow[]; framework: string | null; live_quality: number | null; changes: { "1y": HChange | null; "3y": HChange | null }; status?: string }
const RANGES = { "1Y": 13, "3Y": 37, All: 999 } as const;
const STAGE_NAME: Record<number, string> = { 1: "Basing", 2: "Advancing", 3: "Topping", 4: "Declining" };
const monthLabel = (m: string) => new Date(`${m.slice(0, 7)}-01T00:00:00`).toLocaleDateString("en-GB", { month: "short", year: "numeric" });

/** A small line chart over months: several series, optional shaded bands, end labels nudged apart. */
function Lines({ rows, series, domain, bands, height = 190 }: { rows: HRow[]; series: { key: keyof HRow; label: string; color: string; width?: number }[]; domain: [number, number];
  bands?: { from: number; to: number; fill: string; label: string; at: "top" | "bottom"; color: string }[]; height?: number }) {
  const [ref, w] = useWidth<HTMLDivElement>(540);
  const L = 30, R = 50, top = 8, bot = height - 24, n = rows.length;
  const x = (i: number) => L + (i / Math.max(1, n - 1)) * (w - L - R), y = (v: number) => bot - ((v - domain[0]) / (domain[1] - domain[0])) * (bot - top);
  const ends = series.map((s) => { for (let i = n - 1; i >= 0; i--) { const v = rows[i][s.key] as number | null; if (v != null) return { s, v, at: y(v) }; } return null; }).filter(Boolean) as { s: typeof series[0]; v: number; at: number }[];
  ends.sort((a, b) => a.at - b.at); for (let i = 1; i < ends.length; i++) if (ends[i].at - ends[i - 1].at < 12) ends[i].at = ends[i - 1].at + 12;
  const tickEvery = Math.max(1, Math.round(n / 6));
  return (
    <div ref={ref}><svg width={w} height={height} viewBox={`0 0 ${w} ${height}`} role="img" aria-label={series.map((s) => s.label).join(", ")}>
      {bands?.map((b) => <g key={b.label}><rect x={L} y={y(Math.min(domain[1], b.to))} width={w - L - R} height={Math.abs(y(b.from) - y(Math.min(domain[1], b.to)))} fill={b.fill} />
        <text x={w - R - 6} y={b.at === "top" ? y(Math.min(domain[1], b.to)) + 13 : y(b.from) - 5} fontSize="10.5" fontWeight={600} fill={b.color} textAnchor="end">{b.label}</text></g>)}
      {ticks(domain[0], domain[1], 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke="var(--grid)" /><text x={L - 6} y={y(t) + 3} fontSize="9.5" fill="var(--muted)" textAnchor="end">{t > 0 && domain[0] < 0 ? `+${t}` : t}</text></g>)}
      {rows.map((r, i) => i % tickEvery === 0 && <text key={r.month} x={x(i)} y={height - 6} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{new Date(`${r.month.slice(0, 7)}-01T00:00:00`).toLocaleDateString("en-GB", { month: "short", year: "2-digit" })}</text>)}
      {series.map((s) => <path key={String(s.key)} fill="none" stroke={s.color} strokeWidth={s.width ?? 1.6} strokeLinejoin="round"
        d={rows.map((r, i) => { const v = r[s.key] as number | null; return v == null ? "" : `${i && rows[i - 1][s.key] != null ? "L" : "M"}${x(i).toFixed(1)},${y(Math.max(domain[0], Math.min(domain[1], v))).toFixed(1)}`; }).join("")} />)}
      {ends.map((e) => <g key={String(e.s.key)}><circle cx={x(n - 1)} cy={y(Math.max(domain[0], Math.min(domain[1], e.v)))} r={3} fill={e.s.color} />
        <text x={w - R + 8} y={e.at + 3} fontSize="10.5" fontWeight={600} fill={e.s.color}>{e.v > 0 && domain[0] < 0 ? "+" : ""}{e.v.toFixed(1)}</text></g>)}
    </svg>
      <div style={{ display: "flex", gap: 16, fontSize: 11.5, marginTop: 2 }}>{series.map((s) => <span key={String(s.key)}><i style={{ display: "inline-block", width: 8, height: 8, borderRadius: 9, background: s.color, marginRight: 6 }} />{s.label}</span>)}</div>
    </div>
  );
}

const STAGE_FILL = ["var(--stage-none)", "var(--stage-1)", "var(--stage-2)", "var(--stage-3)", "var(--stage-4)"];
export function HistoryView({ stockId }: { stockId: string }) {
  const [d, setD] = useState<HData | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [range, setRange] = useState<keyof typeof RANGES>("3Y");
  useEffect(() => {
    let live = true;
    setD(null); setErr(null);
    req<HData>(`/technical/chart/screen/history?symbol=${encodeURIComponent(stockId)}`).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [stockId]);
  const rows = useMemo(() => (d?.rows ?? []).slice(-RANGES[range]), [d, range]);
  const runs = useMemo(() => stageRuns(rows), [rows]);
  if (err) return <p className="mut">{err}</p>;
  if (!d) return <p className="mut">Replaying the scores month by month…</p>;
  if (!d.rows?.length) return <p className="mut">No history to replay for this stock.</p>;
  const last = d.rows[d.rows.length - 1];
  const ch = d.changes;
  const zs = rows.flatMap((r) => [r.pe_z, r.pb_z]).filter((v): v is number => v != null);
  const zlim = Math.max(3, Math.ceil(Math.max(0, ...zs.map(Math.abs))));
  const qs = rows.flatMap((r) => [r.quality, r.fundamental, r.business_quality]).filter((v): v is number => v != null);
  const qlo = qs.length ? Math.max(0, Math.floor((Math.min(...qs) - 5) / 10) * 10) : 0, qhi = qs.length ? Math.min(100, Math.ceil((Math.max(...qs) + 5) / 10) * 10) : 100;
  return (
    <div data-testid="score-history">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", margin: "4px 0 12px" }}>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}><b style={{ fontSize: 15 }}>Score history</b><span className="cv-tag blue">Point in time</span></span>
        <span className="cv-seg blue" style={{ background: "var(--panel)", height: 36 }} role="tablist" aria-label="Range">{(Object.keys(RANGES) as (keyof typeof RANGES)[]).map((r) =>
          <button key={r} role="tab" aria-selected={range === r} onClick={() => setRange(r)}>{r}</button>)}</span>
      </div>
      <Tiles items={(["1y", "3y"] as const).flatMap((k) => { const c = ch[k], n = k === "1y" ? "1 year" : "3 years"; return [
        { k: `Quality, ${n}`, v: c ? signed(c.quality) .replace("%", "") : "—", cls: tone(c?.quality) },
        { k: `P/E Z, ${n}`, v: c ? signed(c.pe_z).replace("%", "") : "—" },
        { k: `Price, ${n}`, v: c ? signed(c.price_pct) : "—", cls: tone(c?.price_pct) }]; })} />
      <h4>Quality, fundamental and business quality <small>(0–100)</small></h4>
      <Lines rows={rows} domain={[qlo, qhi]} series={[{ key: "business_quality", label: "Business quality", color: "var(--neutral)", width: 1.3 }, { key: "fundamental", label: "Fundamental", color: "var(--text)", width: 1.4 }, { key: "quality", label: "Quality", color: "var(--blue)", width: 2 }]} />
      <h4>P/E and P/B against their own prior three years <small>(Z)</small></h4>
      <Lines rows={rows} domain={[-zlim, zlim]} height={180} series={[{ key: "pe_z", label: "P/E Z", color: "var(--blue)", width: 1.8 }, { key: "pb_z", label: "P/B Z", color: "var(--text)", width: 1.4 }]}
             bands={[{ from: 1, to: zlim, fill: "var(--dn-soft)", label: "dear by its own history", at: "top", color: "var(--dn-t)" }, { from: -zlim, to: -1, fill: "var(--up-soft)", label: "cheap by its own history", at: "bottom", color: "var(--up-t)" }]} />
      <h4>Weinstein stage at each month-end</h4>
      <div style={{ display: "flex", gap: 2, height: 22 }} aria-label="Stage by month">
        {rows.map((r) => <span key={r.month} style={{ flex: 1, borderRadius: 3, background: STAGE_FILL[r.stage ?? 0] ?? "var(--stage-none)" }} title={`${monthLabel(r.month)}: ${r.stage ? `Stage ${r.stage} (${STAGE_NAME[r.stage]})` : "no stage"}`} />)}
      </div>
      <div className="mut" style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginTop: 4 }}><span>{monthLabel(rows[0].month)}</span><span>{monthLabel(rows[rows.length - 1].month)}</span></div>
      <div style={{ marginTop: 12, display: "grid", gap: 2 }} aria-label="Stage runs">
        {runs.map((r, i) => (
          <div key={i} style={{ display: "grid", gridTemplateColumns: "14px 170px 1fr", alignItems: "center", fontSize: 12, height: 26 }}>
            <i style={{ width: 9, height: 9, borderRadius: 2, background: STAGE_FILL[r.stage ?? 0] ?? "var(--stage-none)" }} />
            <span>{r.stage ? `Stage ${r.stage} · ${STAGE_NAME[r.stage]}` : "No stage"}</span>
            <span className="mut">{r.from === r.to ? monthLabel(r.from) : `${monthLabel(r.from)} – ${monthLabel(r.to)}`} · {r.months} mo</span>
          </div>))}
      </div>
      <p className="mut" style={{ fontSize: 11.5, lineHeight: 1.55, marginTop: 14, whiteSpace: "normal" }}>
        Each month replays the framework on what was known then: annual results from 60 days after the year end, quarterly results from 45 days after the quarter.
        The replay leaves out inputs with no history (Yahoo-only figures, pledge events, concall tracking), so its latest Quality ({last.quality?.toFixed(1) ?? "—"}) can
        differ from today's live score ({d.live_quality?.toFixed(1) ?? "—"}); the changes over time are like for like. Display only.
      </p>
    </div>
  );
}
