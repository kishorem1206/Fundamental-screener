// One slim line at the foot of every page for what runs in the background: full analyses and jobs. The page above it gets shorter
// while it shows (daylight/status.css), so it never covers anything; with nothing to say it is not there.
import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import "../daylight/status.css";

export function StatusLine({ children }: { children: ReactNode }) {
  return createPortal(<div className="st-line" role="region" aria-label="Running in the background">{children}</div>, document.body);
}

/** `state` colours the mark; `more` is what only a wider window has room for. `said` reads the item out once, for one that has ended. */
export function StatusItem({ name, text, more, percent, state = "run", said = false, children }: {
  name: string; text: string; more?: string; percent?: number; state?: "run" | "ok" | "bad"; said?: boolean; children?: ReactNode;
}) {
  return (
    <div className="st-item" role={said ? "status" : undefined}>
      <span className={`dot ${state}`} aria-hidden />
      <b title={name}>{name}</b>
      {percent != null && <span className="bar" role="progressbar" aria-label={name} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent}><i style={{ width: `${percent}%` }} /></span>}
      <span className="txt" title={more ? `${text} · ${more}` : text}>{text}{more && <span className="more"> · {more}</span>}</span>
      {children}
    </div>
  );
}
