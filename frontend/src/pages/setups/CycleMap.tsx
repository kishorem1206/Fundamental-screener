// Kell's cycle of price action: how many stocks stand at each of its points now. Each point is a button that shows its stocks.
// The small curve is our own drawing: a rise, a top, a fall and a low, with a dot where that point lies.
import type { CyclePoint, Phase } from "./setupsApi";

const W = 64, H = 26;
const height = (u: number) => H / 2 + Math.cos(u * 2 * Math.PI) * (H / 2 - 4);          // 0 and 1 are the low, 0.5 is the top
const CURVE = Array.from({ length: 41 }, (_, i) => `${i ? "L" : "M"}${(3 + (i / 40) * (W - 6)).toFixed(1)} ${height(i / 40).toFixed(1)}`).join("");

/** Where each point lies on the curve, what it is called on a chart, and what it means. */
export const PHASE_INFO: Record<Phase, { at: number; up: boolean; short: string; hint: string }> = {
  reversal: { at: 0, up: false, short: "Reversal", hint: "Far below its average, at its lowest price of a month. A turn may follow, but nothing has turned yet" },
  pop: { at: 0.14, up: true, short: "Pop", hint: "Just closed back above both its 10- and 20-day averages" },
  crossback: { at: 0.22, up: true, short: "Crossback", hint: "The first pullback to those averages since the rise began" },
  up: { at: 0.29, up: true, short: "", hint: "On the way up, between two points of the cycle" },
  base: { at: 0.37, up: true, short: "Base", hint: "Two weeks or more sideways in a rise, or just broken out of that" },
  exhaustion: { at: 0.5, up: true, short: "Exhaustion", hint: "Far above its average, at its highest price of a month. The method reads that as late in a rise" },
  drop: { at: 0.64, up: false, short: "Drop", hint: "Just fell below both averages" },
  crossback_down: { at: 0.72, up: false, short: "Crossback ↓", hint: "The first return to the averages from below" },
  down: { at: 0.79, up: false, short: "", hint: "On the way down, between two points of the cycle" },
  base_down: { at: 0.87, up: false, short: "Base ↓", hint: "Two weeks or more sideways in a fall, or just fallen out of that" },
};

export function CycleMap({ cycle, picked, onPick }: { cycle: CyclePoint[]; picked: Phase | ""; onPick: (p: Phase | "") => void }) {
  const total = cycle.reduce((n, c) => n + c.stocks, 0);
  return (
    <section className="dl-card" aria-label="Where every stock is in the cycle">
      <div className="t" style={{ marginBottom: 2 }}>Where every stock is in the cycle</div>
      <div className="dl-note" style={{ marginBottom: 12 }}>{total.toLocaleString("en-IN")} stocks at the last close, leaders in brackets. Pick a point to see its stocks.</div>
      {[true, false].map((up) => (
        <div key={String(up)} style={{ marginTop: up ? 2 : 10 }}>
          <div className="dl-label" style={{ marginTop: 0 }}>{up ? "On the way up" : "On the way down"}</div>
          <div style={{ display: "grid", gap: 8, gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))" }}>
            {cycle.filter((c) => PHASE_INFO[c.phase].up === up).sort((a, b) => (PHASE_INFO[a.phase].at || 1) - (PHASE_INFO[b.phase].at || 1)).map((c) => { const p = PHASE_INFO[c.phase], on = picked === c.phase; return (
              <button key={c.phase} className="dl-toggle" aria-pressed={on} title={p.hint} onClick={() => onPick(on ? "" : c.phase)}
                      style={{ display: "grid", gap: 4, justifyItems: "start", textAlign: "left", padding: "8px 12px", height: "auto", borderRadius: 14 }}>
                <svg width={W} height={H} aria-hidden="true"><path d={CURVE} fill="none" stroke="currentColor" opacity={0.35} strokeWidth={1.4} /><circle cx={3 + p.at * (W - 6)} cy={height(p.at)} r={3.6} fill="currentColor" /></svg>
                <span style={{ fontSize: 12, whiteSpace: "normal" }}>{c.name}</span>
                <span style={{ fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>{c.stocks.toLocaleString("en-IN")} <span style={{ fontWeight: 400, opacity: 0.75 }}>({c.leaders.toLocaleString("en-IN")})</span></span>
              </button>); })}
          </div>
        </div>))}
    </section>);
}
