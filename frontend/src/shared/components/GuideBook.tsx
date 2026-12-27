// The book popup behind each screen's Explain button: two facing pages over the blurred page.
import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ChevronLeft, ChevronRight, X } from "lucide-react";

export interface GuidePage { label: string; node: ReactNode; /** a list of the other pages; only its note is read where the pages follow one another */ contents?: ReactNode }

// Paper colours are fixed on purpose: the book reads the same in any theme. A page that reads the same parts without the book (GuideReader)
// gives its own colours through the --gb-* names.
export const PAPER = "#f7f1e3", INK = "var(--gb-ink, #2e2819)", SOFT = "var(--gb-soft, #6a5f49)", RULE = "var(--gb-rule, #d8ccb2)", GOLD = "var(--gb-eyebrow, #9a7416)";
export const TITLE_FONT = "var(--gb-title, Fraunces, Georgia, serif)";
const BODY_FONT = "Georgia, 'Times New Roman', serif";

export function Box({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <div style={{ border: `1px solid ${RULE}`, borderRadius: 8, padding: "12px 14px", marginBottom: 12, background: "var(--gb-box, rgba(255,255,255,0.45))" }}>
      {title && <div style={{ fontFamily: TITLE_FONT, fontWeight: 600, fontSize: 14, color: INK, marginBottom: 6 }}>{title}</div>}
      {children}
    </div>
  );
}

export function Heading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return (
    <div style={{ marginBottom: 12 }}>
      <div style={{ fontFamily: "Inter, sans-serif", fontSize: "var(--gb-small, 10px)", letterSpacing: "0.14em", textTransform: "uppercase", color: GOLD, fontWeight: 600 }}>{eyebrow}</div>
      <h2 style={{ fontFamily: TITLE_FONT, fontSize: 24, lineHeight: 1.2, fontWeight: 600, color: INK }}>{title}</h2>
    </div>
  );
}

export function Bands({ rows, value = "Score" }: { rows: [string, string][]; value?: string }) {
  return (
    <div style={{ border: `1px solid ${RULE}`, borderRadius: 6, overflow: "hidden" }}>
      <div style={{ display: "flex", justifyContent: "space-between", padding: "4px 10px", background: "var(--gb-band, rgba(154,116,22,0.12))", fontFamily: "Inter, sans-serif", fontSize: "var(--gb-small, 10px)", letterSpacing: "0.08em", textTransform: "uppercase", color: SOFT }}>
        <span>Test</span><span>{value}</span>
      </div>
      {rows.map(([test, score]) => (
        <div key={test} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "5px 10px", borderTop: `1px solid ${RULE}`, fontSize: 13, color: INK }}>
          <span>{test}</span><b style={{ fontFamily: "Inter, sans-serif", fontSize: 12, whiteSpace: "nowrap" }}>{score}</b>
        </div>
      ))}
    </div>
  );
}

export default function GuideBook({ label, pages, onClose }: { label: string; pages: (go: (page: number) => void) => GuidePage[]; onClose: () => void }) {
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 1000px)").matches);
  const [page, setPage] = useState(0);
  const step = wide ? 2 : 1;
  const go = (p: number) => setPage(wide ? p - (p % 2) : p);
  const book = pages(go);
  const last = book.length - 1;
  const left = wide ? page - (page % 2) : page;
  const back = () => setPage((p) => Math.max(0, p - step));
  const next = () => setPage((p) => Math.min(last, p + step));

  useEffect(() => {
    const media = window.matchMedia("(min-width: 1000px)");
    const onChange = () => setWide(media.matches);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft") back();
      if (e.key === "ArrowRight") next();
    };
    const overflow = document.body.style.overflow;
    media.addEventListener("change", onChange);
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      media.removeEventListener("change", onChange);
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [onClose, step]);

  const sheet = (index: number, side: "left" | "right" | "single") => (
    <div key={index} style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", background: PAPER, color: INK, fontFamily: BODY_FONT, fontSize: 14, lineHeight: 1.55,
      boxShadow: side === "left" ? "inset -18px 0 22px -18px rgba(70,52,20,0.35)" : side === "right" ? "inset 18px 0 22px -18px rgba(70,52,20,0.35)" : undefined }}>
      <div style={{ flex: 1, overflowY: "auto", padding: "26px 30px 8px" }}>{book[index]?.node}</div>
      <div style={{ padding: "8px 30px 14px", display: "flex", justifyContent: "space-between", fontSize: 11, color: SOFT, borderTop: `1px solid ${RULE}`, margin: "0 16px" }}>
        <span>{book[index]?.label}</span><span>{index + 1}</span>
      </div>
    </div>
  );
  const control = (disabled: boolean) => ({ color: "#f7f1e3", border: "1px solid rgba(247,241,227,0.4)", opacity: disabled ? 0.35 : 1 });

  // On document.body: the page's fade-in animation would otherwise trap `fixed` inside it
  return createPortal(
    <div role="dialog" aria-modal="true" aria-label={label} onClick={onClose} className="fixed inset-0 flex items-center justify-center p-5"
         style={{ zIndex: 100, background: "rgba(5,10,22,0.55)", backdropFilter: "blur(9px)", WebkitBackdropFilter: "blur(9px)" }}>
      <div onClick={(e) => e.stopPropagation()} style={{ width: "min(1120px, 100%)", height: "min(740px, 100%)", display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ flex: 1, minHeight: 0, display: "flex", borderRadius: 10, overflow: "hidden", border: "6px solid #5b3d1e", boxShadow: "0 24px 70px rgba(0,0,0,0.55)" }}>
          {wide ? <>{sheet(left, "left")}<div style={{ width: 2, background: "#b9a981" }} />{left + 1 <= last ? sheet(left + 1, "right") : <div style={{ flex: 1, background: PAPER }} />}</> : sheet(left, "single")}
        </div>
        <div className="flex items-center justify-between text-xs">
          <button onClick={back} disabled={left === 0} className="flex items-center gap-1 px-3 py-1.5 rounded-lg" style={control(left === 0)}><ChevronLeft size={14} /> Previous</button>
          <span style={{ color: "#f7f1e3" }}>{wide ? `Pages ${left + 1}-${Math.min(left + 2, last + 1)}` : `Page ${left + 1}`} of {last + 1}</span>
          <div className="flex items-center gap-2">
            <button onClick={next} disabled={left + step > last} className="flex items-center gap-1 px-3 py-1.5 rounded-lg" style={control(left + step > last)}>Next <ChevronRight size={14} /></button>
            <button onClick={onClose} aria-label="Close" className="flex items-center gap-1 px-3 py-1.5 rounded-lg" style={control(false)}><X size={14} /> Close</button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
