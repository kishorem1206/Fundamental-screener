// R9: plan a trade beside the chart. Capital, risk per trade, entry and stop give the quantity, its value and what is
// at risk; checks run on the plan's own numbers, the Stage reading and the next results date. "Draw on chart" places
// the matching long or short position drawing (theoretical); a selected position drawing can be read back in. "Save
// the plan" keeps it as a private chart note. A plan to follow, not advice: nothing here places, changes or cancels an
// order, and there are no order controls.
import { useEffect, useMemo, useState } from "react";
import { getScreenX, saveNote } from "../chartApi";
import type { Drawing } from "../drawings/tools";
import { planChecks, planNumbers, type PlanFacts } from "./plan";

interface Facts extends PlanFacts { last: number | null; last_date: string | null; atr14: number | null; low20: number | null; high20: number | null }
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const dim = "var(--text-dim)";
const inr = (v: number | null | undefined, d = 2) => (v == null ? "—" : `₹${v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d })}`);
const num = (s: string) => { const v = Number(s); return s.trim() === "" || !Number.isFinite(v) ? null : v; };
const MARK: Record<string, [string, string]> = { ok: ["✓", "var(--accent-green)"], warn: ["!", "var(--accent-yellow)"], fail: ["✗", "var(--accent-red)"], info: ["·", "var(--text-secondary)"] };

export function PlanPanel({ symbol, selected, addPosition, onClose }: {
  symbol: string; selected: Drawing | null; onClose: () => void;
  addPosition: (p: { dir: 1 | -1; entry: number; stop: number; target: number; style: Record<string, unknown> }) => string | null;
}) {
  const [facts, setFacts] = useState<Facts | null>(null);
  const [dir, setDir] = useState<1 | -1>(1);
  const [capital, setCapital] = useState(() => localStorage.getItem("chart.plan.capital") ?? "");
  const [riskPct, setRiskPct] = useState(() => localStorage.getItem("chart.plan.risk") ?? "1");
  const [lot, setLot] = useState("1");
  const [entry, setEntry] = useState(""), [stop, setStop] = useState(""), [target, setTarget] = useState("");
  const [why, setWhy] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { localStorage.setItem("chart.plan.capital", capital); }, [capital]);
  useEffect(() => { localStorage.setItem("chart.plan.risk", riskPct); }, [riskPct]);
  useEffect(() => {
    let live = true;
    setFacts(null); setEntry(""); setStop(""); setTarget(""); setMsg(null);
    getScreenX<Facts>("plan", symbol).then((f) => { if (!live) return; setFacts(f); if (f.last) setEntry(String(f.last)); }).catch(() => live && setFacts(null));
    return () => { live = false; };
  }, [symbol]);

  const input = { dir, capital: num(capital), riskPct: num(riskPct), lot: num(lot) ?? 1, entry: num(entry), stop: num(stop), target: num(target) };
  const n = useMemo(() => planNumbers(input), [dir, capital, riskPct, lot, entry, stop, target]);   // eslint-disable-line react-hooks/exhaustive-deps
  const checks = useMemo(() => planChecks(input, n, facts), [n, facts]);                            // eslint-disable-line react-hooks/exhaustive-deps
  const e = input.entry;
  const setStopAt = (v: number | null) => v != null && setStop(v.toFixed(2));
  const targetAt = (r: number) => { if (e != null && n.perShare) setTarget((e + dir * r * n.perShare).toFixed(2)); };
  const isPos = selected && (selected.kind === "long_position" || selected.kind === "short_position");
  const readSelected = () => {
    if (!isPos || !selected) return;
    const [en, tg, st] = selected.points, s = selected.style as unknown as Record<string, unknown>;
    setDir(selected.kind === "long_position" ? 1 : -1);
    setEntry(en.p.toFixed(2)); setTarget(tg.p.toFixed(2)); setStop(st.p.toFixed(2));
    if (typeof s.accountSize === "number") setCapital(String(s.accountSize));
    if (typeof s.risk === "number" && s.riskMode !== "amount") setRiskPct(String(s.risk));
    if (typeof s.lotSize === "number") setLot(String(s.lotSize));
  };
  const draw = () => {
    if (e == null || input.stop == null || n.wrongSide || !n.perShare) { setMsg("Set an entry and a stop on the right side first."); return; }
    const t = input.target ?? e + dir * 1.5 * n.perShare;
    const id = addPosition({ dir, entry: e, stop: input.stop, target: t,
      style: { accountSize: input.capital ?? 1000, risk: input.riskPct ?? 1, riskMode: "%", lotSize: input.lot } });
    setMsg(id ? "Drawn on the chart as a position (theoretical; never an order)." : "The chart is still loading; try again.");
  };
  const save = () => {
    if (e == null || input.stop == null) { setMsg("Set an entry and a stop first."); return; }
    const lines = [
      `${dir > 0 ? "Long" : "Short"} plan · ${symbol.replace(/^NSE:/, "")}`,
      `Entry ${inr(e)} · stop ${inr(input.stop)}${input.target ? ` · target ${inr(input.target)}` : ""}`,
      `Capital ${inr(input.capital, 0)} · risk ${input.riskPct ?? "—"}% (${inr(n.riskAmount, 0)}) · quantity ${n.qty} · value ${inr(n.value, 0)}${n.rr != null ? ` · reward/risk ${n.rr.toFixed(2)}` : ""}`,
      ...checks.map((c) => `${MARK[c.state][0]} ${c.text}`),
      ...(why.trim() ? ["", `Why: ${why.trim()}`] : []),
      "", "A plan to follow, not advice. Prices can gap past a stop.",
    ];
    saveNote({ symbol, title: `Plan · ${dir > 0 ? "long" : "short"} · entry ${e} · stop ${input.stop}`, body: lines.join("\n"), kind: "note" })
      .then(() => setMsg("Saved as a private note (Community screen ▸ notes).")).catch((x: Error) => setMsg(x.message));
  };

  const field = (label: string, v: string, set: (s: string) => void, extra?: React.ReactNode) => (
    <div className="flex items-center justify-between gap-2 py-0.5"><span style={{ color: "var(--text-secondary)" }}>{label}</span>
      <span className="flex items-center gap-1">{extra}<input aria-label={label} value={v} onChange={(x) => set(x.target.value)} inputMode="decimal" className="num w-24 px-1 rounded text-right" style={box} /></span></div>
  );
  return (
    <aside className="w-[22rem] shrink-0 overflow-auto px-3 py-2 text-xs" style={{ borderLeft: "1px solid var(--border-subtle)" }} aria-label="Plan">
      <div className="flex items-center justify-between mb-2"><p className="eyebrow">Plan · {symbol.replace(/^NSE:/, "")}</p><button onClick={onClose} aria-label="Close" style={{ color: dim }}>✕</button></div>
      <div className="flex gap-1 mb-2" role="radiogroup" aria-label="Direction">
        {([1, -1] as const).map((d) => <button key={d} role="radio" aria-checked={dir === d} className="stage-pill" aria-pressed={dir === d} onClick={() => setDir(d)}>{d > 0 ? "Long" : "Short"}</button>)}
        {isPos && <button className="stage-pill ml-auto" onClick={readSelected} title="Read the selected position drawing into the plan">From selected</button>}
      </div>
      {field("Capital (₹)", capital, setCapital)}
      <div className="flex items-center justify-between gap-2 py-0.5"><span style={{ color: "var(--text-secondary)" }}>Risk per trade</span>
        <span className="flex items-center gap-1">{["0.5", "1", "2"].map((r) => <button key={r} className="stage-pill px-2" aria-pressed={riskPct === r} onClick={() => setRiskPct(r)}>{r}%</button>)}
          <input aria-label="Risk per trade (%)" value={riskPct} onChange={(x) => setRiskPct(x.target.value)} className="num w-12 px-1 rounded text-right" style={box} /></span></div>
      {field("Lot size", lot, setLot)}
      {field("Entry (₹)", entry, setEntry, facts?.last ? <button className="text-[10.5px]" style={{ color: dim }} onClick={() => setEntry(String(facts.last))} title={`Last close ${facts.last_date}`}>last</button> : null)}
      {field("Stop (₹)", stop, setStop, <>
        {facts?.atr14 && e != null && <button className="text-[10.5px]" style={{ color: dim }} onClick={() => setStopAt(e - dir * 2 * facts.atr14!)} title={`Two average true ranges (14-day ATR ${facts.atr14})`}>2×ATR</button>}
        {(dir > 0 ? facts?.low20 : facts?.high20) && <button className="text-[10.5px]" style={{ color: dim }} onClick={() => setStopAt(dir > 0 ? facts!.low20 : facts!.high20)} title="The last 20 sessions' low (high for a short)">20-day {dir > 0 ? "low" : "high"}</button>}
      </>)}
      {field("Target (₹, optional)", target, setTarget, n.perShare ? <>{[1.5, 2, 3].map((r) => <button key={r} className="text-[10.5px]" style={{ color: dim }} onClick={() => targetAt(r)}>{r}R</button>)}</> : null)}

      <table className="w-full num mt-2" aria-label="Plan figures"><tbody>
        {([["Quantity", n.qty ? n.qty.toLocaleString("en-IN") : "—"], ["Worth", inr(n.value, 0)], ["At risk", inr(n.atRisk, 0)],
           ["Share of capital", n.share != null && n.qty ? `${(n.share * 100).toFixed(1)}%` : "—"], ["Reward / risk", n.rr != null ? n.rr.toFixed(2) : "—"]] as [string, string][])
          .map(([k, v]) => <tr key={k} style={{ borderTop: "1px solid var(--border-subtle)" }}><td className="py-0.5" style={{ color: "var(--text-secondary)", fontFamily: "var(--font-body)" }}>{k}</td><td className="text-right" style={{ color: "var(--text-primary)" }}>{v}</td></tr>)}
      </tbody></table>

      <p className="eyebrow mt-3 mb-1">Before you save</p>
      <ul className="space-y-1 list-none p-0 m-0" aria-label="Plan checks">
        {checks.map((c) => <li key={c.key} className="flex gap-2"><span style={{ color: MARK[c.state][1], width: 10 }}>{MARK[c.state][0]}</span><span>{c.text}</span></li>)}
      </ul>
      <textarea aria-label="Why this plan" value={why} onChange={(x) => setWhy(x.target.value)} placeholder="Why this plan? (optional)" rows={2} className="w-full mt-2 px-1 rounded" style={box} />
      <div className="flex gap-1 mt-2">
        <button className="stage-pill" onClick={draw}>Draw on chart</button>
        <button className="stage-pill" onClick={save}>Save the plan</button>
      </div>
      {msg && <p className="mt-1" style={{ color: "var(--text-secondary)" }}>{msg}</p>}
      <p className="metric-def mt-3">A plan to follow, not advice. Prices can gap past a stop, and returns are not guaranteed. Nothing here places, changes or cancels an order.
        Quantity = capital × risk ÷ (entry − stop), rounded down to whole lots. Stage from the Stage Screener; results date from the NSE calendar.</p>
    </aside>
  );
}
