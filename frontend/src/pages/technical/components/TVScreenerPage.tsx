import { useEffect, useMemo, useState } from "react";
import { getTVFields, getTVMarkets, getTVPresets, scanTV } from "../api";
import type { TVField, TVFilterNode, TVMarkets, TVPreset, TVScanResult } from "../api";
import { openTechnicalChart } from "../chart/open";
import { useExplain } from "../../../insights/useExplain";
import { rowProps, useKeepScroll, useKept } from "../../../app/pageState";
import { Slot, showPicked } from "../../../daylight/AppFrame";
import { Button, Card, Note } from "../../../daylight/components";
import { TableScroll } from "../../../daylight/TableScroll";

// A condition row as edited in the UI. `rhsField` compares against another column instead of a number.
interface Cond { field: string; op: string; value: string; value2: string; rhsField: boolean }

const LS_KEY = "tv_screener_settings_v1";
const NUM_OPS_NO_VALUE = ["empty", "not_empty"];
const RANGE_OPS = ["between", "not_between", "in_day_range", "in_week_range", "in_month_range"];
const LIST_OPS = ["isin", "not_in", "has", "has_none_of"];

function parseVal(s: string): unknown {
  const t = s.trim();
  if (t !== "" && !isNaN(Number(t))) return Number(t);
  return t;
}

function toNode(c: Cond): TVFilterNode {
  const rhs = (s: string) => (c.rhsField ? { field: s } : parseVal(s));
  if (NUM_OPS_NO_VALUE.includes(c.op)) return { op: c.op, field: c.field };
  if (LIST_OPS.includes(c.op)) return { op: c.op, field: c.field, value: c.value.split(",").map((s) => s.trim()).filter(Boolean) };
  if (RANGE_OPS.includes(c.op)) return { op: c.op, field: c.field, value: parseVal(c.value), value2: parseVal(c.value2) };
  if (c.op.endsWith("_pct")) return { op: c.op, field: c.field, value: { field: c.value }, value2: parseVal(c.value2) };
  return { op: c.op, field: c.field, value: rhs(c.value) };
}

function fmt(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") {
    const a = Math.abs(v);
    if (a >= 1e12) return (v / 1e12).toFixed(2) + "T";
    if (a >= 1e9) return (v / 1e9).toFixed(2) + "B";
    if (a >= 1e6) return (v / 1e6).toFixed(2) + "M";
    return Number.isInteger(v) ? v.toLocaleString() : v.toFixed(Math.abs(v) < 1 ? 4 : 2);
  }
  return String(v);
}

function FieldPicker({ fields, value, onChange, listId }: { fields: TVField[]; value: string; onChange: (v: string) => void; listId: string }) {
  // Free-text with datalist: type to search, e.g. "RSI", "donch", "gross_profit". Timeframe via `name|tf`.
  const base = value.split("|")[0];
  const meta = fields.find((f) => f.name === base);
  const tf = value.includes("|") ? value.split("|")[1] : "";
  return (
    <div className="pick">
      <input aria-label="Field"
        list={listId} value={base} placeholder="field…"
        onChange={(e) => onChange(e.target.value + (tf ? "|" + tf : ""))}
        className="dl-field"
        title={meta?.label}
      />
      {meta && meta.timeframes.length > 0 && (
        <select value={tf} onChange={(e) => onChange(base + (e.target.value ? "|" + e.target.value : ""))}
          className="dl-field tf" aria-label="Timeframe of the field" title="Timeframe (minutes / 1W / 1M); blank = daily">
          <option value="">1D</option>
          {meta.timeframes.map((t) => <option key={t} value={t}>{/^\d+$/.test(t) ? t + "m" : t}</option>)}
        </select>
      )}
    </div>
  );
}

export function TVScreenerPage() {
  const saved = useMemo(() => { try { return JSON.parse(localStorage.getItem(LS_KEY) ?? "{}"); } catch { return {}; } }, []);
  const [meta, setMeta] = useState<TVMarkets | null>(null);
  const [presets, setPresets] = useState<TVPreset[]>([]);
  const [market, setMarket] = useState<string>(saved.market ?? "india");
  const [fields, setFields] = useState<TVField[]>([]);
  const [columns, setColumns] = useState<string[]>(saved.columns ?? ["name", "close", "change", "volume", "market_cap_basic"]);
  const [conds, setConds] = useState<Cond[]>(saved.conds ?? []);
  const [join, setJoin] = useState<"and" | "or">(saved.join ?? "and");
  const [sortBy, setSortBy] = useState<string>(saved.sortBy ?? "market_cap_basic");
  const [asc, setAsc] = useState<boolean>(saved.asc ?? false);
  const [limit, setLimit] = useState<number>(saved.limit ?? 100);
  const [assetScope, setAssetScope] = useState<string>(saved.assetScope ?? "all");
  const [tickers, setTickers] = useState<string>(saved.tickers ?? "");
  const [index, setIndex] = useState<string>(saved.index ?? "");
  const [result, setResult] = useKept<TVScanResult | null>("tv.result", null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ms, setMs] = useKept<number | null>("tv.ms", null);
  const [ran, setRan] = useKept<{ market: string; filters: number; at: string } | null>("tv.ran", null); // the scan on the screen, not the one being typed
  const [addCol, setAddCol] = useState("");

  useEffect(() => { getTVMarkets().then(setMeta).catch((e) => setError(String(e.message))); getTVPresets().then(setPresets).catch(() => {}); }, []);
  useEffect(() => { getTVFields(market).then(setFields).catch((e) => setError(String(e.message))); }, [market]);
  useEffect(() => {
    try { localStorage.setItem(LS_KEY, JSON.stringify({ market, columns, conds, join, sortBy, asc, limit, assetScope, tickers, index })); } catch { /* ignore */ }
  }, [market, columns, conds, join, sortBy, asc, limit, assetScope, tickers, index]);

  const listId = "tv-fields-" + market;
  const isStock = meta?.countries.includes(market) ?? true;

  function applyPreset(p: TVPreset) {
    setMarket(p.market);
    setColumns(p.columns ?? []);
    const children = p.filters?.children ?? [];
    setJoin((p.filters?.op as "and" | "or") ?? "and");
    setConds(children.map((c) => {
      const rhsField = typeof c.value === "object" && c.value !== null && "field" in (c.value as object);
      return { field: c.field ?? "", op: c.op, rhsField,
        value: rhsField ? (c.value as { field: string }).field : c.value == null ? "" : Array.isArray(c.value) ? c.value.join(",") : String(c.value),
        value2: c.value2 == null ? "" : String(c.value2) };
    }));
    setSortBy(p.sort_by ?? ""); setAsc(p.ascending ?? false); setAssetScope(p.asset_scope ?? "all");
    setResult(null);
  }

  async function run() {
    setLoading(true); setError(null);
    const t0 = performance.now();
    try {
      const valid = conds.filter((c) => c.field);
      const filters: TVFilterNode | null = valid.length ? { op: join, children: valid.map(toNode) } : null;
      const r = await scanTV({
        markets: [market], columns, filters, sort_by: sortBy || null, ascending: asc, limit,
        tickers: tickers.split(",").map((s) => s.trim()).filter(Boolean),
        index: index.trim() || null, asset_scope: isStock ? assetScope : "all",
      });
      setResult(r); setMs(Math.round(performance.now() - t0));
      setRan({ market, filters: valid.length + (index.trim() ? 1 : 0) + (tickers.trim() ? 1 : 0) + (isStock && assetScope !== "all" ? 1 : 0), at: new Date().toISOString() });
    } catch (e) { setError((e as Error).message); setResult(null); }
    finally { setLoading(false); }
  }

  useKeepScroll("tv", !!result);
  useExplain("tv.rows", result && ran ? { ...ran, rows: Math.max(result.total, result.rows.length), shown: result.rows.length } : null);

  function exportCsv() {
    if (!result) return;
    const esc = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const csv = [result.columns.map(esc).join(","), ...result.rows.map((r) => result.columns.map((c) => esc(r[c])).join(","))].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" })); a.download = `tv_${market}.csv`; a.click();
  }

  const numeric = (c: string) => !!result && result.rows.some((r) => typeof r[c] === "number");
  const allMarkets = meta ? [...meta.countries, ...meta.other] : [market];
  const heading = (c: string) => fields.find((f) => f.name === c.split("|")[0])?.label;
  const openRow = (r: Record<string, unknown>) => { const s = String(r.name ?? r.ticker ?? "").split(":").pop(); if (s) openTechnicalChart(s); };

  return (
    <>
      <datalist id={listId}>{fields.map((f) => <option key={f.name} value={f.name}>{f.label}</option>)}</datalist>
      <Slot name="right" label="Conditions" count={conds.filter((c) => c.field).length}>
        <Card className="dl-filters tv-form" title="Scan conditions">
          <div className="dl-label">Presets</div>
          <select className="dl-field" aria-label="Presets" value="" onChange={(e) => { const p = presets.find((x) => x.id === e.target.value); if (p) applyPreset(p); }}>
            <option value="">Load a preset…</option>
            {presets.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <div className="dl-label">Market</div>
          <select className="dl-field" aria-label="Market" value={market} onChange={(e) => { setMarket(e.target.value); setConds([]); setColumns(["name", "close"]); setSortBy(""); }}>
            {allMarkets.map((m) => <option key={m} value={m}>{m}</option>)}
          </select>
          {isStock && (
            <select className="dl-field" aria-label="Kind of instrument" value={assetScope} onChange={(e) => setAssetScope(e.target.value)} title="Default 'all' keeps TradingView's built-in filter (common/preferred stocks, non-ETF funds, DRs)">
              {(meta?.asset_scopes ?? ["all"]).map((s) => <option key={s} value={s}>{s === "all" ? "Default stock scope" : "Only " + s}</option>)}
            </select>
          )}
          <input className="dl-field" aria-label="Index (optional)" placeholder="Index e.g. SYML:NSE;NIFTY (optional)" value={index} onChange={(e) => setIndex(e.target.value)} />
          <input className="dl-field" aria-label="Tickers (optional)" placeholder="Tickers e.g. NSE:TCS, NSE:INFY (optional)" value={tickers} onChange={(e) => setTickers(e.target.value)} />

          <div className="r spread" style={{ marginTop: 12 }}>
            <div className="dl-label" style={{ margin: 0 }}>Filters</div>
            <select className="dl-field" style={{ width: 130 }} aria-label="How the filters join" value={join} onChange={(e) => setJoin(e.target.value as "and" | "or")}>
              <option value="and">match ALL</option><option value="or">match ANY</option>
            </select>
          </div>
          {conds.map((c, i) => {
            const upd = (patch: Partial<Cond>) => setConds(conds.map((x, j) => (j === i ? { ...x, ...patch } : x)));
            const noVal = NUM_OPS_NO_VALUE.includes(c.op), range = RANGE_OPS.includes(c.op), pct = c.op.endsWith("_pct");
            return (
              <div key={i} className="cond" role="group" aria-label={`Condition ${i + 1}`}>
                <div className="line"><FieldPicker fields={fields} value={c.field} onChange={(v) => upd({ field: v })} listId={listId} />
                  <button className="x" aria-label={`Remove condition ${i + 1}`} title="Remove this condition" onClick={() => setConds(conds.filter((_, j) => j !== i))}>✕</button></div>
                <div className="line">
                  <select className="dl-field" aria-label="Comparison" value={c.op} onChange={(e) => upd({ op: e.target.value })}>
                    {Object.keys(meta?.operators ?? { ">": 1 }).map((o) => <option key={o} value={o}>{o}</option>)}
                  </select>
                  {!noVal && (
                    <input className="dl-field" aria-label="Value" value={c.value} onChange={(e) => upd({ value: e.target.value })}
                      list={c.rhsField || pct ? listId : undefined}
                      placeholder={pct ? "other field" : LIST_OPS.includes(c.op) ? "a, b, c" : c.rhsField ? "other field" : "value"} />
                  )}
                  {(range || pct) && <input className="dl-field" aria-label={pct ? "Per cent" : "Up to"} style={{ flex: "0 0 74px" }} value={c.value2} onChange={(e) => upd({ value2: e.target.value })} placeholder={pct ? "pct" : "to"} />}
                </div>
                {!noVal && !range && !pct && !LIST_OPS.includes(c.op) && (
                  <label className="r" style={{ gap: 6, fontSize: 12, justifyContent: "flex-start" }}>
                    <input type="checkbox" checked={c.rhsField} onChange={(e) => upd({ rhsField: e.target.checked })} style={{ accentColor: "var(--blue)" }} /> compare to another field
                  </label>
                )}
              </div>
            );
          })}
          <Button style={{ marginTop: 8 }} onClick={() => setConds([...conds, { field: "", op: ">", value: "", value2: "", rhsField: false }])}>+ Add condition</Button>

          <div className="dl-label">Columns ({columns.length})</div>
          <div className="dl-chips-wrap">
            {columns.map((c) => <span key={c} className="col" title={heading(c)}>{c}<button aria-label={`Remove the column ${c}`} title="Remove this column" onClick={() => setColumns(columns.filter((x) => x !== c))}>×</button></span>)}
          </div>
          <div className="line" style={{ marginTop: 8 }}>
            <FieldPicker fields={fields} value={addCol} onChange={setAddCol} listId={listId} />
            <Button onClick={() => { if (addCol && !columns.includes(addCol)) setColumns([...columns, addCol]); setAddCol(""); }}>Add</Button>
          </div>
          <Note style={{ marginTop: 6 }}>{fields.length} fields available for {market}. Pick a timeframe (1m–1M) from the dropdown next to a field.</Note>

          <div className="dl-label">Sort & limit</div>
          <div className="line"><FieldPicker fields={fields} value={sortBy} onChange={setSortBy} listId={listId} /></div>
          <div className="line" style={{ marginTop: 6 }}>
            <select className="dl-field" aria-label="Sort order" value={asc ? "asc" : "desc"} onChange={(e) => setAsc(e.target.value === "asc")}><option value="desc">desc</option><option value="asc">asc</option></select>
            <input type="number" className="dl-field" aria-label="Most rows" value={limit} min={1} max={1000} onChange={(e) => setLimit(Math.max(1, Math.min(1000, Number(e.target.value) || 100)))} />
          </div>
          <div className="go"><Button variant="dark" onClick={() => { showPicked(); void run(); }} disabled={loading} style={{ width: "100%", justifyContent: "center" }}>{loading ? "Scanning…" : "Run scan"}</Button></div>
        </Card>
      </Slot>

      <section className="dl-tbl" aria-busy={loading}>
        <div className="head">
          <div><div className="ttl">TradingView's screener</div>
            <Note>{result ? <>{result.total.toLocaleString()} matched · showing {result.rows.length}{result.cached ? " · cached" : ""}{ms !== null ? ` · ${ms} ms` : ""}{ran ? ` · ${ran.market}` : ""}</> : "Data comes from TradingView and may be delayed."}</Note></div>
          {result && <div className="r"><Button onClick={exportCsv}>Export CSV</Button></div>}
        </div>
        {error && <div className="tr-none" role="alert"><b>The scan did not come back</b><span className="dl-note">{error}</span><Button onClick={() => void run()} disabled={loading}>Try again</Button></div>}
        {!error && !result && <div className="tr-none"><b>{loading ? "Scanning…" : "No scan has been run"}</b>
          <span className="dl-note">Choose a market, add filters and columns, then run the scan. Data comes from TradingView (may be delayed).</span>
          {!loading && <Button variant="dark" onClick={() => void run()}>Run scan</Button>}</div>}
        {!error && result && (
          <TableScroll label="TradingView scan">
            <table style={loading ? { opacity: 0.55 } : undefined}>
              <thead><tr>{result.columns.map((c, i) => <th key={c} className={i === 0 ? "dl-id" : numeric(c) ? "dl-r" : ""} title={heading(c)}>{c}</th>)}</tr></thead>
              <tbody>
                {result.rows.length === 0 && <tr><td colSpan={result.columns.length}><div className="tr-none"><b>No symbols matched</b><span className="dl-note">Loosen a condition or choose another market.</span></div></td></tr>}
                {result.rows.map((r, i) => (
                  <tr key={i} title="Open in the chart" {...rowProps(String(r.ticker ?? r.name ?? i), () => openRow(r))} style={{ cursor: "pointer" }}>
                    {result.columns.map((c, j) => {
                      const v = r[c];
                      const signed = typeof v === "number" && /change|perf|growth|chg/i.test(c);
                      return <td key={c} className={`num${j === 0 ? " dl-id" : numeric(c) ? " dl-r" : ""}`} style={{ whiteSpace: "nowrap", fontWeight: j === 0 ? 600 : undefined, color: signed && v < 0 ? "var(--dn-t)" : signed && v > 0 ? "var(--up-t)" : undefined }}>{fmt(v)}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
        )}
      </section>
    </>
  );
}
