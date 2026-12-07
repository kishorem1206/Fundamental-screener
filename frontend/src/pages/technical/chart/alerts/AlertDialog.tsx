// Create or edit an alert (W7): on the price or an indicator line of this chart, against a value, another indicator
// line or a drawing; how often it may fire, expiry, message and how to notify. "Alert me when…" lets a free model
// (Groq/Gemini, never Claude) fill the form from words; the user checks and saves it.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { createAlert, listAlerts, parseAlert, testAlertEmail, updateAlert, type AlertCondition, type AlertFrequency, type AlertOp, type ChartAlert,
  type IndicatorSpec } from "../chartApi";
import type { Drawing } from "../drawings/tools";

const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const OPS: { id: AlertOp; label: string }[] = [
  { id: "crossing", label: "Crossing" }, { id: "crossing_up", label: "Crossing up" }, { id: "crossing_down", label: "Crossing down" },
  { id: "greater", label: "Greater than" }, { id: "less", label: "Less than" }, { id: "entering_channel", label: "Entering channel" },
  { id: "exiting_channel", label: "Exiting channel" }, { id: "moving_up_pct", label: "Moving up %" }, { id: "moving_down_pct", label: "Moving down %" },
];
const FREQ: { id: AlertFrequency; label: string }[] = [
  { id: "once", label: "Only once" }, { id: "once_per_bar", label: "Once per bar" }, { id: "once_per_bar_close", label: "Once per bar close" }, { id: "every_time", label: "Every time (each minute it holds)" },
];
const ALERTABLE = new Set(["hline", "horizontal_ray", "trendline", "ray", "extended_line", "info_line", "trend_angle", "channel", "flat_channel", "disjoint_channel", "rect", "price_range"]);
const CHANNELS = new Set(["channel", "flat_channel", "disjoint_channel", "rect", "price_range"]);
const isoLocal = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);

export function AlertDialog({ symbol, tf, specs, drawings, labelOf, lastClose, initial, drawingId, onClose, onSaved }: {
  symbol: string; tf: string; specs: IndicatorSpec[]; drawings: Drawing[]; labelOf: (id: string) => string; lastClose?: number;
  initial?: ChartAlert; drawingId?: string; onClose: () => void; onSaved?: (a: ChartAlert) => void;
}) {
  const drawable = drawings.filter((d) => ALERTABLE.has(d.kind));
  const [cond, setCond] = useState<AlertCondition>(initial?.condition ?? (drawingId
    ? { source: { type: "price" }, op: CHANNELS.has(drawings.find((d) => d.id === drawingId)?.kind ?? "") ? "entering_channel" : "crossing", target: { type: "drawing", drawing_id: drawingId } }
    : { source: { type: "price" }, op: "crossing", target: { type: "value", value: lastClose ? Math.round(lastClose * 100) / 100 : 0 } }));
  const [freq, setFreq] = useState<AlertFrequency>(initial?.frequency ?? "once");
  const [alertTf, setAlertTf] = useState(initial?.tf ?? tf);
  const [expires, setExpires] = useState(initial?.expires_at ? isoLocal(new Date(initial.expires_at)) : isoLocal(new Date(Date.now() + 60 * 86400000)));
  const [message, setMessage] = useState(initial?.message ?? "");
  const [notify, setNotify] = useState(initial?.notify ?? { popup: true, sound: true, email: false });
  const [words, setWords] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [emailReady, setEmailReady] = useState<boolean | null>(null);
  useEffect(() => { listAlerts().then((r) => setEmailReady(r.email_ready)).catch(() => {}); }, []);

  const specVal = (key: string) => { const s = specs.find((x) => x.key === key); return s ? { id: s.id, params: Object.fromEntries(Object.entries(s.params).filter(([, v]) => typeof v !== "object")) } : null; };
  const srcKey = cond.source.type === "price" ? "price" : specs.find((s) => s.id === cond.source.id)?.key ?? "price";
  const op = cond.op;
  const channel = op === "entering_channel" || op === "exiting_channel";
  const moving = op === "moving_up_pct" || op === "moving_down_pct";
  const tgtSel = cond.target.type === "value" ? "value" : cond.target.type === "drawing" ? `d:${cond.target.drawing_id}` : `i:${specs.find((s) => s.id === cond.target.id)?.key ?? ""}`;

  const interpret = () => {
    if (!words.trim()) return;
    setBusy(true); setNote(null);
    parseAlert(words).then((r) => {
      if (r.error) setNote({ ok: false, text: r.error });
      else if (r.question) setNote({ ok: false, text: r.question });
      else if (r.condition) {
        setCond(r.condition); if (r.frequency) setFreq(r.frequency); if (r.tf) setAlertTf(r.tf);
        setNote({ ok: true, text: `${r.explain ?? "Filled in"} (free model: ${r.provider}). Check the fields, then create.` });
      }
    }).catch((e: Error) => setNote({ ok: false, text: e.message })).finally(() => setBusy(false));
  };
  const save = () => {
    setBusy(true); setNote(null);
    const body = { symbol, tf: alertTf, condition: cond, frequency: freq, expires_at: expires ? new Date(expires).toISOString() : null, message, notify };
    (initial ? updateAlert(initial.id, body) : createAlert(body)).then((a) => { onSaved?.(a); onClose(); })
      .catch((e: Error) => setNote({ ok: false, text: e.message })).finally(() => setBusy(false));
  };
  const field = "flex items-center justify-between gap-3";
  return createPortal(
    <div className="fixed inset-0 z-[90] flex items-start justify-center pt-20" style={{ background: "rgba(0,0,0,0.4)" }} onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-label={initial ? "Edit alert" : "Create alert"} className="w-[30rem] rounded-lg shadow-2xl text-sm" style={box}>
        <div className="flex items-center justify-between px-4 pt-3"><p className="font-medium">{initial ? "Edit alert" : "Create alert"} on {symbol.replace(/^IDX:/, "")}</p>
          <button onClick={onClose} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button></div>
        <div className="px-4 py-3 flex flex-col gap-2 max-h-[70vh] overflow-auto">
          <div className="flex gap-2">
            <input aria-label="Alert me when" value={words} onChange={(e) => setWords(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") interpret(); }}
                   placeholder="Alert me when… (e.g. price crosses above 1,500)" className="px-2 py-1 rounded flex-1" style={box} />
            <button className="stage-pill" onClick={interpret} disabled={busy || !words.trim()}>Fill in</button>
          </div>
          <label className={field}><span>Condition</span>
            <select aria-label="Source" value={srcKey} style={box} className="px-1 py-0.5 rounded w-60" onChange={(e) => {
              const v = e.target.value; const sv = specVal(v);
              setCond({ ...cond, source: v === "price" || !sv ? { type: "price" } : { type: "indicator", ...sv, line: null } });
            }}>
              <option value="price">Price ({symbol.replace(/^IDX:/, "")})</option>
              {specs.map((s) => <option key={s.key} value={s.key}>{labelOf(s.id)}</option>)}
            </select>
          </label>
          <label className={field}><span>Operator</span>
            <select aria-label="Operator" value={op} style={box} className="px-1 py-0.5 rounded w-60" onChange={(e) => {
              const o = e.target.value as AlertOp;
              const firstChannel = drawable.find((d) => CHANNELS.has(d.kind));
              setCond({ ...cond, op: o, ...(o.endsWith("_channel") && firstChannel ? { target: { type: "drawing", drawing_id: firstChannel.id } } : {}),
                        ...(o.startsWith("moving_") ? { pct: cond.pct ?? 2, bars: cond.bars ?? 5 } : {}) });
            }}>
              {OPS.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
            </select>
          </label>
          {moving ? (
            <div className="flex gap-2 items-center justify-end">
              <input aria-label="Percent" type="number" value={cond.pct ?? ""} onChange={(e) => setCond({ ...cond, pct: Number(e.target.value) })} className="w-20 px-1 rounded" style={box} />% in
              <input aria-label="Candles" type="number" value={cond.bars ?? ""} onChange={(e) => setCond({ ...cond, bars: Number(e.target.value) })} className="w-16 px-1 rounded" style={box} />candles
            </div>
          ) : (
            <label className={field}><span>{channel ? "Channel" : "Value"}</span>
              <span className="flex gap-1 w-60">
                <select aria-label="Target" value={tgtSel} style={box} className="px-1 py-0.5 rounded flex-1" onChange={(e) => {
                  const v = e.target.value;
                  if (v === "value") setCond({ ...cond, target: { type: "value", value: lastClose ?? 0 } });
                  else if (v.startsWith("d:")) setCond({ ...cond, target: { type: "drawing", drawing_id: v.slice(2) } });
                  else { const sv = specVal(v.slice(2)); if (sv) setCond({ ...cond, target: { type: "indicator", ...sv, line: null } }); }
                }}>
                  {!channel && <option value="value">Value</option>}
                  {!channel && specs.map((s) => <option key={s.key} value={`i:${s.key}`}>{labelOf(s.id)}</option>)}
                  {drawable.filter((d) => !channel || CHANNELS.has(d.kind)).map((d) => <option key={d.id} value={`d:${d.id}`}>Drawing: {d.kind.replace(/_/g, " ")}</option>)}
                </select>
                {cond.target.type === "value" && <input aria-label="Value" type="number" step="any" value={cond.target.value ?? ""} onChange={(e) => setCond({ ...cond, target: { type: "value", value: Number(e.target.value) } })} className="w-24 px-1 rounded" style={box} />}
              </span>
            </label>
          )}
          <label className={field}><span>Timeframe</span><input aria-label="Timeframe" value={alertTf} onChange={(e) => setAlertTf(e.target.value)} className="w-60 px-1 rounded" style={box} /></label>
          <label className={field}><span>Trigger</span>
            <select aria-label="Frequency" value={freq} onChange={(e) => setFreq(e.target.value as AlertFrequency)} className="w-60 px-1 py-0.5 rounded" style={box}>{FREQ.map((f) => <option key={f.id} value={f.id}>{f.label}</option>)}</select>
          </label>
          <label className={field}><span>Expires</span><input aria-label="Expires" type="datetime-local" value={expires} onChange={(e) => setExpires(e.target.value)} className="w-60 px-1 rounded" style={box} /></label>
          <label className={field}><span>Message</span><input aria-label="Message" value={message} onChange={(e) => setMessage(e.target.value)} className="w-60 px-1 rounded" style={box} /></label>
          <div className="flex flex-wrap gap-3 items-center">
            <span>Notify:</span>
            <label className="flex items-center gap-1"><input type="checkbox" checked={notify.popup} onChange={(e) => setNotify({ ...notify, popup: e.target.checked })} />Pop-up</label>
            <label className="flex items-center gap-1"><input type="checkbox" checked={notify.sound} onChange={(e) => setNotify({ ...notify, sound: e.target.checked })} />Sound</label>
            <label className="flex items-center gap-1"><input type="checkbox" aria-label="Email" checked={notify.email} onChange={(e) => setNotify({ ...notify, email: e.target.checked })} />Email</label>
            {emailReady === false && <span className="text-xs" style={{ color: "var(--text-dim)" }}>Email needs SMTP_USER and SMTP_APP_PASSWORD in backend/.env</span>}
            {emailReady && <button className="text-xs underline" onClick={() => testAlertEmail().then((r) => setNote({ ok: r.result === "sent", text: `Test email: ${r.result}` }))}>Send a test email</button>}
          </div>
          <p className="text-xs" style={{ color: "var(--text-dim)" }}>Checked every minute while NSE is open and the app is running. An alert is your own condition, not advice.</p>
          {note && <p className="text-xs" style={{ color: note.ok ? "#22c55e" : "var(--accent-red)" }}>{note.text}</p>}
        </div>
        <div className="flex justify-end gap-2 px-4 pb-3">
          <button className="stage-pill" onClick={onClose}>Cancel</button>
          <button className="stage-pill" onClick={save} disabled={busy} style={{ color: "var(--accent-gold-bright)" }}>{initial ? "Save" : "Create"}</button>
        </div>
      </div>
    </div>, document.body);
}
