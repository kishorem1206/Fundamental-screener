// Benchmarks: your XIRR against the XIRR the same cash, on the same dates, would have earned in
// each Nifty index (from the stored index closes), and what that cash would be worth today.
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AMBER, BORDER, LoadingDot, MUTED, RED, axisTick, clr, fmtCurrency, fmtPct, tint, usePf, usePrivacy } from "../shared";
import type { MarketComparison } from "../types";

const BENCH = ["var(--pf-amber)", "var(--pf-blue)", "var(--pf-violet)", "var(--pf-pink)"];

function Kpi({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return <div className="pf-card p-4"><div className="text-[10px] uppercase tracking-widest text-slate-500 mb-1">{label}</div><div className="text-xl font-mono font-semibold" style={{ color: color ?? "var(--pf-text)" }}>{value}</div>{sub && <div className="text-[10px] text-slate-500 mt-1">{sub}</div>}</div>;
}

function Tip({ active, payload, label, money }: { active?: boolean; payload?: { value: number; payload: { fill: string } }[]; label?: string; money?: boolean }) {
  const { mask } = usePrivacy();
  if (!active || !payload?.length) return null;
  const p = payload[0];
  return <div className="rounded-lg px-3 py-2 text-xs" style={{ background: "var(--pf-raised)", border: `1px solid ${BORDER}` }}><div className="text-slate-400 mb-1">{label}</div><div className="font-mono font-semibold" style={{ color: p.payload.fill }}>{money ? mask(fmtCurrency(p.value)) : fmtPct(p.value)}</div></div>;
}

export default function Benchmarks() {
  const { mask } = usePrivacy();
  const { data: d, loading } = usePf<MarketComparison>("/analytics/market-comparison");
  if (loading && !d) return <LoadingDot label="Comparing with the indices…" />;
  if (!d || d.empty) return <div className="text-slate-500 text-sm p-8">No trades yet to compare.</div>;
  const nifty = d.benchmarks.find((b) => b.name === "Nifty 50");
  const alpha = nifty?.alpha ?? null;
  const ahead = (alpha ?? 0) >= 0;
  const xirrBars = [{ name: "My Portfolio", xirr: d.portfolio_xirr ?? 0, fill: clr(d.portfolio_xirr) }, ...d.benchmarks.map((b, i) => ({ name: b.name.replace("Nifty ", ""), xirr: b.xirr ?? 0, fill: BENCH[i % BENCH.length] }))];
  const valueNow = d.portfolio_value_now ?? 0;
  const valueBars = [{ name: "Your trades", value: valueNow, fill: "var(--pf-green)" }, ...d.benchmarks.map((b, i) => ({ name: b.name.replace("Nifty ", ""), value: b.value_now, fill: BENCH[i % BENCH.length] }))];
  return (
    <div className="space-y-6 pf-enter" style={{ color: "var(--pf-text)" }}>
      <div><h1 className="text-xl font-semibold">Benchmarks</h1><p className="text-xs text-slate-500 mt-1">All your trades · your portfolio against the Nifty indices, on your own cash flows</p></div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Kpi label="Portfolio XIRR" value={fmtPct(d.portfolio_xirr)} sub="Annualised return on your cash flows" color={clr(d.portfolio_xirr)} />
        <Kpi label="Nifty 50 XIRR" value={fmtPct(nifty?.xirr)} sub="Same cash, same dates, in Nifty 50" color={AMBER} />
        <Kpi label="Alpha vs Nifty 50" value={fmtPct(alpha)} sub={alpha == null ? "" : ahead ? "Ahead of the index" : "Behind the index"} color={alpha == null ? MUTED : clr(alpha)} />
        <Kpi label="Portfolio CAGR" value={fmtPct(d.portfolio_cagr)} sub="Net cash put in grown to today" color={clr(d.portfolio_cagr)} />
      </div>
      {nifty && alpha != null && (
        <div className="pf-card p-5" style={{ background: `linear-gradient(135deg, var(--pf-card) 60%, ${tint("blue", 0.05)} 100%)` }}>
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0" style={{ background: "rgb(99 102 241 / 0.15)", color: "var(--pf-indigo)" }}>✦</div>
            <div className="space-y-1.5">
              <p className="text-[10px] uppercase tracking-widest" style={{ color: "var(--pf-indigo)" }}>How your money did against the index</p>
              <p className="text-sm text-slate-200 leading-relaxed">Your XIRR of {fmtPct(d.portfolio_xirr)} is {ahead ? "ahead of" : "behind"} Nifty 50's {fmtPct(nifty.xirr)} on the same cash flows by {Math.abs(alpha).toFixed(2)} points a year.</p>
              <p className="text-sm text-slate-400 leading-relaxed">{d.basis}</p>
            </div>
          </div>
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="pf-card p-5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 mb-4">XIRR — portfolio vs benchmarks</div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={xirrBars} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
              <XAxis dataKey="name" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v >= 0 ? "+" : ""}${v.toFixed(0)}%`} />
              <ReferenceLine y={0} stroke="var(--pf-border-strong)" />
              <Tooltip content={<Tip />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
              <Bar dataKey="xirr" radius={[4, 4, 0, 0]} maxBarSize={52}>{xirrBars.map((b, i) => <Cell key={i} fill={b.fill} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="pf-card p-5">
          <div className="text-[10px] uppercase tracking-widest text-slate-500 mb-4">What your cash is worth today, held vs in each index</div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={valueBars} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--pf-grid)" vertical={false} />
              <XAxis dataKey="name" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} />
              <YAxis tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => mask(fmtCurrency(v))} width={64} />
              <Tooltip content={<Tip money />} cursor={{ fill: "rgb(255 255 255 / 0.03)" }} />
              <Bar dataKey="value" radius={[4, 4, 0, 0]} maxBarSize={52}>{valueBars.map((b, i) => <Cell key={i} fill={b.fill} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-[10px] text-slate-600 mt-2">Each index bar is every rupee you put in and took out, on the same dates, through the index. Your bar is what your stored trades hold now at today's prices. Money taken out is in neither.</p>
        </div>
      </div>
      <div className="pf-card overflow-hidden">
        <div className="p-4" style={{ borderBottom: `1px solid ${BORDER}` }}><span className="text-[10px] uppercase tracking-widest text-slate-500">Benchmark comparison</span></div>
        <div className="overflow-x-auto">
          <table className="w-full" style={{ fontSize: 12 }}>
            <thead><tr style={{ borderBottom: `1px solid ${BORDER}` }}>{["Benchmark", "Index CAGR", "XIRR on your cash", "Your alpha", "Beta", "Tracking error"].map((h) => <th key={h} className="px-4 py-2.5 text-[10px] uppercase tracking-widest text-slate-500 font-normal text-left">{h}</th>)}</tr></thead>
            <tbody>
              {d.benchmarks.map((b, i) => (
                <tr key={b.name} className="hover:bg-white/[0.02] transition-colors" style={{ borderBottom: "1px solid var(--pf-line)" }}>
                  <td className="px-4 py-3"><div className="flex items-center gap-2"><span className="w-2 h-2 rounded-full" style={{ background: BENCH[i % BENCH.length] }} /><span className="text-slate-200 font-medium">{b.name}</span></div></td>
                  <td className="px-4 py-3 font-mono" style={{ color: AMBER }}>{fmtPct(b.cagr)}</td>
                  <td className="px-4 py-3 font-mono" style={{ color: AMBER }}>{fmtPct(b.xirr)}</td>
                  <td className="px-4 py-3 font-mono font-semibold" style={{ color: clr(b.alpha) }}>{fmtPct(b.alpha)}</td>
                  <td className="px-4 py-3 font-mono text-slate-400">{b.beta == null ? "—" : b.beta.toFixed(2)}</td>
                  <td className="px-4 py-3 font-mono text-slate-400">{b.tracking_error == null ? "—" : `${b.tracking_error.toFixed(1)}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="px-4 py-3 text-[10px] text-slate-600" style={{ borderTop: `1px solid ${BORDER}` }}>
          From the stored index closes{nifty ? `, ${nifty.from} to ${nifty.to}` : ""}. Alpha is your XIRR minus the index's XIRR on the same cash flows. Beta and tracking error come from your portfolio's daily returns against the index's.
        </div>
      </div>
      {!d.benchmarks.length && <p className="text-xs" style={{ color: RED }}>No index closes stored for the benchmark indices.</p>}
    </div>
  );
}
