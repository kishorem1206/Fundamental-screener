// Projections: a wealth simulator from today's holdings, a monthly SIP and planned lump sums, at
// your own XIRR or a return you choose. Arithmetic only; nothing here predicts a return.
import { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Plus, Trash2 } from "lucide-react";
import { useExplain } from "../../../insights/useExplain";
import { BLUE, GREEN, LoadingDot, PageHeader, RED, ThemedPage, axisTick, fmtCurrency, fmtPct, usePf, usePrivacy } from "../shared";
import type { HoldingsResponse, OverviewData } from "../types";

const ORANGE = "var(--pf-orange)";
type Preset = "xirr" | "10" | "12" | "15" | "18" | "20" | "custom";
const PRESETS: { key: Preset; label: string }[] = [{ key: "xirr", label: "Your XIRR" }, { key: "10", label: "10%" }, { key: "12", label: "12%" }, { key: "15", label: "15%" },
  { key: "18", label: "18%" }, { key: "20", label: "20%" }, { key: "custom", label: "Custom" }];
const field = "w-full rounded-lg px-3 py-2 text-sm text-slate-200 outline-none transition focus:ring-1 focus:ring-emerald-500/20";
const fieldStyle = { background: "var(--pf-bg)", border: "1px solid var(--pf-border)" };

function Kpi({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: string }) {
  return <div className="pf-card p-4"><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">{label}</div><div className="text-2xl font-mono font-semibold tabular-nums" style={{ color: accent ?? "var(--pf-text)" }}>{value}</div>{sub && <div className="text-xs text-slate-500 mt-1">{sub}</div>}</div>;
}

function Tip({ active, payload, label }: { active?: boolean; payload?: { name: string; value: number; stroke: string }[]; label?: number }) {
  const { mask } = usePrivacy();
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl px-4 py-3 text-xs" style={{ background: "var(--pf-raised)", border: "1px solid var(--pf-border-strong)", boxShadow: "var(--pf-shadow)" }}>
      <p className="mb-2 uppercase tracking-widest text-slate-500">Month {label}</p>
      {payload.map((p) => <div key={p.name} className="flex items-center justify-between gap-4"><span className="flex items-center gap-1.5"><span className="inline-block h-2 w-2 rounded-full" style={{ background: p.stroke }} /><span className="text-slate-400">{p.name}</span></span><span className="font-mono tabular-nums text-slate-200">{mask(fmtCurrency(p.value ?? 0))}</span></div>)}
    </div>
  );
}

export default function Projections() {
  const { mask } = usePrivacy();
  const { data: ov, loading } = usePf<OverviewData>("/analytics/overview");
  const { data: held } = usePf<HoldingsResponse>("/analytics/holdings");
  const [years, setYears] = useState(5);
  const [preset, setPreset] = useState<Preset>("xirr");
  const [custom, setCustom] = useState(12);
  const [sip, setSip] = useState(10000);
  const [lumps, setLumps] = useState<{ id: number; month: number; year: number; amount: number }[]>([]);
  const [ls, setLs] = useState({ month: 1, year: 1, amount: 50000 });

  const mine = ov && !ov.empty && ov.xirr != null ? ov.xirr : null, xirr = mine ?? 12; // without an XIRR of your own the page starts from an assumed rate, and says so
  const rate = preset === "xirr" ? xirr : preset === "custom" ? custom : Number(preset);
  const current = (held?.holdings ?? []).reduce((s, h) => s + h.current_value, 0);
  const sim = useMemo(() => {
    const months = Math.max(1, years * 12), mr = (1 + rate / 100) ** (1 / 12) - 1;
    const points = Array.from({ length: months + 1 }, (_, m) => ({
      month: m, base: current * (1 + mr) ** m,
      sip: mr > 0 ? sip * (((1 + mr) ** m - 1) / mr) * (1 + mr) : sip * m,
      lump: lumps.reduce((acc, l) => { const start = (l.year - 1) * 12 + l.month; return m >= start ? acc + l.amount * (1 + mr) ** (m - start) : acc; }, 0),
    }));
    const last = points[points.length - 1];
    const value = last.base + last.sip + last.lump;
    const put = current + sip * months + lumps.reduce((a, l) => a + l.amount, 0);
    return { points, last, value, put, gain: value - put, gainPct: put ? ((value - put) / put) * 100 : 0, rows: points.filter((p) => p.month % 12 === 0 && p.month > 0) };
  }, [years, rate, sip, lumps, current]);

  useExplain("pf.projections", { ...(preset === "xirr" ? {} : { rate }), years, monthly: sip, lumps: lumps.map(({ month, year, amount }) => ({ month, year, amount })) });

  if (loading && !ov) return <LoadingDot label="Loading portfolio data..." />;
  return (
    <ThemedPage>
      <PageHeader eyebrow="Wealth simulator" title="Portfolio Projections" description="What today's holdings, a monthly SIP and planned lump sums grow to at a return you choose. Arithmetic, not a forecast." />
      <div className="pf-card p-5">
        <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">Simulation settings</div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block"><span className="block text-xs text-slate-500 mb-1.5">Duration (years)</span>
            <input type="number" min={1} max={40} value={years} onChange={(e) => setYears(Math.max(1, Math.min(40, Number(e.target.value) || 1)))} className={field} style={fieldStyle} /></label>
          <label className="block"><span className="block text-xs text-slate-500 mb-1.5">Return assumption</span>
            <select value={preset} onChange={(e) => setPreset(e.target.value as Preset)} className={field} style={fieldStyle}>{PRESETS.map((p) => <option key={p.key} value={p.key}>{p.key === "xirr" && mine == null ? "12% (no XIRR yet)" : p.label}</option>)}</select></label>
          <label className="block"><span className="block text-xs text-slate-500 mb-1.5">Return a year (%)</span>
            <input type="number" step={0.1} value={preset === "custom" ? custom : Number(rate.toFixed(2))} readOnly={preset !== "custom"} onChange={(e) => setCustom(Number(e.target.value) || 0)} className={field} style={fieldStyle} />
            {preset === "xirr" && <span className="mt-1 block text-[10px] text-slate-600">{mine == null ? "Assumed: your trades give no XIRR yet" : "Your XIRR over all your trades"}</span>}</label>
          <label className="block"><span className="block text-xs text-slate-500 mb-1.5">Monthly SIP (₹)</span>
            <input type="number" min={0} step={500} value={sip} onChange={(e) => setSip(Math.max(0, Number(e.target.value) || 0))} className={field} style={fieldStyle} /></label>
        </div>
        <div className="mt-5 pt-5" style={{ borderTop: "1px solid var(--pf-line)" }}>
          <div className="text-xs uppercase tracking-widest text-slate-500 mb-3">Lump sums</div>
          <div className="flex flex-wrap items-end gap-3">
            <label><span className="block text-[11px] text-slate-600 mb-1">Month</span>
              <select value={ls.month} onChange={(e) => setLs({ ...ls, month: Number(e.target.value) })} className="rounded-lg px-2 py-2 text-sm text-slate-200 outline-none" style={fieldStyle}>{Array.from({ length: 12 }, (_, i) => <option key={i} value={i + 1}>Month {i + 1}</option>)}</select></label>
            <label><span className="block text-[11px] text-slate-600 mb-1">Year</span>
              <select value={ls.year} onChange={(e) => setLs({ ...ls, year: Number(e.target.value) })} className="rounded-lg px-2 py-2 text-sm text-slate-200 outline-none" style={fieldStyle}>{Array.from({ length: years }, (_, i) => <option key={i} value={i + 1}>Year {i + 1}</option>)}</select></label>
            <label><span className="block text-[11px] text-slate-600 mb-1">Amount (₹)</span>
              <input type="number" min={0} step={1000} value={ls.amount} onChange={(e) => setLs({ ...ls, amount: Math.max(0, Number(e.target.value) || 0) })} className="w-36 rounded-lg px-3 py-2 text-sm text-slate-200 outline-none" style={fieldStyle} /></label>
            <button type="button" onClick={() => ls.amount > 0 && setLumps([...lumps, { id: Date.now(), ...ls }])} className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/30 px-4 py-2 text-sm font-medium text-emerald-400 transition hover:bg-emerald-500/30"><Plus className="h-4 w-4" />Add</button>
          </div>
          {lumps.length > 0 && (
            <ul className="mt-3 space-y-2">{lumps.map((l) => (
              <li key={l.id} className="flex items-center justify-between rounded-lg px-4 py-2 text-sm" style={{ border: "1px solid var(--pf-line)", background: "rgb(255 255 255 / 0.02)" }}>
                <span className="text-slate-400">Year {l.year}, month {l.month} — <span className="font-mono text-slate-200">{mask(fmtCurrency(l.amount))}</span></span>
                <button type="button" onClick={() => setLumps(lumps.filter((x) => x.id !== l.id))} aria-label="Remove" className="text-slate-600 transition hover:text-red-400"><Trash2 className="h-4 w-4" /></button>
              </li>))}</ul>
          )}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi label="Current Value" value={mask(fmtCurrency(current))} sub="Your holdings today" />
        <Kpi label="Base Growth" value={mask(fmtCurrency(sim.last.base))} sub="From today's value alone" accent={ORANGE} />
        <Kpi label="SIP Impact" value={mask(fmtCurrency(sim.last.sip))} sub={`₹${sip.toLocaleString("en-IN")} a month`} accent={GREEN} />
        <Kpi label="Lump Sum Impact" value={mask(fmtCurrency(sim.last.lump))} sub={`${lumps.length} addition${lumps.length === 1 ? "" : "s"}`} accent={BLUE} />
      </div>
      <div className="pf-card p-5">
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">Projected value ({years}Y)</div><div className="text-3xl font-mono font-semibold tabular-nums" style={{ color: GREEN }}>{mask(fmtCurrency(sim.value))}</div><div className="text-xs text-slate-500 mt-1">At {rate.toFixed(2)}% a year</div></div>
          <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">Total put in</div><div className="text-3xl font-mono font-semibold tabular-nums text-slate-200">{mask(fmtCurrency(sim.put))}</div><div className="text-xs text-slate-500 mt-1">Today's value + SIP + lump sums</div></div>
          <div><div className="text-xs uppercase tracking-widest text-slate-500 mb-2">Projected gain</div><div className="text-3xl font-mono font-semibold tabular-nums" style={{ color: sim.gain >= 0 ? GREEN : RED }}>{mask(fmtCurrency(sim.gain))}</div><div className="text-xs mt-1 font-mono" style={{ color: sim.gain >= 0 ? GREEN : RED }}>{fmtPct(sim.gainPct)}</div></div>
        </div>
      </div>
      <div className="pf-card p-5">
        <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">Wealth build-up over time</div>
        <ResponsiveContainer width="100%" height={340}>
          <AreaChart data={sim.points} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
            <defs>{[["pfBase", ORANGE], ["pfSip", GREEN], ["pfLump", BLUE]].map(([id, c]) => <linearGradient key={id} id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={c} stopOpacity={0.4} /><stop offset="100%" stopColor={c} stopOpacity={0.02} /></linearGradient>)}</defs>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
            <XAxis dataKey="month" tickFormatter={(m: number) => (m % 12 === 0 ? `Y${m / 12}` : "")} tick={axisTick} axisLine={false} tickLine={false} />
            <YAxis tickFormatter={(v) => mask(fmtCurrency(v))} tick={axisTick} axisLine={false} tickLine={false} width={72} />
            <Tooltip content={<Tip />} />
            <Area type="monotone" dataKey="base" name="Base growth" stroke={ORANGE} fill="url(#pfBase)" strokeWidth={2} dot={false} />
            <Area type="monotone" dataKey="sip" name="SIP" stroke={GREEN} fill="url(#pfSip)" strokeWidth={2} dot={false} />
            <Area type="monotone" dataKey="lump" name="Lump sums" stroke={BLUE} fill="url(#pfLump)" strokeWidth={2} dot={false} />
          </AreaChart>
        </ResponsiveContainer>
        <div className="mt-3 flex flex-wrap items-center gap-5 text-xs text-slate-500">{[["Base growth", ORANGE], ["SIP", GREEN], ["Lump sums", BLUE]].map(([l, c]) => <span key={l} className="flex items-center gap-1.5"><span className="inline-block h-2 w-2 rounded-full" style={{ background: c }} />{l}</span>)}</div>
      </div>
      <div className="pf-card p-5">
        <div className="text-xs uppercase tracking-widest text-slate-500 mb-4">Year by year</div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr style={{ borderBottom: "1px solid var(--pf-line)" }}>{["Year", "Base growth", "SIP", "Lump sums", "Total projected", "Return"].map((h) => <th key={h} className="pb-2 text-left text-xs uppercase tracking-widest text-slate-500 font-normal pr-6">{h}</th>)}</tr></thead>
            <tbody>{sim.rows.map((p) => {
              const total = p.base + p.sip + p.lump, months = p.month;
              const put = current + sip * months + lumps.filter((l) => (l.year - 1) * 12 + l.month <= months).reduce((a, l) => a + l.amount, 0);
              return (
                <tr key={p.month} style={{ borderBottom: "1px solid var(--pf-line)" }}>
                  <td className="py-2.5 pr-6 font-mono text-slate-400">Y{months / 12}</td>
                  <td className="py-2.5 pr-6 font-mono" style={{ color: ORANGE }}>{mask(fmtCurrency(p.base))}</td>
                  <td className="py-2.5 pr-6 font-mono" style={{ color: GREEN }}>{mask(fmtCurrency(p.sip))}</td>
                  <td className="py-2.5 pr-6 font-mono" style={{ color: BLUE }}>{mask(fmtCurrency(p.lump))}</td>
                  <td className="py-2.5 pr-6 font-mono font-semibold text-slate-200">{mask(fmtCurrency(total))}</td>
                  <td className="py-2.5 font-mono" style={{ color: total >= put ? GREEN : RED }}>{fmtPct(put ? ((total - put) / put) * 100 : 0)}</td>
                </tr>
              );
            })}</tbody>
          </table>
        </div>
      </div>
    </ThemedPage>
  );
}
