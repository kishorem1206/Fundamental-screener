// What the company itself published in its quarterly filing. Every number links to its page.
// Reference only: nothing here feeds a score.
import { useCallback, useEffect, useState } from "react";
import { scrollStop } from "../../daylight/scrollStop";
import { FileText, RefreshCw } from "lucide-react";
import { api } from "../../api";

interface Cell { value: number; page: number; url: string | null }
interface Row { segment: string; metric: string; unit: string | null; values: Record<string, Cell> }
interface Section { name: string; page: number; url: string | null; periods: string[]; rows: Row[] }
interface Plan { topic: string; text: string; quote: string; page: number; url: string | null }
interface Filing { quarter: string; status: string; kind: string | null; filed_on: string | null; url: string | null; pages: number | null; kept: number; rejected: number; note: string | null }
export interface CompanyKpiData { symbol: string; reading: boolean; sections: Section[]; plans: Plan[]; filings: Filing[]; latest_status: string | null; shown_quarter: string | null; newer_missing: boolean }

const STATUS: Record<string, string> = {
  NO_FILING: "No deck or press release is on NSE for this quarter yet.",
  NO_TEXT: "This filing is images with no readable text, so its numbers cannot be checked and were not stored.",
  NO_KPIS: "The filing was read, but it holds no operating figures.",
  FAILED: "The last read failed. It will be tried again.",
};
const number = (v: number) => v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const pageLink = (url: string | null, page: number) => (url ? `${url}#page=${page}` : undefined);

export default function CompanyKpis({ symbol }: { symbol: string }) {
  const [data, setData] = useState<CompanyKpiData | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => api.companyKpis(symbol).then((d) => { setData(d); setError(""); return d; }).catch((e: Error) => { setError(e.message); return null; }), [symbol]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!data?.reading) return;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [data?.reading, load]);

  if (error) return <div className="card-rich p-5 text-xs" style={{ color: "var(--text-dim)" }}>{error}</div>;
  if (!data) return <div className="card-rich p-5 text-xs" style={{ color: "var(--text-dim)" }}>Loading…</div>;
  const latest = data.filings.find((f) => f.quarter === data.shown_quarter) ?? data.filings[0];
  const read = () => api.readCompanyKpis(symbol).then(() => load()).catch((e: Error) => setError(e.message));

  return (
    <div className="space-y-4">
      <div className="card-rich p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="eyebrow">Company KPIs</p>
            <h2 className="text-lg font-semibold" style={{ color: "var(--text-primary)" }}>What the company itself reports</h2>
            <p className="text-sm max-w-3xl" style={{ color: "var(--text-secondary)" }}>
              Operating figures, segments and future plans from its quarterly filing. Every number here was found printed on the page it links to. For reading only: nothing here changes a score.</p>
            {latest?.kind && <p className="text-xs mt-2 flex items-center gap-1.5" style={{ color: "var(--text-dim)" }}><FileText size={12} />
              {latest.kind === "PRESS_RELEASE" ? "Results press release" : "Investor presentation"} for the quarter to {latest.quarter}{latest.filed_on ? `, filed ${latest.filed_on}` : ""}{latest.pages ? `, ${latest.pages} pages` : ""}
              {latest.url && <a href={latest.url} target="_blank" rel="noreferrer" className="underline ml-1">Open filing</a>}</p>}
          </div>
          <button onClick={read} disabled={data.reading} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs" style={{ color: "var(--accent-gold-bright)", border: "1px solid rgba(var(--accent-gold-rgb),0.45)" }}>
            <RefreshCw size={13} className={data.reading ? "animate-spin" : ""} /> {data.reading ? "Reading…" : latest ? "Read again" : "Read latest filing"}</button>
        </div>
        {data.newer_missing && <p className="text-sm mt-3" style={{ color: "var(--text-secondary)" }}>
          The quarter to {data.filings[0].quarter} is not on NSE yet, so this shows the last quarter available, to {data.shown_quarter}. It updates after the next filing.</p>}
        {!data.sections.length && !data.reading && <p className="text-sm mt-3" style={{ color: "var(--text-secondary)" }}>
          {(data.latest_status && STATUS[data.latest_status]) ?? "Not read yet. It is read automatically after the company's next results, or use the button."}</p>}
      </div>

      {data.plans.length > 0 && (
        <div className="card-rich p-5">
          <p className="eyebrow mb-2">Future plans, as stated</p>
          {data.plans.map((p, i) => (
            <div key={i} className="py-1.5 text-sm" style={{ borderTop: i ? "1px solid var(--border-subtle)" : undefined, color: "var(--text-primary)" }} title={`"${p.quote}"`}>
              <span className="text-xs mr-2" style={{ color: "var(--text-dim)" }}>{p.topic}</span>{p.text}
              <a href={pageLink(p.url, p.page)} target="_blank" rel="noreferrer" className="text-xs underline ml-2" style={{ color: "var(--text-dim)" }}>p.{p.page}</a>
            </div>
          ))}
        </div>
      )}

      {data.sections.map((s) => {
        const periods = s.periods.slice(0, 6);
        return (
          <div key={s.name} className="card-rich p-5">
            <p className="text-sm font-semibold mb-2" style={{ color: "var(--text-primary)" }}>{s.name}</p>
            <div className="overflow-x-auto" ref={scrollStop}>
              <table className="w-full text-xs">
                <thead><tr style={{ color: "var(--text-dim)" }}>
                  <th className="text-left py-1 pr-3 font-medium">Metric</th>
                  {periods.map((p) => <th key={p} className="text-right py-1 px-2 font-medium whitespace-nowrap">{p}</th>)}
                </tr></thead>
                <tbody>
                  {s.rows.map((r, i) => (
                    <tr key={i} style={{ borderTop: "1px solid var(--border-subtle)" }}>
                      <td className="py-1.5 pr-3" style={{ color: "var(--text-secondary)" }}>
                        {r.segment !== "Company" && <span style={{ color: "var(--text-dim)" }}>{r.segment} · </span>}{r.metric}{r.unit ? <span style={{ color: "var(--text-dim)" }}> ({r.unit})</span> : null}
                      </td>
                      {periods.map((p) => {
                        const c = r.values[p];
                        return <td key={p} className="py-1.5 px-2 text-right tabular-nums" style={{ color: "var(--text-primary)" }}>
                          {c ? <a href={pageLink(c.url, c.page)} target="_blank" rel="noreferrer" title={`Page ${c.page} of the filing`}>{number(c.value)}</a> : "—"}</td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        );
      })}
    </div>
  );
}
