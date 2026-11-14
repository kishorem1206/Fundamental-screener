// Anomalies: problems in the trades themselves (sells with no buy behind them, price jumps no split or
// bonus explains). A sale with no purchase is resolved on the Reconciliation page with an opening lot
// (never a made-up trade); splits and bonuses NSE recorded are already applied.
import { useState } from "react";
import { AMBER, BLUE, BORDER, CARD_BG, GREEN, LoadingDot, RED, openPfPage, tint, usePf } from "../shared";
import type { Anomaly } from "../types";

const SEVERITY = { critical: { c: RED, t: "red" }, warning: { c: AMBER, t: "amber" }, info: { c: BLUE, t: "blue" } } as const;

function AnomalyCard({ a }: { a: Anomaly }) {
  const s = SEVERITY[a.severity] ?? SEVERITY.info;
  return (
    <div className="rounded-xl p-5 space-y-3" style={{ background: CARD_BG, border: `1px solid ${tint(s.t, 0.25)}`, borderLeft: `3px solid ${s.c}` }}>
      <div className="flex items-center gap-2 flex-wrap">
        <span className="px-2 py-0.5 rounded text-[10px] font-bold" style={{ background: tint(s.t, 0.15), color: s.c }}>{a.severity.toUpperCase()}</span>
        <span className="text-xs uppercase tracking-widest text-slate-500 font-mono">{a.type.replace(/_/g, " ")}</span>
        <span className="font-mono font-bold text-slate-200 ml-auto">{a.symbol}</span>
      </div>
      <p className="text-sm text-slate-300 leading-relaxed">{a.description}</p>
      <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-1">Confidence</div>
        <div className="flex items-center gap-2"><div className="flex-1 h-1.5 rounded-full bg-white/[0.06] overflow-hidden"><div className="h-full rounded-full" style={{ width: `${a.confidence}%`, background: s.c }} /></div><span className="text-xs font-mono text-slate-400 w-8 text-right">{a.confidence}%</span></div>
      </div>
      <div className="grid sm:grid-cols-2 gap-3">
        <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-0.5">Impact</div><p className="text-sm text-slate-300">{a.impact}</p></div>
        <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-0.5">What to do</div><p className="text-sm text-slate-200 font-medium">{a.action}</p></div>
      </div>
      {a.type === "negative_inventory" && (
        <div className="pt-2" style={{ borderTop: "1px solid var(--pf-line)" }}>
          <button onClick={() => openPfPage("reconciliation")} className="px-3 py-1.5 rounded-lg text-xs font-medium"
                  style={{ background: tint("green", 0.12), color: GREEN, border: `1px solid ${tint("green", 0.25)}` }}>Resolve on the Reconciliation page</button>
        </div>)}
    </div>
  );
}

export default function Anomalies() {
  const { data, loading } = usePf<{ anomalies: Anomaly[] }>("/analytics/anomalies");
  const [tab, setTab] = useState<"All" | "Critical" | "Warning" | "Info">("All");
  const all = data?.anomalies ?? [];
  const count = (s: string) => all.filter((a) => a.severity === s).length;
  const shown = tab === "All" ? all : all.filter((a) => a.severity === tab.toLowerCase());
  return (
    <div className="space-y-5 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-xl font-semibold">Anomalies</h1><p className="text-sm text-slate-500 mt-0.5">Problems in your trade data. Splits and bonuses NSE recorded are already applied to your trades.</p></div>
      {loading && !data ? <LoadingDot label="Checking your trades…" /> : (
        <>
          <div className="grid grid-cols-3 gap-3">
            {[["Critical", count("critical"), RED], ["Warning", count("warning"), AMBER], ["Info", count("info"), BLUE]].map(([l, n, c]) => (
              <div key={l as string} className="pf-card p-4"><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">{l}</div><div className="text-2xl font-mono font-semibold" style={{ color: c as string }}>{n}</div></div>
            ))}
          </div>
          <div className="flex gap-1 p-1 rounded-lg w-fit" style={{ background: CARD_BG, border: `1px solid ${BORDER}` }}>
            {(["All", "Critical", "Warning", "Info"] as const).map((t) => <button key={t} onClick={() => setTab(t)} aria-pressed={tab === t} className={`px-3 py-1.5 text-xs rounded-md font-medium transition-colors ${tab === t ? "bg-emerald-500/20 text-emerald-400" : "text-slate-500 hover:text-slate-300"}`}>{t}</button>)}
          </div>
          {!shown.length ? (
            <div className="pf-card p-10 text-center"><div className="text-2xl mb-2" style={{ color: GREEN }}>✓</div><div className="text-sm text-slate-400">{all.length ? `No ${tab.toLowerCase()} anomalies.` : "Your trades add up: every sale has a buy behind it and no unexplained price jumps."}</div></div>
          ) : <div className="space-y-3">{shown.map((a, i) => <AnomalyCard key={`${a.symbol}-${a.type}-${i}`} a={a} />)}</div>}
        </>
      )}
    </div>
  );
}
