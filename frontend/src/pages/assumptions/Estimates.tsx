// The report estimates inside Trading (redesign, 27 Dec 2026). The same figures, calls and rules as AssumptionCenter.tsx, laid out so that
// what the model estimates, what the person changed and what follows from both stand apart, each with its unit, year and case.
import { useEffect, useRef, useState, type ReactNode } from "react";
import DeepReportButton from "../../shared/components/DeepReportButton";
import { Button, Field, Segmented } from "../../daylight/components";
import { TableScroll } from "../../daylight/TableScroll";
import { crore, fy, label, rupee, show, unitOf, type Cell, type ControlCentre, type Form, type HistoryRow, type Lenses, type RankRow, type Target } from "./AssumptionCenter";

interface Props {
  input: string; setInput: (v: string) => void; symbol: string; pick: (s: string) => void; scenario: string; setScenario: (s: string) => void;
  data: ControlCentre | null; loading: boolean; error: string; history: HistoryRow[]; reports: { symbol: string; company_name: string; built_at: string }[]; built: () => void;
  ranking: RankRow[] | null; rankBusy: boolean; rank: () => void;
  target: Target | null; open: (t: Target) => void; close: () => void; form: Form; setForm: (f: Form) => void; valid: boolean; saving: boolean; save: () => void;
  trial: (Lenses & { value: number })[] | null; tryRange: () => void; reset: (id: string) => void;
}

const dmy = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
const FEW = 14;

function Part({ id, title, note, children, plain }: { id: string; title: string; note: string; children: ReactNode; plain?: boolean }) {
  return (
    <section className="dl-tbl" id={id} aria-label={title}>
      <div className="head"><div><div className="ttl">{title}</div><div className="dl-note">{note}</div></div></div>
      {plain ? children : <TableScroll label={title}>{children}</TableScroll>}
    </section>
  );
}

const LENS: [string, string, (l: Lenses) => string][] = [
  ["Year-1 revenue", "₹ cr", (l) => crore(l.revenue)], ["Profit after tax", "₹ cr", (l) => crore(l.profit_after_tax)], ["Free cash flow", "₹ cr", (l) => crore(l.free_cash_flow)],
  ["Cash-flow value", "₹ a share", (l) => rupee(l.dcf)], ["Sum of parts", "₹ a share", (l) => rupee(l.sotp)], ["Peer multiple", "₹ a share", (l) => rupee(l.peer_multiple)], ["Average", "₹ a share", (l) => rupee(l.average)],
];

/** One figure being changed: beside the page, so the table it belongs to stays in view. Nothing is kept until it is saved. */
function Change({ target, scenario, form, setForm, valid, saving, save, close, trial, tryRange, error }: Pick<Props, "scenario" | "form" | "setForm" | "valid" | "saving" | "save" | "close" | "trial" | "tryRange" | "error"> & { target: Target }) {
  const box = useRef<HTMLFormElement>(null), first = useRef(form.value), from = useRef<Element | null>(document.activeElement);
  const [ask, setAsk] = useState(false);
  const isPath = target.year !== null, unit = unitOf(target.metric), short = form.reason.trim().length < 10;
  const touched = form.value !== first.current || !!form.reason.trim() || !!form.evidence.trim() || form.allYears || form.thisScenario;
  const leave = () => { if (touched && !ask) setAsk(true); else close(); };
  const now = useRef(leave); now.current = leave;
  useEffect(() => {
    const el = box.current, back = from.current;
    el?.querySelector<HTMLInputElement>("input")?.select();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); now.current(); }
      if (e.key !== "Tab" || !el) return;
      const all = [...el.querySelectorAll<HTMLElement>("input, textarea, button:not(:disabled)")], at = all.indexOf(document.activeElement as HTMLElement);
      if (e.shiftKey ? at <= 0 : at === all.length - 1 || at < 0) { e.preventDefault(); all[e.shiftKey ? all.length - 1 : 0].focus(); }
    };
    window.addEventListener("keydown", key);
    return () => { window.removeEventListener("keydown", key); if (back instanceof HTMLElement && back.isConnected) back.focus({ preventScroll: true }); };
  }, []);
  return (
    <>
      <div className="as-shade" onClick={leave} aria-hidden />
      <div role="dialog" aria-modal="true" aria-label={`Change ${label(target.metric)}, ${target.unit}`}><form ref={box} className="as-form" onSubmit={(e) => { e.preventDefault(); if (valid && !short && !saving) save(); }}>
        <header><h2>{label(target.metric)}</h2><p>{target.unit}{target.year ? ` · ${fy(target.year)}` : " · every year"} · {isPath ? `${scenario} case` : "every case"}</p></header>
        <div className="in">
          <div className="two"><div><span>Model estimate</span><b>{show(target.metric, target.system)}</b></div><div><span>In force now</span><b>{show(target.metric, target.active)}</b></div></div>
          <label className="f"><span>Your value ({unit})</span><input inputMode="decimal" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} aria-invalid={!valid} />
            {!valid && <small role="alert" style={{ color: "var(--dn-t)" }}>Write a number.</small>}</label>
          {isPath && <div>
            <label className="ck"><input type="checkbox" checked={form.allYears} onChange={(e) => setForm({ ...form, allYears: e.target.checked })} /> Every forecast year</label>
            <label className="ck"><input type="checkbox" checked={form.thisScenario} onChange={(e) => setForm({ ...form, thisScenario: e.target.checked })} /> {scenario} case only</label>
          </div>}
          <label className="f"><span>Reason</span><textarea rows={3} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} placeholder="Why is the model's estimate wrong here?" /><small>Required, 10 letters or more. It is kept with the figure.</small></label>
          <label className="f"><span>Evidence link (optional)</span><input value={form.evidence} onChange={(e) => setForm({ ...form, evidence: e.target.value })} /></label>
          {error && <div role="alert" style={{ color: "var(--dn-t)" }}>{error}</div>}
          {trial && <div className="dl-tbl as-t" style={{ border: 0, padding: 0 }}><TableScroll label="If it were set to"><table>
            <thead><tr><th className="dl-id">If set to</th>{["Profit after tax (₹ cr)", "Cash-flow value (₹)", "Sum of parts", "Peer multiple", "Average"].map((h) => <th key={h} className="n">{h}</th>)}</tr></thead>
            <tbody>{trial.map((t) => <tr key={t.value}><td className="dl-id" style={{ minWidth: 70 }}>{show(target.metric, t.value)}</td><td className="n">{crore(t.profit_after_tax)}</td>
              {[t.dcf, t.sotp, t.peer_multiple, t.average].map((v, i) => <td key={i} className="n">{rupee(v)}</td>)}</tr>)}</tbody></table></TableScroll></div>}
        </div>
        <footer>
          {ask ? <><p className="ask" role="alert">What you wrote is not saved.</p><button type="button" className="dl-btn panel" onClick={close}>Discard it</button><button type="button" className="dl-btn dark" onClick={() => setAsk(false)}>Keep editing</button></>
            : <><button type="submit" className="dl-btn dark" disabled={saving || short || !valid}>{saving ? "Saving…" : "Save override"}</button><button type="button" className="dl-btn panel" onClick={tryRange} disabled={!valid}>Test a range first</button><button type="button" className="dl-btn" onClick={leave}>Cancel</button></>}
        </footer>
      </form></div>
    </>
  );
}

export default function Estimates(p: Props) {
  const { data, symbol, scenario, reports } = p, ready = data && !data.skipped ? data : null;
  const [all, setAll] = useState(false), [find, setFind] = useState("");
  const q = find.trim().toLowerCase(), found = reports.filter((r) => !q || r.symbol.toLowerCase().includes(q) || r.company_name.toLowerCase().includes(q));
  const some = all || q ? found : [...found.filter((r) => r.symbol === symbol), ...found.filter((r) => r.symbol !== symbol)].slice(0, FEW);
  const cell = (unit: string, metric: string, c: Cell) => (
    <td key={c.year} className="n">
      <button className="as-cell" data-own={c.override_id ? "" : undefined} aria-label={`${unit}, ${label(metric)}, ${fy(c.year)}: ${show(metric, c.active)}. Change it`} title={c.override_id ? `Model: ${show(metric, c.system)}` : "Click to override"}
              onClick={() => p.open({ metric, unit, year: c.year, system: c.system, active: c.active })}>{show(metric, c.active)}</button>
      {c.override_id && <span className="as-own">model {show(metric, c.system)}</span>}
    </td>);
  const lens = (name: string, l: Lenses, sum = false) => <tr className={sum ? "sum" : undefined}><td className="dl-id">{name}</td>{LENS.map(([h, , get]) => <td key={h} className="n">{get(l)}</td>)}</tr>;
  return (
    <>
      <section className="dl-card" aria-label="Company and case" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr)", gap: 12 }}>
        <div><h2 className="ttl" style={{ fontSize: 16, fontWeight: 600 }}>Challenge the model's assumptions</h2>
          <p className="dl-note" style={{ maxWidth: 820 }}>The model's estimates are the default. Click any figure to override it; the forecast and every valuation recalculate.
            An override needs a reason, is never overwritten, and can be reset to the model at any time.</p></div>
        <form className="as-head" onSubmit={(e) => { e.preventDefault(); p.pick(p.input.trim().toUpperCase()); }}>
          <Field label="NSE symbol" placeholder="NSE symbol" value={p.input} onChange={p.setInput} style={{ width: 170 }} />
          <button type="submit" className="dl-btn dark">Load</button>
          <Segmented label="Case" value={scenario} onChange={p.setScenario} options={["Bear", "Base", "Bull"].map((s) => ({ id: s, label: `${s} case` }))} />
          {ready && <span className="cnt">{ready.system_assumptions} model assumptions · <b style={{ color: "var(--text)", fontWeight: 600 }}>{ready.analyst_overrides} analyst overrides</b></span>}
        </form>
        {p.error && !p.target && <div role="alert" style={{ color: "var(--dn-t)", fontSize: 13 }}>{p.error}</div>}
        {p.loading && <div className="dl-note" role="status">Recalculating…</div>}
        {data?.skipped && <div className="dl-note" style={{ color: "var(--text)" }}>No model for {symbol} yet: {data.skipped}. Build its deep report below, then the assumptions appear here.</div>}
        {symbol && <DeepReportButton symbol={symbol} onBuilt={p.built} />}
      </section>

      {ready && <div style={{ display: "contents" }} aria-busy={p.loading}>
        <Part id="as-effect" title="What follows from the assumptions" note={`Projections of the model, ${ready.scenario} case. Price ₹${ready.price.toFixed(2)}.${ready.analyst_overrides ? "" : " No figure is overridden, so both lines are the same."}`}>
          <table className="as-t"><thead><tr><th className="dl-id">Forecast</th>{LENS.map(([h, u]) => <th key={h} className="n" title={u}>{h}<span className="as-own">{u}</span></th>)}</tr></thead>
            <tbody>{lens("Model alone", ready.before)}{lens("With overrides", ready.after, true)}</tbody></table>
        </Part>

        <Part id="as-paths" title="Growth and margin by segment and year" note={`Estimates, in % a year, ${ready.scenario} case. A solid underline is your own figure.`}>
          <table className="as-t"><thead><tr><th className="dl-id">Segment, metric</th>{ready.fiscal_years.map((y) => <th key={y} className="n">{fy(y)}</th>)}</tr></thead>
            <tbody>{ready.units.flatMap((u) => ([["revenue_growth", u.revenue_growth], ["margin", u.margin]] as [string, Cell[]][]).map(([metric, cells], i) => (
              <tr key={u.name + metric} className={i ? undefined : "grp"}><td className="dl-id"><b style={{ fontWeight: 600 }}>{u.name}</b><small>{label(metric)}</small></td>{cells.map((c) => cell(u.name, metric, c))}</tr>)))}</tbody></table>
        </Part>

        <Part id="as-inputs" title="Company-level inputs and segment multiples" note="Estimates that hold for every year and every case. × is a multiple.">
          <table className="as-t"><thead><tr><th className="dl-id">Input</th><th>Applies to</th><th className="n">Model</th><th className="n">In force</th></tr></thead>
            <tbody>{ready.scalars.map((s) => (
              <tr key={s.metric + s.unit}><td className="dl-id">{label(s.metric)}</td><td className="mut">{s.unit}</td><td className="n">{show(s.metric, s.system)}</td>
                <td className="n"><button className="as-cell" data-own={s.override_id ? "" : undefined} aria-label={`${label(s.metric)}, ${s.unit}: ${show(s.metric, s.active)}. Change it`} title="Click to override"
                                          onClick={() => p.open({ metric: s.metric, unit: s.unit, year: null, system: s.system, active: s.active })}>{show(s.metric, s.active)}</button></td></tr>))}</tbody></table>
        </Part>

        <Part id="as-own" title="Overrides in force" note="Your own figures, each with its reason. Reset returns to the model's estimate." plain={!ready.overrides.length}>
          {!ready.overrides.length ? <div className="tr-none"><b>None</b><span>Every assumption is the model's own estimate.</span></div> :
            <table className="as-t"><thead><tr><th className="dl-id">Assumption</th><th className="n">Model</th><th className="n">Yours</th><th>Reason</th><th><span className="sr-only">Undo</span></th></tr></thead>
              <tbody>{ready.overrides.map((o) => (
                <tr key={o.id ?? o.metric + o.unit}><td className="dl-id">{label(o.metric)}<small>{o.unit}{o.year ? `, ${fy(o.year)}` : ""}{o.scenario !== "All" ? `, ${o.scenario}` : ""}</small></td>
                  <td className="n">{show(o.metric, o.system)}</td><td className="n"><b>{show(o.metric, o.value)}</b></td><td className="why">{o.reason}</td>
                  <td>{o.id && <button className="dl-btn panel" style={{ whiteSpace: "nowrap" }} onClick={() => p.reset(o.id!)}>Reset to model</button>}</td></tr>))}</tbody></table>}
        </Part>

        <Part id="as-rank" title="Which assumptions matter most" note="Each estimate is moved on its own; the bar is how far the average value moves." plain>
          {p.ranking === null ? <div style={{ padding: "0 16px 14px" }}><Button variant="panel" disabled={p.rankBusy} onClick={p.rank}>{p.rankBusy ? "Testing each assumption…" : "Rank assumptions by effect on value"}</Button></div>
            : p.ranking.map((r) => (
              <div key={r.unit + r.metric} className="as-rank"><span>{r.unit}: {r.test}</span>
                <span className="bar"><i style={{ width: `${(r.swing_pct / Math.max(...p.ranking!.map((x) => x.swing_pct))) * 60}%` }} />{(r.swing_pct * 100).toFixed(1)}% (₹{rupee(r.low)}–{rupee(r.high)})</span></div>))}
        </Part>

        {p.history.length > 0 && <Part id="as-history" title="History" note="Every override ever made here, kept as it was.">
          <table className="as-t"><thead><tr><th className="dl-id">Assumption</th><th>Date</th><th className="n">Value</th><th>Status</th><th>Reason</th></tr></thead>
            <tbody>{p.history.map((h) => (
              <tr key={h.id}><td className="dl-id">{label(h.metric)}<small>{h.unit}{h.fiscal_year ? `, ${fy(h.fiscal_year)}` : ""}{h.scenario !== "All" ? `, ${h.scenario}` : ""}</small></td>
                <td style={{ whiteSpace: "nowrap" }}>{dmy(h.created_at)}</td><td className="n">{show(h.metric, h.value)}</td><td className={h.active ? undefined : "mut"}>{h.active ? "In force" : h.superseded_reason ?? "Retired"}</td><td className="why">{h.reason}</td></tr>))}</tbody></table>
        </Part>}
      </div>}

      {reports.length > 0 && <section className="dl-card" aria-label="Deep reports on file" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr)", gap: 10 }}>
        <div className="as-head"><b style={{ fontWeight: 600 }}>Deep reports on file</b><Field label="Search the reports" placeholder="Search a company" value={find} onChange={setFind} style={{ width: 220 }} />
          <span className="cnt">{some.length} of {reports.length}</span></div>
        <div className="as-reports">{some.map((r) => <button key={r.symbol} aria-pressed={r.symbol === symbol} title={`${r.company_name} · built ${dmy(r.built_at)}`} onClick={() => p.pick(r.symbol)}>{r.symbol}</button>)}
          {!found.length && <span className="dl-note">No report matches “{find.trim()}”.</span>}
          {!q && reports.length > FEW && <button className="dl-link" style={{ border: 0 }} onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${reports.length}`}</button>}</div>
      </section>}

      {p.target && <Change key={`${p.target.metric}:${p.target.unit}:${p.target.year}`} target={p.target} scenario={scenario} form={p.form} setForm={p.setForm} valid={p.valid} saving={p.saving} save={p.save} close={p.close} trial={p.trial} tryRange={p.tryRange} error={p.error} />}
    </>
  );
}
