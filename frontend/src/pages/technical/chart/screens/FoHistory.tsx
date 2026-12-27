// Options and futures history (from NSE's daily F&O files, read when asked and cached on this computer), in the
// Daylight layout of phase 13 (8 Dec 2026; no mockup, the nearest pattern): put-call ratio, open interest, max pain
// against the price, futures premium and ATM IV per day; one contract's history (OI as bars, price as a line, with a
// summary); and FII / DII / Pro / Client positions (stat cards, a diverging bar chart by day, then the table). Read only.
import { useEffect, useState } from "react";
import { getFoContract, getFoParticipants, getFoSummary, type FoContract, type FoParticipants, type FoSummary } from "../chartApi";
import { Box, Empty, Foot, Loading, Sect, Stat, signed, ticks, tone, useWidth, Wide } from "./kit";

const big = (v: number | null | undefined) => (v === null || v === undefined ? "—" : Math.abs(v) >= 1e7 ? `${(v / 1e7).toFixed(2)} Cr` : Math.abs(v) >= 1e5 ? `${(v / 1e5).toFixed(2)} L` : v.toLocaleString("en-IN", { maximumFractionDigits: 2 }));
const pctChange = (a: number | null | undefined, b: number | null | undefined) => (a == null || b == null || !a ? null : ((b - a) / Math.abs(a)) * 100);

/** A small line chart: one or two series over the days, with its own scale. */
export function Spark({ title, series, colors, zero }: { title: string; series: (number | null)[][]; colors: string[]; zero?: boolean }) {
  const vals = series.flat().filter((v): v is number => v !== null && Number.isFinite(v));
  if (vals.length < 2) return null;
  let lo = Math.min(...vals), hi = Math.max(...vals);
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
  const span = hi - lo || 1, n = Math.max(...series.map((s) => s.length));
  const x = (i: number) => (i / Math.max(1, n - 1)) * 280 + 10, y = (v: number) => 70 - ((v - lo) / span) * 60;
  return (
    <figure className="cv-box" style={{ margin: 0, padding: "14px 16px" }}>
      <figcaption style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>{title}</figcaption>
      <svg viewBox="0 0 300 80" style={{ width: "100%", height: 80 }} role="img" aria-label={title}>
        {zero && <line x1="10" x2="290" y1={y(0)} y2={y(0)} stroke="var(--grid)" strokeDasharray="3 3" />}
        {series.map((s, k) => <path key={k} fill="none" stroke={colors[k]} strokeWidth="1.6" d={s.map((v, i) => (v === null ? "" : `${i && s[i - 1] !== null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("")} />)}
        <text x="292" y="12" fontSize="9" textAnchor="end" fill="var(--muted)">{big(hi)}</text><text x="292" y="78" fontSize="9" textAnchor="end" fill="var(--muted)">{big(lo)}</text>
      </svg>
    </figure>
  );
}

/** Bars (open interest) with a line (price) on its own right-hand scale, over the days. */
function OiPrice({ dates, oi, price, oiLabel, priceLabel, oiColor = "var(--neutral)" }: { dates: string[]; oi: (number | null)[]; price: (number | null)[]; oiLabel: string; priceLabel: string; oiColor?: string }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const ov = oi.filter((v): v is number => v != null), pv = price.filter((v): v is number => v != null);
  if (ov.length < 2) return <div ref={ref}><p className="mut">Not enough days yet.</p></div>;
  const H = 210, L = 46, R = 50, top = 10, bot = H - 30, cw = (w - L - R) / dates.length;
  const oHi = Math.max(...ov) * 1.1 || 1, pLo = pv.length ? Math.min(...pv) * 0.98 : 0, pHi = pv.length ? Math.max(...pv) * 1.02 : 1;
  const oy = (v: number) => bot - (v / oHi) * (bot - top), py = (v: number) => bot - ((v - pLo) / (pHi - pLo || 1)) * (bot - top);
  const every = Math.max(1, Math.round(dates.length / 6));
  return (
    <div ref={ref}>
      <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={`${oiLabel} and ${priceLabel} by day`}>
        {ticks(0, oHi, 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={oy(t)} y2={oy(t)} stroke="var(--grid)" /><text x={L - 6} y={oy(t) + 3} fontSize="9.5" fill="var(--muted)" textAnchor="end">{big(t)}</text></g>)}
        {pv.length > 1 && ticks(pLo, pHi, 4).map((t) => <text key={t} x={w - R + 6} y={py(t) + 3} fontSize="9.5" fill="var(--muted)">{big(t)}</text>)}
        {oi.map((v, i) => v == null ? null : <rect key={i} x={L + i * cw + cw * 0.15} y={oy(v)} width={cw * 0.7} height={Math.max(1, bot - oy(v))} rx={2} fill={oiColor} opacity={i === oi.length - 1 ? 1 : 0.6}><title>{`${dates[i]}: ${big(v)}`}</title></rect>)}
        {pv.length > 1 && <path fill="none" stroke="var(--blue)" strokeWidth={1.8} d={price.map((v, i) => (v == null ? "" : `${i && price[i - 1] != null ? "L" : "M"}${(L + i * cw + cw / 2).toFixed(1)},${py(v).toFixed(1)}`)).join("")} />}
        {dates.map((d, i) => i % every === 0 && <text key={d} x={L + i * cw + cw / 2} y={H - 10} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{d.slice(5)}</text>)}
      </svg>
      <div className="mut" style={{ display: "flex", gap: 18, justifyContent: "center", fontSize: 11 }}>
        <span><i style={{ display: "inline-block", width: 9, height: 9, borderRadius: 2, background: oiColor, marginRight: 6 }} />{oiLabel} (left)</span>
        <span><i style={{ display: "inline-block", width: 12, height: 2, background: "var(--blue)", marginRight: 6, verticalAlign: "middle" }} />{priceLabel} (right)</span></div>
    </div>
  );
}

export function FoHistory({ symbol, days }: { symbol: string; days: number }) {
  const [d, setD] = useState<FoSummary | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { let live = true; setD(null); setErr(null); getFoSummary(symbol, days).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message)); return () => { live = false; }; }, [symbol, days]);
  const rows = d?.days ?? [];
  const col = <K extends keyof FoSummary["days"][0]>(k: K) => rows.map((r) => r[k] as number | null);
  const first = rows[0], last = rows[rows.length - 1];
  const oiNow = last ? last.call_oi + last.put_oi : null, oiThen = first ? first.call_oi + first.put_oi : null;
  return (
    <div aria-label="Options history">
      {err && <Empty>{err}</Empty>}
      {!d && !err && <Loading>Reading NSE's daily files (the first look at a period downloads them)…</Loading>}
      {d?.error && <Empty>{d.error}</Empty>}
      {d && !d.error && rows.length < 2 && <Empty>Not enough days in NSE's files for this stock yet.</Empty>}
      {rows.length > 1 && last && first && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr 1fr" }}>
          <Box hero label="Open interest over the window">
            <div className="mut" style={{ fontSize: 12 }}>Options open interest · {first.date} to {last.date}</div>
            <div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>{big(oiNow)} <span className={tone(pctChange(oiThen, oiNow))} style={{ fontSize: 14 }}>{signed(pctChange(oiThen, oiNow))}</span></div>
            <div className="mut" style={{ fontSize: 12, marginTop: 6 }}>calls {big(last.call_oi)} · puts {big(last.put_oi)} · {rows.length} trading days</div>
          </Box>
          <Stat k="Put-call ratio, latest" v={last.pcr ?? "—"} s={`nearest expiry ${last.near_pcr ?? "—"} · ${first.pcr ?? "—"} at the start`} />
          <Stat k="Max pain against the price" v={big(last.max_pain)} s={last.max_pain != null && last.underlying ? `${signed((last.max_pain / last.underlying - 1) * 100)} from ${big(last.underlying)}` : ""} />
          <Stat k="ATM implied volatility" v={last.atm_iv != null ? `${last.atm_iv}%` : "—"} s={`futures premium ${last.basis_pct ?? "—"}%`} />
        </div>
        <Box title="Open interest and the price" right="calls and puts together, by day" style={{ marginTop: 12 }}>
          <OiPrice dates={rows.map((r) => r.date)} oi={rows.map((r) => r.call_oi + r.put_oi)} price={col("underlying")} oiLabel="Options OI" priceLabel="Price" />
        </Box>
        <div className="cv-grid" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))", marginTop: 12 }}>
          <Spark title="Put-call ratio: all expiries (blue), nearest (grey)" series={[col("pcr"), col("near_pcr")]} colors={["var(--blue)", "var(--neutral)"]} />
          <Spark title="Open interest: calls (red), puts (green)" series={[col("call_oi"), col("put_oi")]} colors={["var(--dn)", "var(--up)"]} />
          <Spark title="Price (dark) and max pain (blue)" series={[col("underlying"), col("max_pain")]} colors={["var(--text)", "var(--blue)"]} />
          <Spark title="Futures open interest" series={[col("fut_oi")]} colors={["var(--soft)"]} />
          <Spark title="Futures premium over the price, %" series={[col("basis_pct")]} colors={["var(--soft)"]} zero />
          <Spark title="ATM implied volatility, %" series={[col("atm_iv")]} colors={["var(--blue)"]} />
        </div>
        <Sect title="Every day" sub="newest first" />
        <Box><Wide label="Daily options history"><table aria-label="Daily options history">
          <thead><tr>{["Date", "Price", "Call OI", "Put OI", "PCR", "Near PCR", "Max pain", "Futures OI", "Premium %", "ATM IV %", "Option volume"].map((h, i) => <th key={h} className={i ? "n" : ""}>{h}</th>)}</tr></thead>
          <tbody>{[...rows].reverse().map((r) => (
            <tr key={r.date}>{[r.date, big(r.underlying), big(r.call_oi), big(r.put_oi), r.pcr ?? "—", r.near_pcr ?? "—", big(r.max_pain), big(r.fut_oi), r.basis_pct ?? "—", r.atm_iv ?? "—", big(r.option_volume)]
              .map((v, i) => <td key={i} className={i ? "n" : ""} style={i ? undefined : { fontWeight: 600 }}>{String(v)}</td>)}</tr>
          ))}</tbody>
        </table></Wide></Box>
        <Foot>{d?.source}. {d?.note} IV: {d?.model}</Foot>
      </>}
    </div>
  );
}

export function ContractHistory({ symbol, expiry, strike, type, onClose }: { symbol: string; expiry: string; strike: number; type: "CE" | "PE"; onClose: () => void }) {
  const [c, setC] = useState<FoContract | null>(null);
  useEffect(() => { let live = true; setC(null); getFoContract(symbol, expiry, strike, type, 60).then((x) => live && setC(x)).catch(() => {}); return () => { live = false; }; }, [symbol, expiry, strike, type]);
  const ds = c?.days ?? [], a = ds[0], b = ds[ds.length - 1];
  return (
    <Box label="Contract history" title={`${c?.symbol ?? symbol} ${expiry} ${strike} ${type === "CE" ? "call" : "put"}: last 60 days`}
         right={<button className="cv-btn" onClick={onClose} aria-label="Close contract history">Close</button>}>
      {!c && <p className="mut">Reading NSE's daily files…</p>}
      {c?.error && <p className="mut">{c.error}</p>}
      {c && !c.error && (ds.length > 1 && a && b ? <>
        <div className="cv-grid" data-tiles style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))", marginBottom: 10 }}>
          <div className="cv-tile"><div className="k">Open interest, {a.date} → {b.date}</div><div className="v">{big(a.oi)} → {big(b.oi)} <span className={tone(b.oi - a.oi)} style={{ fontSize: 12 }}>{signed(pctChange(a.oi, b.oi))}</span></div></div>
          <div className="cv-tile"><div className="k">Settlement price</div><div className="v">{big(a.settle)} → {big(b.settle)}</div></div>
          <div className="cv-tile"><div className="k">Volume over the window</div><div className="v">{big(ds.reduce((s, x) => s + x.volume, 0))} contracts</div></div>
        </div>
        <OiPrice dates={ds.map((x) => x.date)} oi={ds.map((x) => x.oi)} price={ds.map((x) => x.settle)} oiLabel="Open interest" priceLabel="Settlement price" oiColor={type === "CE" ? "var(--dn-bar)" : "var(--up)"} />
      </> : <p className="mut">No history for this contract yet.</p>)}
    </Box>
  );
}

const WHO = ["FII", "DII", "Pro", "Client"];
const WHAT: [string, string][] = [["index_futures", "Index futures"], ["index_calls", "Index calls"], ["index_puts", "Index puts"], ["stock_futures", "Stock futures"]];
const COL: Record<string, string> = { FII: "var(--blue)", DII: "var(--text)", Pro: "var(--neutral)", Client: "var(--soft)" };
const net = (r: FoParticipants["days"][0] | undefined, w: string, k: string) => (r ? (r[w] as Record<string, number> | undefined)?.[k] ?? null : null);

/** One participant's net position by day: bars up (long) or down (short) from zero. */
function Diverging({ rows, who, what }: { rows: FoParticipants["days"]; who: string; what: string }) {
  const [ref, w] = useWidth<HTMLDivElement>(700);
  const vals = rows.map((r) => net(r, who, what));
  const v = vals.filter((x): x is number => x != null);
  if (v.length < 2) return <div ref={ref} />;
  const lim = Math.max(...v.map(Math.abs)) * 1.1 || 1, H = 190, L = 54, R = 10, top = 10, bot = H - 26, mid = (top + bot) / 2, cw = (w - L - R) / rows.length;
  const y = (x: number) => mid - (x / lim) * (mid - top);
  const every = Math.max(1, Math.round(rows.length / 6));
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={`${who} net ${what.replace("_", " ")} by day`}>
      {ticks(-lim, lim, 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke={t === 0 ? "var(--neutral)" : "var(--grid)"} /><text x={L - 6} y={y(t) + 3} fontSize="9.5" fill="var(--muted)" textAnchor="end">{big(t)}</text></g>)}
      {vals.map((x, i) => x == null ? null : <rect key={i} x={L + i * cw + cw * 0.15} y={Math.min(y(x), y(0))} width={cw * 0.7} height={Math.max(1, Math.abs(y(x) - y(0)))} rx={2} fill={x >= 0 ? "var(--up)" : "var(--dn)"} opacity={i === vals.length - 1 ? 1 : 0.7}><title>{`${rows[i].date}: ${x.toLocaleString("en-IN")}`}</title></rect>)}
      {rows.map((r, i) => i % every === 0 && <text key={r.date} x={L + i * cw + cw / 2} y={H - 8} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{r.date.slice(5)}</text>)}
    </svg></div>
  );
}

export function Participants({ days }: { days: number }) {
  const [p, setP] = useState<FoParticipants | null>(null);
  const [who, setWho] = useState("FII");
  useEffect(() => { let live = true; setP(null); getFoParticipants(days).then((x) => live && setP(x)).catch(() => {}); return () => { live = false; }; }, [days]);
  const rows = p?.days ?? [];
  const last = rows[rows.length - 1], first = rows[0];
  return (
    <div aria-label="Participants">
      {!p && <Loading>Reading NSE's participant files…</Loading>}
      {p?.error && <Empty>{p.error}</Empty>}
      {last && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
          {WHO.map((w) => { const v = net(last, w, "index_futures"), v0 = net(first, w, "index_futures"); return (
            <button key={w} className={`cv-box${w === who ? " cv-hero" : ""}`} style={{ textAlign: "left" }} aria-pressed={w === who} onClick={() => setWho(w)}>
              <div className="mut" style={{ fontSize: 11.5 }}>{w} · index futures, net · {last.date}</div>
              <div className={tone(v)} style={{ fontSize: 22, fontWeight: 600, marginTop: 4 }}>{v == null ? "—" : `${v > 0 ? "+" : ""}${v.toLocaleString("en-IN")}`}</div>
              <div className="mut" style={{ fontSize: 11.5, marginTop: 2 }}>{v == null ? "" : v >= 0 ? "net long" : "net short"}{v != null && v0 != null && rows.length > 1 ? ` · ${v - v0 >= 0 ? "+" : ""}${(v - v0).toLocaleString("en-IN")} since ${first.date}` : ""}</div>
            </button>); })}
        </div>
        {rows.length > 1 && <Box title={`${who}: net index futures by day`} right="contracts · above zero long, below short · pick a participant above" style={{ marginTop: 12 }}><Diverging rows={rows} who={who} what="index_futures" /></Box>}
        {rows.length > 1 && <div className="cv-grid" style={{ gridTemplateColumns: "repeat(2, minmax(0, 1fr))", marginTop: 12 }}>
          {WHAT.map(([k, label]) => <Spark key={k} title={`${label}, net contracts: FII (blue), DII (dark), Pro, Client (greys)`} zero series={WHO.map((w) => rows.map((r) => net(r, w, k)))} colors={WHO.map((w) => COL[w])} />)}
        </div>}
        <Sect title={`Positions on ${last.date}`} sub="net contracts (long minus short)" />
        <Box><Wide label="Participant positions"><table aria-label="Participant positions">
          <thead><tr><th>Participant</th>{WHAT.map(([, l]) => <th key={l} className="n">{l}</th>)}</tr></thead>
          <tbody>{WHO.map((w) => <tr key={w}><td style={{ fontWeight: 600 }}>{w}</td>
            {WHAT.map(([k]) => { const v = net(last, w, k); return <td key={k} className={`n ${tone(v)}`} style={{ fontWeight: 600 }}>{v == null ? "—" : v.toLocaleString("en-IN")}</td>; })}</tr>)}</tbody>
        </table></Wide></Box>
      </>}
      {p && !p.error && <Foot>{p.source}. {p.note}</Foot>}
    </div>
  );
}
