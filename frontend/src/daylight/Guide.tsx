// The bar over a "How it works" or "How to read this" page (Trading redesign, 27 Dec 2026): the page's own parts by name, the one being read
// marked, and it stays in reach. Each part is an element with that id.
import { useEffect, useRef, useState, type ReactNode } from "react";

/** The contents stand beside the text, not over it. */
const aside = (el: HTMLElement) => getComputedStyle(el).flexDirection === "column";
export type GuidePart = [id: string, label: string];
export function GuideNav({ parts, end, label = "On this page", side }: { parts: GuidePart[]; end?: ReactNode; label?: string; /** beside the text where there is room */ side?: boolean }) {
  const bar = useRef<HTMLElement>(null);
  const [at, setAt] = useState(parts[0]?.[0]);
  const ids = parts.map(([id]) => id).join(" ");
  useEffect(() => {
    const el = bar.current, page = el?.closest<HTMLElement>("[data-scroller], .dl-main");
    if (!el || !page) return;
    // a header above this bar, and the names of a table under it, each know how much stays at the top
    const head = page.querySelector<HTMLElement>(".tr-head"), was = page.style.getPropertyValue("--stick");
    const say = () => { el.style.setProperty("--under", `${head?.offsetHeight ?? 0}px`); if (!head) page.style.setProperty("--stick", `${el.offsetHeight}px`); };
    say();
    const ro = new ResizeObserver(say); ro.observe(head ?? el);
    const read = () => {
      const line = page.getBoundingClientRect().top + (head?.offsetHeight ?? 0) + (aside(el) ? 0 : el.offsetHeight) + 40, last = page.scrollTop + page.clientHeight >= page.scrollHeight - 4;
      const seen = ids.split(" ").filter((id) => document.getElementById(id));
      setAt((last && page.scrollTop > 0 ? seen[seen.length - 1] : seen.filter((id) => document.getElementById(id)!.getBoundingClientRect().top <= line).pop()) ?? seen[0]);
    };
    read();
    page.addEventListener("scroll", read, { passive: true });
    return () => { page.removeEventListener("scroll", read); ro.disconnect(); if (!head) page.style.setProperty("--stick", was); };
  }, [ids]);
  useEffect(() => {      // the bar's own row moves sideways to the marked name; the page stays
    const on = bar.current?.querySelector<HTMLElement>("[aria-current]"), row = on?.parentElement;
    if (on && row) row.scrollLeft = Math.min(Math.max(row.scrollLeft, on.offsetLeft + on.offsetWidth - row.clientWidth), on.offsetLeft);
  }, [at]);
  const go = (id: string) => {
    const part = document.getElementById(id), page = bar.current?.closest<HTMLElement>("[data-scroller], .dl-main");
    if (!part || !page) return;
    page.scrollTop += part.getBoundingClientRect().top - page.getBoundingClientRect().top - (page.querySelector<HTMLElement>(".tr-head")?.offsetHeight ?? 0) - (aside(bar.current!) ? 0 : bar.current!.offsetHeight) - 10;
    part.tabIndex = -1; part.focus({ preventScroll: true }); setAt(id);
  };
  return (
    <nav className={`tr-gnav${side ? " side" : ""}`} aria-label={label} ref={bar}>
      <div>{parts.map(([id, l]) => <button key={id} data-part={id} aria-current={at === id ? "true" : undefined} onClick={() => go(id)}>{l}</button>)}</div>
      {end}
    </nav>);
}
