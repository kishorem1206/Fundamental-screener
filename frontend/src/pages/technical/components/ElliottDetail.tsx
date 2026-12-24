// One stock's Elliott counts: a strip of the five timeframes, the chosen timeframe's chart with the count drawn, and the
// reading in full: the count and where it stands, why this count (rules with their numbers, ratio fits, guideline
// parts), the Fibonacci levels with the zone's members marked, where it fails, the alternates and the rejected counts,
// the ranking parts and the change log. Full screen with a pinned header, as the RSI/MACD detail.
import { useEffect, useMemo, useState } from "react";
import { ElliottChart } from "./ElliottChart";
import { EW_TFS, getElliottCandles, getElliottStock, type EwBaseline, type EwCandle, type EwCount, type EwStock, type EwStoredTf, type EwTf } from "../elliottApi";
import { pastLine } from "./ElliottHistory";
import { arrow, atrs, DISCLAIMER, FIT_LABEL, FIT_MAX, inr, PART_INFO, patternLabel, pct, setupLabel, setupShort, STATE_INFO, stateLabel, STATUS_LABEL } from "../elliottView";
import { openTechnicalChart } from "../chart/open";
import type { ChartTf } from "../chart/chartApi";
import { Beside, ExplainButton } from "../../../insights/Explain";
import { read } from "../../../insights/store";
import { useExplain } from "../../../insights/useExplain";

const when = (t: string | null | undefined) => (!t ? "—" : t.length > 10 ? t.slice(0, 16).replace("T", " ") : t);
const H = ({ children }: { children: React.ReactNode }) => <div className="text-[10px] uppercase tracking-widest text-gray-500 mb-1">{children}</div>;
const mark = (v: boolean | number | null | undefined) => (v == null ? <span className="text-gray-500" title="no evidence (half the points)">–</span>
  : v === true || v === 1 ? <span style={{ color: "var(--up-t)" }}>✓</span> : <span className="text-gray-500">✗</span>);

function Bar({ value, max }: { value: number; max: number }) {
  return <span className="dl-bar neutral" style={{ width: 90, display: "inline-block", verticalAlign: "middle" }}><b style={{ width: `${Math.max(0, Math.min(1, value / max)) * 100}%` }} /></span>;
}

function TfStrip({ data, tf, onTf }: { data: EwStock; tf: EwTf; onTf: (t: EwTf) => void }) {
  return (
    <div className="tech-panel overflow-x-auto">
      <table className="w-full text-xs tabular-nums">
        <thead className="text-gray-500 border-b border-gray-800">
          <tr>{["TF", "Count", "Pattern", "Status", "Zone", "Fails beyond", "Room", "Sum of parts", "As of"].map((h) => <th key={h} className="px-2 py-2 text-left font-medium whitespace-nowrap">{h}</th>)}</tr>
        </thead>
        <tbody>
          {EW_TFS.map((t) => {
            const x = data.timeframes[t];
            const p = x?.reading?.primary;
            return (
              <tr key={t} onClick={() => x && onTf(t)} aria-selected={t === tf} className={`border-b border-gray-900 ${x ? "cursor-pointer" : ""} ${t === tf ? "bg-blue-600/10" : "hover:bg-gray-800/40"}`}>
                <td className="px-2 py-1.5 font-semibold text-gray-300">{t}</td>
                {!x ? <td colSpan={8} className="px-2 py-1.5 text-gray-500">not scanned (1H and 4H cover the intraday universe only)</td>
                  : !p ? <td colSpan={8} className="px-2 py-1.5 text-gray-500">{STATUS_LABEL[x.status] ?? x.status}{x.reading?.reason ? `: ${x.reading.reason}` : ""}</td>
                  : (<>
                    <td className="px-2 py-1.5 text-gray-200 whitespace-nowrap">{setupLabel(p.setup)} {arrow(p.direction)}{p.close_call ? <span className="text-gray-500" title="an alternate scores within 10 points"> · close call</span> : null}</td>
                    <td className="px-2 py-1.5 text-gray-400">{p.pattern_name}</td>
                    <td className="px-2 py-1.5 whitespace-nowrap" style={x.state === "INVALIDATED" ? { color: "var(--dn-t)" } : undefined}>{stateLabel(x.state)}</td>
                    <td className="px-2 py-1.5 whitespace-nowrap">{"low" in p.zone ? `₹${inr(p.zone.low)}–${inr(p.zone.high)} · ${p.zone.n}` : "—"}</td>
                    <td className="px-2 py-1.5 whitespace-nowrap">{p.invalidation.side} ₹{inr(p.invalidation.price)}</td>
                    <td className="px-2 py-1.5 whitespace-nowrap">{pct(p.distance.inval_pct)} · {atrs(p.distance.inval_atr)}</td>
                    <td className="px-2 py-1.5">{x.total != null ? x.total.toFixed(0) : "—"}</td>
                    <td className="px-2 py-1.5 whitespace-nowrap text-gray-500">{when(x.last_completed)}</td>
                  </>)}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function CountSummary({ p, x }: { p: EwCount; x: EwStoredTf }) {
  const z = "low" in p.zone ? p.zone : null;
  const d = p.distance;
  return (
    <div className="space-y-3">
      <div>
        <H>Primary count</H>
        <div className="text-base font-semibold text-gray-100">{setupLabel(p.setup)} {arrow(p.direction)}</div>
        <div className="text-gray-400">{p.pattern_name} · {p.degree} degree · fit {p.validity.toFixed(0)}/100{p.rare ? " · rare pattern" : ""}</div>
        {p.close_call && <div className="text-gray-400 mt-1">Close call: an alternate scores within 10 points{p.close_call_against ? " and points the other way" : ""}.</div>}
        {p.kept && <div className="text-gray-500 mt-1">The same count as the last scan (a count changes when a rule breaks or a clearly better fit appears).</div>}
      </div>
      {x.invalidated && (
        <div className="rounded border px-3 py-2" style={{ borderColor: "var(--dn-t)", color: "var(--dn-t)", background: "var(--dn-soft)" }}>
          Invalidated: the earlier {setupLabel(x.invalidated.setup)} {arrow(x.invalidated.direction)} count broke on {when(x.invalidated.at)} ({x.invalidated.rule}, {x.invalidated.side} ₹{inr(x.invalidated.price)}).
        </div>
      )}
      <div>
        <H>Where it stands</H>
        <div className="text-gray-200" title={STATE_INFO[x.state ?? ""]?.hint}>{stateLabel(x.state)}</div>
        <div className="text-gray-400">{z ? `Zone ₹${inr(z.low)}–${inr(z.high)}, ${z.single ? "a single relationship" : `${z.n} independent relationships`}` : "No Fibonacci zone"}
          {d.zone_pct != null ? ` · ${pct(Math.abs(d.zone_pct))} / ${atrs(Math.abs(d.zone_atr ?? 0))} ${d.zone_pct > 0 ? "away" : "beyond its near edge"}` : ""}</div>
        {p.projection && <div className="text-gray-400">First projection: {p.projection.label}, ₹{inr(p.projection.price)}</div>}
        {p.structure_ref && <div className="text-gray-400">Before the zone, an earlier {p.structure_ref.label} at ₹{inr(p.structure_ref.price)}</div>}
        {p.completed_in_zone != null && <div className="text-gray-400">The previous wave ended {p.completed_in_zone ? "inside" : "outside"} its own Fibonacci zone.</div>}
      </div>
      <div>
        <H>Where the count fails</H>
        <div className="text-gray-200">{p.invalidation.side} ₹{inr(p.invalidation.price)} · {pct(d.inval_pct)} / {atrs(d.inval_atr)} from the close</div>
        <div className="text-gray-400">{p.invalidation.rule}</div>
        {p.invalidation.hard && <div className="text-gray-400">Structure: {p.invalidation.hard.side} ₹{inr(p.invalidation.hard.price)} ({p.invalidation.hard.rule})</div>}
        {p.invalidation.cap && <div className="text-gray-400">Cap: {p.invalidation.cap.side} ₹{inr(p.invalidation.cap.price)} ({p.invalidation.cap.rule})</div>}
      </div>
      <div>
        <H>Points</H>
        <div className="text-gray-400 tabular-nums">{p.points.map((q) => `${q.label} ₹${inr(q.price)} (${when(q.date).slice(0, 10)})${q.confirmed === false ? " ?" : ""}`).join(" → ")}</div>
      </div>
    </div>
  );
}

function Why({ p }: { p: EwCount }) {
  return (
    <div className="grid gap-4 lg:grid-cols-3 text-xs">
      <div>
        <H>Rules (any break drops the count)</H>
        {p.rules.length === 0 && <div className="text-gray-500">No rule can be checked yet.</div>}
        <ul className="space-y-1">{p.rules.map((r, i) => <li key={i}>{mark(r.ok)} <span className="text-gray-200">{r.rule}</span><div className="text-gray-500 pl-4">{r.detail}</div></li>)}</ul>
      </div>
      <div>
        <H>Fibonacci ratios of the finished waves</H>
        {p.ratios.length === 0 ? <div className="text-gray-500">No finished wave to measure yet.</div> : (
          <table className="w-full tabular-nums"><tbody>{p.ratios.map((r, i) => (
            <tr key={i} className="border-b border-gray-900" style={r.best === false ? { opacity: 0.6 } : undefined}>
              <td className="py-1 text-gray-300">{r.name}{r.best ? " (best of W5/C)" : ""}</td><td className="py-1 text-right">{r.value.toFixed(3)}</td>
              <td className="py-1 text-right text-gray-500">near {r.nearest}</td><td className="py-1 text-right">fit {r.fit.toFixed(2)}</td></tr>))}</tbody></table>)}
        <ul className="mt-2 space-y-0.5 text-gray-400 list-disc pl-4">{p.why.map((w, i) => <li key={i}>{w}</li>)}</ul>
      </div>
      <div>
        <H>Guideline fit ({p.validity.toFixed(0)}/100)</H>
        {Object.entries(p.fit).map(([k, v]) => (
          <div key={k} className="flex items-center justify-between gap-2 py-0.5"><span className="text-gray-400">{FIT_LABEL[k] ?? k}</span>
            <span className="tabular-nums text-gray-200 whitespace-nowrap">{v.toFixed(1)} / {FIT_MAX[k] ?? "?"} <Bar value={v} max={FIT_MAX[k] ?? 1} /></span></div>))}
        <p className="text-gray-600 mt-1">A part with no evidence yet earns half its points. Rare patterns (diagonals, running flats, truncated C) score × 0.85.</p>
      </div>
    </div>
  );
}

function FibTable({ p }: { p: EwCount }) {
  const inZone = new Set(("members" in p.zone ? p.zone.members : []).map((m) => `${m.base}|${m.price}`));
  const extra = ("members" in p.zone ? p.zone.members : []).filter((m) => m.kind === "swing" || m.kind === "htf");
  const rows = [...p.levels, ...extra].sort((a, b) => b.price - a.price);
  return (
    <div>
      <H>Fibonacci relationships and the zone's members</H>
      <table className="w-full text-xs tabular-nums"><tbody>{rows.map((l, i) => (
        <tr key={i} className="border-b border-gray-900">
          <td className="py-1 text-right pr-3 text-gray-200">₹{inr(l.price)}</td>
          <td className="py-1 text-gray-300">{l.label}</td>
          <td className="py-1 text-gray-500">{l.kind}</td>
          <td className="py-1 text-right">{inZone.has(`${l.base}|${l.price}`) ? <span className="dl-tag" title="part of the zone">in zone</span> : ""}</td>
        </tr>))}</tbody></table>
      <p className="text-gray-600 mt-1 text-xs">A zone needs two independent bases: two ratios of the same wave are one, all earlier swings together are one, each higher timeframe is one.</p>
    </div>
  );
}

function Others({ x }: { x: EwStoredTf }) {
  const alts = x.reading.alternates ?? [], rej = x.reading.rejected ?? [];
  return (
    <div className="grid gap-4 lg:grid-cols-2 text-xs">
      <div>
        <H>Alternates (other readings of the same swings)</H>
        {alts.length === 0 ? <div className="text-gray-500">None scoring at least half the primary.</div> : (
          <table className="w-full tabular-nums"><tbody>{alts.map((a, i) => (
            <tr key={i} className="border-b border-gray-900">
              <td className="py-1 text-gray-200">{setupLabel(a.setup)} {arrow(a.direction)}<div className="text-gray-500">{a.pattern_name} · {a.degree}</div></td>
              <td className="py-1">fit {a.validity.toFixed(0)}</td><td className="py-1">{stateLabel(a.state)}</td>
              <td className="py-1 text-right">fails {a.invalidation.side} ₹{inr(a.invalidation.price)}</td></tr>))}</tbody></table>)}
      </div>
      <div>
        <H>Rejected (each broke one rule)</H>
        {rej.length === 0 ? <div className="text-gray-500">No near miss.</div> : (
          <ul className="space-y-1">{rej.map((r, i) => (
            <li key={i}><span className="text-gray-300">{setupLabel(r.setup)} {arrow(r.direction)}</span> <span className="text-gray-500">({patternLabel(r.pattern)})</span>
              {r.broken.map((b, k) => <div key={k} className="text-gray-500 pl-3">✗ {b.rule}: {b.detail}</div>)}</li>))}</ul>)}
      </div>
    </div>
  );
}

function Parts({ x }: { x: EwStoredTf }) {
  const p = x.parts;
  if (!p) return null;
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1fr] text-xs">
      <div>
        <H>Ranking: sum of parts {p.total.toFixed(0)}/100</H>
        {PART_INFO.map((d) => (
          <div key={d.key} className="flex items-center justify-between gap-2 py-0.5" title={d.hint}><span className="text-gray-400">{d.label}</span>
            <span className="tabular-nums text-gray-200 whitespace-nowrap">{p.parts[d.key].toFixed(1)} / {d.max} <Bar value={p.parts[d.key]} max={d.max} /></span></div>))}
        <p className="text-gray-600 mt-1">The parts rank the list; they forecast nothing.</p>
      </div>
      <div>
        <H>Confirmation and timeframes</H>
        <div className="text-gray-400">EWO {mark(p.confirmation.ewo)} · RSI {mark(p.confirmation.rsi)} · MACD {mark(p.confirmation.macd)} moving the implied way</div>
        <div className="text-gray-400">Lower timeframe turned the implied way {mark(p.confirmation.lower_turn)}</div>
        {p.agreement && <div className="text-gray-400 mt-1">Higher timeframes: {p.agreement.share == null ? "none above" : `${Math.round(p.agreement.share * 100)}% agree`}
          {p.agreement.with.length ? ` (with: ${p.agreement.with.join(", ")})` : ""}{p.agreement.against.length ? ` · against: ${p.agreement.against.join(", ")}` : ""}</div>}
      </div>
    </div>
  );
}

function History({ x }: { x: EwStoredTf }) {
  if (!x.history?.length) return null;
  return (
    <div className="text-xs">
      <H>Count changes</H>
      <ul className="space-y-1">{x.history.map((e, i) => (
        <li key={i} className="text-gray-400"><span className="text-gray-300">{when(e.at)}</span>: {setupShort(e.from.setup)} {arrow(e.from.direction)} → {e.to ? `${setupShort(e.to.setup)} ${arrow(e.to.direction)}` : "no count"} · {e.why}</li>))}</ul>
    </div>
  );
}

export function ElliottDetail({ symbol, initialTf, onClose, past = null }: { symbol: string; initialTf: EwTf; onClose: () => void; past?: EwBaseline | null }) {
  const [data, setData] = useState<EwStock | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tf, setTf] = useState<EwTf>(initialTf);
  const [candles, setCandles] = useState<EwCandle[] | null>(null);
  const [chartError, setChartError] = useState<string | null>(null);
  const [showAlt, setShowAlt] = useState(true), [showZone, setShowZone] = useState(true), [showProj, setShowProj] = useState(true);

  useEffect(() => {
    let off = false;
    setData(null); setError(null);
    getElliottStock(symbol).then((d) => {
      if (off) return;
      setData(d);
      if (!d.timeframes[initialTf]) setTf((EW_TFS.find((t) => d.timeframes[t]) ?? initialTf));
    }).catch((e: Error) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [symbol, initialTf]);
  const x = data?.timeframes[tf];
  const p = x?.reading?.primary ?? null;
  // enough candles to show the whole count with a margin before its first point
  const bars = useMemo(() => {
    const r = x?.reading;
    const first = [p, ...(r?.alternates ?? [])].flatMap((c) => c?.points?.[0]?.i ?? []);
    return r && first.length ? Math.min(1500, Math.max(150, r.candles - Math.min(...first) + 25)) : 200;
  }, [x, p]);
  useEffect(() => {
    if (!x) return;
    let off = false;
    setCandles(null); setChartError(null);
    getElliottCandles(symbol, tf, bars).then((d) => { if (!off) setCandles(d.candles); }).catch((e: Error) => { if (!off) setChartError(e.message); });
    return () => { off = true; };
  }, [symbol, tf, bars, x]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !read().open) onClose(); /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  useExplain("ta.elliott", candles && x ? { symbol, tf, bars } : null);
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto" role="dialog" aria-label={`${symbol} Elliott Wave`} style={{ background: "var(--bg-base)" }}>
      <div className="w-full min-h-full px-6 pb-6 space-y-4">
        <div className="sticky top-0 z-10 -mx-6 px-6 py-3 flex items-start justify-between" style={{ background: "var(--bg-base)", borderBottom: "1px solid var(--border-subtle)" }}>
          <div>
            <div className="font-mono font-bold text-gray-100 text-lg">{symbol} <span className="text-sm font-normal text-gray-500">· Elliott Wave</span></div>
            <div className="text-xs text-gray-500">{data?.company_name ?? ""}{x?.computed_at ? ` · scanned ${when(x.computed_at)} · completed candles to ${when(x.last_completed)}` : ""}</div>
          </div>
          <div className="flex items-center gap-3"><ExplainButton /><button onClick={() => openTechnicalChart(symbol, tf as ChartTf, "elliott")} className="stage-pill text-xs" title="Open this stock in the chart workspace, with the Elliott panel and the count on the chart">Open in chart</button><button onClick={onClose} className="text-gray-500 hover:text-gray-200 text-2xl leading-none" aria-label="Close">×</button></div>
        </div>
        {error && <div className="rounded-lg border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</div>}
        {!data && !error && <div className="text-gray-500 text-sm py-8 text-center animate-pulse">Loading the counts…</div>}
        {data && <TfStrip data={data} tf={tf} onTf={setTf} />}
        {data && !x && <div className="tech-panel p-4 text-xs text-gray-500">{tf} was not scanned for this stock.</div>}
        {x && (
          <div className="ex-gives grid gap-4 xl:grid-cols-[1fr_400px]">
            <Beside><div className="tech-panel p-4">
              <div className="flex items-center justify-between mb-2 text-xs">
                <div className="flex gap-1">{EW_TFS.map((t) => (
                  <button key={t} disabled={!data?.timeframes[t]} aria-pressed={t === tf} onClick={() => setTf(t)} className={`px-2 py-1 rounded text-[11px] ${t === tf ? "bg-blue-600/20 text-blue-300 border border-blue-700/50" : "text-gray-500 hover:text-gray-200 border border-transparent disabled:opacity-40"}`}>{t}</button>))}</div>
                <div className="flex gap-3 text-gray-400">
                  <label className="flex items-center gap-1 cursor-pointer"><input type="checkbox" checked={showAlt} onChange={(e) => setShowAlt(e.target.checked)} /> Alternates</label>
                  <label className="flex items-center gap-1 cursor-pointer"><input type="checkbox" checked={showZone} onChange={(e) => setShowZone(e.target.checked)} /> Zone</label>
                  <label className="flex items-center gap-1 cursor-pointer"><input type="checkbox" checked={showProj} onChange={(e) => setShowProj(e.target.checked)} /> Projection</label>
                </div>
              </div>
              {candles ? <ElliottChart candles={candles} count={p} alternates={x.reading.alternates ?? []} showAlternates={showAlt} showZone={showZone} showProjection={showProj} />
                : chartError ? <div className="text-xs text-red-400 p-4">{chartError}</div> : <div className="text-gray-600 text-xs py-10 text-center animate-pulse">Loading chart…</div>}
            </div></Beside>
            <div className="tech-panel p-4 text-xs">
              {p ? <CountSummary p={p} x={x} /> : <div className="text-gray-500">{STATUS_LABEL[x.status] ?? x.status}{x.reading?.reason ? `: ${x.reading.reason}` : ""}</div>}
            </div>
          </div>
        )}
        {x && p && <div className="tech-panel p-4"><Why p={p} /></div>}
        {x && p && <div className="tech-panel p-4 grid gap-4 lg:grid-cols-2"><FibTable p={p} /><div className="space-y-3"><Parts x={x} />
          {pastLine(past, tf, p.setup, p.state, p.direction) && <div className="text-xs"><H>How past readings went</H><p className="text-gray-400">{pastLine(past, tf, p.setup, p.state, p.direction)}</p></div>}</div></div>}
        {x && <div className="tech-panel p-4 space-y-4"><Others x={x} /><History x={x} /></div>}
        <p className="text-xs text-gray-600">{data?.disclaimer ?? DISCLAIMER} A research reading from completed candles, not a buy or sell call.</p>
      </div>
    </div>
  );
}
