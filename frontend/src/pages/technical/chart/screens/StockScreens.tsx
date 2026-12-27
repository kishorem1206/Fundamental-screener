// Stock screens beside the chart (W11), in the Daylight layout of phase 13 (8 Dec 2026; mockups 13–16): Technicals
// (dials of counts per timeframe, never buy or sell words), Seasonals (monthly returns by year), News and Filings.
// Each view: a summary on top (dark hero + stat cards), one visual that explains the data, then every row it had
// before. Every summary figure is worked out in ./derive.ts from the data the view loads.
import { useExplain } from "../../../../insights/useExplain";
import { Fragment, useMemo, useState } from "react";
import { useKept } from "../../../../app/pageState";
import type { Counts, Filing, NewsItem, RatingRow, SeasonYear, TechTf } from "../chartApi";
import { req } from "../../../../api/client";
import { band, busiest, closest, fullYears, latestResults, lean, monthStats, oscScale, quarterBefore, railOf, resultsGap, shortMa, sourceSplit, strongestWeakest, vsAvg, type Rail } from "./derive";
import { Box, Dial, Empty, Foot, Loading, Sect, Seg, SplitBar, Stat, ViewHead, Wide, day, inr, monogram, signed, ticks, tone, useView, useWidth, useX, weekday } from "./kit";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const FULL_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const readTone = (r: string) => (r === "bullish" ? "up" : r === "bearish" ? "dn" : "");

// ═══ 13 Technicals ═════════════════════════════════════════════════════════════════════════════════════════════════
function DialCard({ title, c, hero }: { title: string; c: Counts; hero?: boolean }) {
  const n = c.bullish + c.bearish + c.neutral, b = band(lean(c));
  return (
    <section className={`cv-box cv-dial${hero ? " cv-hero" : ""}`} aria-label={`${title} dial`} style={hero ? { padding: "20px 24px" } : undefined}>
      <div className="cv-box-h" style={{ width: "100%" }}>
        <span className={hero ? "mut" : "cv-box-t"} style={hero ? { fontSize: 12 } : undefined}>{hero ? `${title} · all ${n} readings` : title}</span>
        {!hero && <span className="cv-box-r">{n} readings</span>}
      </div>
      <Dial c={c} size={hero ? 300 : 220} hero={hero} />
      <div className={`word ${b.tone ? `dl-${b.tone}` : ""}`}>{b.word}</div>
      <SplitBar hero={hero} parts={[{ n: c.bullish, cls: "up", label: "bullish" }, { n: c.neutral, cls: "ne", label: "neutral" }, { n: c.bearish, cls: "dn", label: "bearish" }]} />
    </section>
  );
}

/** Three rails (SMA, EMA, other): each average a dot at its value, the close a blue dashed line. */
function Ladder({ mas, close }: { mas: RatingRow[]; close: number }) {
  const [ref, w] = useWidth<HTMLDivElement>(900);
  const pts = mas.filter((m) => m.value != null) as (RatingRow & { value: number })[];
  if (!pts.length) return null;
  const lo = Math.min(close, ...pts.map((p) => p.value)), hi = Math.max(close, ...pts.map((p) => p.value)), pad = (hi - lo) * 0.06 || 1;
  const L = 70, R = 30, x = (v: number) => L + ((v - (lo - pad)) / (hi - lo + 2 * pad)) * (w - L - R);
  const rails: Rail[] = ["SMA", "EMA", "Other"];
  const y = (r: Rail) => 36 + rails.indexOf(r) * 50;
  const H = 210;
  // names of averages that lie close together go below the rail, then higher up, so that each can be read
  const lift = new Map<string, number>();
  for (const r of rails) {
    const ends = [-1e9, -1e9, -1e9];
    for (const p of pts.filter((q) => railOf(q.name) === r).sort((a, b) => a.value - b.value)) {
      const half = shortMa(p.name).length * 3.1 + 3, k = Math.max(0, ends.findIndex((e) => e < x(p.value) - half));
      ends[k] = x(p.value) + half; lift.set(p.name, [-11, 19, -22][k]);
    }
  }
  return (
    <div ref={ref} style={{ width: "100%" }}>
      <svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label={`Close ${inr(close)} against ${pts.length} moving averages`}>
        {rails.map((r) => <g key={r}><text x={0} y={y(r) + 4} fontSize="11.5" fill="var(--muted)">{r}</text><line x1={L - 10} x2={w - R + 10} y1={y(r)} y2={y(r)} stroke="var(--grid)" /></g>)}
        {ticks(lo - pad, hi + pad, Math.max(2, Math.min(9, Math.floor((w - L - R) / 62)))).map((t) => <text key={t} x={x(t)} y={H - 22} fontSize="10" fill="var(--muted)" textAnchor="middle">{t.toLocaleString("en-IN")}</text>)}
        <line x1={x(close)} x2={x(close)} y1={14} y2={y("Other") + 30} stroke="var(--blue)" strokeWidth={1.6} strokeDasharray="4 4" />
        {pts.map((p) => { const below = p.value < close; const r = railOf(p.name); return (
          <g key={p.name}><title>{`${p.name}: ${inr(p.value)} (${signed(vsAvg(close, p.value), 2)} close vs average)`}</title>
            <circle cx={x(p.value)} cy={y(r)} r={5.5} fill={below ? "var(--up)" : "var(--dn)"} />
            <text x={x(p.value)} y={y(r) + (lift.get(p.name) ?? -11)} fontSize="10.5" fontWeight={600} className="cv-halo" fill="var(--text)" textAnchor="middle">{shortMa(p.name)}</text></g>); })}
        <g transform={`translate(${Math.min(w - R - 50, Math.max(L + 50, x(close)))}, ${y("Other") + 42})`}>
          <rect x={-48} y={-12} width={96} height={22} rx={8} fill="var(--blue)" /><text y={4} fontSize="11.5" fontWeight={600} fill="var(--card)" textAnchor="middle">Close {inr(close)}</text></g>
      </svg>
      <div className="cv-ends">
        <span className="dl-up">● below the close: counts bullish</span><span className="dl-dn">above the close: counts bearish ●</span>
      </div>
    </div>
  );
}

function OscCard({ r, maxAbs }: { r: RatingRow; maxAbs: number }) {
  const s = oscScale(r.name), t = readTone(r.reading), v = r.value;
  return (
    <section className="cv-box" aria-label={r.name}>
      <div className="cv-box-h" style={{ marginBottom: 0, alignItems: "center" }}><span style={{ fontSize: 12.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{r.name}</span>
        <span className={`cv-tag ${t}`}>{r.reading}</span></div>
      <div className="val">{v == null ? "—" : inr(v)}</div>
      {s && v != null ? <>
        <div className="cv-mini">
          <div className="tr">
            <span className="z" style={{ left: 0, width: `${((s.zones[0] - s.min) / (s.max - s.min)) * 100}%` }} />
            <span className="z" style={{ left: `${((s.zones[1] - s.min) / (s.max - s.min)) * 100}%`, right: 0 }} />
          </div>
          <span className={`knob ${t}`} style={{ left: `${Math.max(0, Math.min(1, (v - s.min) / (s.max - s.min))) * 100}%` }} />
        </div>
        <div className="cv-mini-l"><span>{s.min}</span><span>{s.label}</span><span>{s.max}</span></div>
      </> : v != null ? <>
        <div className="cv-zero"><span className="mid" />
          <span className="bar" style={{ [v >= 0 ? "left" : "right"]: "50%", width: `${(Math.abs(v) / (maxAbs || 1)) * 44}%`, background: t === "up" ? "var(--up)" : t === "dn" ? "var(--dn-bar)" : "var(--soft)" } as React.CSSProperties} /></div>
        <div className="cv-mini-l"><span>below 0</span><span>{v >= 0 ? "above zero" : "below zero"}</span><span>above 0</span></div>
      </> : null}
    </section>
  );
}

export function TechnicalsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<{ timeframes: Record<string, TechTf>; note: string }>("technicals", symbol);
  const tfs = Object.keys(data?.timeframes ?? {});
  const [tf, setTf] = useKept(`chart.technicals.${symbol}`, "1D");
  const key = data?.timeframes[tf] ? tf : tfs[0];
  const cur = key ? data?.timeframes[key] : undefined;
  const n = cur ? cur.counts.summary.bullish + cur.counts.summary.bearish + cur.counts.summary.neutral : 0;
  const when = cur ? new Date(cur.as_of * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "";
  const below = cur ? cur.mas.filter((m) => m.value != null && m.value < cur.close).length : 0;
  const above = cur ? cur.mas.filter((m) => m.value != null && m.value > cur.close).length : 0;
  useExplain("ta.technicals", cur && !cur.error ? { symbol, tf: key } : null);
  const unb = cur ? cur.oscillators.filter((o) => !oscScale(o.name) && o.value != null).map((o) => Math.abs(o.value!)) : [];
  return (
    <div aria-label="Technicals screen">
      <ViewHead title="Technicals" sub={cur && !cur.error ? `${short} · ${key} · ${n} readings at the ${when} close` : `${short} · counts of readings per timeframe`}>
        {tfs.length > 0 && <Seg label="Timeframe" value={key ?? "1D"} onChange={setTf} options={tfs.map((x) => ({ id: x, label: x }))} />}
      </ViewHead>
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading the ratings…</Loading>}
      {cur?.error && <Empty>{cur.error}</Empty>}
      {cur && !cur.error && <>
        <div className="cv-dials">
          <DialCard title="Oscillators" c={cur.counts.oscillators} />
          <DialCard title="Summary" c={cur.counts.summary} hero />
          <DialCard title="Moving averages" c={cur.counts.ma} />
        </div>
        <Sect title="Price against its moving averages" sub={`Close ${inr(cur.close)} sits between them: ${below} average${below === 1 ? "" : "s"} below it, ${above} above`} />
        <Box><Ladder mas={cur.mas} close={cur.close} /></Box>
        <Sect title="Oscillators" sub="Value on its usual scale; shaded ends are the indicator's own extreme zones" />
        <div className="cv-osc">
          {cur.oscillators.map((o) => <OscCard key={o.name} r={o} maxAbs={Math.max(1, ...unb)} />)}
          <section className="cv-box" aria-label="Closest averages to the close">
            <div className="cv-box-t" style={{ marginBottom: 8 }}>Closest averages to the close</div>
            {closest(cur.mas, cur.close).map((m) => (
              <div key={m.name} style={{ display: "flex", justifyContent: "space-between", fontSize: 12, padding: "4px 0" }}><span>{m.name}</span><b className={tone(m.pct)}>{signed(m.pct, 2)}</b></div>))}
          </section>
        </div>
        <Sect title="Every moving average" sub="distance = close against the average" />
        <Box>
          <Wide label="Moving averages"><table aria-label="Moving averages"><thead><tr><th>Average</th><th className="n">Value</th><th className="n">Close vs average</th><th style={{ paddingLeft: 18 }}>Reading</th></tr></thead>
            <tbody>{cur.mas.map((m) => { const p = m.value != null ? vsAvg(cur.close, m.value) : null; return (
              <tr key={m.name}><td style={{ fontWeight: 600 }}>{m.name}</td><td className="n">{m.value == null ? "—" : inr(m.value)}</td>
                <td className={`n ${tone(p)}`} style={{ fontWeight: 600 }}>{signed(p, 2)}</td>
                <td style={{ paddingLeft: 18 }}><span className={`cv-tag ${readTone(m.reading)}`}>{m.reading}</span> <span className="mut" style={{ fontSize: 11.5 }}>{m.note ?? ""}</span></td></tr>); })}</tbody></table></Wide>
        </Box>
      </>}
      {data && <Foot>{data.note} The bands on the dials use that indicator's thresholds (±0.1, ±0.5), named by direction.</Foot>}
    </div>
  );
}

// ═══ 14 Seasonals ══════════════════════════════════════════════════════════════════════════════════════════════════
const heat = (v: number | null, max: number) => (v == null ? undefined : `color-mix(in srgb, var(${v >= 0 ? "--up" : "--dn"}) ${Math.round(12 + Math.min(1, Math.abs(v) / (max || 1)) * 68)}%, transparent)`);

function MonthBars({ stats, cur }: { stats: ReturnType<typeof monthStats>; cur: number }) {
  const [ref, w] = useWidth<HTMLDivElement>(460);
  const vals = stats.map((s) => s.average ?? 0), lim = Math.max(2, ...vals.map(Math.abs)) * 1.15;
  const H = 210, top = 18, mid = 100, scale = (mid - top) / lim, L = 30, cw = (w - L) / 12;
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Average return by month">
      <rect x={L + cur * cw + 2} y={2} width={cw - 4} height={H - 4} rx={10} fill="var(--sel-bg)" opacity={0.55} />
      {ticks(-lim, lim, 4).map((t) => <g key={t}><text x={0} y={mid - t * scale + 3} fontSize="9.5" fill="var(--muted)">{t > 0 ? "+" : ""}{t}%</text></g>)}
      <line x1={L} x2={w} y1={mid} y2={mid} stroke="var(--grid)" />
      {stats.map((s, i) => { const v = s.average; if (v == null) return null; const h = Math.abs(v) * scale, cx = L + i * cw + cw / 2;
        return <g key={i}><title>{`${MONTHS[i]}: ${signed(v)} on average, rose in ${s.up} of ${s.of} years`}</title>
          <rect x={cx - cw * 0.3} y={v >= 0 ? mid - h : mid} width={cw * 0.6} height={Math.max(1, h)} rx={3} fill={v >= 0 ? "var(--up)" : "var(--dn-bar)"} opacity={i === cur ? 1 : 0.55} />
          <text x={cx} y={v >= 0 ? mid - h - 5 : mid + h + 12} fontSize="9.5" fontWeight={600} fill="var(--text)" textAnchor="middle">{signed(v, 1, "")}</text>
          <text x={cx} y={H - 30} fontSize="10" fill={i === cur ? "var(--sel-fg)" : "var(--muted)"} fontWeight={i === cur ? 600 : 400} textAnchor="middle">{MONTHS[i]}</text>
          {Array.from({ length: s.of }, (_, k) => <circle key={k} cx={cx - ((Math.min(s.of, 5) - 1) * 4) / 2 + (k % 5) * 4} cy={H - 18 + Math.floor(k / 5) * 4} r={1.4} fill={k < s.up ? "var(--text)" : "var(--track)"} />)}
        </g>; })}
    </svg></div>
  );
}

function SeasonLines({ ys }: { ys: SeasonYear[] }) {
  const [ref, w] = useWidth<HTMLDivElement>(460);
  const lines = ys.slice(-5);
  const all = lines.flatMap((y) => y.path.map((p) => p[1]));
  if (!all.length) return <div ref={ref} />;
  const lo = Math.min(0, ...all), hi = Math.max(0, ...all), H = 210, L = 34, R = 74, top = 12, bot = H - 30;
  const xs = (p: number) => L + (p / 365) * (w - L - R), ys_ = (v: number) => bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
  const curYear = lines[lines.length - 1]?.year;
  // end labels, nudged apart so they never overlap
  const ends = lines.map((y) => ({ y, at: ys_(y.path[y.path.length - 1]?.[1] ?? 0) })).sort((a, b) => a.at - b.at);
  for (let i = 1; i < ends.length; i++) if (ends[i].at - ends[i - 1].at < 12) ends[i].at = ends[i - 1].at + 12;
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Seasonal lines, last 5 years">
      {ticks(lo, hi, 5).map((t) => <g key={t}><line x1={L} x2={w - R} y1={ys_(t)} y2={ys_(t)} stroke="var(--grid)" strokeDasharray={t === 0 ? undefined : "2 4"} /><text x={0} y={ys_(t) + 3} fontSize="9.5" fill="var(--muted)">{t > 0 ? "+" : ""}{t}%</text></g>)}
      {MONTHS.map((m, i) => (w - L - R) / 12 < 24 && i % 2 ? null : <text key={m} x={xs(i * 30.4 + 15)} y={H - 10} fontSize="9.5" fill="var(--muted)" textAnchor="middle">{m}</text>)}
      {lines.map((y) => <path key={y.year} fill="none" stroke={y.year === curYear ? "var(--blue)" : "var(--neutral)"} strokeWidth={y.year === curYear ? 2 : 1.1} opacity={y.year === curYear ? 1 : 0.75}
                              d={y.path.map((p, i) => `${i ? "L" : "M"}${xs(p[0] * 2 / 730 * 365).toFixed(1)},${ys_(p[1]).toFixed(1)}`).join("")} />)}
      {ends.map(({ y, at }) => { const last = y.path[y.path.length - 1]; if (!last) return null; return (
        <g key={y.year}><circle cx={xs(last[0] * 2 / 730 * 365)} cy={ys_(last[1])} r={3} fill={y.year === curYear ? "var(--blue)" : "var(--neutral)"} />
          <text x={w - R + 8} y={at + 3} fontSize="10" fontWeight={y.year === curYear ? 600 : 400} fill={y.year === curYear ? "var(--sel-fg)" : "var(--muted)"}>{y.year} {signed(last[1], 0)}{y.partial ? "*" : ""}</text></g>); })}
    </svg></div>
  );
}

export function SeasonalsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<{ years: SeasonYear[]; average: { month: number; average: number | null; up: number; of: number }[]; note: string }>("seasonals", symbol);
  const [span, setSpan] = useKept<"5" | "10">(`chart.seasonals.${symbol}`, "10");
  const ys = useMemo(() => (data?.years ?? []).slice(-Number(span)), [data, span]);
  const stats = useMemo(() => monthStats(ys), [ys]);
  const m = new Date().getMonth();
  const here = stats[m], sw = ys.length ? strongestWeakest(stats) : null, fy = fullYears(ys);
  const maxAbs = Math.max(1, ...ys.flatMap((y) => y.months.map((v) => Math.abs(v ?? 0))));
  const maxYear = Math.max(1, ...ys.map((y) => Math.abs(y.return)));
  useExplain("ta.seasonals", ys.length ? { symbol, span: Number(span) } : null);
  return (
    <div aria-label="Seasonals screen">
      <ViewHead title="Seasonals" sub={ys.length ? `${short} · how each month has gone since ${ys[0].year}` : `${short} · monthly returns by year`}>
        <Seg label="Years" value={span} onChange={setSpan} options={[{ id: "5", label: "5 years" }, { id: "10", label: "10 years" }]} />
      </ViewHead>
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading the monthly returns…</Loading>}
      {data && !ys.length && <Empty>Not enough price history for seasonals.</Empty>}
      {ys.length > 0 && sw && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr 1fr" }}>
          <Box hero label={`This month, ${FULL_MONTHS[m]}`}>
            <div className="mut" style={{ fontSize: 12 }}>This month · {FULL_MONTHS[m]}</div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 10, marginTop: 6 }}><span className={tone(here.average)} style={{ fontSize: 28, fontWeight: 600 }}>{signed(here.average)}</span><span className="mut">average, {here.of} years</span></div>
            <div className="cv-blocks">{ys.map((y) => { const v = y.months[m]; return <span key={y.year} title={`${y.year}: ${v == null ? "no data yet" : signed(v)}`}
              style={{ background: v == null ? "var(--hero-track)" : `var(${v >= 0 ? "--up" : "--dn"})`, opacity: v == null ? 0.5 : y.partial ? 0.45 : 0.35 + Math.min(1, Math.abs(v) / maxAbs) * 0.65 }} />; })}</div>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11 }} className="mut"><span>{ys[0].year}</span><span>rose in {here.up} of {here.of} years</span><span>{ys[ys.length - 1].year}{ys[ys.length - 1].partial ? "*" : ""}</span></div>
            {here.best && here.worst && <div style={{ fontSize: 12, marginTop: 10 }}><span className="mut">Best {MONTHS[m]} {here.best.year}</span> <b className="dl-up">{signed(here.best.v)}</b> <span className="mut">· worst {here.worst.year}</span> <b className="dl-dn">{signed(here.worst.v)}</b></div>}
          </Box>
          <Stat k="Strongest month on average" v={<>{MONTHS[sw.strongest.month]} {signed(sw.strongest.average)}</>} vClass={tone(sw.strongest.average)} s={`rose in ${sw.strongest.up} of ${sw.strongest.of} years`} />
          <Stat k="Weakest month on average" v={<>{MONTHS[sw.weakest.month]} {signed(sw.weakest.average)}</>} vClass={tone(sw.weakest.average)} s={`rose in ${sw.weakest.up} of ${sw.weakest.of} years`} />
          <Stat k="Full years that ended up" v={`${fy.up} of ${fy.of}`} s={fy.best && fy.worst ? <>best {fy.best.year} <b className="dl-up">{signed(fy.best.return)}</b> · worst {fy.worst.year} <b className={tone(fy.worst.return)}>{signed(fy.worst.return)}</b></> : null} />
        </div>
        <div className="cv-grid" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 12 }}>
          <Box title="Average return by month" right={`dots: years it rose, of ${ys.length}`}><MonthBars stats={stats} cur={m} /></Box>
          <Box title={`Seasonal lines, last ${Math.min(5, ys.length)} years`} right="% from each year's start, month-end"><SeasonLines ys={ys} /></Box>
        </div>
        <Sect title={`Month by month, ${ys[0].year} to ${ys[ys.length - 1].year}`} sub="% · colour depth follows the size of the move · a dashed cell has no data" />
        <Box>
          <Wide label="Monthly returns"><table className="cv-heat" aria-label="Monthly returns">
            <thead><tr><th>Year</th>{MONTHS.map((x, i) => <th key={x} className={`c${i === m ? " cur" : ""}`}>{x}</th>)}<th className="n" style={{ paddingLeft: 16 }}>Year</th></tr></thead>
            <tbody>
              {[...ys].reverse().map((y) => (
                <tr key={y.year} className={y.partial ? "part" : undefined}><td style={{ fontWeight: 600, paddingRight: 10 }}>{y.year}{y.partial && <small className="cv-part">part year</small>}</td>
                  {y.months.map((v, i) => <td key={i}>{v == null ? <span className="hc none" role="img" aria-label="no data" /> : <span className="hc" style={{ background: heat(v, maxAbs) }}>{signed(v, 1, "")}</span>}</td>)}
                  <td className="n" style={{ paddingLeft: 16, whiteSpace: "nowrap" }}><b className={tone(y.return)}>{signed(y.return)}{y.partial ? "*" : ""}</b>
                    <span className="cv-ybar"><b style={{ [y.return >= 0 ? "left" : "right"]: "50%", width: `${(Math.abs(y.return) / maxYear) * 50}%`, background: `var(${y.return >= 0 ? "--up" : "--dn"})` } as React.CSSProperties} /></span></td></tr>
              ))}
              <tr className="avg"><td>Average</td>{stats.map((s) => <td key={s.month} className={`c ${tone(s.average)}`}>{s.average == null ? "" : signed(s.average, 1, "")}</td>)}<td /></tr>
              <tr className="rose"><td>Rose</td>{stats.map((s) => <td key={s.month} className="c">{s.of ? `${s.up}/${s.of}` : ""}</td>)}<td /></tr>
            </tbody>
          </table></Wide>
        </Box>
      </>}
      {data && <Foot>* year to date or a part year. {data.note}</Foot>}
    </div>
  );
}

// ═══ 15 News ═══════════════════════════════════════════════════════════════════════════════════════════════════════
const ICON_LINK = <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" /><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" /></svg>;
const hm = (iso: string | null) => (iso ? iso.slice(11, 16) : "");

function Coverage({ items, cluster, clusterLabel }: { items: NewsItem[]; cluster: { from: string; to: string; n: number } | null; clusterLabel: string | null }) {
  const [ref, w] = useWidth<HTMLDivElement>(900);
  const days = items.map((i) => i.published_at?.slice(0, 10)).filter((x): x is string => !!x);
  if (!days.length) return <div ref={ref} />;
  const t = (d: string) => Date.parse(`${d}T00:00:00Z`) / 86_400_000;
  const a = Math.min(...days.map(t)), b = Math.max(...days.map(t)), L = 40, R = 40;
  const x = (d: number) => L + ((d - a) / Math.max(1, b - a)) * (w - L - R);
  const counts = new Map<string, number>(); days.forEach((d) => counts.set(d, (counts.get(d) ?? 0) + 1));
  const H = 150, base = 96, inC = (d: string) => !!cluster && d >= cluster.from && d <= cluster.to;
  const weeks: number[] = []; for (let d = a; d <= b; d += 7) weeks.push(d);
  // the stretch is named beside it, on the side that has room
  const right = cluster ? x(t(cluster.to)) + 22 : 0, left = cluster ? x(t(cluster.from)) - 22 : 0, after = right + 165 < w || left < 165;
  const at = after ? Math.min(right, Math.max(right - 22, w - 165)) : left, side = after ? undefined : "end";
  const gapDays = Math.max(1, Math.ceil(52 / Math.max(1, ((w - L - R) / Math.max(1, b - a)) * 7)));
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="Coverage by day">
      {cluster && <><rect x={x(t(cluster.from)) - 14} y={22} width={x(t(cluster.to)) - x(t(cluster.from)) + 28} height={base - 4} rx={8} fill="var(--sel-bg)" opacity={0.6} />
        {clusterLabel && <text x={at} y={50} fontSize="12" fontWeight={600} fill="var(--sel-fg)" textAnchor={side}>{clusterLabel} · {cluster.n} stories</text>}
        <text x={at} y={65} fontSize="11" fill="var(--muted)" textAnchor={side}>{day(cluster.from)} – {day(cluster.to)}</text></>}
      <line x1={L - 10} x2={w - R + 10} y1={base + 8} y2={base + 8} stroke="var(--grid)" />
      {weeks.filter((_, i) => i % gapDays === 0).map((d) => <g key={d}><line x1={x(d)} x2={x(d)} y1={base + 4} y2={base + 12} stroke="var(--grid)" /><text x={x(d)} y={H - 8} fontSize="10" fill="var(--muted)" textAnchor="middle">{day(new Date(d * 86_400_000).toISOString())}</text></g>)}
      {[...counts.entries()].map(([d, n]) => <g key={d}><title>{`${day(d)}: ${n} ${n === 1 ? "story" : "stories"}`}</title>
        {Array.from({ length: Math.min(n, 10) }, (_, k) => <circle key={k} cx={x(t(d))} cy={base - k * 7.5} r={3} fill={inC(d) ? "var(--blue)" : "var(--blue)"} opacity={inC(d) ? 1 : 0.8} />)}
        <text x={x(t(d))} y={base + 26} fontSize="10.5" fontWeight={600} fill="var(--text)" textAnchor="middle">{n}</text></g>)}
    </svg></div>
  );
}

export function NewsScreen({ symbol }: { symbol: string }) {
  const { short, goTo } = useView();
  const { data, err } = useX<{ company: NewsItem[]; market: NewsItem[] }>("news", symbol);
  const [src, setSrc] = useKept(`chart.news.${symbol}`, "all");
  const [q, setQ] = useKept(`chart.news.q.${symbol}`, "");
  const all = useMemo(() => [...(data?.company ?? [])].sort((a, b) => (b.published_at ?? "").localeCompare(a.published_at ?? "")), [data]);
  const split = sourceSplit(all);
  const items = all.filter((n) => (src === "all" || (n.source ?? "Other") === src) && (!q || n.headline.toLowerCase().includes(q.toLowerCase())));
  const latest = all[0];
  const cluster = busiest(all);
  const inCluster = cluster ? all.filter((n) => n.published_at && n.published_at.slice(0, 10) >= cluster.from && n.published_at.slice(0, 10) <= cluster.to) : [];
  const resultsQ = cluster && inCluster.some((n) => /\bresults?\b/i.test(n.headline)) ? quarterBefore(cluster.to).split(" ")[1] : null;
  const dated = all.filter((n) => n.published_at);
  const groups = useMemo(() => {
    const m = new Map<string, NewsItem[]>();
    items.forEach((n) => { const k = n.published_at?.slice(0, 10) ?? "—"; m.set(k, [...(m.get(k) ?? []), n]); });
    return [...m.entries()];
  }, [items]);
  return (
    <div aria-label="News screen">
      <ViewHead title="News" sub={`${short} · stories the app has read, newest first`}>
        {split.length > 0 && <Seg label="Source" value={src} onChange={setSrc} options={[{ id: "all", label: <>All<i>{all.length}</i></> }, ...split.map(([s, n]) => ({ id: s, label: <>{s}<i>{n}</i></> }))]} />}
        <label className="cv-field"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></svg>
          <input aria-label="Search headlines" placeholder="Search headlines" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 130 }} /></label>
      </ViewHead>
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading the stored stories…</Loading>}
      {data && !all.length && <Empty>No stored news for this stock.</Empty>}
      {latest && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.65fr 1fr" }}>
          <Box hero label="Latest story">
            <div style={{ display: "flex", gap: 10, alignItems: "center", fontSize: 12 }}><span className="cv-tag">Latest</span><span className="mut">{latest.published_at ? `${weekday(latest.published_at)} · ${hm(latest.published_at)}` : ""}{latest.source ? ` · ${latest.source}` : ""}</span></div>
            <h3>{latest.headline}</h3>
            {latest.summary && <p className="mut" style={{ fontSize: 12.5, lineHeight: 1.55, margin: "0 0 14px", whiteSpace: "normal" }}>{latest.summary}</p>}
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {latest.url && <a className="cv-btn" href={latest.url} target="_blank" rel="noreferrer noopener">{ICON_LINK}Read on {latest.source ?? "the source"}</a>}
              {latest.published_at && goTo && <button className="cv-btn" onClick={() => goTo(latest.published_at!.slice(0, 10))}>Show {day(latest.published_at)} on the chart</button>}
            </div>
          </Box>
          <div className="cv-col">
            <Stat k="Stories in the window" v={<>{all.length} <span className="mut" style={{ fontSize: 12 }}>{dated.length ? `${day(dated[dated.length - 1].published_at)} to ${day(dated[0].published_at)}` : ""}</span></>}>
              <div className="cv-split" style={{ marginTop: 14 }}>{split.slice(0, 3).map(([s, n], i) => <span key={s} className={`k${i + 1}`} style={{ flex: n }} title={`${s}: ${n}`} />)}</div>
              <div className="cv-split-l" style={{ fontSize: 11.5 }}>{split.slice(0, 3).map(([s, n]) => <span key={s}><b>{n}</b> <span className="mut">{s}</span></span>)}</div>
            </Stat>
            <Stat k="Busiest stretch" v={cluster ? `${day(cluster.from)} – ${day(cluster.to)}` : "No cluster"}
                  s={cluster ? `${cluster.n} of ${all.length} stories${resultsQ ? `, around the ${resultsQ} results` : ""}` : "no 4 or more stories within 4 days"} />
          </div>
        </div>
        <Box title="Coverage by day" right="one dot per story" style={{ marginTop: 12 }}>
          <Coverage items={all} cluster={cluster} clusterLabel={resultsQ ? `${resultsQ} results` : cluster ? "Busiest stretch" : null} />
        </Box>
        <Sect title="Every story" sub="newest first; links open the original" />
        {!items.length && <Empty>No story matches.</Empty>}
        {groups.map(([d, xs]) => (
          <Fragment key={d}>
            <div className="cv-news-day"><span>{d === "—" ? "Undated" : weekday(d)}</span><span className="n">{xs.length} {xs.length === 1 ? "story" : "stories"}</span></div>
            <div className="cv-feed">{xs.map((n, i) => (
              <article key={i} className="cv-box cv-story">
                <span className="t">{hm(n.published_at)}</span>
                <div style={{ minWidth: 0 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 11.5 }}><span className="cv-mono" aria-hidden>{monogram(n.source)}</span><span className="mut">{n.source ?? ""}</span>
                    {n.url && <a className="cv-link" style={{ marginLeft: "auto" }} aria-label={`Open the story at ${n.source ?? "its source"}: ${n.headline}`} href={n.url} target="_blank" rel="noreferrer noopener">{ICON_LINK}Open</a>}</div>
                  <h4>{n.url ? <a href={n.url} target="_blank" rel="noreferrer noopener">{n.headline}</a> : n.headline}</h4>
                  {n.summary && <p>{n.summary}</p>}
                </div>
              </article>))}</div>
          </Fragment>
        ))}
      </>}
    </div>
  );
}

// ═══ 16 Filings ════════════════════════════════════════════════════════════════════════════════════════════════════
const KIND: Record<string, string> = { slides: "Slides", transcript: "Call transcript", recording: "Earnings call", interim: "Interim report", annual: "Annual report", event: "Filing" };
const KIND_N: Record<string, string> = { interim: "Interim reports", slides: "Slides", transcript: "Call transcripts", recording: "Earnings calls", annual: "Annual reports", event: "Filings" };
const path = (d: string) => <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={d} /></svg>;
const KIND_ICON: Record<string, JSX.Element> = {
  interim: path("M14 3H6v18h12V7zM14 3v4h4M9 12h6M9 16h6"), slides: path("M3 4h18v12H3zM8 20h8M12 16v4"), transcript: path("M4 5h16v11H9l-5 4z"),
  recording: path("M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3"), annual: path("M3 5h7a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H3zM21 5h-7a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h7z"),
  event: path("M5 3h14v18H5zM9 8h6M9 12h6M9 16h4"),
};
const qEnd = (p: string) => { const m = /^FY(\d+) Q(\d)$/.exec(p); if (!m) return null; const fy = 2000 + Number(m[1]), q = Number(m[2]);
  return q === 4 ? `31 Mar ${fy}` : q === 1 ? `30 Jun ${fy - 1}` : q === 2 ? `30 Sep ${fy - 1}` : `31 Dec ${fy - 1}`; };
type Check = { items: { period_end: string; basis: string; date: string | null; url: string }[]; error?: string; source?: string };

function FilingTimeline({ items, gap }: { items: Filing[]; gap: { period: string; date: string } | null }) {
  const [ref, w] = useWidth<HTMLDivElement>(900);
  const dated = items.filter((x) => x.date);
  if (!dated.length) return <div ref={ref} />;
  const y0 = Math.min(...dated.map((x) => Number(x.date!.slice(0, 4)))), now = new Date();
  const t = (iso: string) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`);
  const a = Date.UTC(y0, 0, 1), b = Math.max(now.getTime(), gap ? t(gap.date) : 0) + 20 * 86_400_000, L = 110, R = 20;
  const x = (ms: number) => L + ((ms - a) / (b - a)) * (w - L - R);
  const rows: [string, (f: Filing) => boolean][] = [["Results", (f) => f.kind === "interim"], ["Slides and calls", (f) => ["slides", "transcript", "recording"].includes(f.kind)],
    ["Annual reports", (f) => f.kind === "annual"], ["Other filings", (f) => f.kind === "event"]];
  const ry = (i: number) => 34 + i * 26, H = 150;
  const years: number[] = []; for (let y = y0; y <= now.getUTCFullYear(); y++) years.push(y);
  return (
    <div ref={ref}><svg width={w} height={H} viewBox={`0 0 ${w} ${H}`} role="img" aria-label="When the filings came out">
      {years.map((y) => <g key={y}><line x1={x(Date.UTC(y, 0, 1))} x2={x(Date.UTC(y, 0, 1))} y1={20} y2={ry(3) + 8} stroke="var(--grid)" /><text x={x(Date.UTC(y, 0, 1)) + 4} y={H - 12} fontSize="10.5" fill="var(--muted)">{y}</text></g>)}
      {rows.map(([lab, f], i) => <g key={lab}><text x={0} y={ry(i) + 4} fontSize="11" fill="var(--muted)">{lab}</text><line x1={L - 6} x2={w - R} y1={ry(i)} y2={ry(i)} stroke="var(--line)" />
        {dated.filter(f).map((d, k) => <circle key={k} cx={x(t(d.date!))} cy={ry(i)} r={4.5} fill={i === 0 ? "var(--blue)" : "var(--text)"} stroke="var(--card)" strokeWidth={1.2}><title>{`${KIND[d.kind] ?? d.kind} · ${day(d.date, true)} · ${d.title}`}</title></circle>)}</g>)}
      {gap && <g><circle cx={x(t(gap.date))} cy={ry(0)} r={6} fill="none" stroke="var(--blue)" strokeWidth={1.5} strokeDasharray="2 2" />
        <text x={Math.min(w - R, x(t(gap.date)))} y={ry(0) - 12} fontSize="10" fontWeight={600} fill="var(--sel-fg)" textAnchor="end">{gap.period.split(" ").reverse().join(" ")} · not read yet</text></g>}
    </svg></div>
  );
}

export function FilingsScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { data, err } = useX<{ items: Filing[]; note: string }>("filings", symbol);
  const { data: news } = useX<{ company: NewsItem[] }>("news", symbol);
  const [cat, setCat] = useKept<"all" | "earnings" | "reports" | "events">(`chart.filings.${symbol}`, "all");
  const [check, setCheck] = useState<Check | "busy" | null>(null);
  const all = data?.items ?? [];
  const items = all.filter((x) => cat === "all" || x.category === cat);
  const groups = useMemo(() => {
    const m = new Map<string, Filing[]>();
    for (const x of items) m.set(x.period ?? "—", [...(m.get(x.period ?? "—") ?? []), x]);
    return [...m.entries()];
  }, [items]);
  const fys = [...new Set(groups.map(([p]) => p.split(" ")[0]))];
  const last = latestResults(all);
  const gap = news ? resultsGap(all, news.company.map((n) => ({ headline: n.headline, published_at: n.published_at }))) : null;
  const counts = Object.keys(KIND_N).map((k) => [k, all.filter((x) => x.kind === k).length] as const).filter(([, n]) => n > 0);
  const dates = all.map((x) => x.date).filter((d): d is string => !!d).sort();
  const ann = all.filter((x) => x.kind === "annual").sort((a, b) => (b.date ?? "").localeCompare(a.date ?? ""))[0];
  const pick = (f: (x: Filing) => boolean) => last?.items.find(f);
  const links: [string, Filing | undefined][] = last ? [
    ["Results, consolidated", pick((x) => x.kind === "interim" && /consolidated/i.test(x.title) && !/standalone/i.test(x.title))],
    ["Results, standalone", pick((x) => x.kind === "interim" && /standalone/i.test(x.title) && !/consolidated/i.test(x.title))],
    ["Media release", pick((x) => /media release/i.test(x.title))], ["Investor presentation", pick((x) => x.kind === "slides")],
    ["Analyst call transcript", pick((x) => x.kind === "transcript")], [ann ? `Annual report ${ann.period ?? ""}`.trim() : "Annual report", ann],
  ] : [];
  const tr = last?.items.find((x) => x.kind === "transcript"), call = last?.items.find((x) => x.kind === "recording");
  const runCheck = () => { setCheck("busy"); req<Check>(`/technical/chart/filings/check?symbol=${encodeURIComponent(symbol)}`).then(setCheck).catch((e: Error) => setCheck({ items: [], error: e.message })); };
  const nseHas = check && check !== "busy" && gap ? check.items.filter((f) => quarterBefore(new Date(Date.parse(f.period_end) + 20 * 86_400_000).toISOString()) === gap.period) : [];
  return (
    <div aria-label="Filings screen">
      <ViewHead title="Filings" sub={`${short} · results, reports and announcements`}>
        <Seg label="Category" value={cat} onChange={setCat} options={[{ id: "all", label: "All" }, { id: "earnings", label: "Earnings" }, { id: "reports", label: "Reports" }, { id: "events", label: "Events" }]} />
      </ViewHead>
      {err && <Empty>{err}</Empty>}
      {!data && !err && <Loading>Reading the filings…</Loading>}
      {data && !all.length && <Empty>No filings stored for this stock.</Empty>}
      {all.length > 0 && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.45fr 1fr" }}>
          <Box hero label="Latest results filed">
            {last ? <>
              <div className="mut" style={{ fontSize: 12 }}>Latest results filed</div>
              <div style={{ fontSize: 22, fontWeight: 600, marginTop: 4 }}>{last.period}{qEnd(last.period) ? ` · quarter to ${qEnd(last.period)}` : ""}</div>
              <div className="mut" style={{ fontSize: 12, marginTop: 4, whiteSpace: "normal" }}>Filed {day(last.date, true)}{call ? `, with the analyst call on ${day(call.date)}` : ""}{tr ? `${call ? " and" : ", with"} its transcript on ${day(tr.date)}` : ""}</div>
              <div className="cv-qlinks">{links.filter(([, f]) => f).map(([l, f]) => f!.url
                ? <a key={l} href={f!.url} target="_blank" rel="noreferrer noopener"><b style={{ fontWeight: 600 }}>{l}</b><small>{day(f!.date, true)} {ICON_LINK}</small></a>
                : <span key={l}><b style={{ fontWeight: 600 }}>{l}</b><small>{day(f!.date, true)}</small></span>)}</div>
            </> : <div className="mut">No quarterly results filing on record.</div>}
          </Box>
          <div className="cv-col">
            {gap && (
              <section className="cv-box cv-gap" aria-label="Results not read yet">
                <div style={{ display: "flex", gap: 10, alignItems: "center", fontWeight: 600 }}><span className="cv-ficon" style={{ background: "var(--sel-bg)", color: "var(--sel-fg)" }}>{path("M12 8v5M12 16h.01M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z")}</span>
                  {gap.period.split(" ").reverse().join(" ")} is not in this list yet</div>
                <p className="mut" style={{ fontSize: 11.5, lineHeight: 1.5, margin: "10px 0", whiteSpace: "normal" }}>News on this page reports {gap.period.split(" ")[1]} results on {day(gap.date, true)}, but no filing for that quarter has been read. The list shows only what the app has read from NSE and company sources.</p>
                <button className="cv-btn" onClick={runCheck} disabled={check === "busy"}>{path("M21 12a9 9 0 1 1-3-6.7L21 8M21 3v5h-5")}{check === "busy" ? "Asking NSE…" : "Check NSE again"}</button>
                {check && check !== "busy" && <p style={{ fontSize: 11.5, margin: "10px 0 0", whiteSpace: "normal" }} aria-live="polite">
                  {check.error ? <span className="mut">{check.error}</span>
                    : nseHas.length ? <>NSE has it: {nseHas.map((f, i) => <span key={i}>{i ? ", " : ""}<a href={f.url} target="_blank" rel="noreferrer noopener"><b>{f.basis.toLowerCase()}</b> filed {day(f.date, true)}</a></span>)}. <span className="mut">The nightly filings job adds it to this list.</span></>
                    : <span className="mut">NSE's results feed has nothing for {gap.period} yet (newest there: {check.items[0] ? `quarter to ${day(check.items[0].period_end, true)}` : "none"}).</span>}</p>}
              </section>)}
            <Stat k="Filings the app has read" v={<>{all.length} <span className="mut" style={{ fontSize: 12 }}>{dates.length ? `${day(dates[0], true).replace(/^\d+ /, "")} to ${day(dates[dates.length - 1], true).replace(/^\d+ /, "")}` : ""}</span></>} />
          </div>
        </div>
        <div className="cv-grid" style={{ gridTemplateColumns: `repeat(${Math.max(1, counts.length)}, minmax(0, 1fr))`, marginTop: 12 }} data-counts>
          {counts.map(([k, n]) => <section key={k} className="cv-box" style={{ display: "flex", gap: 12, alignItems: "center", padding: "14px 16px" }} aria-label={KIND_N[k]}>
            <span className="cv-ficon">{KIND_ICON[k]}</span><div><div style={{ fontSize: 18, fontWeight: 600 }}>{n}</div><div className="mut" style={{ fontSize: 11 }}>{n === 1 ? KIND[k] : KIND_N[k]}</div></div></section>)}
        </div>
        <Box title="When they came out" right="blue: results · dark: everything else" style={{ marginTop: 12 }}><FilingTimeline items={all} gap={gap} /></Box>
        <Sect title="Every filing, by period" sub="links open the original on NSE or the company site" />
        {!items.length && <Empty>No filings stored for this stock in this category.</Empty>}
        {fys.length > 1 && <div className="cv-jump" role="group" aria-label="Go to a year"><span className="mut">Go to</span>{fys.map((y) => (
          <button key={y} onClick={(e) => { const el = e.currentTarget.closest(".dl-screen")?.querySelector<HTMLElement>(`[data-fy="${CSS.escape(y)}"]`); el?.scrollIntoView({ block: "start" }); el?.focus({ preventScroll: true }); }}>{y === "—" ? "No period" : y}</button>))}</div>}
        <div className="cv-col">{groups.map(([p, xs]) => { const ds = xs.map((x) => x.date).filter((d): d is string => !!d).sort(); return (
          <div key={p} data-fy={groups.find(([q]) => q.split(" ")[0] === p.split(" ")[0])?.[0] === p ? p.split(" ")[0] : undefined} tabIndex={-1} className="cv-year"><Box label={`${p} filings`} title={<span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}><span style={{ fontSize: 15 }}>{p === "—" ? "No period given" : p}</span><span className="cv-tag">{xs.length} {xs.length === 1 ? "filing" : "filings"}</span></span>}
               right={ds.length ? (ds[0] === ds[ds.length - 1] ? day(ds[0], true) : `${day(ds[0], true)} – ${day(ds[ds.length - 1], true)}`) : ""}>
            {xs.map((x, i) => (
              <div key={i} className="cv-frow">
                <span className="cv-ficon">{KIND_ICON[x.kind] ?? KIND_ICON.event}</span>
                <div><div className="ty">{KIND[x.kind] ?? x.kind}</div><div className="dt">{day(x.date, true)}</div></div>
                <div className="ti">{x.url ? <a href={x.url} target="_blank" rel="noreferrer noopener">{x.title}</a> : x.title}</div>
                {x.url ? <a className="cv-link" aria-label={`Open ${KIND[x.kind] ?? x.kind}, ${day(x.date, true)}: ${x.title}`} href={x.url} target="_blank" rel="noreferrer noopener">{ICON_LINK}Open</a> : <span />}
              </div>))}
          </Box></div>); })}</div>
      </>}
      {data && <Foot>{data.note}</Foot>}
    </div>
  );
}
