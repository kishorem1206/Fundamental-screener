// "How to read this" as one page to read (Trading redesign, 27 Dec 2026): the same text as the book it replaces, in the app's own colours, every part
// under its name in the contents, and a Close button that is always in view. `at` opens it at one part.
import { useEffect, useRef } from "react";
import type { GuidePage } from "../shared/components/GuideBook";
import { GuideNav } from "./Guide";
import { StockView } from "./StockView";

const idOf = (label: string) => `g-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
export default function GuideReader({ label, pages, onClose, at }: { label: string; pages: (go: (page: number) => void) => GuidePage[]; onClose: () => void; at?: string }) {
  const box = useRef<HTMLDivElement>(null);
  const all = pages(() => undefined), read = all.filter((p) => !p.contents), note = all.find((p) => p.contents)?.contents;
  useEffect(() => { if (at) box.current?.querySelector<HTMLElement>(`[data-part="${idOf(at)}"]`)?.click(); }, [at]);
  return (
    <StockView symbol={label} sub={`${read.length} parts. Escape closes it.`} back="Close" onClose={onClose} explain={false}>
      <div className="tr-guide" ref={box}>
        <GuideNav parts={read.map((p) => [idOf(p.label), p.label])} label="Contents" side />
        <div className="text">
          {read.map((p, i) => <section key={p.label} id={idOf(p.label)} className="dl-card" aria-label={p.label}>{p.node}{i === 0 && note}</section>)}
        </div>
      </div>
    </StockView>);
}
