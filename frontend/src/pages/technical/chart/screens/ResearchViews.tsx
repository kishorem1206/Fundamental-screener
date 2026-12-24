// Business and Quality as stock views of their own (user, 8 Dec 2026: "keep fundamentals like Financials, Business,
// Quality first and remove them from More"). The same research the drawer shows, in the phase 13 layout: a dark hero
// and stat cards, one visual, then the detail. Display only: stored scores and research cards, nothing recomputed.
import { useEffect, useState } from "react";
import { useExplain } from "../../../../insights/useExplain";
import { getScreenX } from "../chartApi";
import { ResearchPanel as ResearchCards } from "../../../full-analysis/research/ResearchCards";
import { CapitalQuality } from "../../../../shared/components/metrics/CapitalQuality";
import { PartBars, QualityDetail, tileText, useFramework, type Snapshot } from "../panels/ResearchPanel";
import { Box, Empty, Loading, Stat, ViewHead, useView } from "./kit";

function useSnapshot(symbol: string) {
  const [d, setD] = useState<Snapshot | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { let live = true; setD(null); setErr(null); getScreenX<Snapshot>("research", symbol).then((x) => live && setD(x)).catch((e: Error) => live && setErr(e.message)); return () => { live = false; }; }, [symbol]);
  return { d, err };
}
const score = (v: number | null | undefined) => (v == null ? "—" : v.toFixed(1));

export function BusinessScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { d, err } = useSnapshot(symbol);
  const { fw } = useFramework(symbol);
  useExplain("chart.business", d?.is_stock ? { symbol } : null);
  const tile = (k: string) => d?.tiles.find((t) => t.key === k);
  return (
    <div aria-label="Business screen">
      <ViewHead title="Business" sub={`${short} · what the company does, its moat and its margins`} />
      {err && <Empty>{err}</Empty>}
      {!d && !err && <Loading>Reading the stored research…</Loading>}
      {d && !d.is_stock && <Empty>Business research is kept for stocks, not indices.</Empty>}
      {d?.is_stock && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr 1fr" }}>
          <Box hero label="Business quality">
            <div className="mut" style={{ fontSize: 12 }}>{fw?.sector ?? "Business"}{fw?.latest_fy ? ` · latest year ${fw.latest_fy}` : ""}</div>
            <div style={{ fontSize: 22, fontWeight: 600, marginTop: 4 }}>{d.name ?? short}</div>
            <div style={{ display: "flex", gap: 22, marginTop: 14 }}>
              <div><div className="mut" style={{ fontSize: 11.5 }}>Business quality</div><div style={{ fontSize: 26, fontWeight: 600 }}>{score(fw?.business_quality)}</div></div>
              <div><div className="mut" style={{ fontSize: 11.5 }}>Classification</div><div style={{ fontSize: 15, fontWeight: 600, marginTop: 8 }}>{fw?.classification ?? "—"}</div></div>
            </div>
          </Box>
          {(["market_cap", "roce", "promoter"] as const).map((k) => { const t = tile(k); return t ? <Stat key={k} k={t.label} v={tileText(t)} s={`${t.source}${t.as_of ? ` · ${t.as_of}` : ""}`} /> : null; })}
        </div>
        <Box title="Moat and margins" style={{ marginTop: 12 }}><CapitalQuality stockId={d.symbol} parts={["moat", "margin"]} /></Box>
        <Box title="The business" right="research cards, read only" style={{ marginTop: 12 }}><ResearchCards stockId={d.symbol} kind="business" variant="panel" readOnly /></Box>
      </>}
    </div>
  );
}

export function QualityScreen({ symbol }: { symbol: string }) {
  const { short } = useView();
  const { fw, err } = useFramework(symbol);
  const d = fw?.detail;
  useExplain("chart.quality", fw ? { symbol } : null);
  return (
    <div aria-label="Quality screen">
      <ViewHead title="Quality" sub={`${short} · the framework's scores part by part${fw?.as_of ? `, as of ${fw.as_of.slice(0, 10)}` : ""}`} />
      {err && <Empty>{err}</Empty>}
      {!fw && !err && <Loading>Reading the stored scores…</Loading>}
      {fw && <>
        <div className="cv-grid" style={{ gridTemplateColumns: "1.3fr 1fr 1fr 1fr" }}>
          <Box hero label="Quality">
            <div className="mut" style={{ fontSize: 12 }}>Quality{d?.quality?.band ? ` · ${d.quality.band}` : ""}</div>
            <div style={{ fontSize: 34, fontWeight: 600, marginTop: 4 }}>{score(fw.quality)}</div>
            <div className="mut" style={{ fontSize: 12, marginTop: 4, whiteSpace: "normal" }}>{fw.classification ?? ""}{fw.quality_change_12m != null ? ` · ${fw.quality_change_12m > 0 ? "+" : ""}${fw.quality_change_12m.toFixed(1)} over 12 months` : ""}</div>
          </Box>
          <Stat k="Fundamental" v={score(fw.fundamental)} s={d?.fundamental ? `${Math.round((d.fundamental.coverage ?? 0) * 100)}% of parts measured` : ""} />
          <Stat k="Business quality" v={score(fw.business_quality)} s={d?.business_quality ? `${d.business_quality.years_on_record} years on record` : ""} />
          <Stat k="Valuation" v={score(fw.valuation)} s={fw.valuation_view ?? ""} />
        </div>
        {d && (d.fundamental || d.business_quality) && <div className="cv-grid" style={{ gridTemplateColumns: "1fr 1fr", marginTop: 12 }}>
          {d.fundamental && <Box title="Fundamental, part by part" right="score · weight"><PartBars title="Fundamental" total={d.fundamental.score} parts={d.fundamental.components} /></Box>}
          {d.business_quality && <Box title="Business quality, part by part" right="score · weight"><PartBars title="Business quality" total={d.business_quality.score} parts={d.business_quality.components} /></Box>}
        </div>}
        <Box style={{ marginTop: 12 }} label="Quality detail"><QualityDetail stockId={symbol} noTiles /></Box>
      </>}
    </div>
  );
}
