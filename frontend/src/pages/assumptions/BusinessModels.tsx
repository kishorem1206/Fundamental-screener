// Classification review: a person decides which business model a company is compared on. The exchange's industry stays
// as it is; this is a label beside it, with the company's own turnover split as evidence where it is stored.
import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { req } from "../../api/client";
import { useAuth } from "../../app/auth";
import { Button, Card, Field, Note, Pager, Segmented, Select } from "../../daylight/components";
import { StockCell } from "../../daylight/ListParts";
import { TableScroll } from "../../daylight/TableScroll";
import { useSide } from "../../daylight/WorkspaceSwitch";

type Status = "REVIEW" | "PROVISIONAL" | "CURATED";
interface Company { id: string; symbol: string; company_name: string; basic_industry: string | null; candidates: { id: string; name: string }[];
  turnover: { activity: string; share: number; period: string }[];
  classification: { framework: string | null; secondary: string | null; reason: string; note: string | null; approved_by: string | null; approved_at: string | null } }
interface Data { total: number; totals: Record<string, number>; industries: Record<string, number>; models: Record<string, string>; companies: Company[] }
const PAGE = 25;

function Row({ c, models, admin, onDone, bare }: { c: Company; models: Record<string, string>; admin: boolean; onDone: () => void; /** inside the table: only what can be decided */ bare?: boolean }) {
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
  if (bare) return (
    <div className="bm-form">
      <p><b>Turnover by activity{c.turnover.length ? `, year to ${c.turnover[0].period} (BRSR)` : ""}</b> {c.turnover.length ? c.turnover.map((t) => `${t.activity} ${t.share}%`).join(" · ") : "None is stored for this company. Its annual report shows the segments."}</p>
      {cls.note && <p><b>Note</b> {cls.note}</p>}
      {admin && <div className="do">
        <label><span>Business model</span><Select label={`Business model of ${c.symbol}`} value={primary} onChange={setPrimary} options={options} /></label>
        <label><span>Second one, shown only</span><Select label={`Second business model of ${c.symbol}`} value={secondary} onChange={setSecondary} options={[{ id: "", label: "None" }, ...options.slice(1).filter((o) => o.id !== primary)]} /></label>
        <label><span>Note</span><Field label={`Note for ${c.symbol}`} placeholder="Why (optional)" value={note} onChange={setNote} /></label>
        <Button variant="dark" disabled={!primary || state.busy} onClick={() => save(primary)}>Approve</Button>
        {cls.approved_by ? <Button disabled={state.busy} onClick={() => send(`/ratios/business-models/${encodeURIComponent(c.id)}`, { method: "DELETE" })}>Undo the decision</Button>
          : cls.framework && <Button disabled={state.busy} onClick={() => save(null)}>Hold for review</Button>}
      </div>}
      {state.error && <p role="alert" style={{ color: "var(--dn-t)" }}>{state.error}</p>}
    </div>
  );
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

const STATUS: [Status, string, string][] = [["REVIEW", "Awaiting review", "No model is set: the exchange's industry mixes several businesses."], ["PROVISIONAL", "Provisional", "The app's own default, from the exchange's industry. A person has not looked at it."], ["CURATED", "Approved", "Chosen by a person; it stands over the default."]];

/** Trading: a table of companies; one opens to decide on it. */
function ModelTable({ data, status, admin, onDone }: { data: Data; status: Status; admin: boolean; onDone: () => void }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <TableScroll label="Business models"><table className="as-t bm-t">
      <thead><tr><th className="dl-id">Company</th><th>Business model</th><th>Set by</th><th>Exchange's industry</th><th>Turnover by activity</th><th><span className="sr-only">Change</span></th></tr></thead>
      <tbody>{data.companies.map((c) => {
        const k = c.classification, on = open === c.id, flip = () => setOpen(on ? null : c.id);
        return (
          <Fragment key={`${c.id}:${k.approved_at ?? ""}`}>
            <tr onClick={flip} style={{ cursor: "pointer" }} data-on={on || undefined}>
              <StockCell sym={c.symbol} name={c.company_name} />
              <td>{k.framework ? data.models[k.framework] ?? k.framework : <span className="mut">Not set</span>}{k.secondary && <small className="mut" style={{ display: "block" }}>also {data.models[k.secondary] ?? k.secondary}</small>}<small className="mut bm-why">{k.reason}.</small></td>
              <td>{k.approved_by ? <>{k.approved_by}<small className="mut" style={{ display: "block" }}>{new Date(k.approved_at!).toLocaleDateString("en-IN")}</small></> : k.framework ? "The app's default" : <span className="mut">Nobody yet</span>}</td>
              <td>{c.basic_industry ?? <span className="mut">—</span>}</td>
              <td className="why">{c.turnover.length ? <span className="bm-does" title={c.turnover.length > 2 ? "All of them are in the details" : undefined}>{c.turnover.map((t) => `${t.activity} ${t.share}%`).join(" · ")}</span> : <span className="mut">No split stored</span>}</td>
              <td><button className="dl-btn panel" aria-expanded={on} aria-label={`${on ? "Close" : status === "REVIEW" && admin ? "Review" : "Details of"} ${c.symbol}`} onClick={(e) => { e.stopPropagation(); flip(); }}>{on ? "Close" : status === "REVIEW" && admin ? "Review" : "Details"}</button></td>
            </tr>
            {on && <tr className="bm-more"><td colSpan={6}><Row c={c} models={data.models} admin={admin} onDone={onDone} bare /></td></tr>}
          </Fragment>);
      })}</tbody>
    </table></TableScroll>
  );
}

export default function BusinessModels() {
  const trading = useSide().side === "trading";
  const turn = useRef(0);      // an answer to an earlier choice is not shown
  const { user } = useAuth();
  const [status, setStatus] = useState<Status>("REVIEW");
  const [industry, setIndustry] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    const p = new URLSearchParams({ status, limit: String(PAGE), offset: String((page - 1) * PAGE), ...(industry ? { basic_industry: industry } : {}), ...(q ? { q } : {}) });
    const mine = ++turn.current;
    req<Data>(`/ratios/business-models?${p}`).then((d) => { if (mine === turn.current) { setData(d); setError(""); } }).catch((e: Error) => { if (mine === turn.current) setError(e.message); });
  }, [status, industry, q, page]);
  useEffect(() => { const t = setTimeout(load, q ? 250 : 0); return () => clearTimeout(t); }, [load, q]);
  const t = data?.totals ?? {};
  if (trading) {
    const pages = data ? Math.ceil(data.total / PAGE) : 1, from = (page - 1) * PAGE;
    return (
      <section className="dl-tbl" aria-label="Business models">
        <div className="head bm-head" style={{ flexWrap: "wrap", gap: 10 }}>
          <div style={{ flex: "1 1 100%" }}><div className="ttl">Business models</div><div className="dl-note" style={{ maxWidth: 900 }}>A company is ranked against peers only after someone approves its business model. Until then peers are described, or left out where the exchange's industry mixes several businesses.</div></div>
          <Segmented label="Status" value={status} onChange={(s) => { setStatus(s); setIndustry(""); setPage(1); }} options={STATUS.map(([id, label, title]) => ({ id, label: `${label} (${(t[id] ?? 0).toLocaleString("en-IN")})`, title }))} />
          <Select label="Industry" value={industry} onChange={(v) => { setIndustry(v); setPage(1); }}
            options={[{ id: "", label: "Every industry" }, ...Object.entries(data?.industries ?? {}).filter(([k]) => k !== "None given").sort((a, b) => b[1] - a[1]).map(([k, n]) => ({ id: k, label: `${k} (${n})` }))]} />
          <Field label="Search companies" placeholder="Search a company" value={q} onChange={(v) => { setQ(v); setPage(1); }} style={{ minWidth: 200 }} />
          <p className="dl-note" style={{ flex: "1 1 100%" }} role="status">{STATUS.find((x) => x[0] === status)![2]}{data && data.total > 0 ? ` ${(from + 1).toLocaleString("en-IN")} to ${Math.min(from + PAGE, data.total).toLocaleString("en-IN")} of ${data.total.toLocaleString("en-IN")}.` : ""}</p>
        </div>
        {error && <div className="tr-none" role="alert"><b>The companies could not be read</b><span>{error}</span><button className="dl-link" onClick={load}>Try again</button></div>}
        {!data && !error && <div className="tr-none" aria-busy="true"><span className="mut">Loading…</span></div>}
        {data && data.companies.length > 0 && <ModelTable key={`${status}:${page}:${industry}`} data={data} status={status} admin={user?.role === "admin"} onDone={load} />}
        {data && !data.companies.length && !error && <div className="tr-none"><b>{status === "CURATED" && !q && !industry ? "No business model has been approved yet." : "No company here."}</b>{(q || industry) && <button className="dl-link" onClick={() => { setQ(""); setIndustry(""); setPage(1); }}>Clear the search</button>}</div>}
        {data && data.total > PAGE && <div className="foot"><Pager page={page} pages={pages} onPage={(n) => { setPage(n); document.querySelector(".dl-main")?.scrollTo({ top: 0 }); }} /></div>}
      </section>
    );
  }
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
