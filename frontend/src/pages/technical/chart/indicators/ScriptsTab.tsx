// My scripts (W6): the user's own formulas. Write, check, save (per user), add to the chart, delete. The formula
// language is arithmetic over the candles only; the server checks it and nothing else is ever run.
import { useEffect, useState } from "react";
import { checkScript, deleteScript, listScripts, saveScript, type IndicatorSpec, type Script } from "../chartApi";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const EXAMPLES: [string, string, "own" | "price"][] = [
  ["EMA spread", "fast = ema(close, 20)\nslow = ema(close, 50)\nplot spread = fast - slow", "own"],
  ["Range %", "plot range_pct = (high - low) / close * 100", "own"],
  ["Mid of 20-day channel", "plot mid = (highest(high, 20) + lowest(low, 20)) / 2", "price"],
  ["RSI of OBV-like flow", "flow = sum(change(close) > 0 ? volume : -volume, 20)\nplot r = rsi(flow, 14)", "own"],
];
const HELP = "Series: open high low close volume hl2 hlc3 ohlc4. Functions: sma ema rma wma rsi(x,n) atr(n) highest lowest stdev sum roc(x,n) change(x[,n]) prev(x,n) abs min max log sqrt cross_up cross_down nz. Operators: + − * / ^ < > <= >= == != && || ! and a ? b : c. Lines `name = …` define a value; `plot name = …` draws it.";

export function ScriptsTab({ onAdd }: { onAdd: (spec: Omit<IndicatorSpec, "key" | "color">) => void }) {
  const [scripts, setScripts] = useState<Script[]>([]);
  const [name, setName] = useState("My script");
  const [code, setCode] = useState(EXAMPLES[0][1]);
  const [pane, setPane] = useState<"own" | "price">("own");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const reload = () => listScripts().then((r) => setScripts(r.scripts)).catch(() => {});
  useEffect(() => { reload(); }, []);
  const check = () => checkScript(code).then((r) => setMsg(r.ok ? { ok: true, text: `OK: draws ${r.plots?.join(", ")}` } : { ok: false, text: r.error ?? "error" })).catch((e: Error) => setMsg({ ok: false, text: e.message }));
  const save = () => saveScript(name, code, pane).then((s) => { setMsg({ ok: true, text: `Saved “${s.name}”: draws ${s.plots?.join(", ")}` }); reload(); }).catch((e: Error) => setMsg({ ok: false, text: e.message }));
  const add = (s: { name: string; code: string; pane: string }) => onAdd({ id: "script", params: { code: s.code, pane: s.pane, name: s.name }, visible: true });
  return (
    <div className="flex gap-3 h-full">
      <div className="w-56 shrink-0 overflow-auto">
        <p className="eyebrow mb-1">Saved ({scripts.length})</p>
        {!scripts.length && <p className="text-xs" style={{ color: "var(--text-dim)" }}>None yet.</p>}
        {scripts.map((s) => (
          <div key={s.name} className="flex items-center gap-1 py-0.5">
            <button className="flex-1 text-left truncate" title="Edit" onClick={() => { setName(s.name); setCode(s.code); setPane(s.pane); setMsg(null); }}>{s.name}</button>
            <button className="text-xs stage-pill px-1.5" onClick={() => add(s)} aria-label={`Add ${s.name} to the chart`}>Add</button>
            <button className="text-xs" style={{ color: "var(--accent-red)" }} aria-label={`Delete ${s.name}`} onClick={() => deleteScript(s.name).then(reload).catch(() => {})}>✕</button>
          </div>
        ))}
        <p className="eyebrow mt-3 mb-1">Examples</p>
        {EXAMPLES.map(([n, c, p]) => <button key={n} className="block text-left py-0.5" onClick={() => { setName(n); setCode(c); setPane(p); setMsg(null); }}>{n}</button>)}
      </div>
      <div className="flex-1 min-w-0 flex flex-col gap-2">
        <div className="flex gap-2 items-center">
          <input aria-label="Script name" value={name} onChange={(e) => setName(e.target.value)} className="px-2 py-1 rounded flex-1" style={box} />
          <select aria-label="Script pane" value={pane} onChange={(e) => setPane(e.target.value as "own" | "price")} className="px-1 py-1 rounded" style={box}>
            <option value="own">Own pane</option><option value="price">On the price</option>
          </select>
        </div>
        <textarea aria-label="Script code" value={code} onChange={(e) => setCode(e.target.value)} rows={9} spellCheck={false} className="px-2 py-1 rounded font-mono text-xs flex-1" style={box} />
        <div className="flex gap-2 items-center">
          <button className="stage-pill" onClick={check}>Check</button>
          <button className="stage-pill" onClick={save} disabled={!name.trim()}>Save</button>
          <button className="stage-pill" onClick={() => add({ name, code, pane })}>Add to chart</button>
          {msg && <span className="text-xs" style={{ color: msg.ok ? "#22c55e" : "var(--accent-red)" }}>{msg.text}</span>}
        </div>
        <p className="text-xs" style={{ color: "var(--text-dim)" }}>{HELP}</p>
      </div>
    </div>
  );
}
