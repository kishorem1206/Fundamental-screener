// Stock screens beside the chart (W11): Technicals (gauges of counts per timeframe, never buy or sell words),
// Seasonals (monthly returns by year and seasonal lines), News and Filings. W12 and W13 add more screens.
import { useEffect, useMemo, useState } from "react";
import { getScreen, type Counts, type Filing, type NewsItem, type RatingRow, type SeasonYear, type TechTf } from "../chartApi";

const row = { borderTop: "1px solid var(--border-subtle)" } as const;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const tone = (r: string) => (r === "bullish" ? "#22c55e" : r === "bearish" ? "#ef4444" : "var(--text-dim)");
const cellTone = (v: number | null) => (v === null ? undefined : v >= 0 ? `rgba(34,197,94,${Math.min(0.6, Math.abs(v) / 15 + 0.08)})` : `rgba(239,68,68,${Math.min(0.6, Math.abs(v) / 15 + 0.08)})`);

function useScreen<T>(screen: string, symbol: string) {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setData(null); setErr(null); getScreen<T>(screen, symbol).then(setData).catch((e: Error) => setErr(e.message)); }, [screen, symbol]);
  return { data, err };
}

/** A half-circle gauge: the needle leans to the side with more readings; the words are the counts. */
function Gauge({ title, c }: { title: string; c: Counts }) {
  const total = c.bullish + c.bearish + c.neutral || 1;
  const lean = (c.bullish - c.bearish) / total;                  // −1 … 1
  const ang = Math.PI * (1 - (lean + 1) / 2);
  const x = 60 + 44 * Math.cos(ang), y = 60 - 44 * Math.sin(ang);
  return (
    <figure className="flex flex-col items-center" aria-label={`${title}: ${c.bullish} bullish, ${c.bearish} bearish, ${c.neutral} neutral`}>
      <svg viewBox="0 0 120 68" className="w-40">
        <path d="M10 60 A50 50 0 0 1 43 13" stroke="#ef4444" strokeWidth="7" fill="none" opacity="0.7" />
        <path d="M45 12 A50 50 0 0 1 75 12" stroke="var(--text-dim)" strokeWidth="7" fill="none" opacity="0.5" />
        <path d="M77 13 A50 50 0 0 1 110 60" stroke="#22c55e" strokeWidth="7" fill="none" opacity="0.7" />
        <line x1="60" y1="60" x2={x} y2={y} stroke="var(--text-primary)" strokeWidth="2.5" strokeLinecap="round" />
        <circle cx="60" cy="60" r="3.5" fill="var(--text-primary)" />
      </svg>
      <figcaption className="text-xs text-center"><p className="font-medium">{title}</p>
        <p><span style={{ color: "#22c55e" }}>{c.bullish} bullish</span> · <span style={{ color: "var(--text-dim)" }}>{c.neutral} neutral</span> · <span style={{ color: "#ef4444" }}>{c.bearish} bearish</span></p>
      </figcaption>
    </figure>
  );
}

function Rows({ rows, title }: { rows: RatingRow[]; title: string }) {
  return (
    <table className="w-full text-xs" aria-label={title}>
      <thead><tr style={{ color: "var(--text-dim)" }}><th className="text-left">{title}</th><th className="text-right">Value</th><th className="text-right">Reading</th></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r.name} style={row}><td className="py-0.5">{r.name}</td><td className="text-right tabular-nums">{r.value ?? "—"}</td>
          <td className="text-right" style={{ color: tone(r.reading) }}>{r.reading}{r.note ? ` (${r.note})` : ""}</td></tr>
      ))}</tbody>
    </table>
  );
}

export function TechnicalsScreen({ symbol }: { symbol: string }) {
  const { data, err } = useScreen<{ timeframes: Record<string, TechTf>; note: string }>("technicals", symbol);
  const tfs = Object.keys(data?.timeframes ?? {});
  const [tf, setTf] = useState("1D");
  const cur = data?.timeframes[tf] ?? data?.timeframes[tfs[0]];
  return (
    <div className="p-4 overflow-auto" aria-label="Technicals screen">
      <div className="flex gap-1 mb-3" role="tablist">{tfs.map((x) => <button key={x} role="tab" aria-selected={x === tf} className="stage-pill px-2" style={{ color: x === tf ? "var(--accent-gold-bright)" : undefined }} onClick={() => setTf(x)}>{x}</button>)}</div>
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      {cur && !cur.error && (
        <>
          <div className="flex flex-wrap justify-around gap-4 mb-4">
            <Gauge title="Oscillators" c={cur.counts.oscillators} /><Gauge title="Summary" c={cur.counts.summary} /><Gauge title="Moving averages" c={cur.counts.ma} />
          </div>
          <div className="grid md:grid-cols-2 gap-6"><Rows rows={cur.oscillators} title="Oscillators" /><Rows rows={cur.mas} title="Moving averages" /></div>
        </>
      )}
      {cur?.error && <p style={{ color: "var(--text-dim)" }}>{cur.error}</p>}
      {data && <p className="mt-3 text-xs" style={{ color: "var(--text-dim)" }}>{data.note}</p>}
    </div>
  );
}

export function SeasonalsScreen({ symbol }: { symbol: string }) {
  const { data, err } = useScreen<{ years: SeasonYear[]; average: { month: number; average: number | null; up: number; of: number }[]; note: string }>("seasonals", symbol);
  const ys = data?.years ?? [];
  const colors = ["#f5b942", "#38bdf8", "#a78bfa", "#f472b6", "#34d399", "#fb923c", "#60a5fa", "#e879f9", "#facc15", "#94a3b8"];
  const lines = ys.slice(-5);
  const all = lines.flatMap((y) => y.path.map((p) => p[1]));
  const lo = Math.min(0, ...all), hi = Math.max(0, ...all), span = hi - lo || 1;
  return (
    <div className="p-4 overflow-auto" aria-label="Seasonals screen">
      {err && <p style={{ color: "var(--accent-red)" }}>{err}</p>}
      <p className="eyebrow mb-1">Seasonal lines (last 5 years, % from each year's start)</p>
      <svg viewBox="0 0 730 220" className="w-full max-w-4xl h-56 mb-1" role="img" aria-label="Seasonal lines">
        <line x1="0" x2="730" y1={200 - ((0 - lo) / span) * 190} y2={200 - ((0 - lo) / span) * 190} stroke="var(--text-dim)" strokeDasharray="3 3" />
        {MONTHS.map((m, i) => <text key={m} x={i * 61 + 4} y="216" fontSize="10" fill="var(--text-dim)">{m}</text>)}
        {lines.map((y, k) => <path key={y.year} fill="none" stroke={colors[k % colors.length]} strokeWidth={k === lines.length - 1 ? 2 : 1.2}
                                    d={y.path.map((p, i) => `${i ? "L" : "M"}${(p[0] * 2).toFixed(1)},${(200 - ((p[1] - lo) / span) * 190).toFixed(1)}`).join("")} />)}
      </svg>
      <p className="text-xs mb-3">{lines.map((y, k) => <span key={y.year} className="mr-3" style={{ color: colors[k % colors.length] }}>{y.year}</span>)}</p>
      <table className="text-xs tabular-nums" aria-label="Monthly returns">
        <thead><tr style={{ color: "var(--text-dim)" }}><th className="text-left pr-2">Year</th>{MONTHS.map((m) => <th key={m} className="px-1.5 text-right">{m}</th>)}<th className="px-2 text-right">Year</th></tr></thead>
        <tbody>
          {[...ys].reverse().map((y) => (
            <tr key={y.year} style={row}><td className="pr-2">{y.year}</td>
              {y.months.map((v, i) => <td key={i} className="px-1.5 text-right" style={{ background: cellTone(v) }}>{v === null ? "" : v.toFixed(1)}</td>)}
              <td className="px-2 text-right font-medium" style={{ color: y.return >= 0 ? "#22c55e" : "#ef4444" }}>{y.return.toFixed(1)}%{y.partial ? "*" : ""}</td></tr>
          ))}
          <tr style={row}><td className="pr-2" style={{ color: "var(--text-dim)" }}>Average</td>
            {(data?.average ?? []).map((a) => <td key={a.month} className="px-1.5 text-right" title={`up in ${a.up} of ${a.of} years`} style={{ background: cellTone(a.average) }}>{a.average?.toFixed(1) ?? ""}</td>)}<td /></tr>
        </tbody>
      </table>
      {data && <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>* year to date or a part year. {data.note}</p>}
    </div>
  );
}

export function NewsScreen({ symbol }: { symbol: string }) {
  const { data } = useScreen<{ company: NewsItem[]; market: NewsItem[] }>("news", symbol);
  return (
    <div className="p-4 overflow-auto max-w-4xl" aria-label="News screen">
      {data && !data.company.length && <p style={{ color: "var(--text-dim)" }}>No stored news for this stock.</p>}
      {data?.company.map((n, i) => (
        <article key={i} className="py-2" style={row}>
          <p className="text-xs" style={{ color: "var(--text-dim)" }}>{n.published_at?.slice(0, 16).replace("T", " ")} · {n.source}</p>
          {n.url ? <a href={n.url} target="_blank" rel="noreferrer noopener" className="font-medium hover:underline">{n.headline}</a> : <p className="font-medium">{n.headline}</p>}
          {n.summary && <p className="text-sm" style={{ color: "var(--text-secondary)" }}>{n.summary}</p>}
        </article>
      ))}
    </div>
  );
}

const KIND: Record<string, string> = { slides: "Slides", transcript: "Call transcript", recording: "Earnings call", interim: "Interim report", annual: "Annual report", event: "Filing" };
export function FilingsScreen({ symbol }: { symbol: string }) {
  const { data } = useScreen<{ items: Filing[]; note: string }>("filings", symbol);
  const [cat, setCat] = useState<"all" | "earnings" | "reports" | "events">("all");
  const items = (data?.items ?? []).filter((x) => cat === "all" || x.category === cat);
  const groups = useMemo(() => {
    const m = new Map<string, Filing[]>();
    for (const x of items) m.set(x.period ?? "—", [...(m.get(x.period ?? "—") ?? []), x]);
    return [...m.entries()];
  }, [items]);
  return (
    <div className="p-4 overflow-auto max-w-5xl" aria-label="Filings screen">
      <div className="flex gap-1 mb-3" role="tablist">
        {(["all", "earnings", "reports", "events"] as const).map((c) => <button key={c} role="tab" aria-selected={cat === c} className="stage-pill px-2 capitalize" style={{ color: cat === c ? "var(--accent-gold-bright)" : undefined }} onClick={() => setCat(c)}>{c}</button>)}
      </div>
      {data && !items.length && <p style={{ color: "var(--text-dim)" }}>No filings stored for this stock in this category.</p>}
      {groups.map(([p, xs]) => (
        <section key={p} className="mb-3">
          <p className="eyebrow mb-1">{p}</p>
          {xs.map((x, i) => (
            <div key={i} className="flex gap-3 py-1 text-sm" style={row}>
              <span className="w-28 shrink-0 text-xs" style={{ color: "var(--accent-gold-bright)" }}>{KIND[x.kind] ?? x.kind}</span>
              <span className="w-24 shrink-0 text-xs tabular-nums" style={{ color: "var(--text-dim)" }}>{x.date}</span>
              {x.url ? <a href={x.url} target="_blank" rel="noreferrer noopener" className="hover:underline">{x.title}</a> : <span>{x.title}</span>}
            </div>
          ))}
        </section>
      ))}
      {data && <p className="mt-2 text-xs" style={{ color: "var(--text-dim)" }}>{data.note}</p>}
    </div>
  );
}
