// One index or sector: its chart, relative strength, breadth, rotation history and member stocks.
import { useEffect, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../../api";
import { QUADRANT } from "../../../shared/lib/marketStatus";
import type { BreadthDay, MarketRow } from "./MarketStructurePage";
import { useLiveTick } from "../../../shared/hooks/useLive";
import { useExplain } from "../../../insights/useExplain";

export interface MarketMember { stock_id: string; symbol: string; company_name: string; close: number; ret_1m: number | null; ret_3m: number | null; vs_index_1m: number | null; vs_index_3m: number | null; stage: number | null; sub_stage: string | null }
export interface MarketIndexPage { reading: MarketRow; benchmark: string; prices: { date: string; close: number; fast: number | null; slow: number | null }[]; rs: { date: string; rs_ratio: number; rs_momentum: number }[];
  moves: { date: string; from: string; to: string }[]; breadth: BreadthDay[]; members: MarketMember[] }

const tip = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", fontSize: 12, color: "var(--text-primary)" };
const axis = { fontSize: 10, fill: "var(--text-dim)" };
const signed = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);
const tone = (v: number | null | undefined) => (v == null || v === 0 ? "var(--text-secondary)" : v > 0 ? "var(--stage-2)" : "var(--stage-4)");

function Chart({ title, data, lines, ref100, domain }: { title: string; data: object[]; lines: [string, string, string][]; ref100?: boolean; domain?: [string | number, string | number] }) {
  return (
    <div className="card-white p-4 mb-4">
      <p className="eyebrow mb-2">{title}</p>
      <div style={{ height: 240 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <CartesianGrid stroke="var(--glass-hi)" vertical={false} />
            <XAxis dataKey="date" tick={axis} minTickGap={60} />
            <YAxis tick={axis} domain={domain ?? ["auto", "auto"]} width={58} />
            <Tooltip contentStyle={tip} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {ref100 && <ReferenceLine y={100} stroke="var(--text-dim)" strokeDasharray="4 4" />}
            {lines.map(([key, name, color]) => <Line key={key} dataKey={key} name={name} stroke={color} dot={false} strokeWidth={1.6} connectNulls />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function Members({ title, rows }: { title: string; rows: MarketMember[] }) {
  return (
    <div className="card-white p-4 mb-4 overflow-x-auto">
      <p className="eyebrow mb-2">{title}</p>
      <table className="w-full text-[13px]">
        <thead><tr className="text-[11px]" style={{ color: "var(--text-dim)", borderBottom: "1px solid var(--border-subtle)" }}>
          <th className="text-left py-2 pr-2 font-semibold">Stock</th>{["1M", "3M", "1M vs index", "3M vs index"].map((h) => <th key={h} className="text-right py-2 px-2 font-semibold whitespace-nowrap">{h}</th>)}<th className="text-left py-2 px-2 font-semibold">Stage</th>
        </tr></thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.stock_id} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
              <td className="py-1.5 pr-2"><span className="font-semibold">{m.symbol}</span><span className="ml-2 text-xs" style={{ color: "var(--text-dim)" }}>{m.company_name}</span></td>
              <td className="text-right px-2 tabular-nums" style={{ color: tone(m.ret_1m) }}>{signed(m.ret_1m)}</td><td className="text-right px-2 tabular-nums" style={{ color: tone(m.ret_3m) }}>{signed(m.ret_3m)}</td>
              <td className="text-right px-2 tabular-nums" style={{ color: tone(m.vs_index_1m) }}>{signed(m.vs_index_1m)}</td><td className="text-right px-2 tabular-nums" style={{ color: tone(m.vs_index_3m) }}>{signed(m.vs_index_3m)}</td>
              <td className="px-2 whitespace-nowrap" style={{ color: "var(--text-secondary)" }}>{m.sub_stage ?? (m.stage ? `Stage ${m.stage}` : "—")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function MarketIndexDetail({ name, benchmark, onBack }: { name: string; benchmark: string; onBack: () => void }) {
  const [data, setData] = useState<MarketIndexPage | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { setData(null); }, [name, benchmark]);
  const screens = useLiveTick("screens");
  useEffect(() => { api.marketIndex(name, benchmark).then(setData).catch((e: Error) => setError(e.message)); }, [name, benchmark, screens]);
  useExplain("ms.index", data ? { name, benchmark } : null);
  const r = data?.reading;
  const ranked = (data?.members ?? []).filter((m) => m.vs_index_1m != null);
  return (
    <div className="max-w-[1500px] mx-auto px-4 md:px-10 py-8 fade-in">
      <button onClick={onBack} className="stage-pill flex items-center gap-1.5 mb-5"><ArrowLeft size={13} /> Market Structure</button>
      {error && <p className="text-sm" style={{ color: "var(--stage-4)" }}>{error}</p>}
      {!data && !error && <p className="text-sm" style={{ color: "var(--text-dim)" }}>Loading…</p>}
      {data && r && <div className="min-w-0">
        <p className="eyebrow mb-1">Against {benchmark}</p>
        <h1 className="text-3xl font-bold mb-2">{r.label}</h1>
        <div className="flex flex-wrap items-center gap-4 text-sm mb-2" style={{ color: "var(--text-secondary)" }}>
          <span style={{ color: QUADRANT[r.quadrant].color }}><b>{QUADRANT[r.quadrant].label}</b></span>
          <span>Rank <b style={{ color: "var(--text-primary)" }}>{r.rank ?? "—"}</b></span><span>RS-Ratio <b style={{ color: "var(--text-primary)" }}>{r.rs_ratio.toFixed(2)}</b></span>
          <span>RS-Momentum <b style={{ color: "var(--text-primary)" }}>{r.rs_momentum.toFixed(2)}</b></span><span>Price state <b style={{ color: "var(--text-primary)" }}>{r.price_state ?? "—"}</b></span>
          <span>Opportunity <b style={{ color: "var(--text-primary)" }}>{r.opportunity}</b></span>
        </div>
        <p className="text-sm mb-5 max-w-4xl" style={{ color: "var(--text-secondary)" }}>{r.reason}</p>
        <div className="grid lg:grid-cols-2 gap-x-4">
          <Chart title="Price with 50 and 200-day averages" data={data.prices} lines={[["close", "Close", "var(--text-primary)"], ["fast", "50-day", "var(--stage-1)"], ["slow", "200-day", "var(--stage-3)"]]} />
          <Chart title={`Relative strength against ${benchmark}`} data={data.rs} ref100 lines={[["rs_ratio", "RS-Ratio", "var(--stage-2)"], ["rs_momentum", "RS-Momentum", "var(--stage-1)"]]} />
          {data.breadth.length > 0 && <Chart title="Members above their averages, %. Past values use today's members" data={data.breadth} domain={[0, 100]} lines={[["above_50", "Above 50-day", "var(--stage-1)"], ["above_200", "Above 200-day", "var(--stage-3)"]]} />}
          <div className="card-white p-4 mb-4 overflow-y-auto" style={{ maxHeight: 322 }}>
            <p className="eyebrow mb-2">Rotation history</p>
            {data.moves.map((m) => <div key={m.date} className="flex justify-between text-[13px] py-1 tabular-nums" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
              <span style={{ color: "var(--text-secondary)" }}>{m.date}</span><span><span style={{ color: QUADRANT[m.from].color }}>{QUADRANT[m.from].label}</span> → <span style={{ color: QUADRANT[m.to].color }}>{QUADRANT[m.to].label}</span></span></div>)}
          </div>
        </div>
        {ranked.length > 0 && <div className="grid lg:grid-cols-2 gap-x-4">
          <Members title="Top performers against the index, 1 month" rows={ranked.slice(0, 10)} />
          <Members title="Weakest against the index, 1 month" rows={ranked.slice(-10).reverse()} />
        </div>}
        {data.members.length > 0 && <Members title={`All ${data.members.length} members`} rows={data.members} />}
      </div>}
    </div>
  );
}
