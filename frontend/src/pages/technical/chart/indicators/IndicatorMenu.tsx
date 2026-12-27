// The indicator dialog (W5): search, tabs (Favorites, My scripts, Technicals with Indicators / Strategies / Profiles /
// Patterns / Options, Fundamentals), a star per indicator for favourites, the indicators on the chart with their
// settings, and named templates (saved per user). Several of the same indicator are allowed.
import { TV_COLORS } from "./styles";
import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { deleteTemplate, getCatalog, listTemplates, saveTemplate, type CatalogItem, type IndicatorSpec, type Template } from "../chartApi";
import { IndicatorSettings } from "./IndicatorSettings";
import { ScriptsTab } from "./ScriptsTab";

// a new indicator's own colour: TradingView's (blue first), so every indicator follows the same colour coding
export const PALETTE = TV_COLORS;
const box = { background: "var(--bg-card)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" } as const;
const FAV = "chart_indicator_favs_v1";
type Tab = "favorites" | "scripts" | "technicals" | "fundamentals";
type Sub = "indicators" | "strategies" | "profiles" | "patterns" | "options";
const SUBS: { id: Sub; label: string }[] = [
  { id: "indicators", label: "Indicators" }, { id: "strategies", label: "Strategies" }, { id: "profiles", label: "Profiles" }, { id: "patterns", label: "Patterns" }, { id: "options", label: "Options" },
];
const LATER: Partial<Record<Sub | Tab, string>> = {
  options: "",

};

function loadFavs(): string[] { try { return JSON.parse(localStorage.getItem(FAV) ?? "[]"); } catch { return []; } }

export function IndicatorMenu({ specs, onChange, errors, intraday, extraTabs, buttonClassName = "stage-pill", icon }: {
  specs: IndicatorSpec[]; onChange: (s: IndicatorSpec[]) => void; errors: Record<string, string>; intraday: boolean;
  /** W6: "My scripts" content (the formula editor) */
  extraTabs?: { scripts?: React.ReactNode };
  /** the page's own button style and icon (Daylight's chip) */
  buttonClassName?: string; icon?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [q, setQ] = useState("");
  const [tab, setTab] = useState<Tab>("technicals");
  const [sub, setSub] = useState<Sub>("indicators");
  const [favs, setFavs] = useState<string[]>(loadFavs);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [tplName, setTplName] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  useEffect(() => { getCatalog().then((r) => setCatalog(r.indicators)).catch(() => {}); }, []);
  useEffect(() => { if (open) listTemplates().then((r) => setTemplates(r.templates)).catch(() => {}); }, [open]);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open]);
  const byId = useMemo(() => Object.fromEntries(catalog.map((c) => [c.id, c])), [catalog]);
  const toggleFav = (id: string) => { const next = favs.includes(id) ? favs.filter((x) => x !== id) : [...favs, id]; setFavs(next); localStorage.setItem(FAV, JSON.stringify(next)); };

  const match = (c: CatalogItem) => !q || `${c.label} ${c.id} ${c.group}`.toLowerCase().includes(q.toLowerCase());
  const list = q ? catalog.filter((c) => match(c) && c.id !== "script")                                 // search runs across every tab
    : tab === "favorites" ? catalog.filter((c) => favs.includes(c.id))
    : tab === "technicals" ? catalog.filter((c) => (c.tab ?? "indicators") === sub)
    : tab === "fundamentals" ? catalog.filter((c) => c.tab === "fundamentals") : [];
  const groups = useMemo(() => {
    const g = new Map<string, CatalogItem[]>();
    for (const c of list) g.set(c.group, [...(g.get(c.group) ?? []), c]);
    return [...g.entries()];
  }, [list]);

  const add = (c: CatalogItem) => {
    onChange([...specs, { key: `${c.id}-${Date.now().toString(36)}`, id: c.id, params: { ...c.inputs }, color: PALETTE[specs.length % PALETTE.length], visible: true }]);
    setNote(`Added ${c.label}`);
  };
  const tabBtn = (on: boolean) => ({ color: on ? "var(--accent-gold-bright)" : "var(--text-secondary)", background: on ? "rgba(var(--accent-gold-rgb),0.12)" : undefined });
  const later = q ? null : tab === "technicals" ? LATER[sub] : LATER[tab];

  const dialog = open && createPortal(
    <div className="fixed inset-0 z-[80] flex items-start justify-center pt-16" style={{ background: "rgba(0,0,0,0.45)" }} onMouseDown={(e) => { if (e.target === e.currentTarget) setOpen(false); }}>
      <div role="dialog" aria-label="Indicators" className="w-[58rem] max-w-[95vw] h-[75vh] flex flex-col rounded-lg shadow-2xl text-sm" style={box}>
        <div className="flex items-center gap-3 px-4 py-3" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
          <p className="font-medium">Indicators, metrics and strategies</p>
          <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search" aria-label="Search indicators" className="px-2 py-1 rounded flex-1" style={box} />
          <button onClick={() => setOpen(false)} aria-label="Close" style={{ color: "var(--text-dim)" }}>✕</button>
        </div>
        <div className="flex flex-1 min-h-0">
          <nav className="w-44 shrink-0 p-2 flex flex-col gap-0.5" aria-label="Indicator tabs" style={{ borderRight: "1px solid var(--border-subtle)" }}>
            <p className="eyebrow px-2 pt-1">Personal</p>
            <div role="tablist" aria-label="Indicator lists" aria-orientation="vertical" className="flex flex-col gap-0.5">
            <button role="tab" aria-selected={tab === "favorites"} className="text-left px-2 py-1 rounded" style={tabBtn(tab === "favorites" && !q)} onClick={() => { setTab("favorites"); setQ(""); }}>Favorites ({favs.length})</button>
            <button role="tab" aria-selected={tab === "scripts"} className="text-left px-2 py-1 rounded" style={tabBtn(tab === "scripts" && !q)} onClick={() => { setTab("scripts"); setQ(""); }}>My scripts</button>
            <p className="eyebrow px-2 pt-3">Built-in</p>
            <button role="tab" aria-selected={tab === "technicals"} className="text-left px-2 py-1 rounded" style={tabBtn(tab === "technicals" && !q)} onClick={() => { setTab("technicals"); setQ(""); }}>Technicals</button>
            <button role="tab" aria-selected={tab === "fundamentals"} className="text-left px-2 py-1 rounded" style={tabBtn(tab === "fundamentals" && !q)} onClick={() => { setTab("fundamentals"); setQ(""); }}>Fundamentals</button></div>
            <div className="flex-1" />
            <p className="eyebrow px-2">On the chart ({specs.length})</p>
            <div className="overflow-auto max-h-48">
              {specs.map((s) => (
                <div key={s.key} className="flex items-center gap-1 px-2 py-0.5">
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ background: s.color }} />
                  <button className="flex-1 text-left truncate text-xs" onClick={() => setEditing(s.key)} title="Settings" style={{ color: s.visible ? "var(--text-primary)" : "var(--text-dim)" }}>{s.id === "script" ? String(s.params.name) : byId[s.id]?.label ?? s.id}</button>
                  <button className="text-xs" aria-label={`Remove ${byId[s.id]?.label ?? s.id}`} onClick={() => onChange(specs.filter((x) => x.key !== s.key))} style={{ color: "var(--accent-red)" }}>✕</button>
                </div>
              ))}
            </div>
          </nav>
          <div className="flex-1 min-w-0 flex flex-col">
            {tab === "technicals" && !q && (
              <div className="flex gap-1 px-3 py-2" role="tablist" aria-label="Technicals" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                {SUBS.map((x) => <button key={x.id} role="tab" aria-selected={sub === x.id} className="px-2 py-0.5 rounded" style={tabBtn(sub === x.id)} onClick={() => setSub(x.id)}>{x.label}</button>)}
              </div>
            )}
            <div className="flex-1 overflow-auto px-3 py-2">
              {tab === "scripts" && !q && (extraTabs?.scripts ?? <ScriptsTab onAdd={(x) => { onChange([...specs, { ...x, key: `script-${Date.now().toString(36)}`, color: PALETTE[specs.length % PALETTE.length] }]); setNote(`Added ${String(x.params.name)}`); }} />)}
              {later && <p style={{ color: "var(--text-dim)" }}>{later}</p>}
              {tab === "favorites" && !q && !favs.length && <p style={{ color: "var(--text-dim)" }}>Star an indicator to keep it here.</p>}
              {(q || tab !== "scripts") && groups.map(([g, items]) => (
                <div key={g} className="mb-2">
                  <p className="eyebrow mb-1">{g}</p>
                  {items.map((c) => {
                    const off = (c.intraday_only && !intraday) || (c.daily_only && intraday);
                    return (
                      <div key={c.id} className="flex items-center gap-2 rounded hover:bg-[rgba(var(--accent-gold-rgb),0.06)]">
                        <button aria-label={favs.includes(c.id) ? `Unstar ${c.label}` : `Star ${c.label}`} onClick={() => toggleFav(c.id)} className="px-1" style={{ color: favs.includes(c.id) ? "var(--accent-gold-bright)" : "var(--text-dim)" }}>{favs.includes(c.id) ? "★" : "☆"}</button>
                        <button onClick={() => add(c)} disabled={off} title={off ? (c.intraday_only ? "Needs an intraday timeframe" : "Needs a daily or longer timeframe") : c.note || c.label}
                                className="flex-1 text-left py-1 disabled:opacity-40" style={{ color: "var(--text-secondary)" }}>
                          {c.label}{c.note ? <span className="text-xs ml-2" style={{ color: "var(--text-dim)" }}>{c.note.length > 80 ? `${c.note.slice(0, 80)}…` : c.note}</span> : null}
                        </button>
                      </div>
                    );
                  })}
                </div>
              ))}
              {q && !list.length && <p style={{ color: "var(--text-dim)" }}>Nothing matches “{q}”.</p>}
            </div>
            <div className="px-3 py-2 flex flex-wrap items-center gap-2" style={{ borderTop: "1px solid var(--border-subtle)" }}>
              <span className="eyebrow">Templates</span>
              <input value={tplName} onChange={(e) => setTplName(e.target.value)} placeholder="Name this set" className="px-2 py-0.5 rounded w-40" style={box} />
              <button className="stage-pill" disabled={!tplName.trim() || !specs.length}
                      onClick={() => saveTemplate(tplName.trim(), specs).then(() => { setNote(`Saved “${tplName.trim()}”`); setTplName(""); return listTemplates(); }).then((r) => r && setTemplates(r.templates)).catch((e: Error) => setNote(e.message))}>Save</button>
              {templates.map((t) => (
                <span key={t.name} className="flex items-center gap-1 px-2 py-0.5 rounded" style={box}>
                  <button onClick={() => onChange(t.specs.map((s, i) => ({ ...s, key: `${s.id}-${Date.now().toString(36)}${i}` })))}>{t.name} ({t.specs.length})</button>
                  <button className="text-xs" aria-label={`Delete template ${t.name}`} style={{ color: "var(--accent-red)" }} onClick={() => deleteTemplate(t.name).then(() => setTemplates(templates.filter((x) => x.name !== t.name))).catch(() => {})}>✕</button>
                </span>
              ))}
              {note && <span className="text-xs ml-auto" style={{ color: "var(--text-dim)" }}>{note}</span>}
              {Object.entries(errors).filter(([k]) => k !== "_").slice(0, 2).map(([k, e]) => <span key={k} className="text-xs" style={{ color: "var(--accent-red)" }}>{byId[specs.find((s) => s.key === k)?.id ?? ""]?.label ?? k}: {e}</span>)}
            </div>
          </div>
        </div>
      </div>
    </div>, document.body);

  const edited = specs.find((s) => s.key === editing);
  return (
    <>
      <button className={buttonClassName} data-indicators-button aria-pressed={open} onClick={() => setOpen(!open)}>{icon}<span className="lbl">Indicators{specs.length ? ` (${specs.length})` : ""}</span>{icon && specs.length ? <span className="lbl-n">{specs.length}</span> : null}</button>
      {dialog}
      {edited && <IndicatorSettings spec={edited} item={byId[edited.id]} others={specs.filter((s) => s.key !== edited.key)} labelOf={(id) => byId[id]?.label ?? id}
                                    onChange={(n) => onChange(specs.map((s) => (s.key === n.key ? n : s)))} onClose={() => setEditing(null)} />}
    </>
  );
}
