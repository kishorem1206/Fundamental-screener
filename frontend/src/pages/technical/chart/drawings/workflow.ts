// What a person does with drawings beyond placing them, as pure functions (tests/drawings/workflow.test.ts): the look a
// tool remembers and its saved templates, clones and copies, names and groups, stacking order, and which intervals a
// drawing shows on. A drawing keeps all of it in its `style` JSON; an absent key means what it always meant.
import { parseTf } from "../chartApi";
import type { Mapper, Pt } from "./geometry";
import { FREEHAND } from "./stroke";
import type { Drawing } from "./tools";

// ── look: what a template and "remember the last style" carry ────────────────────────────────────────────────────
export type Look = Record<string, unknown>;
/** Belongs to one drawing, not to the look of a tool. */
const OWN = new Set(["hidden", "z", "name", "groupId", "groupName", "vis", "closed", "bars"]);
const styleOf = (d: Drawing) => d.style as unknown as Look;
export const lookOf = (d: Drawing): Look => Object.fromEntries(Object.entries(d.style).filter(([k, v]) => !OWN.has(k) && v !== undefined));
/** The drawing with another look: its own keys stay, everything else is the look's. */
export function withLook(d: Drawing, look: Look): Drawing {
  const own = Object.fromEntries(Object.entries(d.style).filter(([k]) => OWN.has(k)));
  return { ...d, style: { ...look, ...own } as Drawing["style"] };
}

/** Per user, on the server (chart settings, section "drawing"). */
export interface DrawStore { templates: Record<string, Record<string, Look>>; last: Record<string, Look>; favorites: string[]; favBar: boolean }
export const EMPTY_STORE: DrawStore = { templates: {}, last: {}, favorites: [], favBar: true };
export const readStore = (x: unknown): DrawStore => ({ ...EMPTY_STORE, ...(x && typeof x === "object" ? (x as Partial<DrawStore>) : {}) });
export const setLast = (s: DrawStore, kind: string, look: Look | null): DrawStore => {
  const last = { ...s.last };
  if (look) last[kind] = look; else delete last[kind];
  return { ...s, last };
};
export const saveTemplate = (s: DrawStore, kind: string, name: string, look: Look): DrawStore =>
  ({ ...s, templates: { ...s.templates, [kind]: { ...s.templates[kind], [name]: look } } });
export function dropTemplate(s: DrawStore, kind: string, name: string): DrawStore {
  const own = { ...s.templates[kind] }; delete own[name];
  const templates = { ...s.templates, [kind]: own };
  if (!Object.keys(own).length) delete templates[kind];
  return { ...s, templates };
}
export const toggleFavorite = (s: DrawStore, kind: string): DrawStore =>
  ({ ...s, favorites: s.favorites.includes(kind) ? s.favorites.filter((k) => k !== kind) : [...s.favorites, kind] });

// ── copies ───────────────────────────────────────────────────────────────────────────────────────────────────────
/** The same drawing as a new one, moved by pixels so it does not hide the first; outside any group. */
export function copyOf(d: Drawing, id: string, stockId: string, m: Mapper | null, dx = 20, dy = 20): Drawing {
  const move = (p: Pt): Pt => {
    const x = m?.toX(p.t), y = m?.toY(p.p);
    if (!m || x == null || y == null) return { ...p };
    return { t: (FREEHAND.has(d.kind) ? m.fromXFine(x + dx) : m.fromX(x + dx)) ?? p.t, p: m.fromY(y + dy) ?? p.p };
  };
  const { groupId: _g, groupName: _n, z: _z, hidden: _h, ...style } = styleOf(d);
  void _g; void _n; void _z; void _h;
  return { ...d, id, stock_id: stockId, points: isPinned(d.kind) ? d.points.map((p) => ({ t: Math.min(0.95, p.t + 0.02), p: Math.min(0.95, p.p + 0.03) })) : d.points.map(move),
           style: style as unknown as Drawing["style"], locked: false, version: 0 };
}

/** Text fixed to the window: its point is a fraction of the pane (0–1 across, 0–1 down), not a time and price. */
export const isPinned = (kind: string) => kind === "anchored_text" || kind === "anchored_note";

// ── names and groups ─────────────────────────────────────────────────────────────────────────────────────────────
export const nameOf = (d: Drawing) => styleOf(d).name as string | undefined;
export const groupOf = (d: Drawing) => styleOf(d).groupId as string | undefined;
export const groupNameOf = (d: Drawing) => (styleOf(d).groupName as string | undefined) ?? "Group";
export const patchStyle = (d: Drawing, p: Look): Drawing => {
  const style = { ...d.style, ...p } as Look;
  for (const k of Object.keys(p)) if (p[k] === undefined) delete style[k];
  return { ...d, style: style as unknown as Drawing["style"] };
};

// ── stacking order (painted from low z to high) ──────────────────────────────────────────────────────────────────
export type Order = "front" | "forward" | "backward" | "back";
const zOf = (d: Drawing) => d.style.z ?? 0;
/** Bottom to top, as painted: by z, ties in list order. */
export const stacked = (all: Drawing[]) => all.map((d, i) => ({ d, i })).sort((a, b) => zOf(a.d) - zOf(b.d) || a.i - b.i).map((x) => x.d);

/** The z values to write so that `id` moves one step or to an end. Drawings with equal z are first told apart. */
export function restack(all: Drawing[], id: string, where: Order): Record<string, number> {
  const order = stacked(all).map((d) => d.id), at = order.indexOf(id);
  if (at < 0) return {};
  const to = where === "front" ? order.length - 1 : where === "back" ? 0 : Math.max(0, Math.min(order.length - 1, at + (where === "forward" ? 1 : -1)));
  if (to === at) return {};
  order.splice(at, 1); order.splice(to, 0, id);
  return zFor(all, order);
}
/** The fewest z changes that paint the drawings in `order` (ids, bottom to top). */
export function zFor(all: Drawing[], order: string[]): Record<string, number> {
  const z = new Map(all.map((d) => [d.id, zOf(d)])), out: Record<string, number> = {};
  // keep the longest run already strictly rising; the rest get values between their neighbours
  const best = order.map((id, i) => { let len = 1, from = -1; return { id, i, len, from }; });
  for (let i = 0; i < order.length; i++) for (let j = 0; j < i; j++) if (z.get(order[j])! < z.get(order[i])! && best[j].len + 1 > best[i].len) { best[i].len = best[j].len + 1; best[i].from = j; }
  const keep = new Set<number>();
  for (let i = best.reduce((a, b, k) => (b.len > best[a].len ? k : a), 0); i >= 0 && order.length; i = best[i].from) keep.add(i);
  for (let i = 0; i < order.length; i++) {
    if (keep.has(i)) continue;
    const lo = i ? z.get(order[i - 1])! : null;
    let k = i + 1; while (k < order.length && !keep.has(k)) k++;
    const hi = k < order.length ? z.get(order[k])! : null;
    const v = lo === null && hi === null ? 0 : lo === null ? hi! - 1 : hi === null ? lo + 1 : lo + (hi - lo) / (k - i + 1);
    z.set(order[i], v); out[order[i]] = v;
  }
  return out;
}

// ── visibility by interval ───────────────────────────────────────────────────────────────────────────────────────
export type VisUnit = "minutes" | "hours" | "days" | "weeks" | "months";
export interface VisRule { on: boolean; from: number; to: number }
export type Vis = Partial<Record<VisUnit, VisRule>>;
/** The app's shortest interval is five minutes. */
export const VIS_UNITS: [VisUnit, string, number, number][] = [["minutes", "Minutes", 5, 59], ["hours", "Hours", 1, 24], ["days", "Days", 1, 366], ["weeks", "Weeks", 1, 52], ["months", "Months", 1, 12]];
export const visRule = (v: Vis | undefined, u: VisUnit): VisRule => {
  const [, , from, to] = VIS_UNITS.find(([k]) => k === u)!;
  return v?.[u] ?? { on: true, from, to };
};
export function unitOf(tf: string): { unit: VisUnit; n: number } | null {
  const p = parseTf(tf);
  if (!p) return null;
  if (p.kind === "min") return p.n >= 60 ? { unit: "hours", n: Math.floor(p.n / 60) } : { unit: "minutes", n: p.n };
  return { unit: p.kind === "day" ? "days" : p.kind === "week" ? "weeks" : "months", n: p.n };
}
export function visibleOn(d: Drawing, tf: string): boolean {
  const v = styleOf(d).vis as Vis | undefined, u = v && unitOf(tf);
  if (!v || !u) return true;
  const r = visRule(v, u.unit);
  return r.on && u.n >= r.from && u.n <= r.to;
}
/** Shown on some intervals only (the object tree marks these). */
export const limited = (d: Drawing) => d.tf_scope !== "all" || VIS_UNITS.some(([u, , lo, hi]) => { const r = visRule(styleOf(d).vis as Vis | undefined, u); return !r.on || r.from > lo || r.to < hi; });
