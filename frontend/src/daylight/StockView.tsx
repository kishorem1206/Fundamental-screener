// One stock opened over its list (Trading redesign, 27 Dec 2026): one header for every page's stock, with the way back at the left, who it is and
// how fresh the reading is, then what can be done with it. The left menu stays in reach. Closing returns to the row it was opened from
// (app/pageState.ts, useDetail). Escape closes the view on top.
import { createPortal } from "react-dom";
import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { ExplainButton } from "../insights/Explain";
import { read } from "../insights/store";

/** While a stock is open the page under it takes no keys and is not read out; the left menu stays. */
let views = 0;
const still = () => document.querySelectorAll(".dl-app > :is(.dl-top, .dl-tabs-row, .dl-main, .dl-rc-box, .dl-rc-toggle)").forEach((e) => e.toggleAttribute("inert", views > 0));

export function StockView({ symbol, of, tag, sub, back = "Back", onClose, actions, explain = true, covered, over, children }: {
  symbol: string; /** the page it is read on, after the symbol */ of?: string; tag?: ReactNode; sub: ReactNode;
  back?: string; onClose: () => void; actions?: ReactNode; explain?: boolean;
  /** another view of the same stock lies over this one */ covered?: boolean; over?: ReactNode; children: ReactNode;
}) {
  const head = useRef<HTMLHeadingElement>(null), box = useRef<HTMLDivElement>(null), view = useRef<HTMLDivElement>(null), bar = useRef<HTMLElement>(null);
  useEffect(() => { head.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => { box.current?.toggleAttribute("inert", !!covered); }, [covered]);
  useEffect(() => {
    if (covered) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented && !read().open) { e.preventDefault(); onClose(); } /* the Explain panel closes first */ };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [covered, onClose]);
  useLayoutEffect(() => {      // the column names of a table stop under the header, whatever its height
    const say = () => view.current?.style.setProperty("--stick", `${bar.current?.offsetHeight ?? 0}px`);
    say();
    const ro = new ResizeObserver(say);
    if (bar.current) ro.observe(bar.current);
    return () => ro.disconnect();
  }, []);
  useLayoutEffect(() => { views += 1; still(); return () => { views -= 1; still(); }; }, []);
  // drawn beside the page, not inside it, so the page under it can be put to rest whole
  return createPortal(
    <div className="tr-view" role="dialog" aria-label={`${symbol}${of ? `, ${of}` : ""}`} data-scroller ref={view}>
      <div className="in" ref={box}>
        <header className="tr-head" ref={bar}>
          <button className="dl-btn back" onClick={onClose} aria-label="Close" title="Back to where you were (Esc)"><span aria-hidden>←</span> <span className="lb">{back}</span></button>
          <div className="who">
            <h1 ref={head} tabIndex={-1} style={{ outline: 0 }}>{symbol}{of && <small>{of}</small>}{tag}</h1>
            <p>{sub}</p>
          </div>
          <div className="do">{explain && !covered && <ExplainButton />}{actions}</div>
        </header>
        {children}
      </div>
      {over}
    </div>, document.querySelector(".dl-app") ?? document.body);
}
