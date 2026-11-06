// Holdings heatmap: block size is what was invested, colour is the P&L (overall or today's).
// Scroll to zoom, drag to pan.
import { useCallback, useEffect, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent } from "react";
import { BORDER, GREEN, LoadingDot, PageHeader, RED, ThemedPage, fmtCurrency, usePf, usePrivacy } from "../shared";
import type { Holding, HoldingsResponse } from "../types";

type Cell = { holding: Holding; x: number; y: number; w: number; h: number };

function squarify(items: Holding[], x0: number, y0: number, w0: number, h0: number): Cell[] {
  const total = items.reduce((s, i) => s + i.invested_value, 0);
  if (!items.length || w0 <= 0 || h0 <= 0 || !total) return [];
  const scaled = items.map((i) => ({ h: i, area: (i.invested_value / total) * w0 * h0 }));
  const out: Cell[] = [];
  const worst = (row: { area: number }[], rowArea: number, shorter: number) => {
    if (!row.length || !rowArea || !shorter) return Infinity;
    const max = Math.max(...row.map((r) => r.area)), min = Math.min(...row.map((r) => r.area));
    return Math.max((shorter * shorter * max) / (rowArea * rowArea), (rowArea * rowArea) / (shorter * shorter * min));
  };
  const layout = (list: typeof scaled, x: number, y: number, w: number, h: number) => {
    if (!list.length || w <= 0 || h <= 0) return;
    if (list.length === 1) { out.push({ holding: list[0].h, x, y, w, h }); return; }
    const shorter = Math.min(w, h), landscape = w >= h;
    const row: typeof scaled = [];
    let rowArea = 0, i = 0;
    while (i < list.length) {
      const next = rowArea + list[i].area;
      if (!row.length || worst([...row, list[i]], next, shorter) <= worst(row, rowArea, shorter)) { row.push(list[i]); rowArea = next; i++; } else break;
    }
    const strip = rowArea / shorter;
    let offset = landscape ? y : x;
    for (const it of row) {
      const dim = (it.area / rowArea) * shorter;
      out.push(landscape ? { holding: it.h, x, y: offset, w: strip, h: dim } : { holding: it.h, x: offset, y, w: dim, h: strip });
      offset += dim;
    }
    if (landscape) layout(list.slice(i), x + strip, y, w - strip, h); else layout(list.slice(i), x, y + strip, w, h - strip);
  };
  layout(scaled, x0, y0, w0, h0);
  return out;
}

const NEUTRAL = "var(--pf-tile-zero, #1e293b)";
function tileColor(p: number | null): string {
  if (p === null) return NEUTRAL;
  if (p > 5) return "#064e3b";
  if (p > 2) return "#065f46";
  if (p > 1) return "#047857";
  if (p > 0.1) return "#059669";
  if (p > -0.1) return NEUTRAL;
  if (p > -1) return "#dc2626";
  if (p > -2) return "#b91c1c";
  if (p > -5) return "#991b1b";
  return "#7f1d1d";
}
const LEGEND = [{ color: "#064e3b", label: ">+5%" }, { color: "#047857", label: "+1 to +5%" }, { color: "#059669", label: "0 to +1%" },
  { color: NEUTRAL, label: "~0%" }, { color: "#dc2626", label: "0 to −1%" }, { color: "#991b1b", label: "−1 to −5%" }, { color: "#7f1d1d", label: "<−5%" }];
const pctText = (n: number | null) => (n === null ? "N/A" : `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`);

function Chip({ label, value, pct }: { label: string; value: string; pct?: number | null }) {
  const color = pct == null ? "var(--pf-text-2)" : pct >= 0 ? GREEN : RED;
  return (
    <div className="text-right">
      <div className="text-[10px] uppercase tracking-wider text-slate-500 mb-0.5">{label}</div>
      <div className="text-[15px] font-bold tabular-nums leading-tight" style={{ color }}>{value}</div>
      {pct != null && <div className="text-[11px] tabular-nums" style={{ color }}>{pctText(pct)}</div>}
    </div>
  );
}

export default function Heatmap() {
  const { mask } = usePrivacy();
  const { data, loading, error } = usePf<HoldingsResponse>("/analytics/holdings");
  const [mode, setMode] = useState<"overall" | "daily">("overall");
  const [tip, setTip] = useState<{ cell: Cell; mx: number; my: number } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const [dims, setDims] = useState({ w: 900, h: 600 });
  const [view, setView] = useState({ scale: 1, x: 0, y: 0 });
  const drag = useRef<{ sx: number; sy: number; px: number; py: number } | null>(null);

  const holdings = useMemo(() => (data?.holdings ?? []).filter((h) => h.invested_value > 500).sort((a, b) => b.invested_value - a.invested_value), [data]);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const o = new ResizeObserver(([e]) => { const { width, height } = e.contentRect; if (width > 0 && height > 0) setDims({ w: Math.floor(width), h: Math.floor(height) }); });
    o.observe(el);
    return () => o.disconnect();
  }, [loading]);
  const onWheel = useCallback((e: WheelEvent) => {
    e.preventDefault();
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top, f = e.deltaY < 0 ? 1.18 : 1 / 1.18;
    setView((v) => { const s = Math.max(0.9, Math.min(8, v.scale * f)); return { scale: s, x: mx - (mx - v.x) * (s / v.scale), y: my - (my - v.y) * (s / v.scale) }; });
    setTip(null);
  }, []);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [onWheel, loading]);

  const GAP = 2;
  const cells = squarify(holdings, GAP, GAP, dims.w - 2 * GAP, dims.h - 2 * GAP);
  const invested = holdings.reduce((s, h) => s + h.invested_value, 0);
  const current = holdings.reduce((s, h) => s + h.current_value, 0);
  const withDay = holdings.filter((h) => h.today_pnl != null);
  const dayPnl = withDay.reduce((s, h) => s + (h.today_pnl ?? 0), 0);
  const dayBase = withDay.reduce((s, h) => s + h.current_value - (h.today_pnl ?? 0), 0);
  const zoomed = view.scale !== 1 || view.x !== 0 || view.y !== 0;
  const valueOf = (h: Holding) => (mode === "daily" ? h.day_change_pct : h.priced ? h.pnl_pct : null);

  return (
    <ThemedPage>
      <div className="flex items-start justify-between gap-4 flex-wrap">
        <PageHeader eyebrow="Portfolio" title="Holdings Heatmap" description="Block size = total invested · Colour = P&L % · Scroll to zoom · Drag to pan" />
        <div className="flex flex-col items-end gap-2.5 shrink-0">
          {!loading && !error && (
            <div className="flex gap-5 items-start">
              <Chip label="Invested" value={mask(fmtCurrency(invested))} />
              <Chip label="Current" value={mask(fmtCurrency(current))} />
              <div className="w-px self-stretch" style={{ background: BORDER }} />
              <Chip label="Overall P&L" value={mask(`${current - invested >= 0 ? "+" : ""}${fmtCurrency(current - invested)}`)} pct={invested ? ((current - invested) / invested) * 100 : 0} />
              {withDay.length > 0 && <Chip label="Today's P&L" value={mask(`${dayPnl >= 0 ? "+" : ""}${fmtCurrency(dayPnl)}`)} pct={dayBase ? (dayPnl / dayBase) * 100 : null} />}
            </div>
          )}
          <div className="flex items-center gap-2">
            {zoomed && <button onClick={() => setView({ scale: 1, x: 0, y: 0 })} className="px-3 py-1 rounded-md text-xs font-medium text-slate-400 bg-white/[0.06] border border-white/[0.12]">Reset ({Math.round(view.scale * 100)}%)</button>}
            <div className="flex gap-1 rounded-lg p-1 bg-white/[0.06]">
              {(["overall", "daily"] as const).map((m) => (
                <button key={m} onClick={() => setMode(m)} aria-pressed={mode === m} className="px-4 py-1 rounded-md text-[13px] font-semibold transition-all"
                        style={{ background: mode === m ? "#059669" : "transparent", color: mode === m ? "#fff" : "var(--pf-muted)" }}>{m === "daily" ? "Daily P&L" : "Overall P&L"}</button>
              ))}
            </div>
          </div>
        </div>
      </div>
      {loading && !data && <LoadingDot label="Loading holdings…" />}
      {error && <p className="text-sm" style={{ color: RED }}>Failed to load: {error}</p>}
      {data && (
        <>
          <div ref={box} className="relative w-full rounded-xl overflow-hidden" style={{ height: "calc(100vh - var(--header-h, 65px) - 210px)", minHeight: 480, background: "var(--pf-sidebar)", cursor: drag.current ? "grabbing" : zoomed ? "grab" : "default" }}>
            <svg width={dims.w} height={dims.h} className="block select-none" role="img" aria-label="Holdings heatmap"
                 onMouseDown={(e: ReactMouseEvent<SVGSVGElement>) => { if (e.button === 0) { drag.current = { sx: e.clientX, sy: e.clientY, px: view.x, py: view.y }; setTip(null); } }}
                 onMouseMove={(e) => { const d = drag.current; if (!d) return; const dx = e.clientX - d.sx, dy = e.clientY - d.sy; if (Math.abs(dx) > 2 || Math.abs(dy) > 2) { setView((v) => ({ ...v, x: d.px + dx, y: d.py + dy })); setTip(null); } }}
                 onMouseUp={() => { drag.current = null; }} onMouseLeave={() => { drag.current = null; }}>
              <g transform={`translate(${view.x},${view.y}) scale(${view.scale})`}>
                {cells.map((cell) => {
                  const h = cell.holding, p = valueOf(h);
                  const cw = Math.max(0, cell.w - GAP), ch = Math.max(0, cell.h - GAP), cx = cell.x + cw / 2, cy = cell.y + ch / 2;
                  const ecw = cw * view.scale, ech = ch * view.scale;
                  const sym = Math.min(15, Math.max(9, Math.floor(Math.min(ecw / Math.max(1, h.symbol.length * 0.65), ech / 2.5)))) / view.scale;
                  const pSize = Math.max(8, sym * view.scale - 2) / view.scale, lSize = Math.max(7, pSize * view.scale - 1) / view.scale;
                  const showSym = ecw > 28 && ech > 18, showPct = ecw > 46 && ech > 36 && p !== null, showLtp = ecw > 85 && ech > 58 && !!h.ltp;
                  const lines = [showSym, showPct, showLtp].filter(Boolean).length, lineH = sym + 3, top = cy - ((lines - 1) / 2) * lineH;
                  let n = 0;
                  return (
                    <g key={h.symbol} onMouseMove={(e) => { if (!drag.current) setTip({ cell, mx: e.clientX, my: e.clientY }); }} onMouseLeave={() => setTip(null)}>
                      <rect x={cell.x} y={cell.y} width={cw} height={ch} rx={3} fill={tileColor(p)} stroke="rgba(0,0,0,0.35)" strokeWidth={0.5 / view.scale} />
                      {showSym && <text x={cx} y={top + n++ * lineH} textAnchor="middle" dominantBaseline="central" fontSize={sym} fontWeight="700" fill="rgba(255,255,255,0.92)">{h.symbol.length > 9 ? `${h.symbol.slice(0, 8)}…` : h.symbol}</text>}
                      {showPct && <text x={cx} y={top + n++ * lineH} textAnchor="middle" dominantBaseline="central" fontSize={pSize} fontWeight="500" fill="rgba(255,255,255,0.75)">{pctText(p)}</text>}
                      {showLtp && <text x={cx} y={top + n++ * lineH} textAnchor="middle" dominantBaseline="central" fontSize={lSize} fill="rgba(255,255,255,0.48)">{mask(fmtCurrency(h.ltp ?? 0))}</text>}
                    </g>
                  );
                })}
              </g>
            </svg>
            {!zoomed && <div className="absolute bottom-2.5 right-3 text-[11px] pointer-events-none" style={{ color: "var(--pf-muted)", opacity: 0.6 }}>Scroll to zoom · Drag to pan</div>}
            {tip && (() => {
              const h = tip.cell.holding;
              return (
                <div className="fixed pointer-events-none z-[9999] rounded-lg px-3.5 py-2.5 text-xs min-w-[195px]"
                     style={{ left: Math.min(tip.mx + 14, window.innerWidth - 215), top: Math.max(8, tip.my - 90), background: "var(--pf-raised)", border: "1px solid var(--pf-border-strong)", boxShadow: "var(--pf-shadow)", color: "var(--pf-text)" }}>
                  <div className="font-bold text-sm mb-2">{h.symbol}<span className="font-normal text-[11px] ml-2 text-slate-500">{h.sector}</span></div>
                  <div className="grid grid-cols-[auto_1fr] gap-x-3.5 gap-y-1 leading-relaxed">
                    <span className="text-slate-500">Invested</span><span>{mask(fmtCurrency(h.invested_value))}</span>
                    <span className="text-slate-500">Current</span><span>{mask(fmtCurrency(h.current_value))}</span>
                    <span className="text-slate-500">Overall P&amp;L</span><span style={{ color: h.total_pnl >= 0 ? GREEN : RED }}>{mask(fmtCurrency(h.total_pnl))} ({pctText(h.pnl_pct)})</span>
                    {h.day_change_pct !== null && <><span className="text-slate-500">Today</span><span style={{ color: h.day_change_pct >= 0 ? GREEN : RED }}>{pctText(h.day_change_pct)}</span></>}
                    {h.ltp ? <><span className="text-slate-500">LTP</span><span>{mask(fmtCurrency(h.ltp))}</span></> : null}
                    <span className="text-slate-500">Qty</span><span>{h.quantity.toLocaleString("en-IN")}</span>
                  </div>
                </div>
              );
            })()}
          </div>
          <div className="flex items-center flex-wrap gap-x-3.5 gap-y-1.5 mt-1 text-[11px] text-slate-500">
            <span className="font-semibold">P&amp;L%</span>
            {LEGEND.map((l) => <span key={l.label} className="flex items-center gap-1.5"><span className="w-[11px] h-[11px] rounded-sm shrink-0" style={{ background: l.color, border: "1px solid var(--pf-border)" }} />{l.label}</span>)}
            <span className="ml-auto">{cells.length} holdings · block size ∝ invested</span>
          </div>
        </>
      )}
    </ThemedPage>
  );
}
