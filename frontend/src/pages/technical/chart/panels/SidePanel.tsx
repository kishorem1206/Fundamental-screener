// The frame every chart side panel shares (Trading redesign, 27 Dec 2026): its name and Close stay at the top, only the body scrolls,
// and actions that must stay in reach sit in a foot. Where it stands (beside the chart, over it, or a sheet on a phone) is the chart
// page's business (ChartTab.tsx, daylight/trading.css part 8).
import type { ReactNode } from "react";
import { scrollStop } from "../../../../daylight/scrollStop";

export function SidePanel({ title, sub, label, onClose, pinned, foot, children }: {
  title: ReactNode; /** a line under the name: what it reads, its date */ sub?: ReactNode; label: string; onClose: () => void;
  /** stays above the scrolling part: the list picker, the chosen ranking */ pinned?: ReactNode; foot?: ReactNode; children: ReactNode;
}) {
  return (
    <aside className="ch-side" aria-label={label}>
      <header>
        <div><h2>{title}</h2>{sub && <p>{sub}</p>}</div>
        <button className="dl-ic" onClick={onClose} aria-label="Close" title="Close this panel">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg></button>
      </header>
      {pinned && <div className="pinned">{pinned}</div>}
      <div className="body text-xs" ref={scrollStop}>{children}</div>
      {foot && <footer>{foot}</footer>}
    </aside>
  );
}
