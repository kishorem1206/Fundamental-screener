// The reference page "Ratios by industry": which ratios matter for each business, and where each definition comes from.
import { useEffect, useMemo, useState } from "react";
import { req } from "../../api/client";
import { boundText } from "../../shared/components/metrics/BusinessModelCard";
import { Card, Field, Note, Segmented } from "../../daylight/components";

interface Item { id: string; label: string; unit: string; direction: string; formula: string; source_class: string; kind?: string; why?: string | null; note?: string | null;
  good?: { op: "min" | "max"; value: number } | null; fair?: { op: "min" | "max"; value: number } | null }
interface Framework { id: string; type: "business_model" | "industry_band" | "under_review"; name: string; economics: string; misleading: { measure: string; why: string }[];
  first_level: Item[]; supporting: Item[]; valuation: Item[] }
interface Data { source: string; frameworks: Framework[]; companies: Record<string, Record<string, number>> }

const KIND = { business_model: "Compared with peers", industry_band: "Reference bands", under_review: "Under review" } as const;
const CLASS: Record<string, string> = { A: "Official definition", B: "Reference framework", C: "Provider's or app's own" };
const DIRECTION: Record<string, string> = { higher: "Higher is stronger", lower: "Lower is stronger", context: "Context only" };
const td: React.CSSProperties = { padding: "8px 10px 8px 0", borderBottom: "1px solid var(--border-subtle)", verticalAlign: "top", textAlign: "left" };

function Ratios({ title, items, band }: { title: string; items: Item[]; band: boolean }) {
  if (!items.length) return null;
  return (
    <div style={{ marginTop: 14 }}>
      <b style={{ fontSize: 12.5 }}>{title}</b>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}><tbody>
          {items.map((i) => (
            <tr key={i.id}>
              <td style={{ ...td, width: "26%", color: "var(--text-primary)" }}>{i.label}</td>
              <td style={td}>{i.formula}{i.note && <div style={{ color: "var(--text-dim)" }}>{i.note}</div>}{i.why && <div style={{ color: "var(--accent-gold)" }}>No figure yet: {i.why}</div>}</td>
              <td style={{ ...td, width: "19%" }}>{band && (i.good || i.fair) ? <>Good {boundText(i.good, i.unit)}<br />Fair {boundText(i.fair, i.unit)}</> : band ? "No band" : DIRECTION[i.direction]}</td>
              <td style={{ ...td, width: "16%", color: "var(--text-dim)" }}>{CLASS[i.source_class]}</td>
            </tr>
          ))}
        </tbody></table>
      </div>
    </div>
  );
}

export default function RatioFrameworks() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const [kind, setKind] = useState<"all" | Framework["type"]>("all");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { req<Data>("/ratios/frameworks").then(setData).catch((e: Error) => setError(e.message)); }, []);
  const shown = useMemo(() => (data?.frameworks ?? []).filter((f) => (kind === "all" || f.type === kind)
    && (!q || `${f.name} ${f.economics} ${f.first_level.map((i) => i.label).join(" ")}`.toLowerCase().includes(q.toLowerCase()))), [data, kind, q]);
  if (error) return <Card><Note>{error}</Note></Card>;
  if (!data) return <Card><Note>Loading the frameworks…</Note></Card>;
  const n = (t: Framework["type"]) => data.frameworks.filter((f) => f.type === t).length;
  return (
    <div className="space-y-4">
      <Card title="Ratios by industry" sub="Which ratios matter depends on how a company makes money. These frameworks add context to the Sector tab and never change a score.">
        <div className="r" style={{ gap: 12, flexWrap: "wrap" }}>
          <Segmented label="Kind of framework" value={kind} onChange={setKind} options={[
            { id: "all", label: `All (${data.frameworks.length})` }, { id: "business_model", label: `Business models (${n("business_model")})` },
            { id: "industry_band", label: `Bands (${n("industry_band")})` }, { id: "under_review", label: `Under review (${n("under_review")})` }]} />
          <Field label="Search frameworks" placeholder="Search a business or a ratio" value={q} onChange={setQ} style={{ minWidth: 240 }} />
        </div>
      </Card>
      {shown.map((f) => {
        const on = open === f.id, c = data.companies[f.id] ?? {}, total = Object.values(c).reduce((a, b) => a + b, 0);
        return (
          <Card key={f.id}>
            <button aria-expanded={on} onClick={() => setOpen(on ? null : f.id)} style={{ width: "100%", textAlign: "left", display: "block" }}>
              <div className="r" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                <b style={{ color: "var(--text-primary)" }}>{f.name}</b>
                <span className="dl-note">{KIND[f.type]}{total > 0 && ` · ${total} companies${c.CURATED ? `, ${c.CURATED} approved` : ""}`}</span>
              </div>
              <div className="dl-note">{f.economics}</div>
            </button>
            {on && (
              <>
                <Ratios title="First to look at" items={f.first_level} band={f.type === "industry_band"} />
                <Ratios title="Supporting" items={f.supporting} band={f.type === "industry_band"} />
                <Ratios title="Valuation, separate from business quality" items={f.valuation} band={false} />
                {f.misleading.length > 0 && <div style={{ marginTop: 14, fontSize: 13 }}><b style={{ fontSize: 12.5 }}>What can mislead</b>{f.misleading.map((m) => <div key={m.measure}>{m.measure}: {m.why}</div>)}</div>}
              </>
            )}
          </Card>
        );
      })}
      {shown.length === 0 && <Card><Note>No framework matches.</Note></Card>}
      <Note>Source: {data.source}. Bands are that framework's own; no regulator sets them.</Note>
    </div>
  );
}
