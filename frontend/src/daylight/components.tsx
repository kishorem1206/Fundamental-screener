// Daylight's shared pieces (the user's "00-MASTER-PROMPT" and phase-00 brief, 8 Dec 2026). Pages arrange these; colours come
// only from the theme variables in theme.css, so a page never carries a hex value of its own.
import { TableScroll } from "./TableScroll";
import { scrollStop } from "./scrollStop";
import { useSide } from "./WorkspaceSwitch";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useOutside } from "./Shell";

type Kids = { children?: ReactNode };
const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

/** A white (dark: #1c222b) card, 22px corners; `hero` is the dark summary card. */
export function Card({ hero, title, sub, right, className, style, children, id }: Kids & {
  hero?: boolean; title?: ReactNode; sub?: ReactNode; right?: ReactNode; className?: string; style?: CSSProperties; id?: string;
}) {
  return (
    <section id={id} className={cx("dl-card", hero && "dl-hero", className)} style={style}>
      {(title || right) && (
        <div className="r" style={{ justifyContent: "space-between", gap: 12, marginBottom: sub ? 2 : 10, flexWrap: "wrap" }}>
          {title && <div className="t">{title}</div>}{right}
        </div>
      )}
      {sub && <div className="dl-note" style={{ marginBottom: 12 }}>{sub}</div>}
      {children}
    </section>
  );
}

export function Pill({ children, className, style, title }: Kids & { className?: string; style?: CSSProperties; title?: string }) {
  return <div className={cx("dl-pill", className)} style={style} title={title}>{children}</div>;
}

/** Choices side by side; the chosen one is dark (or blue with `blue`). */
export function Segmented<T extends string>({ value, onChange, options, blue, label, className }: {
  value: T; onChange: (v: T) => void; options: { id: T; label: ReactNode; title?: string }[]; blue?: boolean; label: string; className?: string;
}) {
  // where the choices are wider than the page (a phone, in Trading), the chosen one is brought into view
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = row.current, on = el?.querySelector<HTMLElement>("[aria-pressed=true]");
    if (!el || !on || el.scrollWidth <= el.clientWidth + 1) return;
    const x = on.offsetLeft - el.offsetLeft;
    if (x < el.scrollLeft || x + on.offsetWidth > el.scrollLeft + el.clientWidth) el.scrollLeft = x - (el.clientWidth - on.offsetWidth) / 2;
  }, [value]);
  return (
    <div ref={row} role="group" aria-label={label} className={cx("dl-seg dl-seg-card", blue && "blue", className)}>
      {options.map((o) => <button key={o.id} aria-pressed={o.id === value} title={o.title} onClick={() => onChange(o.id)}>{o.label}</button>)}
    </div>
  );
}

export function Button({ variant, children, onClick, title, pressed, disabled, className, style, ...rest }: Kids & {
  variant?: "dark" | "panel"; onClick?: () => void; title?: string; pressed?: boolean; disabled?: boolean; className?: string; style?: CSSProperties;
  "aria-label"?: string; "aria-expanded"?: boolean;
}) {
  return <button className={cx("dl-btn", variant, className)} onClick={onClick} title={title} aria-pressed={pressed} disabled={disabled} style={style} {...rest}>{children}</button>;
}

export function Field({ icon, value, onChange, placeholder, label, style, type = "text" }: {
  icon?: ReactNode; value: string; onChange: (v: string) => void; placeholder?: string; label: string; style?: CSSProperties; type?: string;
}) {
  return (
    <label className="dl-field" style={style}>
      {icon}<input type={type} value={value} placeholder={placeholder} aria-label={label} onChange={(e) => onChange(e.target.value)} />
    </label>
  );
}

export function Select<T extends string>({ value, onChange, options, label, style }: {
  value: T; onChange: (v: T) => void; options: { id: T; label: string }[]; label: string; style?: CSSProperties;
}) {
  return (
    <select className="dl-field" aria-label={label} value={value} style={style} onChange={(e) => onChange(e.target.value as T)}>
      {options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
    </select>
  );
}

export function Toggle({ on, onChange, children, title }: Kids & { on: boolean; onChange: (v: boolean) => void; title?: string }) {
  return <button className="dl-toggle" aria-pressed={on} title={title} onClick={() => onChange(!on)}>{children}</button>;
}

export function Checkbox({ checked, onChange, children }: Kids & { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="r" style={{ gap: 8, fontSize: 12.5, cursor: "pointer" }}>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} style={{ accentColor: "var(--blue)" }} />{children}
    </label>
  );
}

/** Two handles on one track. */
export function RangeSlider({ min, max, step = 1, value, onChange, label }: {
  min: number; max: number; step?: number; value: [number, number]; onChange: (v: [number, number]) => void; label: string;
}) {
  const pct = (v: number) => ((v - min) / (max - min || 1)) * 100;
  return (
    <div className="dl-range" role="group" aria-label={label}>
      <span className="tr" /><span className="fi" style={{ left: `${pct(value[0])}%`, width: `${pct(value[1]) - pct(value[0])}%` }} />
      <input type="range" min={min} max={max} step={step} value={value[0]} aria-label={`${label}: from`} onChange={(e) => onChange([Math.min(+e.target.value, value[1]), value[1]])} />
      <input type="range" min={min} max={max} step={step} value={value[1]} aria-label={`${label}: to`} onChange={(e) => onChange([value[0], Math.max(+e.target.value, value[0])])} />
    </div>
  );
}

export type Stat = { id: string; label: ReactNode; value: ReactNode; sub?: ReactNode; title?: string };
/** Many small counters in one card; with `onPick` each one is a button and the chosen one is blue. */
export function StatStrip({ stats, selected, onPick, label }: { stats: Stat[]; selected?: string | null; onPick?: (id: string) => void; label: string }) {
  return (
    <div className="dl-stats" ref={scrollStop} role="group" aria-label={label}>
      {stats.map((s) => {
        const body = <><div className="k">{s.label}</div><div className="v">{s.value}</div>{s.sub && <div className="s">{s.sub}</div>}</>;
        return onPick
          ? <button key={s.id} aria-pressed={selected === s.id} title={s.title} onClick={() => onPick(s.id)}>{body}</button>
          : <div key={s.id} title={s.title}>{body}</div>;
      })}
    </div>
  );
}

/** Separate small cards in a row (the mockups' "six stat cards"). */
export function Kpis({ items }: { items: Stat[] }) {
  const [all, setAll] = useState(false);       // on a phone the second lines wait behind a button (daylight/trading.css)
  return <div className={cx("dl-kpis", !all && "brief")}>{items.map((s) => <div key={s.id} className="dl-kpi" title={s.title}><div className="k">{s.label}</div><div className="v">{s.value}</div>{s.sub && <div className="s">{s.sub}</div>}</div>)}
    <button className="more-stats" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show less" : "Show the details"}</button></div>;
}

/** The table card: a header line (title, one-line note, controls), the table, a footer line. */
export function DataTable({ title, sub, controls, footer, children, className, id }: Kids & {
  title?: ReactNode; sub?: ReactNode; controls?: ReactNode; footer?: ReactNode; className?: string; id?: string;
}) {
  return (
    <section id={id} className={cx("dl-tbl", className)}>
      {(title || controls) && (
        <div className="head">
          <div style={{ minWidth: 0 }}>{title && <div className="ttl">{title}</div>}{sub && <div className="dl-note">{sub}</div>}</div>
          {controls && <div className="r" style={{ gap: 8, flexWrap: "wrap" }}>{controls}</div>}
        </div>
      )}
      {useSide().side === "trading" ? <TableScroll label={typeof title === "string" ? title : "Results"}>{children}</TableScroll> : <div style={{ overflowX: "auto" }}>{children}</div>}
      {footer && <div className="foot">{footer}</div>}
    </section>
  );
}

/** The "Columns" picker for columns that do not fit. */
export function ColumnsPicker({ columns, shown, onChange }: { columns: { id: string; label: string }[]; shown: string[]; onChange: (ids: string[]) => void }) {
  const [open, setOpen] = useState(false);
  const ref = useOutside<HTMLDivElement>(open, () => setOpen(false));
  return (
    <div className="relative" ref={ref}>
      <Button variant="panel" onClick={() => setOpen(!open)} aria-expanded={open}>Columns</Button>
      {open && (
        <div className="dl-pop" style={{ top: 46, right: 0, width: 240, maxHeight: 360, overflow: "auto" }}>
          {columns.map((c) => (
            <Checkbox key={c.id} checked={shown.includes(c.id)} onChange={(v) => onChange(v ? [...shown, c.id] : shown.filter((x) => x !== c.id))}>{c.label}</Checkbox>
          ))}
        </div>
      )}
    </div>
  );
}

/** Grey circle with the first letter, symbol, then name · sector. */
export function StockCell({ symbol, name, sector, onClick }: { symbol: string; name?: string | null; sector?: string | null; onClick?: () => void }) {
  const inner = (
    <span className="r" style={{ gap: 10, minWidth: 0 }}>
      <span className="dl-av" aria-hidden>{symbol.slice(0, 1)}</span>
      <span style={{ minWidth: 0, textAlign: "left" }}>
        <span className="dl-sym" style={{ display: "block" }}>{symbol}</span>
        {(name || sector) && <span className="dl-nm" style={{ display: "block" }}>{[name, sector].filter(Boolean).join(" · ")}</span>}
      </span>
    </span>
  );
  return onClick ? <button onClick={onClick} title={`Open ${symbol}`}>{inner}</button> : inner;
}

/** Score pills: `main` (one per row) is blue; otherwise grey pill ≥80, plain 45–79, muted 30–44, red under 30. */
export function ScoreCell({ value, main, title, digits = 0 }: { value: number | null | undefined; main?: boolean; title?: string; digits?: number }) {
  if (value == null || !Number.isFinite(value)) return <span className="dl-hc qx" title={title}>—</span>;
  const q = main ? "qb" : value >= 80 ? "q4" : value >= 45 ? "q2" : value >= 30 ? "q1" : "q0";
  return <span className={`dl-hc ${q}`} title={title}>{value.toFixed(digits)}</span>;
}

/** Neutral by default; blue for a brief's "good" state; up/dn only for confirmed and weak. */
export function Tag({ tone, children, title }: Kids & { tone?: "blue" | "up" | "dn"; title?: string }) {
  return <span className={cx("dl-tag", tone)} title={title}>{children}</span>;
}

export function ChangeText({ value, digits = 2, suffix = "%" }: { value: number | null | undefined; digits?: number; suffix?: string }) {
  if (value == null || !Number.isFinite(value)) return <span className="mut">—</span>;
  return <span className={value > 0 ? "dl-up" : value < 0 ? "dl-dn" : "mut"}>{value > 0 ? "+" : value < 0 ? "−" : ""}{Math.abs(value).toFixed(digits)}{suffix}</span>;
}

export function Bar({ pct, neutral, style }: { pct: number; neutral?: boolean; style?: CSSProperties }) {
  return <span className={cx("dl-bar", neutral && "neutral")} style={style}><b style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></span>;
}

export function Note({ children, style }: Kids & { style?: CSSProperties }) {
  return <div className="dl-note" style={style}>{children}</div>;
}

/** Status tag for the top bar: "Market open" with a green dot only while the reading is current. */
export function StatusTag({ live, children, title }: Kids & { live?: boolean; title?: string }) {
  return (
    <span className="dl-pill" style={{ height: 44, fontSize: 12.5 }} title={title}>
      <i style={{ width: 8, height: 8, borderRadius: 9, background: live ? "var(--up)" : "var(--neutral)", flex: "none" }} />{children}
    </span>
  );
}

/** Runs `fn` once after the first paint (pages use it to scroll to a section opened from a right-column card). */
export function useScrollTo() {
  const pending = useRef<string | null>(null);
  const [, force] = useState(0);
  useEffect(() => { if (pending.current) { document.getElementById(pending.current)?.scrollIntoView({ behavior: "smooth", block: "start" }); pending.current = null; } });
  return (id: string) => { pending.current = id; force((n) => n + 1); };
}

/** Green for confirmed, red for weak or invalidated, otherwise neutral (Daylight's only use of green and red outside price moves). */
export const signalTone = (text: string): "up" | "dn" | undefined =>
  (/confirmed/i.test(text) ? "up" : /weak|invalid|failed|structural down/i.test(text) ? "dn" : undefined);

/** A readiness or state as a dot and its words. */
export function DotText({ text, sub }: { text: string; sub?: ReactNode }) {
  const t = signalTone(text);
  return (
    <span style={{ display: "inline-block" }}>
      <span className="r" style={{ gap: 8, whiteSpace: "nowrap", color: t === "up" ? "var(--up-t)" : t === "dn" ? "var(--dn-t)" : undefined }}>
        <i style={{ width: 7, height: 7, borderRadius: 9, flex: "none", background: t === "up" ? "var(--up)" : t === "dn" ? "var(--dn)" : "var(--neutral)" }} />{text}</span>
      {sub && <span className="dl-nm" style={{ display: "block", paddingLeft: 15 }}>{sub}</span>}
    </span>
  );
}

/** "‹ 1 / 5 ›" paging. */
export function Pager({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  return (
    <span className="r" style={{ gap: 4 }} role="group" aria-label="Pages">
      <button className="dl-btn panel" style={{ width: 38, padding: 0, justifyContent: "center" }} aria-label="Previous page" disabled={page <= 0} onClick={() => onPage(page - 1)}>‹</button>
      <span style={{ minWidth: 44, textAlign: "center", fontSize: 12.5 }}>{page + 1} / {Math.max(1, pages)}</span>
      <button className="dl-btn panel" style={{ width: 38, padding: 0, justifyContent: "center" }} aria-label="Next page" disabled={page + 1 >= pages} onClick={() => onPage(page + 1)}>›</button>
    </span>
  );
}

/** A "More ▾" pill holding the choices that do not fit in a row. The menu is drawn on the page body (fixed beside the button),
 *  so a scrolling row (the tabs row, the preset rows) can never clip it. */
export function MoreMenu<T extends string>({ options, value, onChange, label = "More" }: {
  options: { id: T; label: string; title?: string }[]; value: T; onChange: (v: T) => void; label?: string;
}) {
  const [at, setAt] = useState<{ x: number; y: number } | null>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const picked = options.find((o) => o.id === value);
  const close = () => setAt(null);
  useEffect(() => {
    if (!at) return;
    const out = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !menu.current?.contains(t)) close(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    const away = () => close();
    window.addEventListener("mousedown", out); window.addEventListener("keydown", esc); window.addEventListener("resize", away);
    document.addEventListener("scroll", away, true);
    return () => { window.removeEventListener("mousedown", out); window.removeEventListener("keydown", esc); window.removeEventListener("resize", away); document.removeEventListener("scroll", away, true); };
  }, [at]);
  const toggle = () => {
    if (at) return close();
    const r = btn.current!.getBoundingClientRect();
    setAt({ x: Math.max(8, Math.min(r.left, window.innerWidth - 248)), y: r.bottom + 8 });
  };
  return (
    <div className="more">
      <button ref={btn} aria-pressed={!!picked} aria-expanded={!!at} aria-haspopup="menu" onClick={toggle}>{picked ? picked.label : label} ▾</button>
      {at && createPortal(
        <div ref={menu} className="dl-pop" role="menu" aria-label={label} style={{ position: "fixed", left: at.x, top: at.y, minWidth: 220, padding: 6, maxHeight: "70vh", overflowY: "auto" }}>
          {options.map((o) => (
            <button key={o.id} role="menuitemradio" aria-checked={o.id === value} title={o.title} className="dl-menu-item" onClick={() => { onChange(o.id); close(); }}>{o.label}</button>
          ))}
        </div>, document.body)}
    </div>
  );
}
