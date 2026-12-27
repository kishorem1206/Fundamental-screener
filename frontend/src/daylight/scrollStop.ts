// A strip that scrolls inside itself must be reachable without a mouse: once it is wider or taller than its room it becomes a Tab stop,
// so the arrow keys move it (Trading redesign, 27 Dec 2026). Used as a ref: <div ref={scrollStop}>. Outside Trading it does nothing.
const seen = new WeakSet<HTMLElement>();
const inTrading = () => document.documentElement.dataset.side === "trading";

export function scrollStop(el: HTMLElement | null) {
  if (!el || seen.has(el) || typeof ResizeObserver === "undefined") return;
  seen.add(el);
  const check = () => {
    const moves = /auto|scroll/.test(`${getComputedStyle(el).overflowX} ${getComputedStyle(el).overflowY}`) && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1);
    if (inTrading() && moves && !el.querySelector("a[href], button, input, select, [tabindex]")) el.tabIndex = 0;
    else el.removeAttribute("tabindex");
  };
  const ro = new ResizeObserver(check);
  ro.observe(el);
  for (const c of el.children) ro.observe(c);
}

/** The arrow keys, Home and End move between the tabs of a row, as they do in any desktop app; Enter or Space opens the one in focus. */
export function tabKeys(e: KeyboardEvent) {
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key) || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  const tab = e.target instanceof Element ? e.target.closest<HTMLElement>("[role=tab]") : null, row = tab?.closest("[role=tablist]");
  if (!tab || !row) return;
  const all = [...row.querySelectorAll<HTMLElement>("[role=tab]:not(:disabled)")], at = all.indexOf(tab);
  const next = e.key === "Home" ? 0 : e.key === "End" ? all.length - 1 : (at + (e.key === "ArrowRight" ? 1 : -1) + all.length) % all.length;
  e.preventDefault(); e.stopPropagation();               // the chart must not move its candles for the same key
  all[next]?.focus();
}

/** The button at the end of the tabs row says how wide it is, so the row stops before it whatever its label: <button ref={endWidth}>. */
export function endWidth(el: HTMLElement | null) {
  if (!el?.parentElement || seen.has(el) || typeof ResizeObserver === "undefined") return;
  seen.add(el);
  const tell = () => { if (el.offsetWidth) el.parentElement?.style.setProperty("--end-w", `${el.offsetWidth + 10}px`); };
  tell(); new ResizeObserver(tell).observe(el);
}
