// Alerts manager (W7): every alert the user set, on any stock, with pause / resume, edit and delete, and the log of
// when they fired and how each was delivered.
import { useEffect, useState } from "react";
import { alertEvents, checkAlertsNow, deleteAlert, listAlerts, markAlertsSeen, updateAlert, type AlertEvent, type ChartAlert } from "../chartApi";
import { SidePanel } from "../panels/SidePanel";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const OPW: Record<string, string> = { crossing: "crossing", crossing_up: "crossing up", crossing_down: "crossing down", greater: "greater than", less: "less than",
  entering_channel: "entering", exiting_channel: "exiting", moving_up_pct: "moving up", moving_down_pct: "moving down" };
const STATUS: Record<string, string> = { active: "var(--up-t)", paused: "var(--text-dim)", triggered: "var(--sel-fg)", expired: "var(--text-dim)", error: "var(--accent-red)" };

export function describe(a: ChartAlert): string {
  const c = a.condition;
  const src = c.source.type === "price" ? "Price" : (c.source.id ?? "").toUpperCase();
  const tgt = c.op.startsWith("moving_") ? `${c.pct}% in ${c.bars} candles` : c.target.type === "value" ? String(c.target.value) : c.target.type === "drawing" ? "a drawing" : (c.target.id ?? "").toUpperCase();
  return `${src} ${OPW[c.op] ?? c.op} ${tgt}`;
}

export function AlertsPanel({ onEdit, onOpen, onClose, refresh }: { onEdit: (a: ChartAlert) => void; onOpen: (symbol: string) => void; onClose: () => void; refresh: number }) {
  const [alerts, setAlerts] = useState<ChartAlert[]>([]);
  const [events, setEvents] = useState<AlertEvent[]>([]);
  const [tab, setTab] = useState<"alerts" | "log">("alerts");
  const [note, setNote] = useState<string | null>(null);
  const load = () => { listAlerts().then((r) => setAlerts(r.alerts)).catch(() => {}); alertEvents(0).then((r) => setEvents(r.events)).catch(() => {}); };
  useEffect(() => { load(); markAlertsSeen().catch(() => {}); }, [refresh]);   // eslint-disable-line react-hooks/exhaustive-deps
  const tabBtn = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", borderBottom: on ? "2px solid var(--accent-gold-bright)" : "2px solid transparent" });
  return (
    <SidePanel label="Alerts" title={<>Alerts</>} onClose={onClose}>
      <div className="flex gap-3 mb-2"><div className="flex gap-3" role="tablist" aria-label="Alerts">
        <button role="tab" aria-selected={tab === "alerts"} className="py-1" style={tabBtn(tab === "alerts")} onClick={() => setTab("alerts")}>Alerts ({alerts.length})</button>
        <button role="tab" aria-selected={tab === "log"} className="py-1" style={tabBtn(tab === "log")} onClick={() => setTab("log")}>Log ({events.length})</button></div>
        <button className="ml-auto stage-pill px-2" onClick={() => checkAlertsNow().then((r) => { setNote(`${r.fired} fired`); load(); })}>Check now</button>
      </div>
      {note && <p className="mb-1" style={{ color: "var(--text-dim)" }}>{note}</p>}
      {tab === "alerts" && (alerts.length ? alerts.map((a) => (
        <div key={a.id} className="py-1.5" style={row} aria-label={`Alert ${a.id}`}>
          <div className="flex items-center gap-2">
            <button className="font-medium" onClick={() => onOpen(a.symbol)} title="Open on the chart">{a.symbol.replace(/^IDX:/, "")}</button>
            <span style={{ color: "var(--text-dim)" }}>{a.tf}</span>
            <span className="ml-auto tr-chip"><i style={{ background: STATUS[a.status] }} />{a.status}</span>
          </div>
          <p>{describe(a)}{a.message ? ` · ${a.message}` : ""}</p>
          <p style={{ color: "var(--text-dim)" }}>{a.frequency.replace(/_/g, " ")}{a.expires_at ? ` · until ${a.expires_at.slice(0, 10)}` : ""}{a.notify.email ? " · email" : ""}</p>
          <div className="flex gap-1 mt-1">
            {(a.status === "active" || a.status === "paused") && <button className="stage-pill" onClick={() => updateAlert(a.id, { status: a.status === "active" ? "paused" : "active" }).then(load)}>{a.status === "active" ? "Pause" : "Resume"}</button>}
            <button className="stage-pill" onClick={() => onEdit(a)}>Edit</button>
            <button className="stage-pill ml-auto" style={{ color: "var(--dn-t)" }} onClick={() => deleteAlert(a.id).then(load)}>Delete</button>
          </div>
        </div>
      )) : <p style={{ color: "var(--text-dim)" }}>No alerts yet. Use Alert on the top bar, or select a drawing and choose Alert.</p>)}
      {tab === "log" && (events.length ? events.map((e) => (
        <div key={e.id} className="py-1" style={row}>
          <p style={{ color: "var(--text-dim)" }}>{e.fired_at.slice(0, 16).replace("T", " ")} UTC</p>
          <p>{e.text}</p>
          {"email" in e.delivery && <p style={{ color: "var(--text-dim)" }}>Email: {String(e.delivery.email)}</p>}
        </div>
      )) : <p style={{ color: "var(--text-dim)" }}>Nothing has fired yet.</p>)}
    </SidePanel>
  );
}
