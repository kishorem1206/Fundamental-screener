// One index or sector: its chart, relative strength, breadth, rotation history and member stocks.
import { useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../../api";
import type { BreadthDay, MarketRow } from "./MarketStructurePage";
import { axis, LineKey, tip } from "./chartParts";
import { rowProps } from "../../../app/pageState";
import { Card, StatStrip, Tag } from "../../../daylight/components";
import { Quad, StockCell } from "../../../daylight/ListParts";
import { StockView } from "../../../daylight/StockView";
import { TableScroll } from "../../../daylight/TableScroll";
import { openGlance } from "../../../shared/components/StockGlance";
import { useLiveTick } from "../../../shared/hooks/useLive";
import { useExplain } from "../../../insights/useExplain";

export interface MarketMember { stock_id: string; symbol: string; company_name: string; close: number; ret_1m: number | null; ret_3m: number | null; vs_index_1m: number | null; vs_index_3m: number | null; stage: number | null; sub_stage: string | null }
export interface MarketIndexPage { reading: MarketRow; benchmark: string; prices: { date: string; close: number; fast: number | null; slow: number | null }[]; rs: { date: string; rs_ratio: number; rs_momentum: number }[];
  moves: { date: string; from: string; to: string }[]; breadth: BreadthDay[]; members: MarketMember[] }

const signed = (v: number | null | undefined) => (v == null ? "—" : `${v > 0 ? "+" : ""}${v.toFixed(2)}%`);

type Lines = [key: string, name: string, color: string, dash?: string][];
function Chart({ title, note, data, lines, ref100, domain }: { title: string; note?: string; data: object[]; lines: Lines; ref100?: boolean; domain?: [string | number, string | number] }) {
  return (
    <Card title={title} sub={note}>
      <LineKey lines={lines.map(([, name, color, dash]) => ({ name, color, dash }))} />
      {data.length < 2 ? <div className="tr-none"><span className="mut">Not enough stored history to draw this.</span></div> : <div style={{ height: 240 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} syncId="ms-index">
            <CartesianGrid stroke="var(--line)" vertical={false} />
            <XAxis dataKey="date" tick={axis} minTickGap={60} />
            <YAxis tick={axis} domain={domain ?? ["auto", "auto"]} width={58} />
            <Tooltip contentStyle={tip} />
            {ref100 && <ReferenceLine y={100} stroke="var(--muted)" strokeDasharray="2 3" />}
            {lines.map(([key, name, color, dash]) => <Line key={key} dataKey={key} name={name} stroke={color} strokeDasharray={dash} dot={false} strokeWidth={1.8} connectNulls isAnimationActive={false} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>}
    </Card>
  );
}

function Members({ title, rows, id }: { title: string; rows: MarketMember[]; id?: string }) {
  return (
    <section className="dl-tbl ms-members" aria-label={title} id={id}>
      <div className="head"><div className="ttl">{title}</div></div>
      <TableScroll label={title}><table>
        <thead><tr><th className="dl-id">Stock</th>{["1M", "3M", "1M vs index", "3M vs index"].map((h) => <th key={h} className="dl-r">{h}</th>)}<th>Stage</th></tr></thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.stock_id} {...rowProps(m.stock_id, () => openGlance(m.stock_id))} style={{ cursor: "pointer" }}>
              <StockCell sym={m.symbol} name={m.company_name} />
              {[m.ret_1m, m.ret_3m, m.vs_index_1m, m.vs_index_3m].map((v, i) => <td key={i} className={`dl-r ${v == null || v === 0 ? "" : v > 0 ? "dl-up" : "dl-dn"}${i === 2 ? " da-start" : ""}`}>{signed(v)}</td>)}
              <td className="da-start" style={{ whiteSpace: "nowrap" }}>{m.stage ? <><i className="st-dot" style={{ background: `var(--stage-${m.stage})` }} />{m.sub_stage ?? `Stage ${m.stage}`}</> : <span className="mut">{m.sub_stage ?? "—"}</span>}</td>
            </tr>
          ))}
        </tbody>
      </table></TableScroll>
    </section>
  );
}

export default function MarketIndexDetail({ name, benchmark, onBack }: { name: string; benchmark: string; onBack: () => void }) {
  const [got, setGot] = useState<{ key: string; data: MarketIndexPage } | null>(null);
  const [error, setError] = useState("");
  const key = `${name}|${benchmark}`, data = got?.key === key ? got.data : null;
  const screens = useLiveTick("screens");
  useEffect(() => { let off = false; setError(""); api.marketIndex(name, benchmark).then((d) => { if (!off) setGot({ key, data: d }); }).catch((e: Error) => { if (!off) setError(e.message); }); return () => { off = true; }; }, [name, benchmark, screens, key]);
  useExplain("ms.index", data ? { name, benchmark } : null);
  const r = data?.reading;
  const ranked = (data?.members ?? []).filter((m) => m.vs_index_1m != null);
  return (
    <StockView symbol={r?.label ?? name} tag={r && <Tag><Quad q={r.quadrant} /></Tag>} back="Market Structure" onClose={onBack} sub={<>Against {benchmark}{r ? ` · prices to ${r.as_of}` : ""}</>}>
      {error && <div className="dl-card tr-none" role="alert"><b>{name} could not be read</b><span>{error}</span></div>}
      {!data && !error && <div className="dl-card tr-none" aria-busy="true"><span className="mut">Loading…</span></div>}
      {data && r && <>
        <Card className="ms-condition"><StatStrip label="Reading" stats={[{ id: "rank", label: "Rank", value: r.rank ?? "—" }, { id: "ratio", label: "RS-Ratio", value: r.rs_ratio.toFixed(2) }, { id: "mom", label: "RS-Momentum", value: r.rs_momentum.toFixed(2) }, { id: "price", label: "Price state", value: r.price_state ?? "—" }, { id: "opp", label: "Opportunity", value: r.opportunity }]} />
          {r.reason && <p className="ms-why">{r.reason}</p>}</Card>
        <div className="ms-three">
          <Chart title="Price with 50 and 200-day averages" data={data.prices} lines={[["close", "Close", "var(--text)"], ["fast", "50-day", "var(--stage-1)", "6 3"], ["slow", "200-day", "var(--stage-3)", "2 3"]]} />
          <Chart title={`Relative strength against ${benchmark}`} data={data.rs} ref100 lines={[["rs_ratio", "RS-Ratio", "var(--stage-2)"], ["rs_momentum", "RS-Momentum", "var(--stage-1)", "6 3"]]} />
          {data.breadth.length > 0 && <Chart title="Members above their averages, %" note="Past values use today's members" data={data.breadth} domain={[0, 100]} lines={[["above_50", "Above 50-day", "var(--stage-1)", "6 3"], ["above_200", "Above 200-day", "var(--stage-3)"]]} />}
        </div>
        {ranked.length > 0 && <div className="ms-two">
          <Members title="Top performers against the index, 1 month" rows={ranked.slice(0, 10)} />
          <Members title="Weakest against the index, 1 month" rows={ranked.slice(-10).reverse()} />
        </div>}
        <Card title="Rotation history" className="ms-moves">
          {data.moves.length ? <ul>{data.moves.map((m) => <li key={m.date}><span className="mut">{m.date}</span><span><Quad q={m.from} /> → <Quad q={m.to} /></span></li>)}</ul> : <p className="dl-note">No change of quadrant in the stored history.</p>}
        </Card>
        {data.members.length > 0 && <Members title={`All ${data.members.length} members`} rows={data.members} />}
      </>}
    </StockView>
  );
}
