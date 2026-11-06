// Allocation (framework section 14): everything owned across asset classes against your own
// targets, sector exposure against your limit, risk against your drawdown tolerance; your limits
// and targets; and the holdings no broker reports (gold, debt, cash, property) by hand or CSV.
import { useEffect, useState } from "react";
import { AMBER, BORDER, Card, GREEN, LoadingDot, PageHeader, RED, ThemedPage, fmtCurrency, invalidatePortfolio, pfPost, tint, usePf, usePrivacy } from "../shared";
import type { PortfolioResponse } from "../types";
import { CLASS_LABEL } from "./Review";

const CLASSES = ["EQUITY", "EQUITY_FUND", "DEBT", "GOLD", "CASH", "INTERNATIONAL", "CRYPTO", "OTHER"];
const BY_HAND = CLASSES.filter((c) => c !== "INTERNATIONAL" && c !== "CRYPTO");   // US shares and crypto have their own page
const field = { background: "rgb(255 255 255 / 0.04)", border: `1px solid ${BORDER}`, color: "var(--pf-text)" };
const n = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? "—" : v.toFixed(d));

export default function Allocation() {
  const { mask } = usePrivacy();
  const { data, loading } = usePf<PortfolioResponse>("");
  const [settings, setSettings] = useState<PortfolioResponse["settings"] | null>(null);
  const [manual, setManual] = useState({ name: "", asset_class: "GOLD", value: "" });
  const [csvSource, setCsvSource] = useState("DHAN_CSV");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setSettings(data.settings); }, [data]);

  const run = async (work: () => Promise<string>) => {
    setBusy(true); setMsg(null);
    try { setMsg({ ok: true, text: await work() }); invalidatePortfolio(); } catch (e) { setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) }); } finally { setBusy(false); }
  };
  if (loading && !data) return <LoadingDot label="Loading allocation…" />;
  const manualRows = data?.holdings.filter((h) => h.source === "MANUAL" && BY_HAND.includes(h.asset_class)) ?? [];   // US and crypto entries show on their own page

  return (
    <ThemedPage>
      <PageHeader eyebrow="Portfolio" title="Allocation" description="Everything you own across asset classes, against the targets you set. Nothing is judged against a target you have not set." />
      {msg && <div role={msg.ok ? "status" : "alert"} className="rounded-lg px-4 py-2.5 text-xs" style={{ background: tint(msg.ok ? "green" : "red", 0.08), border: `1px solid ${tint(msg.ok ? "green" : "red", 0.25)}`, color: msg.ok ? GREEN : RED }}>{msg.text}</div>}
      {data && !data.empty && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card title={<>Asset classes · {mask(fmtCurrency(data.total))}</>}>
            <table className="w-full text-xs"><tbody>
              {data.allocation!.map((a) => (
                <tr key={a.asset_class} style={{ borderTop: "1px solid var(--pf-line)" }}>
                  <td className="py-1.5 text-slate-300">{CLASS_LABEL[a.asset_class] ?? a.asset_class}</td>
                  <td className="py-1.5 text-right font-mono tabular-nums">{a.pct}%</td>
                  <td className="py-1.5 text-right font-mono tabular-nums text-slate-500">{a.target_pct === null ? "no target" : `target ${a.target_pct}%`}</td>
                  <td className="py-1.5 text-right" style={{ color: a.status === "on target" ? GREEN : a.status ? AMBER : "var(--pf-muted)" }}>{a.status ?? ""}</td>
                </tr>))}
            </tbody></table>
          </Card>
          <Card title="Sector exposure (share of equity)">
            <table className="w-full text-xs"><tbody>
              {data.sectors!.map((s) => (
                <tr key={s.sector} style={{ borderTop: "1px solid var(--pf-line)" }}>
                  <td className="py-1.5 text-slate-300">{s.sector}</td>
                  <td className="py-1.5 text-right font-mono tabular-nums" style={{ color: s.over_limit ? AMBER : "var(--pf-text)" }}>{n(s.pct_of_equity)}%{s.over_limit ? " over limit" : ""}</td>
                </tr>))}
            </tbody></table>
          </Card>
          <Card title="Risk">
            <div className="text-xs space-y-1.5 text-slate-400">
              {data.risk?.reason ? <div>{data.risk.reason}</div> : (<>
                <div>Volatility <b className="font-mono" style={{ color: "var(--pf-text)" }}>{n(data.risk?.volatility_pct)}%</b> a year</div>
                <div>Worst fall in the last year <b className="font-mono" style={{ color: data.risk?.within_drawdown_tolerance ? GREEN : RED }}>{n(data.risk?.max_fall_1y_pct)}%</b>{" "}
                  ({data.risk?.within_drawdown_tolerance ? "within" : "beyond"} your {data.settings.drawdown_tolerance_pct}% tolerance)</div>
                <div>Return over the year <span className="font-mono">{n(data.risk?.return_1y_pct)}%</span></div>
                <div className="text-slate-500">{data.risk?.basis}; prices to {data.prices_as_of}.</div>
              </>)}
            </div>
          </Card>
        </div>
      )}
      {settings && (
        <Card title="Your limits and targets">
          <div className="flex flex-wrap gap-3 text-xs items-center text-slate-400">
            {([["max_stock_pct", "Max per stock %"], ["max_sector_pct", "Max per sector %"], ["drawdown_tolerance_pct", "Drawdown tolerance %"]] as const).map(([k, l]) => (
              <label key={k} className="flex items-center gap-1.5">{l}
                <input type="number" value={settings[k]} onChange={(e) => setSettings({ ...settings, [k]: Number(e.target.value) })} className="rounded-md px-2 py-1 w-16" style={field} /></label>
            ))}
          </div>
          <div className="flex flex-wrap gap-3 text-xs items-center mt-3 text-slate-400">
            Targets %:
            {CLASSES.map((c) => (
              <label key={c} className="flex items-center gap-1.5">{CLASS_LABEL[c]}
                <input type="number" value={settings.targets?.[c] ?? ""} placeholder="—" className="rounded-md px-2 py-1 w-14" style={field}
                       onChange={(e) => { const t = { ...(settings.targets || {}) }; if (e.target.value === "") delete t[c]; else t[c] = Number(e.target.value); setSettings({ ...settings, targets: t }); }} /></label>
            ))}
            <button disabled={busy} className="px-3 py-1 rounded-md font-medium" style={{ background: tint("green", 0.15), color: GREEN, border: `1px solid ${tint("green", 0.25)}` }}
                    onClick={() => run(async () => { await pfPost("/settings", settings, "PUT"); return "Saved your limits and targets."; })}>Save</button>
          </div>
        </Card>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Holdings no broker reports">
          <div className="flex flex-wrap gap-2">
            <input placeholder="Name (e.g. Sovereign gold bonds)" value={manual.name} onChange={(e) => setManual({ ...manual, name: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-56" style={field} />
            <select value={manual.asset_class} onChange={(e) => setManual({ ...manual, asset_class: e.target.value })} aria-label="Asset class" className="rounded-md px-2 py-1.5 text-xs" style={field}>
              {BY_HAND.map((c) => <option key={c} value={c}>{CLASS_LABEL[c]}</option>)}
            </select>
            <input placeholder="Value ₹" value={manual.value} onChange={(e) => setManual({ ...manual, value: e.target.value })} className="rounded-md px-3 py-1.5 text-xs w-28" style={field} />
            <button disabled={busy || !manual.name || !Number(manual.value)} className="px-3 py-1.5 rounded-md text-xs font-medium disabled:opacity-40" style={{ background: tint("green", 0.15), color: GREEN, border: `1px solid ${tint("green", 0.25)}` }}
                    onClick={() => run(async () => { await pfPost("/manual", { name: manual.name, asset_class: manual.asset_class, value: Number(manual.value) }); setManual({ ...manual, name: "", value: "" }); return `Added ${manual.name}.`; })}>Add</button>
          </div>
          {manualRows.length > 0 && (
            <table className="w-full text-xs mt-3"><tbody>
              {manualRows.map((h) => (
                <tr key={h.id} style={{ borderTop: "1px solid var(--pf-line)" }}>
                  <td className="py-1.5 text-slate-300">{h.name}</td><td className="py-1.5 text-slate-500">{CLASS_LABEL[h.asset_class]}</td>
                  <td className="py-1.5 text-right font-mono">{mask(fmtCurrency(h.value))}</td>
                  <td className="py-1.5 text-right"><button className="underline text-slate-500" onClick={() => run(async () => { await pfPost(`/holdings/${h.id}`, undefined, "DELETE"); return `Removed ${h.name}.`; })}>remove</button></td>
                </tr>))}
            </tbody></table>
          )}
        </Card>
        <Card title="Holdings CSV and prices">
          <div className="flex flex-wrap items-center gap-2">
            <label className="px-3 py-1.5 rounded-md text-xs cursor-pointer text-slate-300" style={field}>
              Upload holdings CSV
              <input type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => {
                const f = e.target.files?.[0]; e.target.value = ""; if (!f) return;
                run(async () => {
                  const r = await fetch(`/api/portfolio/import/csv?source=${encodeURIComponent(csvSource)}`, { method: "POST", body: await f.text(), headers: { "Content-Type": "text/csv" } });
                  const b = await r.json(); if (!r.ok) throw new Error(b.detail ?? "Upload failed");
                  return `Read ${b.rows} rows (${b.matched_stocks} matched to listed stocks, ${b.skipped} skipped).`;
                });
              }} />
            </label>
            <select value={csvSource} onChange={(e) => setCsvSource(e.target.value)} aria-label="CSV from" className="rounded-md px-2 py-1.5 text-xs" style={field}>
              <option value="DHAN_CSV">from Dhan</option><option value="ZERODHA_CSV">from Zerodha console</option><option value="CSV">from another broker</option>
            </select>
            <button disabled={busy} className="px-3 py-1.5 rounded-md text-xs text-slate-300" style={field} title="Latest NSE close for every listed stock you hold and the latest AMFI NAV for every fund"
                    onClick={() => run(async () => { const r = await pfPost<{ updated: number; of: number; price_date: string | null; nav_date?: string | null }>("/reprice");
                      return `Repriced ${r.updated} of ${r.of} holdings at NSE's ${r.price_date ?? "latest"} close${r.nav_date ? ` and AMFI's ${r.nav_date} NAV` : ""}.`; })}>Refresh prices (NSE + AMFI)</button>
          </div>
          <p className="text-[11px] text-slate-500 mt-2">For a broker without an API. Funds are valued and classed by ISIN from AMFI's daily NAV file.</p>
        </Card>
      </div>
    </ThemedPage>
  );
}
