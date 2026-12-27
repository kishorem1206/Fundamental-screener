// R10: Your ratios. Your own formulas over a company's yearly figures (for example `cfo / pat`), saved for you and
// shown on every stock. The server checks each formula with the same language as My scripts. Price series are refused
// and nothing but the arithmetic runs. Backend: app/fundamental/calculations/user_ratios.py. Display only: none of
// this feeds a score.
import { useCallback, useEffect, useState } from "react";
import { scrollStop } from "../../../daylight/scrollStop";
import { req } from "../../../api/client";
import { fixed } from "../../lib/display";

interface Catalogue { ratios: Record<string, string>; fields: { name: string; about: string }[]; examples: { name: string; formula: string }[]; max: number }
interface Values { years: string[]; basis: string; ratios: { name: string; formula: string; values: (number | null)[]; error: string | null }[] }
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const dim = "var(--text-dim)";
const fmt = (v: number | null) => (v == null ? "—" : Math.abs(v) >= 1000 ? v.toLocaleString("en-IN", { maximumFractionDigits: 0 }) : fixed(v, Math.abs(v) >= 10 ? 1 : 2));

export function YourRatios({ stockId, years: showYears = 8 }: { stockId: string; years?: number }) {
  const [cat, setCat] = useState<Catalogue | null>(null);
  const [vals, setVals] = useState<Values | null>(null);
  const [edit, setEdit] = useState<{ old?: string; name: string; formula: string } | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    req<Catalogue>("/technical/chart/ratios").then(setCat).catch((e: Error) => setErr(e.message));
    req<Values>(`/technical/chart/ratios/values?symbol=${encodeURIComponent(stockId)}`).then(setVals).catch((e: Error) => setErr(e.message));
  }, [stockId]);
  useEffect(() => { setVals(null); load(); }, [load]);

  const test = (formula: string) => req<{ ok: boolean; error?: string }>("/technical/chart/ratios/check", { method: "POST", body: JSON.stringify({ formula }) })
    .then((r) => setCheck(r.ok ? "Looks right." : r.error ?? "Not valid"));
  const save = () => {
    if (!edit) return;
    req<{ ratios: Record<string, string> }>("/technical/chart/ratios", { method: "PUT", body: JSON.stringify({ name: edit.name, formula: edit.formula, old_name: edit.old }) })
      .then(() => { setEdit(null); setCheck(null); load(); }).catch((e: Error) => setCheck(e.message));
  };
  const remove = (name: string) => { if (window.confirm(`Delete “${name}”?`)) req(`/technical/chart/ratios/${encodeURIComponent(name)}`, { method: "DELETE" }).then(load); };

  const years = vals?.years.slice(-showYears) ?? [];
  const cut = vals ? vals.years.length - years.length : 0;
  return (
    <div className="rounded-lg p-3" style={{ border: "1px solid var(--border-subtle)", background: "var(--bg-card)" }} data-testid="your-ratios">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <p className="text-[13px] font-semibold" style={{ color: "var(--text-primary)" }}>Your ratios</p>
        <button className="stage-pill" onClick={() => { setEdit({ name: "", formula: "" }); setCheck(null); }} disabled={!!cat && Object.keys(cat.ratios).length >= cat.max}>New ratio</button>
      </div>
      {err && <p className="text-xs" style={{ color: "var(--accent-red)" }}>{err}</p>}
      {cat && !Object.keys(cat.ratios).length && !edit && (
        <p className="text-xs mb-2" style={{ color: dim }}>No ratios yet. Build one from the company's yearly figures, e.g.{" "}
          {cat.examples.map((x, i) => <button key={x.name} className="underline num" onClick={() => setEdit({ name: x.name, formula: x.formula })}>{x.formula}{i < cat.examples.length - 1 ? ", " : ""}</button>)}.</p>
      )}
      {edit && cat && (
        <div className="mb-3 space-y-1">
          <input aria-label="Ratio name" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} placeholder="Name" maxLength={40} className="w-full px-1 rounded text-xs" style={box} />
          <textarea aria-label="Ratio formula" value={edit.formula} onChange={(e) => { setEdit({ ...edit, formula: e.target.value }); setCheck(null); }} placeholder="e.g. cfo / pat" rows={2} maxLength={200}
                    className="num w-full px-1 rounded text-xs" style={box} />
          <div className="flex gap-1 items-center">
            <button className="stage-pill" onClick={() => test(edit.formula)}>Check</button>
            <button className="stage-pill" aria-pressed onClick={save} disabled={!edit.name.trim() || !edit.formula.trim()}>Save</button>
            <button className="stage-pill" onClick={() => { setEdit(null); setCheck(null); }}>Cancel</button>
            {check && <span className="text-xs" style={{ color: check === "Looks right." ? "var(--accent-green)" : "var(--accent-red)" }}>{check}</span>}
          </div>
          <details className="text-[11px]" style={{ color: dim }}>
            <summary className="cursor-pointer">Fields and functions</summary>
            <p className="mt-1">{cat.fields.map((f) => <span key={f.name} className="mr-2"><b className="num" style={{ color: "var(--text-secondary)" }}>{f.name}</b> {f.about};</span>)}</p>
            <p className="mt-1">Functions: prev(x, n) (n years back), change(x), sum(x, n), sma(x, n), abs, min, max, log, sqrt, nz(x, 0). Operators + − × ÷ ^, comparisons, a ? b : c. Lines `name = …` define a value; the last line is shown. ₹ crore unless stated.</p>
          </details>
        </div>
      )}
      {vals && !!vals.ratios.length && (
        <div className="overflow-x-auto" ref={scrollStop}>
          <table className="w-full num text-xs" aria-label="Your ratios by year">
            <thead><tr style={{ color: dim }}><th className="text-left font-normal">Ratio</th>{years.map((y) => <th key={y} className="text-right font-normal">FY{y.slice(2)}</th>)}<th /></tr></thead>
            <tbody>{vals.ratios.map((r) => (
              <tr key={r.name} style={{ borderTop: "1px solid var(--border-subtle)" }}>
                <td className="py-0.5 pr-2" title={r.formula} style={{ fontFamily: "var(--font-body)" }}>
                  <span style={{ color: "var(--text-primary)" }}>{r.name}</span><span className="block text-[10.5px] num" style={{ color: dim }}>{r.formula}</span></td>
                {r.error ? <td colSpan={years.length} style={{ color: "var(--accent-red)" }}>{r.error}</td>
                  : years.map((y, i) => <td key={y} className="text-right">{fmt(r.values[cut + i] ?? null)}</td>)}
                <td className="text-right whitespace-nowrap">
                  <button className="text-[10.5px] mr-1" style={{ color: dim }} onClick={() => { setEdit({ old: r.name, name: r.name, formula: r.formula }); setCheck(null); }}>edit</button>
                  <button className="text-[10.5px]" style={{ color: dim }} aria-label={`Delete ${r.name}`} onClick={() => remove(r.name)}>✕</button></td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
      <p className="metric-def mt-2">Your own formulas over Screener's yearly figures ({vals?.basis ?? "consolidated first"}), one value per fiscal year; saved for you and shown on every stock.
        Checked on the server: only arithmetic over the company's figures runs. Display only: none of this feeds a score.</p>
    </div>
  );
}
