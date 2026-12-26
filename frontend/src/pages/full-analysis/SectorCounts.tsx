import { useState, useEffect, useMemo, useRef } from "react";
import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { api } from "../../api";
import type { SectorCount, SectorMemberStock } from "../../types";
import { MAIN_SECTORS, mainSectorFor } from "./sectorTaxonomy";
import { Slot } from "../../daylight/AppFrame";
import { Card } from "../../daylight/components";
import { fixed } from "../../shared/lib/display";

const CATEGORY_LABEL: Record<string, string> = {
  LARGE_CAP: "Large Cap",
  MID_CAP: "Mid Cap",
  SMALL_CAP: "Small Cap",
  MICRO_CAP: "Micro Cap",
  NANO_CAP: "Nano Cap",
};
const CATEGORY_COLOR: Record<string, string> = {
  LARGE_CAP: "var(--accent-green)",
  MID_CAP: "var(--accent-gold)",
  SMALL_CAP: "var(--accent-yellow)",
  MICRO_CAP: "var(--accent-red)",
  NANO_CAP: "var(--t-8b7fd1)",
};

function CategoryBadge({ category }: { category: string | null }) {
  if (!category) {
    return <span className="text-[11px]" style={{ color: "var(--text-dim)" }}>—</span>;
  }
  const color = CATEGORY_COLOR[category] || "var(--text-dim)";
  return (
    <span
      className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full flex-shrink-0"
      style={{ background: `color-mix(in srgb, ${color} 9%, transparent)`, border: `1px solid color-mix(in srgb, ${color} 18.8%, transparent)`, color }}
    >
      {CATEGORY_LABEL[category] || category}
    </span>
  );
}

function fmtCr(v: number | null) {
  if (v === null) return "—";
  return v >= 1000 ? `₹${fixed(v / 1000, 1)}k Cr` : `₹${fixed(v, 0)} Cr`;
}

interface Division {
  name: string;
  stocks: SectorMemberStock[];
}

interface MainGroup {
  name: string;
  macroSector: string;
  count: number;
  divisions: Division[];
}

function groupByBasicIndustry(stocks: SectorMemberStock[]): Division[] {
  const byBI = new Map<string, SectorMemberStock[]>();
  const order: string[] = [];
  for (const s of stocks) {
    const key = s.basic_industry || "Other";
    if (!byBI.has(key)) { byBI.set(key, []); order.push(key); }
    byBI.get(key)!.push(s);
  }
  return order
    .map((name) => ({ name, stocks: byBI.get(name)! }))
    .sort((a, b) => b.stocks.length - a.stocks.length);
}

function buildMainGroups(sectors: SectorCount[]): MainGroup[] {
  // sector.sector here is the backend's already-resolved framework name
  // (e.g. "Banks", "Healthcare") — bucket those into the 22 NSE main
  // sectors (+ Other), keeping every underlying stock accounted for.
  const byMain = new Map<string, SectorCount[]>();
  for (const s of sectors) {
    const main = mainSectorFor(s.sector);
    if (!byMain.has(main)) byMain.set(main, []);
    byMain.get(main)!.push(s);
  }

  const macroFor = (name: string) => MAIN_SECTORS.find((m) => m.name === name)?.macroSector || "Other";

  const groups: MainGroup[] = [];
  for (const [name, buckets] of byMain) {
    const allStocks = buckets.flatMap((b) => b.stocks);
    const divisions = buckets.length > 1
      ? buckets
          .map((b) => ({ name: b.sector, stocks: b.stocks }))
          .sort((a, b) => b.stocks.length - a.stocks.length)
      : groupByBasicIndustry(buckets[0].stocks);
    groups.push({ name, macroSector: macroFor(name), count: allStocks.length, divisions });
  }
  return groups.sort((a, b) => b.count - a.count);
}

function SectorRow({ group, onClick }: { group: MainGroup; onClick: () => void }) {
  return (
    <button onClick={onClick} title={`Show the ${group.count.toLocaleString("en-IN")} stocks of ${group.name}`}
            className="interactive w-full flex items-center gap-3 py-2 text-left" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
      <span className="flex-1 min-w-0">
        <span className="block truncate" style={{ fontSize: 13, color: "var(--text-primary)" }} title={group.name}>{group.name}</span>
        {group.macroSector.toLowerCase() !== group.name.toLowerCase() &&
          <span className="block truncate" style={{ fontSize: 11, color: "var(--text-dim)" }}>{group.macroSector}</span>}
      </span>
      <span className="tabular-nums flex-shrink-0" style={{ fontSize: 14, fontWeight: 600, color: "var(--text-primary)" }}>{group.count.toLocaleString("en-IN")}</span>
      <ChevronRight className="h-3.5 w-3.5 flex-shrink-0" style={{ color: "var(--text-dim)" }} />
    </button>
  );
}

function StockRow({ stock, onAnalyze, starting }: { stock: SectorMemberStock; onAnalyze: (s: SectorMemberStock) => void; starting: boolean }) {
  const clickable = !!stock.stock_id;
  return (
    <div
      onClick={clickable ? () => onAnalyze(stock) : undefined}
      title={clickable ? "Run its full analysis" : undefined}
      className={`flex items-center gap-3 py-1.5 ${clickable ? "interactive cursor-pointer" : ""}`}
      style={{ borderBottom: "1px solid var(--border-subtle)" }}
    >
      <div className="flex-1 min-w-0">
        <div className="text-xs truncate" style={{ color: "var(--text-secondary)" }}>{stock.company_name}</div>
        <div className="text-[10px]" style={{ color: "var(--text-dim)" }}>{stock.symbol}</div>
      </div>
      <span className="text-xs tabular-nums flex-shrink-0" style={{ color: "var(--text-primary)", minWidth: 72, textAlign: "right" }}>
        {fmtCr(stock.market_cap_cr)}
      </span>
      <CategoryBadge category={stock.market_cap_category} />
      {clickable && (
        starting
          ? <Loader2 className="h-3.5 w-3.5 animate-spin flex-shrink-0" style={{ color: "var(--text-dim)" }} />
          : <ChevronRight className="h-3.5 w-3.5 flex-shrink-0" style={{ color: "var(--text-dim)" }} />
      )}
    </div>
  );
}

interface Props {
  onAnalysisStarted?: (analysisId: string) => void;
}

/** The sectors one to a line in the right column, scrolling on their own; picking one shows its stocks in the same place. */
export default function SectorCounts({ onAnalysisStarted }: Props) {
  const [sectors, setSectors] = useState<SectorCount[]>([]);
  const [total, setTotal] = useState(0);
  const [loaded, setLoaded] = useState(false);
  const [selectedMain, setSelectedMain] = useState<string | null>(null);
  const [selectedDivision, setSelectedDivision] = useState<string | null>(null);
  const [starting, setStarting] = useState<string | null>(null);
  const [error, setError] = useState("");
  const list = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.getSectorCounts().then((data) => {
      setSectors(data.sector_counts || []);
      setTotal(data.total || 0);
      setLoaded(true);
    }).catch(() => setLoaded(true));
  }, []);

  const groups = useMemo(() => buildMainGroups(sectors), [sectors]);

  if (!loaded || groups.length === 0) return null;

  const activeGroup = groups.find((g) => g.name === selectedMain) || null;
  const activeDivision = activeGroup?.divisions.find((d) => d.name === selectedDivision) || null;
  const showDivisionChips = !!activeGroup && activeGroup.divisions.length > 1;
  const visibleStocks = activeDivision?.stocks
    ?? (activeGroup?.divisions.flatMap((d) => d.stocks) ?? []).sort((a, b) => (b.market_cap_cr ?? -1) - (a.market_cap_cr ?? -1));

  const openSector = (name: string | null) => {
    setSelectedMain(name);
    setSelectedDivision(null);
    setError("");
    list.current?.scrollTo({ top: 0 });
  };

  const handleAnalyze = async (stock: SectorMemberStock) => {
    if (!stock.stock_id || !onAnalysisStarted) return;
    setStarting(stock.stock_id);
    setError("");
    try {
      const { analysis_id } = await api.startAnalysis(stock.stock_id);
      onAnalysisStarted(analysis_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to start analysis");
    } finally {
      setStarting(null);
    }
  };

  return (
    <Slot name="right">
      <Card style={{ flex: "1 1 0", minHeight: 240, display: "flex", flexDirection: "column" }}
            title={activeGroup ? (
              <button className="flex items-center gap-1 text-left" onClick={() => openSector(null)} aria-label="Back to all sectors" title="Back to all sectors">
                <ChevronLeft className="h-4 w-4 flex-shrink-0" />{activeGroup.name}
              </button>) : "Stocks by sector"}
            right={<span className="dl-note tabular-nums">{(activeGroup?.count ?? total).toLocaleString("en-IN")} stocks</span>}>
        {activeGroup && showDivisionChips && (
          <select className="dl-field w-full" style={{ marginBottom: 8, flex: "none" }} aria-label={`Part of ${activeGroup.name}`}
                  value={selectedDivision ?? ""} onChange={(e) => { setSelectedDivision(e.target.value || null); list.current?.scrollTo({ top: 0 }); }}>
            <option value="">All parts</option>
            {activeGroup.divisions.map((d) => <option key={d.name} value={d.name}>{d.name} ({d.stocks.length})</option>)}
          </select>
        )}
        {error && <p className="text-xs mb-2" style={{ color: "var(--accent-red)" }}>{error}</p>}
        <div ref={list} tabIndex={0} aria-label={activeGroup ? `Stocks of ${activeGroup.name}` : "Sectors"}
             style={{ flex: "1 1 0", minHeight: 0, overflowY: "auto", scrollbarWidth: "thin", marginRight: -10, paddingRight: 10 }}>
          {activeGroup
            ? visibleStocks.map((stock) => <StockRow key={stock.symbol} stock={stock} onAnalyze={handleAnalyze} starting={starting === stock.stock_id} />)
            : groups.map((g) => <SectorRow key={g.name} group={g} onClick={() => openSector(g.name)} />)}
        </div>
      </Card>
    </Slot>
  );
}
