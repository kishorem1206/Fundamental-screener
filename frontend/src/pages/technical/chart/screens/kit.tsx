// Daylight phase 13 (8 Dec 2026): the parts every view under Technical › Chart shares (header, hero and stat cards,
// the dial, small charts) and the data hook. Colours come from the Daylight tokens only (src/daylight/theme.css):
// greys do the work, blue marks the current or selected thing, green and red only say direction.
import { createContext, useCallback, useContext, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { getScreenX } from "../chartApi";
import { band, lean, needleAngle, type Counts } from "./derive";
import { TableScroll } from "../../../../daylight/TableScroll";
import "./views.css";

/** What the chart page hands every view: the stock, and the way back to the chart. */
export const ViewCtx = createContext<{ symbol: string; short: string; back: () => void; openResearch?: (tab: string) => void; goTo?: (iso: string) => void }>({ symbol: "", short: "", back: () => {} });
export const useView = () => useContext(ViewCtx);

export function useX<T>(screen: string, symbol: string, expiry?: string) {
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setData(null); setErr(null);
    getScreenX<T>(screen, symbol, expiry).then((d) => live && setData(d)).catch((e: Error) => live && setErr(e.message));
    return () => { live = false; };
  }, [screen, symbol, expiry]);
  return { data, err };
}

// ── formatting ────────────────────────────────────────────────────────────────────────────────────────────────────
export const inr = (v: number | null | undefined, d = 2) => (v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const whole = (v: number | null | undefined) => (v == null ? "—" : Math.round(v).toLocaleString("en-IN"));
export const signed = (v: number | null | undefined, d = 1, unit = "%") => (v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}${unit}`);
export const tone = (v: number | null | undefined) => (v == null || v === 0 ? "" : v > 0 ? "dl-up" : "dl-dn");
export const day = (iso: string | null | undefined, year = false) =>
  iso ? new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}) }) : "—";
export const weekday = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });

// ── frame ─────────────────────────────────────────────────────────────────────────────────────────────────────────
const tops = new Map<string, number>();                     // how far each page of each stock was read, while the app is open
/** The scrolling page of one stock view. Coming back to it (Business, then Quality, then Business) opens it at the same place;
 *  a page still being read grows into that place, and stops doing so once the person scrolls. */
export function ScreenBox({ id, label, children }: { id: string; label?: string; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current, top = tops.get(id) ?? 0;
    if (!el) return;
    // the chart's own controls lie underneath: out of the keyboard's way while this page is open
    const under = [...(el.parentElement?.children ?? [])].filter((x) => x !== el);
    under.forEach((x) => x.setAttribute("inert", ""));
    let going = top > 0;
    const go = () => { if (!going) return; el.scrollTop = top; if (el.scrollTop >= top - 1) stop(); };
    const grow = new ResizeObserver(go);
    const stop = () => { going = false; grow.disconnect(); };
    if (going) { [...el.children].forEach((x) => grow.observe(x)); go(); }
    const t = window.setTimeout(stop, 6000);
    const keep = () => { if (!going) tops.set(id, el.scrollTop); };
    el.addEventListener("scroll", keep, { passive: true });
    for (const e of ["wheel", "touchstart", "keydown"] as const) el.addEventListener(e, stop, { passive: true });
    return () => { stop(); window.clearTimeout(t); el.removeEventListener("scroll", keep); under.forEach((x) => x.removeAttribute("inert")); };
  }, [id]);
  return <div className="dl-screen cv" ref={box} data-scroller role="tabpanel" aria-label={label}>{children}</div>;
}

type Spot = { el: HTMLElement; text: string; deep: boolean };
/** The page's own headings, in their order, from anywhere on it. */
function Contents() {
  const [open, setOpen] = useState<{ spots: Spot[]; at: number } | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const show = () => {
    const page = root.current?.closest<HTMLElement>(".dl-screen");
    if (!page) return;
    const seen = new Set<string>();
    const spots = [...page.querySelectorAll<HTMLElement>(".cv-sect > b, .cv-box-h .cv-box-t, .cv-news-day > span:first-child, .cv-box section > h4, .cv-box h3")]
      .filter((el) => !el.closest(".cv-hero, .cv-osc") && el.offsetParent)
      .map((el) => ({ el, text: (el.dataset.name ?? el.firstChild?.textContent ?? el.textContent ?? "").trim(), deep: !el.matches(".cv-sect > b, .cv-box-t, .cv-news-day > span, section > h4") }))
      .filter((s) => s.text && !seen.has(s.text) && seen.add(s.text));
    const line = page.getBoundingClientRect().top + 110;
    setOpen({ spots, at: spots.reduce((k, s, i) => (s.el.getBoundingClientRect().top <= line ? i : k), -1) });
  };
  useEffect(() => {
    if (!open) return;
    const out = (e: Event) => { if (!root.current?.contains(e.target as Node)) setOpen(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setOpen(null); root.current?.querySelector("button")?.focus(); } };
    document.addEventListener("pointerdown", out); document.addEventListener("keydown", esc, true);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc, true); };
  }, [open]);
  const go = (s: Spot) => {
    setOpen(null);
    s.el.tabIndex = -1; s.el.focus({ preventScroll: true });
    (s.el.closest<HTMLElement>(".cv-sect, .cv-news-day") ?? s.el).scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  return (
    <div className="cv-toc" ref={root}>
      <button className="cv-back" aria-expanded={!!open} aria-haspopup="true" onClick={() => (open ? setOpen(null) : show())} title="The sections of this page">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M4 6h16M4 12h11M4 18h14" /></svg><span>Contents</span></button>
      {open && <nav className="cv-toc-list" aria-label="Contents">
        {open.spots.map((s, i) => <button key={i} className={s.deep ? "deep" : ""} aria-current={i === open.at ? "true" : undefined} onClick={() => go(s)}>{s.text}</button>)}
        {!open.spots.length && <p className="mut">Nothing on the page yet.</p>}
      </nav>}
    </div>
  );
}

/** A table that may be wider than the page: its names stay on top, its first column at the left. In the narrow Research panel it just moves sideways. */
export const Wide = ({ label, plain, children }: { label: string; plain?: boolean; children: ReactNode }) =>
  plain ? <div className="cv-scroll">{children}</div> : <TableScroll label={label}>{children}</TableScroll>;

export function ViewHead({ title, sub, children }: { title: string; sub: ReactNode; children?: ReactNode }) {
  const { back } = useView();
  const watch = useRef<ResizeObserver | null>(null);
  const head = useCallback((el: HTMLElement | null) => {      // what stays on top, so that names and headings stop below it
    watch.current?.disconnect();
    const page = el?.closest<HTMLElement>(".dl-screen");
    if (!el || !page) return;
    watch.current = new ResizeObserver(() => page.style.setProperty("--stick", `${el.offsetHeight}px`));
    watch.current.observe(el);
  }, []);
  return (
    <header className="cv-head" ref={head}>
      <div className="cv-head-t">
        <h2 className="cv-title">{title}</h2>
        <div className="cv-sub">{sub}</div>
      </div>
      {children && <div className="cv-ctrl">{children}</div>}
      <div className="cv-head-end">
        <Contents />
        <button className="cv-back" onClick={back} aria-label="Back to the chart">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M15 18l-6-6 6-6" /></svg>
          <span>Back to the chart</span>
        </button>
      </div>
    </header>
  );
}

/** A small segmented switch in a white pill (timeframes, filters, statement groups). */
export function Seg<T extends string>({ value, options, onChange, label, blue = true }: { value: T; options: { id: T; label: ReactNode; title?: string; disabled?: boolean }[]; onChange: (v: T) => void; label: string; blue?: boolean }) {
  return (
    <div className={`cv-seg${blue ? " blue" : ""}`} role="tablist" aria-label={label}>
      {options.map((o) => <button key={o.id} role="tab" aria-selected={o.id === value} title={o.title} disabled={o.disabled} onClick={() => onChange(o.id)}>{o.label}</button>)}
    </div>
  );
}

export function Box({ title, sub, right, children, className = "", style, hero, label }: { title?: ReactNode; sub?: ReactNode; right?: ReactNode; children?: ReactNode; className?: string; style?: CSSProperties; hero?: boolean; label?: string }) {
  return (
    <section className={`cv-box${hero ? " cv-hero" : ""} ${className}`} style={style} aria-label={label ?? (typeof title === "string" ? title : undefined)}>
      {(title || right) && <div className="cv-box-h"><span className="cv-box-t">{title}{sub && <span className="cv-box-s">{sub}</span>}</span>{right && <span className="cv-box-r">{right}</span>}</div>}
      {children}
    </section>
  );
}

/** A section heading between cards: "Oscillators  value on its usual scale…". */
export const Sect = ({ title, sub, right }: { title: string; sub?: ReactNode; right?: ReactNode }) => (
  <div className="cv-sect"><b>{title}</b>{sub && <span>{sub}</span>}{right && <span className="cv-sect-r">{right}</span>}</div>
);

export const Stat = ({ k, v, s, vClass, children }: { k: ReactNode; v: ReactNode; s?: ReactNode; vClass?: string; children?: ReactNode }) => (
  <div className="cv-stat"><div className="k">{k}</div><div className={`v ${vClass ?? ""}`}>{v}</div>{s && <div className="s">{s}</div>}{children}</div>
);

export const Empty = ({ children }: { children: ReactNode }) => <div className="cv-empty">{children}</div>;
export const Loading = ({ children = "Reading…" }: { children?: ReactNode }) => <div className="cv-empty" aria-busy="true">{children}</div>;
export const Foot = ({ children }: { children: ReactNode }) => <p className="cv-foot">{children}</p>;

/** A three-part bar: bullish / neutral / bearish (or any split), with its counts below. */
export function SplitBar({ parts, hero }: { parts: { n: number; cls: string; label: string }[]; hero?: boolean }) {
  return (
    <div style={{ width: "100%" }}>
      <div className="cv-split">{parts.filter((p) => p.n > 0).map((p, i) => <span key={i} className={p.cls} style={{ flex: p.n }} />)}</div>
      <div className="cv-split-l">{parts.map((p, i) => <span key={i}><b className={p.cls === "up" ? "dl-up" : p.cls === "dn" ? "dl-dn" : ""}>{p.n}</b> <span className={hero ? "hm" : "mut"}>{p.label}</span></span>)}</div>
    </div>
  );
}

// ── the dial ──────────────────────────────────────────────────────────────────────────────────────────────────────
const BANDS: [number, number, string][] = [[-1, -0.5, "var(--dn)"], [-0.5, -0.1, "var(--dn-bar)"], [-0.1, 0.1, "track"], [0.1, 0.5, "var(--up-soft)"], [0.5, 1, "var(--up)"]];
export function Dial({ c, size = 220, hero = false }: { c: Counts; size?: number; hero?: boolean }) {
  const r = size * 0.373, w = size * 0.06, cx = size / 2, cy = r + w + 6, h = cy + 22;
  const pt = (x: number, rr = r) => { const a = needleAngle(x); return [cx + rr * Math.cos(a), cy - rr * Math.sin(a)]; };
  const arc = (a: number, b: number) => { const g = 0.012; const [x1, y1] = pt(a + g), [x2, y2] = pt(b - g); return `M${x1.toFixed(1)},${y1.toFixed(1)} A${r},${r} 0 0 1 ${x2.toFixed(1)},${y2.toFixed(1)}`; };
  const x = lean(c), [nx, ny] = pt(x, r * 0.78);
  const ink = hero ? "var(--hero-text)" : "var(--text)";
  return (
    <svg width={size} height={h} viewBox={`0 0 ${size} ${h}`} role="img" aria-label={`${band(x).word}: ${c.bullish} bullish, ${c.neutral} neutral, ${c.bearish} bearish`}>
      {BANDS.map(([a, b, col]) => <path key={a} d={arc(a, b)} stroke={col === "track" ? (hero ? "var(--hero-track)" : "var(--track)") : col} strokeWidth={w} fill="none" />)}
      <line x1={cx} y1={cy} x2={nx} y2={ny} stroke={ink} strokeWidth={3} strokeLinecap="round" />
      <circle cx={cx} cy={cy} r={size * 0.025} fill={ink} />
      <text x={size * 0.03} y={h - 4} fontSize="10.5" fill={hero ? "var(--hero-mut)" : "var(--muted)"}>bearish</text>
      <text x={size * 0.97} y={h - 4} fontSize="10.5" fill={hero ? "var(--hero-mut)" : "var(--muted)"} textAnchor="end">bullish</text>
    </svg>
  );
}

// ── small charts ──────────────────────────────────────────────────────────────────────────────────────────────────
/** A sparkline, oldest to newest, the last point blue. */
export function Spark({ values, w = 70, h = 22, color = "var(--neutral)", last = "var(--blue)", width = 1.5 }: { values: (number | null)[]; w?: number; h?: number; color?: string; last?: string | null; width?: number }) {
  const pts = values.map((v, i) => [i, v] as const).filter((p): p is readonly [number, number] => p[1] != null && Number.isFinite(p[1]));
  if (pts.length < 2) return <svg width={w} height={h} aria-hidden />;
  const lo = Math.min(...pts.map((p) => p[1])), hi = Math.max(...pts.map((p) => p[1])), span = hi - lo || 1, n = values.length - 1 || 1;
  const xy = pts.map(([i, v]) => [(i / n) * (w - 4) + 2, h - 3 - ((v - lo) / span) * (h - 6)]);
  const [lx, ly] = xy[xy.length - 1];
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden>
      <polyline points={xy.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(" ")} fill="none" stroke={color} strokeWidth={width} strokeLinejoin="round" strokeLinecap="round" />
      {last && <circle cx={lx} cy={ly} r={2.6} fill={last} />}
    </svg>
  );
}

/** Nice round ticks for an axis. */
export function ticks(lo: number, hi: number, n = 5): number[] {
  const span = hi - lo || 1, raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) ?? 10 * mag;
  const out: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) out.push(Number(t.toFixed(10)));
  return out;
}

/** A source's two-letter mark for the news feed (Economic Times → ET, Mint → M). */
export const monogram = (s: string | null | undefined) => {
  const w = (s ?? "?").replace(/^The /, "").split(/\s+/).filter(Boolean);
  return (w.length > 1 ? w.slice(0, 2).map((x) => x[0]).join("") : w[0]?.[0] ?? "?").toUpperCase();
};

/** The width of an element, kept up to date (charts draw at their real pixel width so their text never stretches). */
export function useWidth<T extends HTMLElement>(fallback = 600): [(el: T | null) => void, number] {
  const [el, setEl] = useState<T | null>(null);
  const [w, setW] = useState(fallback);
  useEffect(() => {
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(200, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, [el]);
  return [setEl, w];
}
