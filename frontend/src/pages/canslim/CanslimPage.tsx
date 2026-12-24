// CANSLIM screen for every stock. A separate read: nothing here feeds the framework's scores.
import { ChartLink } from "../../shared/components/ChartLink";
import { StockGlance } from "../../shared/components/StockGlance";
import { Fragment, useEffect, useState } from "react";
import { ArrowDown, ArrowUp, CircleHelp } from "lucide-react";
import { Slot } from "../../daylight/AppFrame";
import { Bar, Button, Card, Note, Pager, ScoreCell } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";
import { api } from "../../api";
import { useExplain } from "../../insights/useExplain";
import CanslimGuide from "./CanslimGuide";
import { useLiveTick } from "../../shared/hooks/useLive";

type Letter = "c" | "a" | "n" | "s" | "l" | "i" | "m";
type SortKey = Letter | "canslim" | "peer_quality" | "combined";
interface Part { score: number | null; text: string }
export interface CanslimRow { stock_id: string; symbol: string; company_name: string; sector: string | null; basic_industry: string | null;
  c: number | null; a: number | null; n: number | null; s: number | null; l: number | null; i: number | null; m: number | null;
  canslim: number | null; peer_quality: number | null; combined: number | null; letters: number; basis: string | null;
  detail: (Record<Letter, Part> & { peer: { rank: number; of: number; group: string; level: string } | null }) | null }
export interface CanslimResponse { total: number; weights?: { canslim: number; peer_quality: number }; as_of: string | null; market: (Part & { view?: string }) | null; results: CanslimRow[] }

const LETTERS: { key: Letter; name: string; rule: string }[] = [
  { key: "c", name: "Current earnings", rule: "Latest quarter's profit against a year ago: 25%+ strong, 15%+ ok. Sales only nudge it." },
  { key: "a", name: "Annual earnings", rule: "3-year profit CAGR: 25%+ strong, 15%+ ok. Strong growth with ROE of 17%+ scores 100." },
  { key: "n", name: "New highs", rule: "Within 15% of the 52-week high scores high, within 5% highest." },
  { key: "s", name: "Supply and demand", rule: "10-day volume against the 50-day: 1.25x strong, 1.0x ok." },
  { key: "l", name: "Leader", rule: "RS Rating 1-99, ranked against every stock. 80+ is a leader." },
  { key: "i", name: "Institutions", rule: "FII + DII holding: 20-70% healthy, 10-20% fair, above 70% crowded." },
  { key: "m", name: "Market", rule: "Nifty 50 against its 50- and 200-day averages. The same for every stock." },
];
const MEANING: Record<Letter, string> = { c: "Current quarterly earnings", a: "Annual earnings growth", n: "New highs, products, management",
  s: "Supply and demand, volume", l: "Leader or laggard, relative strength", i: "Institutional sponsorship", m: "Market direction" };
const PAGE = 100;
const cell = (v: number | null) => (v === null ? "—" : v.toFixed(0));

export default function CanslimPage({ onAnalyse }: { onAnalyse?: (stockId: string) => void }) {
  const [data, setData] = useState<CanslimResponse | null>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [sector, setSector] = useState("");
  const [sectors, setSectors] = useState<string[]>([]);
  const [strong, setStrong] = useState("");
  const [sortBy, setSortBy] = useState<SortKey>("canslim");
  const [order, setOrder] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [guide, setGuide] = useState(false);

  useEffect(() => { api.getSectors().then((r) => setSectors(r.sectors)).catch(() => setSectors([])); }, []);
  useEffect(() => { setPage(0); }, [search, sector, strong, sortBy, order]);
  const screens = useLiveTick("screens");
  useEffect(() => {
    const params: Record<string, string> = { sort_by: sortBy, order, limit: String(PAGE), offset: String(page * PAGE) };
    if (search.trim()) params.q = search.trim();
    if (sector) params.sector = sector;
    if (strong) params.strong = strong;
    const t = setTimeout(() => {
      api.canslimScores(params).then((r) => { setData(r); setError(""); })
        .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load"));
    }, 250);
    return () => clearTimeout(t);
  }, [search, sector, strong, sortBy, order, page, screens]);

  const sort = (key: SortKey) => {
    if (sortBy === key) setOrder((o) => (o === "desc" ? "asc" : "desc"));
    else { setSortBy(key); setOrder("desc"); }
  };
  const Icon = order === "desc" ? ArrowDown : ArrowUp;
  const head = (key: SortKey, label: string, title?: string, center = false) => (
    <th key={key} title={title} onClick={() => sort(key)} className={center ? "" : "dl-r"} aria-sort={sortBy === key ? (order === "desc" ? "descending" : "ascending") : undefined}
        style={{ cursor: "pointer", userSelect: "none", textAlign: center ? "center" : undefined, color: sortBy === key ? "var(--sel-fg)" : undefined }}>
      {label}{sortBy === key && <Icon size={11} className="inline ml-0.5" />}
    </th>
  );
  const shown = data?.results.find((r) => r.stock_id === open);
  useExplain(shown ? "cn.stock" : "cn.list", !data ? null : shown ? { symbol: shown.symbol } : { q: search.trim() || undefined, sector: sector || undefined, strong });
  const m = data?.market;
  const nifty = (m?.text ?? "").match(/Nifty 50 ([\d,.]+), 50-day ([\d,.]+), 200-day ([\d,.]+)/);
  const day = (t?: string | null) => (t ? new Date(`${t.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");
  const w = data?.weights;
  const pct = (x?: number) => (x == null ? "—" : `${Math.round(x * 100)}%`);
  const cols = LETTERS.length + 4;

  return (
    <>
      {guide && <CanslimGuide onClose={() => setGuide(false)} />}
      <Slot name="top">{data?.as_of && <span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>Prices to {day(data.as_of)}</span>}</Slot>
      <Slot name="tabs">
        <div className="dl-pill" role="group" aria-label="Must be strong (70+) on" style={{ height: 44, gap: 2, padding: "0 8px 0 14px" }}>
          <span className="mut" style={{ fontSize: 12.5, marginRight: 8 }} title="Only stocks scoring 70 or more on every letter picked">Must pass</span>
          {LETTERS.filter((l) => l.key !== "m").map(({ key, name }) => {
            const on = strong.includes(key);
            return <button key={key} title={`${name}: must score 70+`} aria-pressed={on} onClick={() => setStrong(on ? strong.replace(key, "") : strong + key)}
                           className="dl-letter">{key.toUpperCase()}</button>;
          })}
        </div>
        <Button className="tall" onClick={() => setGuide(true)}><CircleHelp size={15} /> How to read this</Button>
      </Slot>
      <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>Every stock scored on earnings growth, new highs, volume, relative strength, institutions and the market.
        Combined is {pct(w?.canslim)} CANSLIM and {pct(w?.peer_quality)} peer quality. A letter with no data is left out, never counted as zero.
        This is a separate read: it does not change your Quality, classifications or any other score.</p></Slot>
      <Slot name="right">
        {m && (
          <Card hero>
            <div className="mut" style={{ fontSize: 12 }}>Market (M)</div>
            <div style={{ fontSize: 22, fontWeight: 600, margin: "2px 0 10px", textTransform: "capitalize" }}>{m.view ?? "—"}</div>
            {nifty ? <div className="r" style={{ gap: 18 }}>{[["Nifty 50", nifty[1]], ["50-day", nifty[2]], ["200-day", nifty[3]]].map(([k, v]) => (
              <div key={k}><div className="mut" style={{ fontSize: 11.5 }}>{k}</div><div style={{ fontSize: 17, fontWeight: 600 }}>{v}</div></div>))}</div>
              : <div style={{ fontSize: 12.5 }}>{m.text}</div>}
            <div className="mut" style={{ fontSize: 12, marginTop: 10 }}>
              {(m.score ?? 0) < 50 ? "O'Neil's rule is to hold back from new buying until the market recovers. " : ""}{data?.as_of ? `Prices to ${day(data.as_of)}.` : ""}</div>
          </Card>
        )}
        <Card title="The seven letters">
          {LETTERS.map((l) => (
            <div key={l.key} className="r" style={{ gap: 12, padding: "6px 0", fontSize: 12.5 }} title={l.rule}>
              <span className="dl-hc q4" style={{ minWidth: 24 }}>{l.key.toUpperCase()}</span>{MEANING[l.key]}</div>))}
        </Card>
        <Card title="How Combined is built">
          {w ? <>
            <div className="r" style={{ gap: 4 }}>
              <Bar pct={100} style={{ flex: w.canslim, height: 10 }} /><Bar pct={100} neutral style={{ flex: w.peer_quality, height: 10 }} />
            </div>
            <div className="r" style={{ justifyContent: "space-between", fontSize: 12, marginTop: 8 }}>
              <span>CANSLIM {pct(w.canslim)}</span><span className="mut">Peer quality {pct(w.peer_quality)}</span></div>
          </> : <Note>Weights load with the scores.</Note>}
          <Note style={{ marginTop: 10 }}>Nothing here feeds the framework's scores.</Note>
        </Card>
      </Slot>

      <section className="dl-tbl" aria-label="CANSLIM scores" style={{ flex: "1 0 auto" }}>
        <div className="head">
          <div style={{ minWidth: 0, flex: "1 1 300px" }}>
            <div className="ttl">{data ? `${data.total.toLocaleString("en-IN")} ${data.total === 1 ? "company" : "companies"}` : "Loading…"}, by {sortBy === "canslim" ? "CANSLIM score" : sortBy.replace("_", " ")}</div>
            <div className="dl-note">Combined is {pct(w?.canslim)} CANSLIM and {pct(w?.peer_quality)} peer quality. A letter with no data is left out, never counted as zero.</div>
          </div>
          <div className="r" style={{ gap: 8 }}>
            <label className="dl-field" style={{ width: 200 }}><NavIcon.search /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or symbol" aria-label="Search name or symbol" /></label>
            <select className="dl-field" aria-label="Sector" value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{sectors.map((x) => <option key={x} value={x}>{x}</option>)}</select>
          </div>
        </div>
        {error && <div className="dl-note" style={{ color: "var(--dn-t)", padding: "0 8px 8px" }}>{error}</div>}
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead><tr>
              <th>Company</th>
              {LETTERS.map((l) => head(l.key, l.key.toUpperCase(), `${l.name}. ${l.rule}`, true))}
              {head("canslim", "CANSLIM", "Average of the letters available")}
              {head("peer_quality", "Peer quality", "Quality percentile among its peers")}
              {head("combined", "Combined", `${pct(w?.canslim)} CANSLIM + ${pct(w?.peer_quality)} peer quality`)}
            </tr></thead>
            <tbody>
              {(data?.results ?? []).map((r) => (
                <Fragment key={r.stock_id}>
                  <tr style={{ cursor: "pointer" }} aria-expanded={open === r.stock_id} onClick={() => setOpen(open === r.stock_id ? null : r.stock_id)} title="Letter-by-letter evidence">
                    <td><span className="r" style={{ gap: 10 }}><span className="dl-av" aria-hidden>{r.symbol.slice(0, 1)}</span>
                      <span style={{ minWidth: 0 }}><span className="r" style={{ gap: 4 }}><span className="dl-sym">{r.symbol}</span><span onClick={(e) => e.stopPropagation()}><ChartLink symbol={r.symbol} stockId={r.stock_id} /></span></span>
                        <span className="dl-nm" style={{ display: "block" }}>{r.company_name}{r.basic_industry ? ` · ${r.basic_industry}` : ""}</span></span></span></td>
                    {LETTERS.map(({ key }) => <td key={key} style={{ textAlign: "center" }}><ScoreCell value={r[key]} /></td>)}
                    <td className="dl-r" style={{ fontWeight: 600 }}>{r.canslim === null ? "—" : r.canslim.toFixed(1)}</td>
                    <td className="dl-r">{cell(r.peer_quality)}</td>
                    <td><span className="r" style={{ gap: 8, justifyContent: "flex-end" }}><b style={{ fontWeight: 600 }}>{r.combined === null ? "—" : r.combined.toFixed(1)}</b>
                      {r.combined !== null && <Bar pct={r.combined} style={{ width: 56, height: 5 }} />}</span></td>
                  </tr>
                  {open === r.stock_id && r.detail && (
                    <tr><td colSpan={cols} style={{ height: "auto", padding: 14, background: "var(--panel)", whiteSpace: "normal", fontSize: 12.5 }}>
                      {LETTERS.map(({ key, name }) => (
                        <div key={key} style={{ padding: "2px 0" }}><b>{key.toUpperCase()} {cell(r[key])}</b> <span className="mut">{name}:</span> {r.detail![key]?.text ?? "not read"}</div>
                      ))}
                      <div className="mut" style={{ paddingTop: 6 }}>
                        {r.letters} of 7 letters read{r.basis ? ` · Combined: ${r.basis}` : ""}
                        {r.detail.peer ? ` · Quality ranks #${r.detail.peer.rank} of ${r.detail.peer.of} in ${r.detail.peer.group}` : ""}
                        {onAnalyse && <button onClick={() => onAnalyse(r.stock_id)} style={{ marginLeft: 12, textDecoration: "underline", color: "var(--sel-fg)" }}>Run full analysis</button>}
                      </div>
                      <div style={{ paddingTop: 12 }}><StockGlance stockId={r.stock_id} hide={["canslim"]} onAnalyse={onAnalyse} /></div>
                    </td></tr>
                  )}
                </Fragment>
              ))}
              {data && data.results.length === 0 && <tr><td colSpan={cols} className="mut" style={{ textAlign: "center", height: 80 }}>No stocks match.</td></tr>}
            </tbody>
          </table>
        </div>
        <div className="foot">
          <span>Click a company for its letter-by-letter evidence. A research screen, not buy or sell calls.</span>
          {data && <span className="r" style={{ gap: 10, whiteSpace: "nowrap" }}>
            {data.total ? `${(page * PAGE + 1).toLocaleString("en-IN")}–${Math.min((page + 1) * PAGE, data.total).toLocaleString("en-IN")} of ${data.total.toLocaleString("en-IN")}` : ""}
            {data.total > PAGE && <Pager page={page} pages={Math.ceil(data.total / PAGE)} onPage={setPage} />}</span>}
        </div>
      </section>
    </>
  );
}
