// The holder of a wide table (Trading redesign, 27 Dec 2026). The page itself scrolls up and down; only the table moves sideways. The
// column names stay at the top of the page's scrolling part (a sideways scroller would otherwise carry them away), the stock's column
// stays at the left, and the edge says when more columns are waiting. Where the table fits, nothing here shows.
import { useEffect, useRef, useState, type ReactNode } from "react";

const SMOOTH = typeof CSS !== "undefined" && CSS.supports("animation-timeline: --x");      // the browser itself moves the names; otherwise the scroll event does

export function TableScroll({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);                 // columns waiting at the right
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const page = el.closest<HTMLElement>("[data-scroller], .dl-main");
    let frame = 0;
    const move = () => {
      const by = Math.max(0, Math.min(+el.dataset.travel!, (page?.scrollTop ?? 0) - +el.dataset.from!));
      el.style.setProperty("--head-y", `${by}px`);
    };
    const side = () => { el.toggleAttribute("data-moved", el.scrollLeft > 2); setMore(el.scrollWidth - el.clientWidth - el.scrollLeft > 4); };
    const measure = () => {
      frame = 0;
      const table = el.querySelector("table"), head = table?.tHead;
      if (!table || !page) return;
      el.toggleAttribute("data-wide", table.scrollWidth > el.clientWidth + 1);
      const under = parseFloat(getComputedStyle(page).getPropertyValue("--stick")) || 0;      // a header that stays above the table
      const from = table.getBoundingClientRect().top - page.getBoundingClientRect().top + page.scrollTop - page.clientTop - under;
      const travel = Math.max(0, table.offsetHeight - (head?.offsetHeight ?? 0) - 48);
      el.dataset.from = String(from); el.dataset.travel = String(travel);
      el.style.setProperty("--from", `${from}px`); el.style.setProperty("--to", `${from + travel}px`); el.style.setProperty("--travel", `${travel}px`);
      side(); if (!SMOOTH) move();
    };
    const soon = () => { frame ||= requestAnimationFrame(measure); };
    measure();
    const size = new ResizeObserver(soon);
    size.observe(el);
    if (el.firstElementChild) size.observe(el.firstElementChild);
    if (page) for (const x of page.children) size.observe(x);
    const inside = new MutationObserver(soon);
    if (page) inside.observe(page, { childList: true });
    el.addEventListener("scroll", side, { passive: true });
    if (!SMOOTH) page?.addEventListener("scroll", move, { passive: true });
    return () => { cancelAnimationFrame(frame); size.disconnect(); inside.disconnect(); el.removeEventListener("scroll", side); page?.removeEventListener("scroll", move); };
  }, []);
  return (
    <div className={`dl-sideways${more ? " more" : ""}${className ? ` ${className}` : ""}`}>
      {/* a scrolling area must be reachable from the keyboard */}
      <div ref={box} data-sideways data-smooth={SMOOTH || undefined} role="region" aria-label={`${label}, table`} tabIndex={more ? 0 : -1}>{children}</div>
      {more && <button type="button" className="dl-sideways-go" aria-label="Show more columns" title="Show more columns"
                       onClick={() => box.current?.scrollBy({ left: box.current.clientWidth * 0.6, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })}>›</button>}
    </div>
  );
}
