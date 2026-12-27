// The toolbar's overflow (Trading redesign, 27 Dec 2026): each item is shown here only while its button is hidden on the bar. Both
// follow the same width rules (daylight/trading.css part 8), so a control is always in exactly one of the two places.
import { useState, type ReactNode } from "react";
import { useOutside } from "../../../../daylight/Shell";

export function ToolsMore({ items }: { items: { cls: string; label: string; keys?: string; icon: ReactNode; disabled?: boolean; run: () => void }[] }) {
  const [open, setOpen] = useState(false);
  const ref = useOutside<HTMLSpanElement>(open, () => setOpen(false));
  return (
    <span className="relative t-more" ref={ref}>
      <button className="dl-ic" aria-haspopup="menu" aria-expanded={open} aria-label="More chart tools" title="More chart tools" onClick={() => setOpen(!open)}>
        <svg width={20} height={20} viewBox="0 0 24 24" fill="currentColor" aria-hidden><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg></button>
      {open && <div className="dl-menu" role="menu" aria-label="More chart tools">
        {items.map((x) => <button key={x.label} role="menuitem" className={x.cls} disabled={x.disabled} onClick={() => { setOpen(false); x.run(); }}>{x.icon}<span style={{ flex: 1 }}>{x.label}</span>{x.keys && <span className="mut">{x.keys}</span>}</button>)}
      </div>}
    </span>
  );
}
