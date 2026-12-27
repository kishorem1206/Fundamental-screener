// Stock screens II (W12), in the Daylight layout of phase 13 (8 Dec 2026; mockup 18 for the chain, the nearest
// pattern for the rest): Options (NSE's live chain, read when opened, never stored; its history and FII / DII
// positions), Volatility, Bonds and ETFs (official NSE lists, read live), and Community (the user's private notes;
// nothing is published). Summary figures (days left, ±1σ, largest OI, biggest change, HV percentile) come from ./derive.ts.
import { ordinal } from "../../../../shared/ordinal";
import { useCallback, useEffect, useMemo, useState } from "react";
import { deleteNote, getCandles, getScreenX, listNotes, saveNote, type OptionChain, type OptLeg, type Vol } from "../chartApi";
import { biggestChange, daysLeft, hvSeries, largestOi, nseDate, percentile, sigmaMove, thinStrikes } from "./derive";
import { Box, Empty, Foot, Loading, Sect, Seg, Stat, ViewHead, Wide, signed, ticks, tone, useView, useWidth, useX } from "./kit";
import { useKept } from "../../../../app/pageState";
import { ContractHistory, FoHistory, Participants } from "./FoHistory";

const num = (v: number | null | undefined, d = 2) => (v === null || v === undefined ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d }));
const nseDay = (s: string) => new Date(nseDate(s)).toLocaleDateString("en-GB", { timeZone: "UTC", day: "numeric", month: "short", year: "numeric" });

// ═══ 18 Options ════════════════════════════════════════════════════════════════════════════════════════════════════
export function OptionsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const [tab, setTab] = useKept<"chain" | "history" | "participants">(`chart.options.${symbol}`, "chain");
  const [expiry, setExpiry] = useState<string | undefined>(undefined);
  const [span, setSpan] = useKept("chart.options.span", 12);
  const [greeks, setGreeks] = useKept("chart.options.greeks", false);
  const [days, setDays] = useKept("chart.options.days", 60);
  const [pDays, setPDays] = useKept("chart.options.pdays", 30);
  const chain = useX<OptionChain>("options", symbol, expiry);
  const oc = chain.data && !chain.data.error ? chain.data : null;
  return (
    <div aria-label="Options screen">
      <ViewHead title="Options" sub={tab === "chain" ? `${short} · NSE option chain` : tab === "history" ? `${short} · NSE's daily F&O files` : "FII, DII, Pro and Client positions · NSE's participant files"}>
        <Seg label="Options views" value={tab} onChange={setTab} options={[{ id: "chain", label: "Chain" }, { id: "history", label: "History" }, { id: "participants", label: "FII / DII positions" }]} />
        {tab === "chain" && oc && <>
          <label className="cv-field"><select aria-label="Expiry" value={oc.expiry} onChange={(e) => setExpiry(e.target.value)}>{oc.expiries.map((x) => <option key={x}>{x}</option>)}</select></label>
          <label className="cv-field">Strikes ±<select aria-label="Strikes around ATM" value={span} onChange={(e) => setSpan(Number(e.target.value))}>{[6, 12, 20, 40].map((x) => <option key={x}>{x}</option>)}</select></label>
          <label className="cv-field" style={{ color: "var(--text)" }}><input type="checkbox" checked={greeks} onChange={(e) => setGreeks(e.target.checked)} />Greeks</label>
        </>}
        {tab === "history" && <label className="cv-field">Last<select aria-label="History days" value={days} onChange={(e) => setDays(Number(e.target.value))}>{[20, 60, 120, 250].map((n) => <option key={n} value={n}>{n} trading days</option>)}</select></label>}
        {tab === "participants" && <label className="cv-field">Last<select aria-label="Participant days" value={pDays} onChange={(e) => setPDays(Number(e.target.value))}>{[10, 30, 60, 120].map((n) => <option key={n} value={n}>{n} trading days</option>)}</select></label>}
      </ViewHead>
      {tab === "chain" && (chain.err ? <Empty>{chain.err}</Empty> : !chain.data ? <Loading>Reading NSE's option chain…</Loading>
        : chain.data.error ? <Empty>{chain.data.error}</Empty> : <ChainView symbol={symbol} oc={chain.data} span={span} showGreeks={greeks} />)}
      {tab === "history" && <FoHistory symbol={symbol} days={days} />}
      {tab === "participants" && <Participants days={pDays} />}
    </div>
  );
}

/** Open interest by strike: puts to the left (green), calls to the right (red), the spot as a blue line. */
function Butterfly({ rows, spot, maxPain }: { rows: OptionChain["rows"]; spot: number; maxPain: number | null }) {
  const [ref, w] = useWidth<HTMLDivElement>(540);
  const max = Math.max(1, ...rows.flatMap((r) => [r.ce?.oi ?? 0, r.pe?.oi ?? 0]));
  const rh = 20, top = 26, mid = w / 2, half = mid - 70, H = top + rows.length * rh + 10;
  const topPut = new Set(largestOi(rows, "pe", 4).map((x) => x.strike)), topCall = new Set(largestOi(rows, "ce", 4).map((x) => x.strike));
  // the spot line between the two strikes around it
  const k = rows.findIndex((r) => r.strike >= spot);
  const sy = k <= 0 ? top + (k === 0 ? 0 : rows.length) * rh : top + (k - 1 + (spot - rows[k - 1].strike) / (rows[k].strike - rows[k - 1].strike)) * rh + rh / 2;
  const mp = maxPain == null ? -1 : rows.findIndex((r) => r.strike === maxPain);
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Open interest by strike">
      <text x={mid - 26} y={12} fontSize="11" fontWeight={600} fill="var(--up-t)" textAnchor="end">◀ Put OI</text>
      <text x={mid + 26} y={12} fontSize="11" fontWeight={600} fill="var(--dn-t)">Call OI ▶</text>
      {rows.map((r, i) => { const y = top + i * rh, pe = r.pe?.oi ?? 0, ce = r.ce?.oi ?? 0, pw = (pe / max) * half, cw = (ce / max) * half;
        return <g key={r.strike}><title>{`${num(r.strike)}: put OI ${num(pe, 0)}, call OI ${num(ce, 0)}`}</title>
          <rect x={mid - 26 - pw} y={y + 3} width={Math.max(1, pw)} height={rh - 7} rx={3} fill="var(--up)" opacity={0.85} />
          <rect x={mid + 26} y={y + 3} width={Math.max(1, cw)} height={rh - 7} rx={3} fill="var(--dn)" opacity={0.75} />
          <text x={mid} y={y + rh / 2 + 3} fontSize="10.5" fontWeight={topPut.has(r.strike) || topCall.has(r.strike) ? 600 : 400} fill="var(--text)" textAnchor="middle">{num(r.strike)}</text>
          {topPut.has(r.strike) && <text x={mid - 30 - pw} y={y + rh / 2 + 3} fontSize="10" fill="var(--muted)" textAnchor="end">{num(pe, 0)}</text>}
          {topCall.has(r.strike) && <text x={mid + 30 + cw} y={y + rh / 2 + 3} fontSize="10" fill="var(--muted)">{num(ce, 0)}</text>}
        </g>; })}
      <line x1={0} x2={w - 100} y1={sy} y2={sy} stroke="var(--blue)" strokeWidth={1.5} strokeDasharray="4 4" />
      <rect x={w - 98} y={sy - 10} width={96} height={20} rx={7} fill="var(--blue)" /><text x={w - 50} y={sy + 4} fontSize="11" fontWeight={600} fill="var(--card)" textAnchor="middle">Spot {num(spot, 1)}</text>
      {mp >= 0 && <g><rect x={0} y={top + mp * rh} width={88} height={rh - 2} rx={6} fill="var(--active-bg)" /><text x={44} y={top + mp * rh + rh / 2 + 3} fontSize="10.5" fontWeight={600} fill="var(--active-fg)" textAnchor="middle">Max pain {num(maxPain!)}</text></g>}
    </svg></div>
  );
}

function Smile({ rows, spot, thin }: { rows: { strike: number; ce_iv: number | null; pe_iv: number | null }[]; spot: number; thin: { strike: number; side: string; volume: number }[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(400);
  const pts = rows.filter((r) => (r.ce_iv ?? 0) > 0 || (r.pe_iv ?? 0) > 0);
  const ivs = pts.flatMap((r) => [r.ce_iv, r.pe_iv]).filter((v): v is number => !!v && v > 0);
  if (pts.length < 2 || ivs.length < 2) return <div ref={ref}><p className="mut">Not enough strikes with an implied volatility.</p></div>;
  const ks = pts.map((r) => r.strike), H = 170, L = 34, R = 10, top = 8, bot = H - 26;
  const lo = Math.floor(Math.min(...ivs)), hi = Math.ceil(Math.max(...ivs));
  const x = (k: number) => L + ((k - Math.min(...ks)) / (Math.max(...ks) - Math.min(...ks) || 1)) * (w - L - R), y = (v: number) => bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
  const line = (f: (r: typeof pts[0]) => number | null) => pts.filter((r) => (f(r) ?? 0) > 0).map((r, i) => `${i ? "L" : "M"}${x(r.strike).toFixed(1)},${y(f(r)!).toFixed(1)}`).join("");
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Volatility smile">
      {ticks(lo, hi, 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke="var(--grid)" /><text x={0} y={y(t) + 3} fontSize="9.5" fill="var(--muted)">{t}%</text></g>)}
      {ticks(Math.min(...ks), Math.max(...ks), 4).map((t) => <text key={t} x={x(t)} y={H - 8} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{num(t, 0)}</text>)}
      <line x1={x(spot)} x2={x(spot)} y1={top} y2={bot} stroke="var(--blue)" strokeDasharray="3 3" />
      <path d={line((r) => r.ce_iv)} fill="none" stroke="var(--dn)" strokeWidth={1.6} />
      <path d={line((r) => r.pe_iv)} fill="none" stroke="var(--up)" strokeWidth={1.8} strokeDasharray="6 3" />
    </svg>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, gap: 10 }}><span className="cv-key" style={{ margin: 0 }}><span><i className="ln" style={{ borderColor: "var(--dn)" }} />Call IV</span><span><i className="ln dash" style={{ borderColor: "var(--up)" }} />Put IV</span><span><i className="ln dot" style={{ borderColor: "var(--blue)" }} />the price now</span></span>
        {thin.length > 0 && <span className="mut" style={{ whiteSpace: "normal", textAlign: "right" }}>{thin.slice(0, 2).map((t) => `${num(t.strike, 0)} ${t.side === "ce" ? "call" : "put"}: only ${t.volume} traded`).join(" · ")}</span>}</div>
    </div>
  );
}

function ChainView({ symbol, oc, span, showGreeks }: { symbol: string; oc: OptionChain; span: number; showGreeks: boolean }) {
  const [pick, setPick] = useState<{ strike: number; type: "CE" | "PE" } | null>(null);
  const k = oc.rows.findIndex((r) => r.strike === oc.atm);
  const rows = oc.rows.slice(Math.max(0, k - span), k + span + 1);
  const atm = oc.rows[k];
  const left = daysLeft(oc.expiry, oc.timestamp);
  const ivs = [atm?.ce?.iv, atm?.pe?.iv].filter((v): v is number => !!v);
  const iv = ivs.length ? ivs.reduce((a, b) => a + b, 0) / ivs.length : null;
  const sd = iv != null ? sigmaMove(oc.spot, iv, left) : null;
  const maxOi = Math.max(1, ...rows.flatMap((r) => [r.ce?.oi ?? 0, r.pe?.oi ?? 0]));
  const calls = largestOi(rows, "ce"), puts = largestOi(rows, "pe"), moves = biggestChange(rows), thin = thinStrikes(rows);
  const maxMove = Math.max(1, ...moves.map((m) => Math.abs(m.chg)));
  // where the chain is wider than the page it opens on the strike, calls to one side and puts to the other
  const centre = useCallback((el: HTMLTableElement | null) => { const box = el?.closest<HTMLElement>("[data-sideways]"); if (box) requestAnimationFrame(() => { box.scrollLeft = (el!.scrollWidth - box.clientWidth) / 2; }); }, []);
  const heads = ["OI", "Chg OI", "Volume", "IV", ...(showGreeks ? ["Delta", "Gamma", "Theta", "Vega"] : []), "LTP"];
  const leg = (l: OptLeg | null, side: "ce" | "pe", itm: boolean, strike: number) => {
    const g = l?.greeks, oi = l?.oi ?? 0;
    const cells: [string, JSX.Element | string, string][] = [
      ["oi", <><i style={{ [side === "ce" ? "left" : "right"]: 0, width: `${(oi / maxOi) * 100}%`, background: side === "ce" ? "var(--dn-soft)" : "var(--up-soft)" }} />
        <button title="This contract's last 60 days" onClick={() => setPick({ strike, type: side === "ce" ? "CE" : "PE" })}>{l ? num(l.oi, 0) : "—"}</button></>, "oi n"],
      ["chg", l ? `${l.chg_oi > 0 ? "+" : ""}${num(l.chg_oi, 0)}` : "—", `n ${l ? tone(l.chg_oi) : ""}`],
      ["vol", num(l?.volume, 0), "n g"], ["iv", num(l?.iv), "n g"],
      ...(showGreeks ? [["d", g ? g.delta.toFixed(2) : "—", "n g"], ["gm", g ? g.gamma.toFixed(4) : "—", "n g"], ["t", g ? g.theta.toFixed(2) : "—", "n g"], ["v", g ? g.vega.toFixed(2) : "—", "n g"]] as [string, string, string][] : []),
      ["ltp", num(l?.ltp), "n"],
    ];
    const ordered = side === "ce" ? cells : [...cells].reverse();
    return ordered.map(([key, c, cls]) => <td key={key} className={`${cls}${itm ? " itm" : ""}`} style={key === "ltp" ? { fontWeight: 600 } : undefined}>{c}</td>);
  };
  return (
    <div aria-label="Option chain view">
      <div className="cv-grid" style={{ gridTemplateColumns: "1.15fr 1fr 1fr 1fr" }}>
        <Box hero label="Spot and expiry">
          <div className="mut" style={{ fontSize: 12 }}>Expiry {nseDay(oc.expiry)} · {left} days left</div>
          <div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>₹{num(oc.spot, 1)} <span className="mut" style={{ fontSize: 13 }}>spot</span></div>
          <div className="mut" style={{ fontSize: 12, marginTop: 8, lineHeight: 1.5, whiteSpace: "normal" }}>ATM strike {num(oc.atm)} · call IV {num(atm?.ce?.iv)} · put IV {num(atm?.pe?.iv)}<br />As of {oc.timestamp} · read now, not stored</div>
        </Box>
        <Stat k="Put/call ratio (OI)" v={oc.pcr ?? "—"}>
          <div className="cv-split" style={{ marginTop: 10 }}><span className="up" style={{ flex: oc.put_oi || 1 }} /><span className="dn" style={{ flex: oc.call_oi || 1, opacity: 0.75 }} /></div>
          <div className="cv-split-l" style={{ fontSize: 11 }}><span>Put OI <b>{num(oc.put_oi, 0)}</b></span><span>Call OI <b>{num(oc.call_oi, 0)}</b></span></div>
        </Stat>
        <Stat k="Max pain" v={<>{num(oc.max_pain)} <span className="mut" style={{ fontSize: 12 }}>{oc.max_pain != null ? `· ${signed((oc.max_pain / oc.spot - 1) * 100)} from spot` : ""}</span></>}
              s="The strike where option buyers, together, would lose the most at expiry." />
        <Stat k="Range implied by ATM IV, to expiry" v={<>±{sd == null ? "—" : num(sd, 0)} <span className="mut" style={{ fontSize: 12 }}>{sd != null ? `· ±${((sd / oc.spot) * 100).toFixed(1)}%` : ""}</span></>}>
          {sd != null && <div className="cv-range"><span>{num(oc.spot - sd, 0)}</span><i /><span className="mid">{num(oc.spot, 0)}</span><i /><span>{num(oc.spot + sd, 0)}</span></div>}
          <div className="s">One standard deviation from IV {iv?.toFixed(1) ?? "—"}% over {left} days. A convention, not a forecast.</div>
        </Stat>
      </div>
      <div className="cv-grid" style={{ gridTemplateColumns: "1.35fr 1fr", marginTop: 12, alignItems: "start" }}>
        <Box title="Open interest by strike" right={`contracts · strikes ±${span} around spot`}><Butterfly rows={rows} spot={oc.spot} maxPain={oc.max_pain} /></Box>
        <div className="cv-col">
          <Box title="Largest open interest">
            <div className="cv-grid" data-keep style={{ gridTemplateColumns: "1fr 1fr", gap: 18, fontSize: 12 }}>
              {([["Calls", calls], ["Puts", puts]] as const).map(([h, xs]) => <div key={h}><div className="mut" style={{ fontSize: 11, marginBottom: 4 }}>{h}</div>
                {xs.map((x) => <div key={x.strike} style={{ display: "flex", justifyContent: "space-between", height: 24, alignItems: "center" }}><b>{num(x.strike)}</b><span>{num(x.oi, 0)}</span></div>)}</div>)}
            </div>
          </Box>
          <Box title="Biggest change in OI today" right="contracts added or cut">
            {moves.map((m) => <div key={`${m.side}${m.strike}`} style={{ display: "grid", gridTemplateColumns: "44px 50px 1fr 56px", gap: 8, alignItems: "center", height: 26, fontSize: 12 }}>
              <span className={`cv-tag ${m.side === "ce" ? "dn" : "up"}`}>{m.side === "ce" ? "Call" : "Put"}</span><b>{num(m.strike)}</b>
              <span className="dl-bar"><b style={{ width: `${(Math.abs(m.chg) / maxMove) * 100}%`, background: m.chg < 0 ? "var(--neutral)" : m.side === "ce" ? "var(--dn)" : "var(--up)" }} /></span>
              <b style={{ textAlign: "right" }} className={tone(m.chg)}>{m.chg > 0 ? "+" : ""}{num(m.chg, 0)}</b></div>)}
          </Box>
          <Box title="Volatility smile" right="IV by strike">
            <Smile rows={rows.map((r) => ({ strike: r.strike, ce_iv: r.ce?.iv ?? null, pe_iv: r.pe?.iv ?? null }))} spot={oc.spot} thin={thin} />
          </Box>
        </div>
      </div>
      <Sect title="Option chain" sub="in-the-money side shaded · ATM row outlined · bars show OI against the largest strike" />
      {pick && <div style={{ marginBottom: 12 }}><ContractHistory symbol={symbol} expiry={oc.expiry} strike={pick.strike} type={pick.type} onClose={() => setPick(null)} /></div>}
      <Box>
        <Wide label="Option chain"><table className="cv-chain" aria-label="Option chain" ref={centre}>
          <thead>
            <tr><th colSpan={heads.length} className="c dl-dn" style={{ fontWeight: 600 }}>Calls</th><th className="k"><span className="sr-only">Strike</span></th><th colSpan={heads.length} className="c dl-up" style={{ fontWeight: 600 }}>Puts</th></tr>
            <tr>{heads.map((h) => <th key={h} className="n">{h}</th>)}<th className="c k">Strike</th>{[...heads].reverse().map((h) => <th key={h} className="n">{h}</th>)}</tr>
          </thead>
          <tbody>{rows.map((r) => (
            <tr key={r.strike} className={r.strike === oc.atm ? "atm" : undefined}>
              {leg(r.ce, "ce", r.strike < oc.spot, r.strike)}
              <td className="c k"><span className={`cv-strike${r.strike === oc.atm ? " atm" : ""}`}><b>{num(r.strike)}</b><small>{signed((r.strike / oc.spot - 1) * 100)}</small></span></td>
              {leg(r.pe, "pe", r.strike > oc.spot, r.strike)}
            </tr>))}</tbody>
        </table></Wide>
      </Box>
      <Foot>{oc.lot_note} Click an OI figure for that contract's history. Greeks: {oc.model} Read only: the app never places orders.</Foot>
    </div>
  );
}

// ═══ Volatility ════════════════════════════════════════════════════════════════════════════════════════════════════
export function VolatilityScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const [expiry, setExpiry] = useState<string | undefined>(undefined);
  const { data, err } = useX<Vol>("volatility", symbol, expiry);
  const [closes, setCloses] = useState<{ t: number; c: number }[] | null>(null);
  useEffect(() => { let live = true; getCandles(symbol, "1D", { limit: 300 }).then((r) => live && setCloses(r.candles.map((c) => ({ t: c.t, c: c.c })))).catch(() => live && setCloses([])); return () => { live = false; }; }, [symbol]);
  // term structure: the ATM IV of each listed expiry (one NSE read each, in turn)
  const [term, setTerm] = useState<{ expiry: string; iv: number | null }[]>([]);
  const expiries = data && !data.error ? data.expiries.join("|") : "";
  useEffect(() => {
    if (!expiries) return;
    let live = true;
    (async () => {
      const out: { expiry: string; iv: number | null }[] = [];
      for (const e of expiries.split("|")) {
        try {
          const v = await getScreenX<Vol>("volatility", symbol, e);
          const a = [v.atm_iv?.ce, v.atm_iv?.pe].filter((x): x is number => !!x);
          out.push({ expiry: e, iv: a.length ? a.reduce((s, x) => s + x, 0) / a.length : null });
        } catch { out.push({ expiry: e, iv: null }); }
        if (live) setTerm([...out]);
      }
    })();
    return () => { live = false; };
  }, [expiries, symbol]);
  const hv = useMemo(() => (closes && closes.length > 21 ? hvSeries(closes.map((c) => c.c), 20).slice(-252) : []), [closes]);
  const hvNow = hv.length ? hv[hv.length - 1] : null;
  const hvPct = hvNow != null ? percentile(hv.filter((v): v is number => v != null), hvNow) : null;
  const atm = data && !data.error ? [data.atm_iv.ce, data.atm_iv.pe].filter((x): x is number => !!x) : [];
  const ivNow = atm.length ? atm.reduce((a, b) => a + b, 0) / atm.length : null;
  return (
    <div aria-label="Volatility screen">
      <ViewHead title="Volatility" sub={`${short} · implied volatility from NSE's chain against the stock's own historical volatility`}>
        {data && !data.error && <label className="cv-field"><select aria-label="Expiry" value={data.expiry} onChange={(e) => setExpiry(e.target.value)}>{data.expiries.map((x) => <option key={x}>{x}</option>)}</select></label>}
      </ViewHead>
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading NSE's option chain…</Loading>}
      {data?.error && <Empty>{data.error}</Empty>}
      {data && !data.error && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr 1fr" }}>
          <Box hero label="Implied volatility now">
            <div className="mut" style={{ fontSize: 12 }}>ATM implied volatility · {data.expiry}</div>
            <div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>{ivNow == null ? "—" : `${ivNow.toFixed(1)}%`}</div>
            <div className="mut" style={{ fontSize: 12, marginTop: 6 }}>call {num(data.atm_iv.ce)}% · put {num(data.atm_iv.pe)}% · read now, not stored</div>
          </Box>
          <Stat k="Historical volatility, 20 days" v={hvNow == null ? (data.hv["20"] != null ? `${data.hv["20"]}%` : "—") : `${hvNow.toFixed(1)}%`}
                s={hvPct != null ? `${ordinal(Math.round(hvPct))} percentile of the past year's 20-day readings` : "from NSE daily closes"} />
          <Stat k="Historical volatility, 60 days" v={data.hv["60"] != null ? `${data.hv["60"]}%` : "—"} s="annualised over 252 trading days" />
          <Stat k="Implied against historical" v={ivNow != null && data.hv["20"] != null ? `${signed(ivNow - data.hv["20"], 1, "")} pts` : "—"} s="ATM IV minus 20-day HV" />
        </div>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.4fr 1fr", marginTop: 12 }}>
          <Box title="Historical volatility, past year" right="20-day HV; the blue line is today's ATM IV">
            <HvChart hv={hv} iv={ivNow} dates={closes?.slice(-hv.length).map((c) => c.t) ?? []} />
          </Box>
          <Box title="Term structure" right="ATM IV by expiry">
            {term.length ? term.map((t) => <div key={t.expiry} style={{ display: "grid", gridTemplateColumns: "100px 1fr 54px", gap: 8, alignItems: "center", height: 30, fontSize: 12 }}>
              <span style={{ fontWeight: t.expiry === data.expiry ? 600 : 400 }}>{nseDay(t.expiry)}</span>
              <span className="dl-bar"><b style={{ width: `${((t.iv ?? 0) / Math.max(1, ...term.map((x) => x.iv ?? 0))) * 100}%`, background: t.expiry === data.expiry ? "var(--blue)" : "var(--neutral)" }} /></span>
              <b style={{ textAlign: "right" }}>{t.iv == null ? "—" : `${t.iv.toFixed(1)}%`}</b></div>) : <p className="mut">Reading each expiry…</p>}
          </Box>
        </div>
        <Box title="Volatility smile" right={`IV by strike · ${data.expiry}`} style={{ marginTop: 12 }}>
          <Smile rows={data.smile} spot={data.spot} thin={[]} />
        </Box>
        <Sect title="Every strike" sub="implied volatility of the call and the put" />
        <Box><Wide label="Implied volatility by strike"><table aria-label="Implied volatility by strike"><thead><tr><th>Strike</th><th className="n">Distance</th><th className="n">Call IV %</th><th className="n">Put IV %</th></tr></thead>
          <tbody>{data.smile.filter((r) => r.ce_iv || r.pe_iv).map((r) => <tr key={r.strike}><td style={{ fontWeight: 600 }}>{num(r.strike)}</td><td className="n mut">{signed((r.strike / data.spot - 1) * 100)}</td><td className="n">{num(r.ce_iv)}</td><td className="n">{num(r.pe_iv)}</td></tr>)}</tbody></table></Wide></Box>
        <Foot>Implied volatility by strike for one expiry, from NSE's option chain (read now, not stored). Historical volatility from NSE daily closes, annualised over 252 trading days.</Foot>
      </>}
    </div>
  );
}
function HvChart({ hv, iv, dates }: { hv: (number | null)[]; iv: number | null; dates: number[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(560);
  const v = hv.filter((x): x is number => x != null);
  if (v.length < 2) return <div ref={ref}><p className="mut">Not enough daily closes.</p></div>;
  const lo = 0, hi = Math.max(...v, iv ?? 0) * 1.1, H = 190, L = 34, R = 10, top = 8, bot = H - 28;
  const on = (i: number) => (dates[i] ? new Date(dates[i] * 1000).toLocaleDateString("en-GB", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric" }) : "");
  const x = (i: number) => L + (i / (hv.length - 1)) * (w - L - R), y = (t: number) => bot - ((t - lo) / (hi - lo)) * (bot - top);
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Historical volatility over the past year">
      {ticks(lo, hi, 4).map((t) => <g key={t}><line x1={L} x2={w - R} y1={y(t)} y2={y(t)} stroke="var(--grid)" /><text x={0} y={y(t) + 3} fontSize="9.5" fill="var(--muted)">{t}%</text></g>)}
      <path fill="none" stroke="var(--neutral)" strokeWidth={1.6} d={hv.map((t, i) => (t == null ? "" : `${i && hv[i - 1] != null ? "L" : "M"}${x(i).toFixed(1)},${y(t).toFixed(1)}`)).join("")} />
      {iv != null && <><line x1={L} x2={w - R} y1={y(iv)} y2={y(iv)} stroke="var(--blue)" strokeDasharray="4 4" /><text x={w - R} y={y(iv) - 5} fontSize="10.5" fontWeight={600} fill="var(--sel-fg)" textAnchor="end" className="cv-halo">ATM IV {iv.toFixed(1)}%</text></>}
      {[0, Math.floor((hv.length - 1) / 2), hv.length - 1].map((i, k) => <text key={k} x={x(i)} y={H - 6} fontSize="10" fill="var(--muted)" textAnchor={k === 0 ? "start" : k === 2 ? "end" : "middle"}>{on(i)}</text>)}
    </svg></div>
  );
}

// ═══ Bonds ═════════════════════════════════════════════════════════════════════════════════════════════════════════
type Bond = { symbol: string; series: string; isin: string; coupon: string; maturity: string; face_value: string; last: string | null; chg_pct: string | null; volume: string; value: string };
export function BondsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<{ items: Bond[]; note: string; source?: string; error?: string; issuer_code?: string }>("bonds", symbol);
  const items = data?.items ?? [];
  const sorted = [...items].sort((a, b) => nseDate(a.maturity) - nseDate(b.maturity));
  const coupons = items.map((b) => Number(b.coupon)).filter((x) => Number.isFinite(x));
  const next = sorted.find((b) => nseDate(b.maturity) >= Date.now());
  return (
    <div aria-label="Bonds screen">
      <ViewHead title="Bonds" sub={`${short} · bonds that trade on NSE's cash market${data?.issuer_code ? ` · issuer ${data.issuer_code}` : ""}`} />
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading NSE's bond list…</Loading>}
      {data?.error && <Empty>{data.error}</Empty>}
      {data && !data.error && !items.length && <Empty>No bonds of this company trade on NSE's cash market.</Empty>}
      {items.length > 0 && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr" }}>
          <Box hero label="Listed bonds">
            <div className="mut" style={{ fontSize: 12 }}>Listed bonds on NSE</div>
            <div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>{items.length}</div>
            <div className="mut" style={{ fontSize: 12, marginTop: 6 }}>{next ? `next to mature: ${next.symbol}, ${next.maturity}` : "none maturing ahead"}</div>
          </Box>
          <Stat k="Coupons" v={coupons.length ? `${Math.min(...coupons).toFixed(2)}–${Math.max(...coupons).toFixed(2)}%` : "—"} s="lowest to highest" />
          <Stat k="Last maturity" v={sorted.length ? sorted[sorted.length - 1].maturity : "—"} s={sorted.length ? sorted[sorted.length - 1].symbol : ""} />
        </div>
        <Box title="Maturities" right="each bond at its maturity date; dot size = coupon" style={{ marginTop: 12 }}><Maturities items={sorted} /></Box>
        <div className="cv-grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", marginTop: 12 }}>
          {sorted.map((b) => <section key={b.isin + b.series} className="cv-box" aria-label={b.symbol}>
            <div style={{ display: "flex", justifyContent: "space-between" }}><b>{b.symbol}</b><span className="cv-tag">{b.series}</span></div>
            <div style={{ fontSize: 22, fontWeight: 600, marginTop: 8 }}>{b.coupon}% <span className="mut" style={{ fontSize: 12 }}>coupon</span></div>
            <div className="mut" style={{ fontSize: 12, marginTop: 4 }}>matures {b.maturity} · face ₹{num(Number(b.face_value), 0)}</div>
            <div className="mut" style={{ fontSize: 11, marginTop: 4 }}>{b.isin} · last {b.last ?? "—"}{b.chg_pct ? ` (${b.chg_pct}%)` : ""}</div>
          </section>)}
        </div>
        <Sect title="Every bond" />
        <Box><Wide label="Bonds"><table aria-label="Bonds"><thead><tr>{["Symbol", "Series", "ISIN", "Coupon %", "Maturity", "Face value", "Last", "Chg %", "Volume", "Value"].map((h) => <th key={h}>{h}</th>)}</tr></thead>
          <tbody>{items.map((b) => <tr key={b.isin + b.series}>{[b.symbol, b.series, b.isin, b.coupon, b.maturity, b.face_value, b.last ?? "—", b.chg_pct ?? "—", b.volume, b.value].map((v, i) => <td key={i} style={i === 0 ? { fontWeight: 600 } : undefined}>{v}</td>)}</tr>)}</tbody></table></Wide></Box>
      </>}
      {data && !data.error && <Foot>{data.source} · {data.note}</Foot>}
    </div>
  );
}
function Maturities({ items }: { items: Bond[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(800);
  const ts = items.map((b) => nseDate(b.maturity)), now = Date.now();
  const a = Math.min(now, ...ts), b = Math.max(...ts), L = 16, R = 16, H = 90;
  const x = (t: number) => L + ((t - a) / Math.max(1, b - a)) * (w - L - R);
  const y0 = new Date(a).getUTCFullYear(), y1 = new Date(b).getUTCFullYear();
  const years: number[] = []; for (let y = y0; y <= y1; y += Math.max(1, Math.ceil((y1 - y0) / 10))) years.push(y);
  const step = Math.max(1, Math.ceil(years.length / Math.max(1, Math.floor((w - L - R) / 40))));
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Bond maturities">
      <line x1={L} x2={w - R} y1={40} y2={40} stroke="var(--grid)" />
      {years.filter((_, i) => i % step === 0).map((y) => <text key={y} x={Math.max(14, x(Date.UTC(y, 0, 1)))} y={H - 8} fontSize="10" fill="var(--muted)" textAnchor="middle">{y}</text>)}
      <line x1={x(now)} x2={x(now)} y1={22} y2={58} stroke="var(--blue)" strokeDasharray="3 3" /><text x={x(now)} y={16} fontSize="10" fill="var(--sel-fg)" textAnchor={x(now) < 24 ? "start" : "middle"}>today</text>
      {items.map((bd, i) => <g key={bd.isin + bd.series}><title>{`${bd.symbol}: ${bd.coupon}%, matures ${bd.maturity}`}</title>
        <circle cx={x(nseDate(bd.maturity))} cy={40} r={4 + Math.max(0, Number(bd.coupon) - 6)} fill="var(--text)" opacity={0.8} />
        <text x={x(nseDate(bd.maturity))} y={i % 2 ? 66 : 24} fontSize="10" fill="var(--soft)" textAnchor={x(nseDate(bd.maturity)) > w - 50 ? "end" : x(nseDate(bd.maturity)) < 50 ? "start" : "middle"}>{bd.symbol}</text></g>)}
    </svg></div>
  );
}

// ═══ ETFs ══════════════════════════════════════════════════════════════════════════════════════════════════════════
type Etf = { symbol: string; tracks: string; assets: string; last: string; nav: string | null; chg_pct: string; one_year_pct: number | null; value: string };
export function EtfsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<{ items: Etf[]; indices: string[]; note: string; source?: string; error?: string }>("etfs", symbol);
  const items = data?.items ?? [];
  const tracks = useMemo(() => { const m = new Map<string, Etf[]>(); items.forEach((e) => m.set(e.tracks, [...(m.get(e.tracks) ?? []), e])); return [...m.entries()].sort((a, b) => b[1].length - a[1].length); }, [items]);
  const yr = items.filter((e) => e.one_year_pct != null);
  const best = yr.reduce<Etf | null>((b, e) => (!b || e.one_year_pct! > b.one_year_pct! ? e : b), null);
  const maxN = Math.max(1, ...tracks.map((t) => t[1].length));
  return (
    <div aria-label="ETFs screen">
      <ViewHead title="ETFs" sub={`${short} · NSE-listed ETFs that track an index this stock belongs to`} />
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading NSE's ETF list…</Loading>}
      {data?.error && <Empty>{data.error}</Empty>}
      {data && !data.error && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr" }}>
          <Box hero label="Index membership">
            <div className="mut" style={{ fontSize: 12 }}>Member of</div>
            <div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>{data.indices?.length ?? 0} <span className="mut" style={{ fontSize: 13 }}>NSE indices</span></div>
            {data.indices?.length ? <ul className="cv-chips">{data.indices.map((x) => <li key={x}>{x}</li>)}</ul> : <div className="mut" style={{ fontSize: 12, marginTop: 6 }}>no NSE index in the app's files</div>}
          </Box>
          <Stat k="ETFs tracking them" v={items.length} s={`${tracks.length} ${tracks.length === 1 ? "index" : "indices"} with an ETF`} />
          <Stat k="Best one-year return" v={best ? signed(best.one_year_pct) : "—"} vClass={tone(best?.one_year_pct)} s={best ? `${best.symbol} · ${best.tracks}` : ""} />
        </div>
        {tracks.length > 0 && <Box title="ETFs by index" right="how many NSE ETFs track each" style={{ marginTop: 12 }}>
          {tracks.map(([t, xs]) => <div key={t} className="cv-etf-row" style={{ display: "grid", gridTemplateColumns: "minmax(120px, 220px) 1fr 40px", gap: 10, alignItems: "center", minHeight: 28, fontSize: 12.5 }}>
            <span>{t}</span><span className="dl-bar"><b style={{ width: `${(xs.length / maxN) * 100}%`, background: "var(--blue)" }} /></span><b style={{ textAlign: "right" }}>{xs.length}</b></div>)}
        </Box>}
        {items.length > 0 ? <>
          <Sect title="Every ETF" sub="each tracks an index the stock belongs to" />
          <Box><Wide label="ETFs"><table aria-label="ETFs"><thead><tr><th>ETF</th><th>Tracks</th><th className="n">Last</th><th className="n">NAV</th><th className="n">Chg %</th><th className="n">1 year %</th></tr></thead>
            <tbody>{items.map((e) => <tr key={e.symbol}><td style={{ fontWeight: 600 }}>{e.symbol}</td><td className="mut">{e.tracks}</td><td className="n">{e.last}</td><td className="n">{e.nav ?? "—"}</td>
              <td className={`n ${tone(Number(e.chg_pct))}`}>{e.chg_pct}</td><td className={`n ${tone(e.one_year_pct)}`} style={{ fontWeight: 600 }}>{e.one_year_pct ?? "—"}</td></tr>)}</tbody></table></Wide></Box>
        </> : <Empty>No NSE-listed ETF tracks an index this stock belongs to.</Empty>}
        <Foot>{data.source} · {data.note}</Foot>
      </>}
    </div>
  );
}

// ═══ Community (private notes) ═════════════════════════════════════════════════════════════════════════════════════
export function CommunityScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const [d, setD] = useState<Awaited<ReturnType<typeof listNotes>> | null>(null);
  const [edit, setEdit] = useKept<{ id?: number; title: string; body: string; kind: string } | null>(`chart.note.${symbol}`, null);      // a half-written note is still there after a look at another page
  const load = () => listNotes(symbol).then(setD).catch(() => {});
  useEffect(() => { load(); }, [symbol]);   // eslint-disable-line react-hooks/exhaustive-deps
  const notes = d?.notes ?? [], ideas = notes.filter((n) => n.kind === "idea").length;
  const lastAt = notes.map((n) => n.updated_at).sort().pop();
  const field = { background: "var(--panel)", border: 0, borderRadius: 12, color: "var(--text)", padding: "9px 12px", font: "inherit", outline: 0 } as const;
  return (
    <div aria-label="Community screen">
      <ViewHead title="Community" sub={`${short} · your own notes and ideas; nothing is published`}>
        <button className="cv-back" onClick={() => setEdit({ title: "", body: "", kind: "note" })}>New note</button>
      </ViewHead>
      <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr" }}>
        <Box hero label="Your notes"><div className="mut" style={{ fontSize: 12 }}>Your notes on {short} <span className="cv-tag" style={{ marginLeft: 6 }}>Private</span></div><div style={{ fontSize: 28, fontWeight: 600, marginTop: 4 }}>{notes.length}</div>
          <div className="mut" style={{ fontSize: 12, marginTop: 6, whiteSpace: "normal" }}>{d?.note}</div></Box>
        <Stat k="Ideas" v={ideas} s={`${(d?.chart_ideas.length ?? 0)} pinned on the chart`} />
        <Stat k="Last written" v={lastAt ? lastAt.slice(0, 10) : "—"} />
      </div>
      {edit && (
        <Box title={edit.id ? "Edit note" : "New note"} style={{ marginTop: 12 }}>
          <div style={{ display: "grid", gap: 8 }}>
            <input aria-label="Note title" value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} placeholder="Title" style={field} />
            <textarea aria-label="Note text" value={edit.body} onChange={(e) => setEdit({ ...edit, body: e.target.value })} rows={5} style={field} />
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <select aria-label="Kind" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value })} style={field}><option value="note">Note</option><option value="idea">Idea</option></select>
              <button className="cv-btn" style={{ background: "var(--active-bg)", color: "var(--active-fg)" }} onClick={() => saveNote({ ...edit, symbol }).then(() => { setEdit(null); load(); })}>Save</button>
              <button className="cv-btn" onClick={() => setEdit(null)}>Cancel</button>
            </div>
          </div>
        </Box>
      )}
      {notes.length > 0 && <Sect title="Every note" sub="newest first" />}
      <div className="cv-col">{notes.map((n) => (
        <article key={n.id} className="cv-box">
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}><span className={`cv-tag${n.kind === "idea" ? " blue" : ""}`}>{n.kind}</span><b>{n.title}</b>
            <span className="mut" style={{ marginLeft: "auto", fontSize: 11.5 }}>{n.updated_at.slice(0, 10)}</span>
            <button className="cv-btn" onClick={() => setEdit({ id: n.id, title: n.title, body: n.body, kind: n.kind })}>Edit</button>
            <button className="cv-btn dl-dn" onClick={() => deleteNote(n.id).then(load)}>Delete</button></div>
          <p style={{ whiteSpace: "pre-wrap", fontSize: 12.5, color: "var(--soft)", margin: "10px 0 0", lineHeight: 1.55 }}>{n.body}</p>
        </article>))}</div>
      {!!d?.chart_ideas.length && <><Sect title="Ideas pinned on the chart" /><Box>{d.chart_ideas.map((x) => <p key={x.id} style={{ padding: "8px 0", borderTop: "1px solid var(--line)", margin: 0, fontSize: 12.5 }}>{x.text}</p>)}</Box></>}
      {d && !notes.length && !d.chart_ideas.length && !edit && <div style={{ marginTop: 12 }}><Empty>No notes on this stock yet.<br /><button className="cv-btn" style={{ marginTop: 12 }} onClick={() => setEdit({ title: "", body: "", kind: "note" })}>Write the first note</button></Empty></div>}
    </div>
  );
}

