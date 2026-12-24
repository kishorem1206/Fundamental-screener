// The three sides of the app (user, 23 Dec 2026): Investing, Trading and F&O, picked at the top middle of every page. Each side
// has its own left menu and remembers the page it was left on. Portfolio, AI and Assumptions belong to both Investing and
// Trading, so opening one keeps the side it was opened from.
import { createContext, useContext } from "react";
import type { Section } from "../app/TopBar";

export type Side = "investing" | "trading" | "fno";
export const SIDES: { id: Side; label: string; title: string; first: Section }[] = [
  { id: "investing", label: "Investing", title: "Companies: scores, full analysis and long-term screens", first: "explore" },
  { id: "trading", label: "Trading", title: "Charts, technical screens and the day's market", first: "opportunities" },
  { id: "fno", label: "F&O", title: "Futures and options: chains, strategies and open interest", first: "fno" },
];

const OWN: Partial<Record<Section, Side>> = {
  combined: "investing", explore: "investing", quick: "investing", canslim: "investing", macro: "investing",
  opportunities: "trading", technical: "trading", setups: "trading", stages: "trading", trendlines: "trading", daily: "trading", market: "trading", fno: "fno",
};
/** The side a page is on; a shared page stays on the side already open. */
export const sideOf = (section: Section, current: Side): Side => OWN[section] ?? (current === "fno" ? "investing" : current);

/** What each side was left on. Kept in the browser, so it survives a reload. */
export type Left = { section: Section; analysis?: string | null };
const KEY = "app-sides";
type Kept = { side?: Side; left?: Partial<Record<Side, Left>> };
export function readSides(): Kept {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "{}") as Kept; } catch { return {}; }
}
export function keepSides(k: Kept) {
  try { localStorage.setItem(KEY, JSON.stringify(k)); } catch { /* private window: lasts until the page closes */ }
}

type Ctx = { side: Side; pick: (s: Side) => void; sides: Side[] };
const SideCtx = createContext<Ctx>({ side: "investing", pick: () => undefined, sides: [] });
export const SideProvider = SideCtx.Provider;
export const useSide = () => useContext(SideCtx);

export function WorkspaceSwitch() {
  const { side, pick, sides } = useSide();
  return (
    <div className="dl-pill dl-sides" role="group" aria-label="Side of the app">
      {SIDES.filter((s) => sides.includes(s.id)).map((s) => (
        <button key={s.id} aria-pressed={s.id === side} title={s.title} onClick={() => { if (s.id !== side) pick(s.id); }}>{s.label}</button>
      ))}
    </div>
  );
}
