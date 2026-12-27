// E6: how past Elliott readings went (backend app/technical/elliott/backtest.py, weekly). Shown as it is and never used
// to set a rule: held is the reference level reached before the failure level, set against what a coin-flip walk gives
// over the same two distances. Survivorship and overlapping readings are stated with it.
import { useState } from "react";
import { scrollStop } from "../../../daylight/scrollStop";
import type { EwBaseline, EwBaselineRow } from "../elliottApi";

export const PAST_SETUP: Record<string, string> = { W2: "Wave 2 at its zone", W4: "Wave 4 at its zone", W3: "Early wave 3", C: "Wave C at its zone" };
const HELD: Record<string, string> = { W2: "passed the end of wave 1", W4: "passed the end of wave 3", W3: "reached 161.8% of wave 1", C: "retraced 38.2% of B→C" };
const GROUPS = [{ id: "all", label: "All stocks" }, { id: "nifty500", label: "Nifty 500 today" }, { id: "zone:1", label: "Zone: 1 relationship" },
  { id: "zone:2", label: "Zone: 2" }, { id: "zone:3+", label: "Zone: 3 or more" }];
const pc = (v: number | null | undefined) => (v == null ? "—" : `${v.toFixed(1)}%`);

/** One line for a stock's detail: how this setup went on this timeframe, all stocks, the count's direction. */
export function pastLine(b: EwBaseline | null, tf: string, setup: string | null | undefined, state: string | null | undefined, direction: string | null | undefined): string | null {
  if (!b?.available || !setup) return null;
  const key = setup === "W3" && (state === "FORMING" || state === "APPROACHING") ? "W3" : ["W2", "W4"].includes(setup) && state === "TESTING" ? setup
    : setup === "C" && (state === "TESTING" || state === "NEAR_PROJECTION") ? "C" : null;
  const r = key && b.rows.find((x) => x.timeframe === tf && x.setup === key && x.direction === direction && x.grp === "all");
  if (!r || !key) return null;
  return `Past ${tf} readings like this (${PAST_SETUP[key].toLowerCase()}, ${direction}): ${r.readings.toLocaleString("en-IN")} seen; ${pc(r.held_pct)} of those resolved ${HELD[key]} first, `
    + `against ${pc(r.chance_pct)} for a coin-flip walk over the same distances. Not used to set any rule.`;
}

export function ElliottHistory({ data }: { data: EwBaseline | null }) {
  const [grp, setGrp] = useState("all");
  const [tf, setTf] = useState<"1D" | "1W">("1D");
  if (!data) return null;
  const rows = data.rows.filter((r) => r.grp === grp && r.timeframe === tf);
  const order = (r: EwBaselineRow) => ["W2", "W3", "W4", "C"].indexOf(r.setup) * 2 + (r.direction === "up" ? 0 : 1);
  return (
    <section className="dl-tbl" aria-label="Exploratory history · earlier wave setups">
      <div className="head">
        <div style={{ minWidth: 0, flex: "1 1 260px" }}>
          <div className="ttl">Exploratory history · earlier wave setups</div>
          <div className="dl-note">{data.available ? `Replayed weekly${data.computed_at ? `, last on ${data.computed_at.slice(0, 10)}` : ""}; horizon ${data.horizon?.["1D"] ?? 60} daily or ${data.horizon?.["1W"] ?? 13} weekly candles. Not used to set any rule.`
            : "Not run yet: the weekly job fills this once the table exists."}</div>
        </div>
        <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>
          <div className="dl-tfseg" role="group" aria-label="History timeframe">
            {(["1D", "1W"] as const).map((t) => <button key={t} aria-pressed={tf === t} onClick={() => setTf(t)}>{t}</button>)}
          </div>
          <select value={grp} onChange={(e) => setGrp(e.target.value)} aria-label="History group" className="dl-field" style={{ width: 190 }}>
            {GROUPS.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
          </select>
        </div>
      </div>
      {data.available && <div ref={scrollStop} style={{ overflowX: "auto" }}>
        <table>
          <thead><tr><th>Reading</th><th>Count</th><th className="dl-r">Seen</th><th className="dl-r">Held</th><th className="dl-r">Failed</th><th className="dl-r">Open</th>
            <th className="dl-r" title="held, of the readings that resolved within the horizon">Held %</th><th className="dl-r" title="what a coin-flip walk gives over the same two distances">Chance %</th>
            <th className="dl-r" title="candles until the first level was reached">Median candles</th><th>Held means</th><th>Dates</th></tr></thead>
          <tbody>{rows.sort((a, b) => order(a) - order(b)).map((r) => (
            <tr key={`${r.setup}${r.direction}`}>
              <td style={{ fontWeight: 600 }}>{PAST_SETUP[r.setup]}</td>
              <td><span style={{ color: r.direction === "up" ? "var(--up-t)" : "var(--dn-t)" }}>{r.direction === "up" ? "↑ rising" : "↓ falling"}</span></td>
              <td className="dl-r">{r.readings.toLocaleString("en-IN")}</td><td className="dl-r">{r.held.toLocaleString("en-IN")}</td>
              <td className="dl-r">{r.failed.toLocaleString("en-IN")}</td><td className="dl-r">{r.unresolved.toLocaleString("en-IN")}</td>
              <td className="dl-r" style={{ fontWeight: 600 }}>{pc(r.held_pct)}</td><td className="dl-r mut">{pc(r.chance_pct)}</td>
              <td className="dl-r">{r.median_bars ?? "—"}</td><td className="mut">{HELD[r.setup]}</td>
              <td className="mut" style={{ whiteSpace: "nowrap" }}>{r.first_date?.slice(0, 7)} – {r.last_date?.slice(0, 7)}</td>
            </tr>))}
            {rows.length === 0 && <tr><td colSpan={11} className="mut" style={{ textAlign: "center", height: 60 }}>No readings in this group.</td></tr>}
          </tbody>
        </table>
      </div>}
      <div className="foot"><span>{data.note}</span></div>
    </section>
  );
}

