// R9: the Plan panel's arithmetic and checks, kept pure so they can be tested. A plan to follow, not advice; nothing
// here places, changes or cancels an order.

export interface PlanInput { dir: 1 | -1; capital: number | null; riskPct: number | null; lot: number; entry: number | null; stop: number | null; target: number | null }
export interface PlanNumbers {
  perShare: number | null;     // risk per share: |entry − stop|
  riskAmount: number | null;   // capital × risk %
  qty: number;                 // whole lots: floor(risk amount ÷ risk per share ÷ lot) × lot
  value: number | null;        // qty × entry
  atRisk: number | null;       // qty × risk per share
  share: number | null;        // value ÷ capital
  rr: number | null;           // (target − entry) ÷ (entry − stop), in the plan's direction
  stopPct: number | null;      // the stop's distance from the entry, % of entry
  wrongSide: boolean;          // the stop on the wrong side of the entry for the direction
}

export function planNumbers(p: PlanInput): PlanNumbers {
  const ok = (x: number | null): x is number => x != null && Number.isFinite(x) && x > 0;
  const wrongSide = ok(p.entry) && ok(p.stop) && (p.dir > 0 ? p.stop >= p.entry : p.stop <= p.entry);
  const perShare = ok(p.entry) && ok(p.stop) && !wrongSide ? Math.abs(p.entry - p.stop) : null;
  const riskAmount = ok(p.capital) && ok(p.riskPct) ? (p.capital * p.riskPct) / 100 : null;
  const lot = p.lot > 0 ? p.lot : 1;
  const qty = perShare && riskAmount ? Math.floor(riskAmount / perShare / lot + 1e-9) * lot : 0;
  const value = ok(p.entry) ? qty * p.entry : null;
  const rr = perShare && ok(p.target) && ok(p.entry) ? ((p.target - p.entry) * p.dir) / perShare : null;
  return { perShare, riskAmount, qty, value, atRisk: perShare != null ? qty * perShare : null,
           share: value != null && ok(p.capital) ? value / p.capital : null, rr,
           stopPct: perShare != null && ok(p.entry) ? (perShare / p.entry) * 100 : null, wrongSide };
}

export type CheckState = "ok" | "warn" | "fail" | "info";
export interface Check { key: string; state: CheckState; text: string }
export interface PlanFacts { stage: { stage: number | null } | null; next_results: { date: string; days: number } | null }

/** Before you save: plain checks on the plan's own numbers and two facts from the app (Stage, results date). */
export function planChecks(p: PlanInput, n: PlanNumbers, f: PlanFacts | null): Check[] {
  const out: Check[] = [];
  if (n.wrongSide) out.push({ key: "side", state: "fail", text: `The stop is ${p.dir > 0 ? "above" : "below"} the entry: for a ${p.dir > 0 ? "long" : "short"} plan it goes ${p.dir > 0 ? "below" : "above"}` });
  else if (n.stopPct != null) out.push({ key: "stop", state: n.stopPct > 12 ? "warn" : n.stopPct < 0.5 ? "warn" : "ok",
    text: `Stop is ${n.stopPct.toFixed(1)}% ${p.dir > 0 ? "below" : "above"} the entry${n.stopPct > 12 ? ": a wide stop, so few shares fit" : n.stopPct < 0.5 ? ": a very tight stop, inside a normal day's noise" : ""}` });
  out.push(n.riskAmount != null ? { key: "risk", state: "ok", text: `Risking ₹${n.riskAmount.toLocaleString("en-IN", { maximumFractionDigits: 0 })} (${p.riskPct}% of capital)` }
    : { key: "risk", state: "fail", text: "Set your capital and how much you risk" });
  if (n.perShare != null && n.riskAmount != null) {
    out.push(n.qty > 0 ? { key: "fits", state: "ok", text: `${n.qty.toLocaleString("en-IN")} shares fit this risk and stop` }
      : { key: "fits", state: "fail", text: "Not even one share (or lot) fits this risk and stop" });
  }
  if (n.share != null && n.qty > 0) {
    out.push(n.share > 1 ? { key: "share", state: "fail", text: `The position (${(n.share * 100).toFixed(0)}% of capital) is larger than your capital` }
      : { key: "share", state: n.share > 0.25 ? "warn" : "ok", text: `The position is ${(n.share * 100).toFixed(0)}% of your capital${n.share > 0.25 ? ": a large share in one stock" : ""}` });
  }
  const st = f?.stage?.stage ?? null;
  if (st != null) {
    const against = p.dir > 0 ? st === 4 : st === 2;
    const withIt = p.dir > 0 ? st === 2 : st === 4;
    out.push({ key: "stage", state: against ? "warn" : "info",
      text: against ? `The chart argues against a ${p.dir > 0 ? "long" : "short"}: Stage ${st} (${st === 4 ? "declining" : "advancing"})`
        : withIt ? `The chart agrees with the direction: Stage ${st}` : `Stage ${st}: the chart takes no side` });
  }
  const r = f?.next_results;
  out.push(r && r.days <= 21 ? { key: "results", state: "warn", text: `Results on ${r.date} (in ${r.days} day${r.days === 1 ? "" : "s"}): prices can gap past a stop` }
    : { key: "results", state: "ok", text: "No results date in the next three weeks" });
  return out;
}
