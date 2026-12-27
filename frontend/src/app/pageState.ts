// Coming back to a page as it was left (Trading redesign, 27 Dec 2026). A page's choices, its scroll and the stock it had open are
// kept in memory while the app is open, so a stock opened from a list, and the browser's Back button, return to the same row.
// A reload still starts from the address bar alone, as before (urlState.ts).
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type Dispatch, type KeyboardEvent, type SetStateAction } from "react";

const kept = new Map<string, unknown>();
type Place = { row: string | null; top: number; left: number; from?: Element | null };
const places = new Map<string, Place>();
let arrived: "new" | "back" = "new";                       // how the page in view was reached

/** Another view of the app is opened by the person: Back returns here. `params` are the new view's; null removes one. */
export function pushView(params: Record<string, string | null | undefined>) {
  const q = new URLSearchParams(window.location.search);
  for (const [k, v] of Object.entries(params)) { if (v == null || v === "") q.delete(k); else q.set(k, v); }
  arrived = "new";
  window.history.pushState({}, "", `${window.location.pathname}?${q}`);
}
/** Runs when the person goes back or forward. */
export function onReturn(f: () => void) {
  const pop = () => { arrived = "back"; f(); };
  window.addEventListener("popstate", pop);
  return () => window.removeEventListener("popstate", pop);
}

/** useState whose value is still there when the page is opened again. */
export function useKept<T>(key: string, initial: T | (() => T)): [T, Dispatch<SetStateAction<T>>] {
  const [value, set] = useState<T>(() => (kept.has(key) ? (kept.get(key) as T) : typeof initial === "function" ? (initial as () => T)() : initial));
  useEffect(() => { kept.set(key, value); }, [key, value]);
  return [value, set];
}

const main = () => document.querySelector<HTMLElement>(".dl-main");
const rowOf = (id: string) => document.querySelector<HTMLElement>(`.dl-main [data-row="${CSS.escape(id)}"]`);
function mark(id: string) {
  document.querySelectorAll("[data-last]").forEach((e) => e.removeAttribute("data-last"));
  rowOf(id)?.setAttribute("data-last", "");
}
/** Puts the list back where it was: its scroll, the row that was opened, and the keyboard on that row. */
function putBack(key: string, tries = 40) {
  const p = places.get(key), m = main();
  if (!p || !m) return;
  const row = p.row ? rowOf(p.row) : null;
  if (p.row && !row && tries > 0) { window.setTimeout(() => putBack(key, tries - 1), 80); return; }      // the list is still being read
  if (!p.row) { if (p.from instanceof HTMLElement && p.from.isConnected) p.from.focus({ preventScroll: true }); return; }      // a view over a view: the button that opened it
  m.scrollTop = p.top;
  const wide = row?.closest<HTMLElement>("[data-sideways]");
  if (wide) wide.scrollLeft = p.left;
  if (row) { mark(p.row!); row.focus({ preventScroll: true }); const r = row.getBoundingClientRect(), b = m.getBoundingClientRect(); if (r.top < b.top + 40 || r.bottom > b.bottom) row.scrollIntoView({ block: "center" }); }
}

/** The stock (or index) a page has open over its list. Opening it adds a step for Back, closing it returns to the same row.
 *  `id` names its row (see rowProps); `initial` is one opened by another page. */
export function useDetail<T>(key: string, id: (v: T) => string, initial: T | null = null): [T | null, (v: T | null) => void] {
  const here = () => { const d = (window.history.state as { detail?: string } | null)?.detail; return d === key || !!d?.startsWith(`${key}.`); };      // "opp.deeper" lies over "opp"
  const [value, set] = useState<T | null>(() => initial ?? (here() ? ((kept.get(key) as T | undefined) ?? null) : null));
  const now = useRef(value); now.current = value;
  const name = useRef(id); name.current = id;
  const open = useCallback((v: T | null) => {
    if (v && !now.current) {
      const row = name.current(v), m = main();
      places.set(key, { row, top: m?.scrollTop ?? 0, left: rowOf(row)?.closest<HTMLElement>("[data-sideways]")?.scrollLeft ?? 0, from: document.activeElement });
      window.history.pushState({ detail: key }, "", window.location.href);
    }
    if (v) kept.set(key, v);
    set(v);
    if (!v && now.current && here()) window.history.back();
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const pop = () => set(here() ? ((kept.get(key) as T | undefined) ?? null) : null);
    window.addEventListener("popstate", pop);
    return () => window.removeEventListener("popstate", pop);
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  const was = useRef(false);
  useLayoutEffect(() => {
    if (was.current && !value) putBack(key);
    was.current = !!value;
  }, [key, value]);
  return [value, open];
}

/** Keeps the page's scroll for the way back from another page (a chart opened from a row). `ready`: the list is on the page. */
export function useKeepScroll(key: string, ready: boolean) {
  const done = useRef(false);
  useEffect(() => {
    const m = main();
    if (!m || !ready) return;
    if (!done.current) { done.current = true; const top = kept.get(`${key}:scroll`); if (arrived === "back" && typeof top === "number") m.scrollTop = top; }
    const keep = () => { kept.set(`${key}:scroll`, m.scrollTop); };
    m.addEventListener("scroll", keep, { passive: true });
    return () => m.removeEventListener("scroll", keep);
  }, [key, ready]);
}

/** A table row or card that opens something: mouse, Enter or Space, and a name the way back can find. */
export const rowProps = (id: string, open: () => void) => ({
  "data-row": id, tabIndex: 0, onClick: open,
  onKeyDown: (e: KeyboardEvent<HTMLElement>) => { if (e.target === e.currentTarget && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); open(); } },
});

/** Runs `f` when one of `deps` changes, and not when the page is opened again with what it had. */
export function useChanged(f: () => void, deps: unknown[]) {
  const was = useRef(deps), run = useRef(f); run.current = f;
  useEffect(() => {
    const before = was.current; was.current = deps;
    if (deps.some((d, i) => d !== before[i])) run.current();
  }, deps);     // eslint-disable-line react-hooks/exhaustive-deps
}
