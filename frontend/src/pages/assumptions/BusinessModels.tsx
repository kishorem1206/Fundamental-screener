// Classification review: a person decides which business model a company is compared on. The exchange's industry stays
// as it is; this is a label beside it, with the company's own turnover split as evidence where it is stored.
import { useCallback, useEffect, useState } from "react";
import { req } from "../../api/client";
import { useAuth } from "../../app/auth";
import { Button, Card, Field, Note, Pager, Segmented, Select } from "../../daylight/components";

type Status = "REVIEW" | "PROVISIONAL" | "CURATED";
interface Company { id: string; symbol: string; company_name: string; basic_industry: string | null; candidates: { id: string; name: string }[];
  turnover: { activity: string; share: number; period: string }[];
  classification: { framework: string | null; secondary: string | null; reason: string; note: string | null; approved_by: string | null; approved_at: string | null } }
interface Data { total: number; totals: Record<string, number>; industries: Record<string, number>; models: Record<string, string>; companies: Company[] }
const PAGE = 25;

function Row({ c, models, admin, onDone }: { c: Company; models: Record<string, string>; admin: boolean; onDone: () => void }) {
  const cls = c.classification;
  const [primary, setPrimary] = useState(cls.framework && models[cls.framework] ? cls.framework : "");
  const [secondary, setSecondary] = useState(cls.secondary ?? "");
  const [note, setNote] = useState(cls.note ?? "");
  const [state, setState] = useState<{ busy: boolean; error: string }>({ busy: false, error: "" });
  const likely = new Set(c.candidates.map((x) => x.id));
  const options = [{ id: "", label: "Choose…" }, ...c.candidates.map((x) => ({ id: x.id, label: x.name })),
    ...Object.entries(models).filter(([id]) => !likely.has(id)).sort((a, b) => a[1].localeCompare(b[1])).map(([id, label]) => ({ id, label }))];
  const send = async (path: string, init: RequestInit) => {
    setState({ busy: true, error: "" });
    try { await req(path, init); onDone(); } catch (e) { setState({ busy: false, error: e instanceof Error ? e.message : "Could not save" }); }
  };
  const save = (p: string | null) => send("/ratios/business-models", { method: "PUT", body: JSON.stringify({ stock_id: c.id, primary: p, secondary: p && secondary ? secondary : null, note: note || null }) });
  return (
    <Card title={`${c.company_name} · ${c.symbol}`} sub={`${cls.reason}.${cls.approved_by ? ` ${cls.approved_by}, ${new Date(cls.approved_at!).toLocaleDateString("en-IN")}.` : ""}`}>
      {c.turnover.length > 0
        ? <Note>Turnover by activity, year to {c.turnover[0].period} (BRSR): {c.turnover.map((t) => `${t.activity} ${t.share}%`).join(" · ")}</Note>
        : <Note>No turnover split is stored for this company. Its annual report shows the segments.</Note>}
      {admin && (
        <div className="r" style={{ gap: 10, flexWrap: "wrap", marginTop: 12, alignItems: "flex-end" }}>
          <label className="dl-note">Business model<br /><Select label={`Business model of ${c.symbol}`} value={primary} onChange={setPrimary} options={options} /></label>
          <label className="dl-note">Second one, shown only<br /><Select label={`Second business model of ${c.symbol}`} value={secondary} onChange={setSecondary} options={[{ id: "", label: "None" }, ...options.slice(1).filter((o) => o.id !== primary)]} /></label>
          <Field label={`Note for ${c.symbol}`} placeholder="Why (optional)" value={note} onChange={setNote} style={{ minWidth: 200 }} />
          <Button variant="dark" disabled={!primary || state.busy} onClick={() => save(primary)}>Approve</Button>
          {cls.approved_by ? <Button disabled={state.busy} onClick={() => send(`/ratios/business-models/${encodeURIComponent(c.id)}`, { method: "DELETE" })}>Undo the decision</Button>
            : cls.framework && <Button disabled={state.busy} onClick={() => save(null)}>Hold for review</Button>}
        </div>
      )}
      {state.error && <p style={{ color: "var(--accent-red)", fontSize: 13, marginTop: 8 }}>{state.error}</p>}
    </Card>
  );
}

export default function BusinessModels() {
  const { user } = useAuth();
  const [status, setStatus] = useState<Status>("REVIEW");
  const [industry, setIndustry] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    const p = new URLSearchParams({ status, limit: String(PAGE), offset: String((page - 1) * PAGE), ...(industry ? { basic_industry: industry } : {}), ...(q ? { q } : {}) });
    req<Data>(`/ratios/business-models?${p}`).then((d) => { setData(d); setError(""); }).catch((e: Error) => setError(e.message));
  }, [status, industry, q, page]);
  useEffect(() => { const t = setTimeout(load, q ? 250 : 0); return () => clearTimeout(t); }, [load, q]);
  const t = data?.totals ?? {};
  return (
    <div className="space-y-4">
      <Card title="Business models" sub="A company is ranked against peers only after someone approves its business model. Until then peers are described, or left out where the exchange's industry mixes several businesses.">
        <div className="r" style={{ gap: 12, flexWrap: "wrap" }}>
          <Segmented label="Status" value={status} onChange={(s) => { setStatus(s); setIndustry(""); setPage(1); }} options={[
            { id: "REVIEW", label: `Awaiting review (${t.REVIEW ?? 0})` }, { id: "PROVISIONAL", label: `Provisional (${t.PROVISIONAL ?? 0})` }, { id: "CURATED", label: `Approved (${t.CURATED ?? 0})` }]} />
          <Select label="Industry" value={industry} onChange={(v) => { setIndustry(v); setPage(1); }}
            options={[{ id: "", label: "Every industry" }, ...Object.entries(data?.industries ?? {}).filter(([k]) => k !== "None given").sort((a, b) => b[1] - a[1]).map(([k, n]) => ({ id: k, label: `${k} (${n})` }))]} />
          <Field label="Search companies" placeholder="Search a company" value={q} onChange={(v) => { setQ(v); setPage(1); }} style={{ minWidth: 200 }} />
        </div>
      </Card>
      {error && <Card><Note>{error}</Note></Card>}
      {data?.companies.map((c) => <Row key={`${c.id}:${c.classification.approved_at ?? ""}`} c={c} models={data.models} admin={user?.role === "admin"} onDone={load} />)}
      {data && data.companies.length === 0 && <Card><Note>{status === "CURATED" ? "No business model has been approved yet." : "No company here."}</Note></Card>}
      {data && data.total > PAGE && <Pager page={page} pages={Math.ceil(data.total / PAGE)} onPage={setPage} />}
    </div>
  );
}
