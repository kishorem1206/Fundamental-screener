// The reference page "Ratios by industry": which ratios matter for each business, and where each definition comes from.
import { useEffect, useMemo, useState } from "react";
import { showPicked, Slot } from "../../daylight/AppFrame";
import { useSide } from "../../daylight/WorkspaceSwitch";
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

/** Trading: one group of ratios as rows that fold on a phone: name, how it is worked out, how to read it, whose definition. */
function RatioRows({ title, items, band }: { title: string; items: Item[]; band: boolean }) {
  if (!items.length) return null;
  return (
    <><h3>{title}</h3><div className="rf-t" role="list">
      {items.map((i) => (
        <div key={i.id} role="listitem"><b>{i.label}</b><span>{i.formula}{i.note && <span className="mut" style={{ display: "block" }}>{i.note}</span>}{i.why && <span className="why" style={{ display: "block" }}>No figure yet: {i.why}</span>}</span>
          <span>{band && (i.good || i.fair) ? <>Good {boundText(i.good, i.unit)}<br />Fair {boundText(i.fair, i.unit)}</> : band ? "No band" : DIRECTION[i.direction]}</span><span className="mut">{CLASS[i.source_class]}</span></div>))}
    </div></>
  );
}

const TYPES: Framework["type"][] = ["business_model", "industry_band", "under_review"];
const NAME = { business_model: "Business models", industry_band: "Bands", under_review: "Under review" } as const;

/** Trading: the list of names beside the frameworks, both in the registry's own order; the one being read is marked. */
function Reader({ data, shown, kind, setKind, q, setQ }: { data: Data; shown: Framework[]; kind: "all" | Framework["type"]; setKind: (k: "all" | Framework["type"]) => void; q: string; setQ: (v: string) => void }) {
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [at, setAt] = useState<string | null>(null);
  const flip = (id: string) => setOpen((o) => { const n = new Set(o); if (!n.delete(id)) n.add(id); return n; });
  useEffect(() => {
    const main = document.querySelector<HTMLElement>(".dl-main");
    if (!main) return;
    const look = () => {
      const top = main.getBoundingClientRect().top + 60, all = [...main.querySelectorAll<HTMLElement>("[data-rf]")];
      const under = all.filter((e) => e.getBoundingClientRect().top <= top), end = main.scrollTop + main.clientHeight >= main.scrollHeight - 2 && main.scrollTop > 0;
      setAt((was) => { const now = (under[under.length - 1] ?? all[0])?.dataset.rf ?? null; return end && was && all.slice(all.findIndex((e) => e.dataset.rf === now)).some((e) => e.dataset.rf === was) ? was : now; });
    };
    look(); main.addEventListener("scroll", look, { passive: true });
    return () => main.removeEventListener("scroll", look);
  }, [shown]);
  useEffect(() => { document.querySelector(".rf-list [aria-current]")?.scrollIntoView({ block: "nearest" }); }, [at]);
  const jump = (id: string) => {
    setOpen((o) => new Set(o).add(id)); showPicked();
    requestAnimationFrame(() => { const el = document.querySelector<HTMLElement>(`[data-rf="${CSS.escape(id)}"]`); el?.scrollIntoView({ block: "start" }); el?.querySelector("button")?.focus({ preventScroll: true }); setAt(id); });
  };
  const n = (t: Framework["type"]) => data.frameworks.filter((f) => f.type === t).length;
  return (
    <>
      <Slot name="right" label="Industries">
        <nav className="dl-card" aria-label="Go to a framework">
          <Field label="Search frameworks" placeholder="Search a business or a ratio" value={q} onChange={setQ} />
          <p className="dl-note" style={{ margin: "8px 2px 0" }} role="status">{shown.length} of {data.frameworks.length}{q && <> · <button className="dl-link" onClick={() => setQ("")}>Clear the search</button></>}</p>
          <div className="rf-list">{TYPES.filter((t) => shown.some((f) => f.type === t)).map((t) => (
            <div key={t} style={{ display: "grid", gap: 1 }}><h3>{NAME[t]}</h3>{shown.filter((f) => f.type === t).map((f) => <button key={f.id} aria-current={at === f.id ? "true" : undefined} onClick={() => jump(f.id)}>{f.name}</button>)}</div>))}</div>
        </nav>
      </Slot>
      <section className="dl-card" aria-label="Ratios by industry" style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr)", gap: 10 }}>
        <p className="dl-note">Which ratios matter depends on how a company makes money. These frameworks add context to the Sector tab and never change a score.</p>
        <div className="r" style={{ gap: 10, flexWrap: "wrap", justifyContent: "space-between" }}>
          <Segmented label="Kind of framework" value={kind} onChange={setKind} options={[{ id: "all", label: `All (${data.frameworks.length})` }, ...TYPES.map((t) => ({ id: t, label: `${NAME[t]} (${n(t)})` }))]} />
          <button className="dl-link" style={{ fontSize: 13 }} onClick={() => setOpen(open.size ? new Set() : new Set(shown.map((f) => f.id)))}>{open.size ? "Close all" : "Open all"}</button></div>
      </section>
      {shown.map((f) => {
        const on = open.has(f.id), c = data.companies[f.id] ?? {}, total = Object.values(c).reduce((a, b) => a + b, 0), band = f.type === "industry_band";
        return (
          <section key={f.id} className="dl-card rf" data-rf={f.id} aria-label={`${f.name}, ${KIND[f.type]}`}>
            <button aria-expanded={on} onClick={() => flip(f.id)}><b>{f.name}</b><span className="dl-note">{KIND[f.type]}{total > 0 && ` · ${total} companies${c.CURATED ? `, ${c.CURATED} approved` : ""}`} <i aria-hidden style={{ fontStyle: "normal" }}>{on ? "▾" : "▸"}</i></span><span className="dl-note">{f.economics}</span></button>
            {on && <div className="in">
              <RatioRows title="First to look at" items={f.first_level} band={band} /><RatioRows title="Supporting" items={f.supporting} band={band} />
              <RatioRows title="Valuation, separate from business quality" items={f.valuation} band={false} />
              {f.misleading.length > 0 && <><h3>What can mislead</h3><div style={{ fontSize: 13, lineHeight: 1.5 }}>{f.misleading.map((m) => <div key={m.measure}><b style={{ fontWeight: 600 }}>{m.measure}</b>: {m.why}</div>)}</div></>}
            </div>}
          </section>);
      })}
      {shown.length === 0 && <div className="dl-card tr-none"><b>No framework matches “{q}”.</b><span className="r" style={{ gap: 14 }}><button className="dl-link" onClick={() => setQ("")}>Clear the search</button>{kind !== "all" && <button className="dl-link" onClick={() => { setQ(""); setKind("all"); }}>Show every kind</button>}</span></div>}
      <Note>Source: {data.source}. Bands are that framework's own; no regulator sets them.</Note>
    </>
  );
}

export default function RatioFrameworks() {
  const trading = useSide().side === "trading";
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
  if (trading) return <Reader {...{ data, shown, kind, setKind, q, setQ }} />;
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
