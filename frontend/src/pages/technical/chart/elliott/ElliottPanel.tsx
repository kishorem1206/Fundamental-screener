// E4: the Elliott side panel of the chart workspace. The count on the chart's timeframe (the stored scan's count on
// 1M/1W/1D/4H/1H, counted now by the same engine on any other timeframe), where it stands, where it fails, its rules,
// Fibonacci relationships, momentum, alternates and rejected counts; toggles for what the overlay shows; the five
// scanned timeframes; and "Draw on chart", which places the count as ordinary, editable drawings.
// One reading of the swings, not a fact: zones and projections are reference levels, not targets or stops.
import { useEffect, useState } from "react";
import { EW_TFS, getElliottStock, type EwStock } from "../../elliottApi";
import { arrow, atrs, DISCLAIMER, inr, patternLabel, pct, setupLabel, setupShort, STATE_INFO, stateLabel } from "../../elliottView";
import { countDrawings, FIB_FOR, waveTool, type EwChartCount, type NewDrawing } from "./ewChart";
import type { EwPrefs } from "./useElliott";

const DIM = "var(--text-dim)", SEC = "var(--text-secondary)";
const dirColor = (d?: string | null) => (d === "up" ? "var(--up-t)" : d === "down" ? "var(--dn-t)" : undefined);

function H({ children }: { children: React.ReactNode }) {
  return <p className="eyebrow mt-3 mb-1">{children}</p>;
}

interface Props {
  symbol: string; tf: string; onTf: (tf: string) => void; onClose: () => void;
  data: EwChartCount | null; error: string | null; hidden: string | null; prefs: EwPrefs; setPrefs: (p: EwPrefs) => void;
  focus: () => void; addDrawing: (d: NewDrawing) => string | null;
}

export function ElliottPanel({ symbol, tf, onTf, onClose, data, error, hidden, prefs, setPrefs, focus, addDrawing }: Props) {
  const [stock, setStock] = useState<EwStock | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setStock(null); setMsg(null);
    getElliottStock(symbol).then((s) => live && setStock(s)).catch(() => live && setStock(null));
    return () => { live = false; };
  }, [symbol]);
  useEffect(() => setMsg(null), [tf]);
  const p = data?.available ? data.primary : null;
  const toggle = (k: keyof EwPrefs) => setPrefs({ ...prefs, [k]: !prefs[k] });
  const draw = () => {
    if (!p) return;
    const ds = countDrawings(p);
    const ids = ds.map((d) => addDrawing(d)).filter(Boolean);
    const f = FIB_FOR[p.setup];
    setMsg(ids.length ? `Drawn: the ${waveTool(p).name} wave${ids.length > 1 && f ? ` and a Fibonacci ${f.kind === "fib_extension" ? "extension" : "retracement"} (${f.what})` : ""}. They are ordinary drawings now: edit, move or delete them like any other.`
      : "The chart is still loading; try again.");
  };

  return (
    <aside className="w-[24rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Elliott Wave">
      <div className="flex items-center justify-between mb-1">
        <p className="eyebrow">Elliott Wave · {tf}</p>
        <button onClick={onClose} aria-label="Close" style={{ color: DIM }}>✕</button>
      </div>
      <p className="mb-2" style={{ color: SEC }}>{DISCLAIMER}</p>
      {hidden && <p className="mb-2" style={{ color: "var(--accent-gold-bright)" }}>{hidden}</p>}
      {error && <p className="mb-2" style={{ color: "var(--accent-red)" }}>{error}</p>}

      <div className="flex flex-wrap gap-x-3 gap-y-1 mb-2" role="group" aria-label="What the chart shows">
        <label className="flex items-center gap-1"><input type="checkbox" checked={prefs.alternates} onChange={() => toggle("alternates")} />Alternates</label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={prefs.zone} onChange={() => toggle("zone")} />Zone</label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={prefs.projection} onChange={() => toggle("projection")} />Projection</label>
        <label className="flex items-center gap-1" title="Keep the count on the chart after this panel is closed"><input type="checkbox" checked={prefs.pinned} onChange={() => toggle("pinned")} />Keep on chart</label>
      </div>

      <div className="flex gap-1 mb-2" role="group" aria-label="Scanned timeframes">
        {EW_TFS.map((t) => {
          const s = stock?.timeframes[t];
          return (
            <button key={t} onClick={() => onTf(t)} aria-pressed={tf === t} className="dl-chip" style={{ flex: 1, flexDirection: "column", padding: "3px 2px", lineHeight: 1.2 }}
                    title={s ? `${t}: ${setupLabel(s.setup)} ${arrow(s.direction)} · ${stateLabel(s.state)}` : `${t}: not scanned for this stock`}>
              <span style={{ fontWeight: 600 }}>{t}</span>
              <span style={{ color: s?.setup ? dirColor(s.direction) : DIM }}>{s?.setup ? `${setupShort(s.setup)} ${arrow(s.direction)}` : s?.state === "INVALIDATED" ? "✗" : "—"}</span>
            </button>
          );
        })}
      </div>

      {!data && !error && <p style={{ color: DIM }}>Reading the count…</p>}
      {data && !data.available && <p style={{ color: DIM }}>{data.reason ?? "No count on this timeframe."}</p>}
      {data?.available && !p && <p style={{ color: DIM }}>{data.reason ?? "No candidate count passes the rules."}</p>}
      {data?.invalidated && <p className="mt-1" style={{ color: "var(--dn-t)" }}>The earlier count ({data.invalidated.name ?? data.invalidated.setup}) broke on {data.invalidated.at}: {data.invalidated.rule}.</p>}

      {p && data && (<>
        <H>Primary count</H>
        <p style={{ fontSize: 14, fontWeight: 600 }}>{p.name} <span style={{ color: dirColor(p.direction) }}>{arrow(p.direction)}</span></p>
        <p style={{ color: SEC }}>{p.pattern_name} · {p.degree} degree · fit {p.validity.toFixed(0)}/100</p>
        <p style={{ color: DIM }}>{data.source === "stored" ? `From the scan of ${data.computed_at?.slice(0, 16).replace("T", " ")}, completed candles to ${data.as_of?.slice(0, 16).replace("T", " ")}.`
          : `Counted now on ${tf} from completed candles to ${data.as_of?.slice(0, 16).replace("T", " ")} (this timeframe is not in the daily scan).`}</p>
        {p.close_call && <p style={{ color: SEC }}>Close call: an alternate scores within 10 points{p.close_call_against ? " and points the other way" : ""}.</p>}

        <H>Where it stands</H>
        <p title={STATE_INFO[p.state]?.hint}>{stateLabel(p.state)}</p>
        {"low" in p.zone && <p>Zone ₹{inr(p.zone.low)}–{inr(p.zone.high)}, {p.zone.single ? "a single relationship" : `${p.zone.n} independent relationships`} · {pct(p.distance.zone_pct)} / {atrs(p.distance.zone_atr)} away</p>}
        {p.projection && <p>First projection: {p.projection.label}, ₹{inr(p.projection.price)}</p>}
        {p.structure_ref && <p style={{ color: SEC }}>{p.structure_ref.label}, ₹{inr(p.structure_ref.price)}</p>}

        <H>Where the count fails</H>
        <p style={{ color: "var(--dn-t)" }}>{p.invalidation.side} ₹{inr(p.invalidation.price)} · {pct(p.distance.inval_pct)} / {atrs(p.distance.inval_atr)} from the close</p>
        <p style={{ color: SEC }}>{p.invalidation.rule}</p>
        {p.invalidation.cap && <p style={{ color: SEC }}>Also {p.invalidation.cap.side} ₹{inr(p.invalidation.cap.price)}: {p.invalidation.cap.rule}</p>}

        <div className="flex gap-2 mt-3">
          <button className="stage-pill" onClick={focus} title="Scroll the chart so the whole count is in view">Show the whole count</button>
          <button className="stage-pill" onClick={draw} disabled={!!hidden} title="Place this count as editable Elliott and Fibonacci drawings">Draw on chart</button>
        </div>
        {msg && <p className="mt-1" style={{ color: SEC }}>{msg}</p>}

        <H>Points</H>
        <p style={{ color: SEC }}>{p.points.map((x) => `${x.label} ₹${inr(x.price)} (${x.date.slice(0, 16).replace("T", " ")})${x.confirmed === false ? " ?" : ""}`).join(" → ")}</p>

        <H>Rules (any break drops the count)</H>
        {p.rules.length === 0 && <p style={{ color: DIM }}>No rule can be checked yet.</p>}
        {p.rules.map((r) => <p key={r.rule}><span style={{ color: r.ok ? "var(--up-t)" : "var(--dn-t)" }}>{r.ok ? "✓" : "✗"}</span> {r.rule}<span style={{ color: DIM }}> · {r.detail}</span></p>)}

        <H>Fibonacci relationships</H>
        {p.levels.length === 0 && <p style={{ color: DIM }}>None for this setup.</p>}
        {p.levels.map((l, i) => {
          const inZone = "members" in p.zone && p.zone.members.some((m) => m.base === l.base && m.price === l.price);
          return <p key={`${l.base}${i}`} style={{ fontWeight: inZone ? 600 : 400 }}>{l.label} · ₹{inr(l.price)}{inZone ? " · in the zone" : ""}</p>;
        })}

        <H>Momentum (Elliott wave oscillator)</H>
        <p style={{ color: SEC }}>{data.ewo?.now == null ? "Not enough candles." : `${data.ewo.now.toFixed(2)}, ${data.ewo.rising ? "rising" : "falling"}`}</p>
        {p.why.length > 0 && <p className="mt-1" style={{ color: DIM }}>{p.why.join(" · ")}</p>}

        <H>Alternates</H>
        {(data.alternates ?? []).length === 0 && <p style={{ color: DIM }}>None that differs enough.</p>}
        {(data.alternates ?? []).map((a, i) => (
          <p key={i}>{a.name} <span style={{ color: dirColor(a.direction) }}>{arrow(a.direction)}</span><span style={{ color: SEC }}> · {patternLabel(a.pattern)} · fit {a.validity.toFixed(0)} · fails {a.invalidation.side} ₹{inr(a.invalidation.price)}</span></p>
        ))}
        <H>Rejected</H>
        {(data.rejected ?? []).length === 0 && <p style={{ color: DIM }}>None near enough to list.</p>}
        {(data.rejected ?? []).map((r, i) => (
          <p key={i}>{r.name} {arrow(r.direction)}<span style={{ color: SEC }}> · {r.broken.map((b) => b.rule).join("; ")}</span></p>
        ))}
        {data.history && data.history.length > 0 && (<>
          <H>Count changes</H>
          {data.history.slice().reverse().map((h, i) => <p key={i} style={{ color: SEC }}>{h.at?.slice(0, 10)}: {setupLabel(h.from.setup)} {arrow(h.from.direction)} → {h.to ? `${setupLabel(h.to.setup)} ${arrow(h.to.direction)}` : "none"} · {h.why}</p>)}
        </>)}
      </>)}
    </aside>
  );
}
