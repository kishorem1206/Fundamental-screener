// The assistant's own screen (Daylight phase 12, 8 Dec 2026; the user's mockups 11-ai-assistant-empty and 12-ai-assistant-chat).
// It answers from the app's readings, runs scans and full analyses and opens pages, typed or spoken. Answers stream: the
// tool steps tick off while they run, then the prose and the blocks the backend built from the tool results (stock card,
// dated readings, scan tables, sources). Conversations are saved on the backend.
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Loader2 } from "lucide-react";
import type { AnswerBlock, AnswerStep, AssistantAction, ChatMessage, ChatSession } from "../technical/types";
import { createChatSession, deleteChatSession, getChatMessages, listChatSessionsMany, streamChatMessage } from "../technical/api";
import { useVoiceInput } from "./useVoiceInput";
import type { Section } from "../../app/TopBar";
import type { Stock } from "../../types";
import { findStocks } from "../../app/stockSearch";
import { api } from "../../api";
import { req } from "../../api/client";
import { readParam, writeParams } from "../../app/urlState";
import { openOnPage } from "../../shared/components/StockGlance";
import { showPicked, Slot } from "../../daylight/AppFrame";
import { useSide } from "../../daylight/WorkspaceSwitch";
import { Tag } from "../../daylight/components";
import { NavIcon } from "../../daylight/icons";
import { CompareTable, ReadingsTable, ScanTable, SourceChips, StockCard, shortDay } from "./AnswerBlocks";
import "./assistant.css";

// ── icons (stroke icons in the app's style; no emoji) ──────────────────────────────────────────────────────────
const I = (d: ReactNode, size = 16, w = 1.8) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" aria-hidden>{d}</svg>);
const Ico = {
  spark: (s = 16) => I(<><path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z" /><path d="M20 2v4" /><path d="M22 4h-4" /><circle cx="4" cy="20" r="2" /></>, s),
  at: () => I(<><circle cx="12" cy="12" r="4" /><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8" /></>, 13),
  slash: () => I(<path d="M16 3 8 21" />, 13),
  down: () => I(<path d="m6 9 6 6 6-6" />, 12),
  mic: () => I(<><rect x="9" y="2" width="6" height="12" rx="3" /><path d="M5 10a7 7 0 0 0 14 0" /><path d="M12 17v4" /></>, 17),
  send: () => I(<><path d="M12 19V5" /><path d="m5 12 7-7 7 7" /></>, 18, 2),
  stop: () => <svg width={14} height={14} viewBox="0 0 24 24" aria-hidden><rect x="5" y="5" width="14" height="14" rx="2" fill="currentColor" /></svg>,
  check: () => I(<path d="M20 6 9 17l-5-5" />, 13, 2),
  plus: () => I(<path d="M12 5v14M5 12h14" />, 14, 2),
  chart: () => I(<><path d="M9 5v4" /><rect width="4" height="6" x="7" y="9" rx="1" /><path d="M9 15v2" /><path d="M17 3v2" /><rect width="4" height="8" x="15" y="5" rx="1" /><path d="M17 13v3" /><path d="M3 3v16a2 2 0 0 0 2 2h16" /></>, 15),
  grid: () => I(<><rect width="7" height="7" x="3" y="3" rx="1" /><rect width="7" height="7" x="14" y="3" rx="1" /><rect width="7" height="7" x="14" y="14" rx="1" /><rect width="7" height="7" x="3" y="14" rx="1" /></>, 15),
  star: () => I(<path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9Z" />, 15),
  bell: () => I(<><path d="M6 17V11a6 6 0 0 1 12 0v6l1.8 2.4H4.2Z" /><path d="M10 21a2 2 0 0 0 4 0" /></>, 15),
  copy: () => I(<><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" /></>, 16),
  again: () => I(<><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8" /><path d="M21 3v5h-5" /><path d="M21 12a9 9 0 0 1-15.5 6.2L3 16" /><path d="M3 21v-5h5" /></>, 16),
  download: () => I(<><path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M5 21h14" /></>, 17),
  link: () => I(<><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7" /><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7" /></>, 17),
  scan: () => I(<><path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2" /><path d="M7 12h10" /></>, 15),
  book: () => I(<><path d="M12 6v14" /><path d="M3 5h6a3 3 0 0 1 3 3 3 3 0 0 1 3-3h6v13h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3H3Z" /></>, 15),
  compare: () => I(<><path d="M8 3v18M16 3v18" /><path d="m4 8 4-4 4 4" /><path d="m12 16 4 4 4-4" /></>, 15),
};

// ── commands: each maps to tools the backend already has (tools.py); nothing here invents one ─────────────────────
const COMMANDS: { cmd: string; what: string; ask: (rest: string) => string }[] = [
  { cmd: "/scan", what: "run a screener", ask: (r) => `Run a scan: ${r}` },
  { cmd: "/analyse", what: "one stock, every reading", ask: (r) => `How does ${r} look? Show every reading.` },
  { cmd: "/compare", what: "two or more stocks", ask: (r) => `Compare ${r} on the same readings.` },
  { cmd: "/explain", what: "why a score came out", ask: (r) => `Explain why ${r} came out as it did, from its readings.` },
  { cmd: "/open", what: "jump to a page", ask: (r) => `Open the ${r} page.` },
];
const CAPABILITIES: { title: string; sub: string; icon: () => ReactNode; examples: string[] }[] = [
  { title: "Analyse a stock", sub: "Every reading, with dates", icon: Ico.chart, examples: ["How does Petronet look?", "Try full analysis of HCL Tech"] },
  { title: "Scan the market", sub: "Runs the screeners for you", icon: Ico.scan, examples: ["Show the top Pre-Breakout stocks", "Show me oversold stocks in Nifty 50"] },
  { title: "Explain a reading", sub: "Why a score or class came out", icon: Ico.book, examples: ["Why is ACE High Priority?", "What is the market condition now?"] },
  { title: "Compare", sub: "Side by side, on the same readings", icon: Ico.compare, examples: ["Compare TCS and Infosys", "Top CANSLIM scores"] },
];
const UNIVERSES: [string, string][] = [["all_stocks", "All stocks"], ["nifty_total_market", "Nifty Total Market"], ["nifty_500", "Nifty 500"], ["nifty_50", "Nifty 50"]];
const UNIVERSE_KEY = "ai-universe";

// ── markdown-lite for the model's prose and old plain-text answers ───────────────────────────────────────────────
function renderContent(text: string) {
  return text.split("\n").map((line, i) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g).map((p, j) => (p.startsWith("**") && p.endsWith("**") ? <b key={j} style={{ fontWeight: 600 }}>{p.slice(2, -2)}</b> : p));
    if (line.startsWith("## ") || line.startsWith("# ")) return <p key={i} style={{ fontWeight: 600, marginTop: 8 }}>{line.replace(/^#+ /, "")}</p>;
    if (/^(- |\* |\d+\.\s)/.test(line)) return <p key={i} style={{ paddingLeft: 14, textIndent: -10 }}>• {parts.map((p) => (typeof p === "string" ? p.replace(/^(- |\* )/, "") : p))}</p>;
    if (!line.trim()) return <div key={i} style={{ height: 8 }} />;
    return <p key={i}>{parts}</p>;
  });
}

const dayGroup = (iso: string) => {
  const d = new Date(iso), now = new Date();
  const start = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(now) - start(d)) / 86400000);
  return diff <= 0 ? "Today" : diff === 1 ? "Yesterday" : "Earlier";
};
const readingsUsed = (m: ChatMessage) => (m.blocks ?? []).reduce((n, b) => n + (b.type === "readings" ? b.rows.length : 0), 0);
const stepsText = (steps: AnswerStep[], m?: ChatMessage) => {
  const n = m ? readingsUsed(m) : 0;
  const secs = ((m?.ms ?? steps.reduce((t, s) => t + s.ms, 0)) / 1000).toFixed(1);
  return `${n ? `Read ${n} readings` : `${steps.length} step${steps.length === 1 ? "" : "s"}`} · ${secs} s`;
};

// ── one answer ───────────────────────────────────────────────────────────────────────────────────────────────────
function Answer({ m, onAsk, onAction, onRegenerate, last, tr }: { tr: boolean;
  m: ChatMessage; onAsk: (text: string, stock?: string) => void; onAction: (a: AssistantAction) => void; onRegenerate?: () => void; last: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const blocks = m.blocks ?? [];
  const cards = blocks.filter((b): b is Extract<AnswerBlock, { type: "stock_card" }> => b.type === "stock_card");
  const readings = blocks.filter((b): b is Extract<AnswerBlock, { type: "readings" }> => b.type === "readings");
  const tables = blocks.filter((b): b is Extract<AnswerBlock, { type: "table" }> => b.type === "table");
  const sources = blocks.find((b): b is Extract<AnswerBlock, { type: "sources" }> => b.type === "sources");
  // with a table, the stored plain-text list is the fallback for old chats; the table shows it here
  const prose = tables.length ? m.content.split("\n").filter((l) => !/^(- |\* )/.test(l) && !/^…and \d+ more/.test(l.trim())).join("\n").trim() : m.content;
  const compare = readings.length >= 2;
  const watch = async (stockId: string) => { try { await api.stageWatch(stockId, true); } catch { /* shown by the button state only */ } };
  const [watched, setWatched] = useState<string[]>([]);
  const first = cards[0];
  return (
    <div className="r ai-answer" style={{ gap: 12, alignItems: "flex-start", marginTop: 18 }}>
      <span className="ai-badge" aria-hidden>{Ico.spark(15)}</span>
      <div style={{ flex: 1, minWidth: 0 }}>
        {(m.steps?.length ?? 0) > 0 && (
          <div className="r" style={{ gap: 8 }}>
            <button className="ai-mini card" aria-expanded={open} onClick={() => setOpen(!open)}>{Ico.check()}{stepsText(m.steps!, m)} {Ico.down()}</button>
            <span className="mut" style={{ fontSize: 11 }}>from the app, not the web</span>
          </div>)}
        {open && <div className="ai-steps">{m.steps!.map((s, i) => <div key={i} className="ai-step"><i className={s.ok ? "" : "bad"}>{s.ok ? "✓" : "!"}</i>{s.label}<span className="mut">{(s.ms / 1000).toFixed(1)} s</span></div>)}</div>}
        <div className="ai-prose">{renderContent(prose)}</div>
        {tr && (cards.length > 0 || readings.length > 0 || tables.length > 0) && <h3 className="ai-ev">What the app's own pages say</h3>}
        {cards.length > 0 && !compare && cards.map((c) => {
          const r = readings.find((x) => x.symbol === c.symbol);
          return <div key={c.symbol} className="r ai-row">{<StockCard b={c} />}{r && <ReadingsTable b={r} />}</div>;
        })}
        {compare && <>
          <div className="r ai-row">{cards.slice(0, 3).map((c) => <StockCard key={c.symbol} b={c} />)}</div>
          <div className="ai-row"><CompareTable items={readings} /></div>
        </>}
        {tables.map((t, i) => (
          <div key={i} className="ai-row"><ScanTable b={t} onStock={(s) => onAsk(`How does ${s} look?`, s)}
            onOpen={() => { writeParams(t.link.tab ? { tab: t.link.tab } : {}); onAction({ type: "page", label: t.title, page: t.link.section as Section }); }} /></div>))}
        {(first || (m.actions ?? []).some((a) => a.type !== "page" && !a.go)) && (
          <div className="r" style={{ gap: 6, marginTop: 12, flexWrap: "wrap" }}>
            {first && <>
              <button className="dl-btn panel ai-act" onClick={() => openOnPage({ section: "technical", stock_id: first.stock_id, symbol: first.symbol, company_name: first.company, sector: first.sector })}>{Ico.chart()}Open chart</button>
              <button className="dl-btn panel ai-act" onClick={() => onAsk(`Try full analysis of ${first.symbol}`, first.symbol)} title="Opens it if one finished in the last day; otherwise starts it">{Ico.grid()}Full analysis</button>
              <button className="dl-btn panel ai-act" aria-pressed={watched.includes(first.stock_id)} onClick={() => void watch(first.stock_id).then(() => setWatched((w) => [...w, first.stock_id]))}>{Ico.star()}{watched.includes(first.stock_id) ? "On the watchlist" : "Watchlist"}</button>
              <button className="dl-btn panel ai-act" title="Alerts are set on the chart: this opens it" onClick={() => openOnPage({ section: "technical", stock_id: first.stock_id, symbol: first.symbol, company_name: first.company, sector: first.sector })}>{Ico.bell()}Set alert</button>
            </>}
            {(m.actions ?? []).filter((a) => a.type !== "page" && !a.go).map((a) => <button key={a.label} className="dl-btn panel ai-act" onClick={() => onAction(a)}>{a.label}</button>)}
          </div>)}
        {sources && sources.items.length > 0 && <div style={{ marginTop: 12 }}><SourceChips b={sources} onOpen={(s) => {
          const card = cards.find((c) => c.symbol === s.symbol);
          if (card && (s.section === "stages" || s.section === "trendlines" || s.section === "technical"))
            openOnPage({ section: s.section, stock_id: card.stock_id, symbol: card.symbol, company_name: card.company, sector: card.sector });
          else onAction({ type: "page", label: s.page, page: s.section as Section });
        }} /></div>}
        <div className="r" style={{ gap: 2, marginTop: 8, color: "var(--muted)" }}>
          <button className="dl-ic" title={copied ? "Copied" : "Copy the answer"} aria-label="Copy the answer" onClick={() => { void navigator.clipboard?.writeText(m.content); setCopied(true); window.setTimeout(() => setCopied(false), 1500); }}>{copied ? Ico.check() : Ico.copy()}</button>
          {last && onRegenerate && <button className="dl-ic" title="Ask again" aria-label="Ask again" onClick={onRegenerate}>{Ico.again()}</button>}
        </div>
      </div>
    </div>
  );
}

/** The answer while it is being worked out: the steps tick off as the tools run; skeleton rows below. */
function Working({ steps, running }: { steps: AnswerStep[]; running: string | null }) {
  return (
    <div className="r ai-answer" style={{ gap: 12, alignItems: "flex-start", marginTop: 18 }} aria-live="polite">
      <span className="ai-badge" aria-hidden>{Ico.spark(15)}</span>
      <div style={{ flex: 1 }}>
        <div className="r" style={{ gap: 8 }}><span className="ai-mini card"><Loader2 className="h-3 w-3 animate-spin" />{running ? `${running}…` : steps.length ? stepsText(steps) : "Reading the app…"}</span>
          <span className="mut" style={{ fontSize: 11 }}>from the app, not the web</span></div>
        {steps.length > 0 && <div className="ai-steps">{steps.map((s, i) => <div key={i} className="ai-step"><i>✓</i>{s.label}<span className="mut">{(s.ms / 1000).toFixed(1)} s</span></div>)}</div>}
        <div className="ai-skel" style={{ height: 14, width: "70%", marginTop: 14 }} /><div className="ai-skel" style={{ height: 14, width: "52%", marginTop: 8 }} />
      </div>
    </div>
  );
}

// ── the composer ─────────────────────────────────────────────────────────────────────────────────────────────────
function Composer({ scope, value, setValue, onSend, onStop, busy, stocks, setStocks, allStocks, universe, setUniverse, voice, placeholder, inputRef, large }: {
  value: string; setValue: (v: string) => void; onSend: () => void; onStop: () => void; busy: boolean;
  stocks: Stock[]; setStocks: (s: Stock[]) => void; allStocks: Stock[]; universe: string; setUniverse: (u: string) => void;
  voice: ReturnType<typeof useVoiceInput>; placeholder: string; inputRef: React.RefObject<HTMLTextAreaElement>; large?: boolean; scope?: ReactNode;
}) {
  const [hi, setHi] = useState(0);
  const [uniOpen, setUniOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const mention = /(?:^|\s)@([\w&.-]*)$/.exec(value);
  const command = /^\/(\w*)$/.exec(value);
  const people = mention ? findStocks(allStocks, mention[1] || "a", 6).filter(() => mention[1].length > 0) : [];
  const cmds = command ? COMMANDS.filter((c) => c.cmd.slice(1).startsWith(command[1].toLowerCase())) : [];
  const listening = voice.state === "listening", reading = voice.state === "working";
  useEffect(() => setHi(0), [value]);
  const pickStock = (s: Stock) => {
    if (!stocks.some((x) => x.id === s.id)) setStocks([...stocks, s].slice(0, 4));
    setValue(value.replace(/@[\w&.-]*$/, "").replace(/\s+$/, "") + (value.replace(/@[\w&.-]*$/, "").trim() ? " " : ""));
    inputRef.current?.focus();
  };
  const pickCmd = (c: (typeof COMMANDS)[number]) => { setValue(`${c.cmd} `); inputRef.current?.focus(); };
  const pop = people.length ? "stocks" : cmds.length ? "cmds" : null;
  const n = pop === "stocks" ? people.length : cmds.length;
  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (pop && (e.key === "ArrowDown" || e.key === "ArrowUp")) { e.preventDefault(); setHi((h) => (h + (e.key === "ArrowDown" ? 1 : n - 1)) % n); return; }
    if (pop && (e.key === "Enter" || e.key === "Tab")) { e.preventDefault(); if (pop === "stocks") pickStock(people[hi]); else pickCmd(cmds[hi]); return; }
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); onSend(); }
    if (e.key === "Escape" && busy) { e.preventDefault(); onStop(); }
    if (e.key === "Backspace" && !value && stocks.length) setStocks(stocks.slice(0, -1));
  };
  return (
    <div className={`ai-compose${large ? " large" : ""}`} ref={box}>
      <textarea ref={inputRef} rows={1} value={value} aria-label="Message" onKeyDown={onKey}
                placeholder={listening ? "Listening…" : reading ? "Reading what you said…" : placeholder}
                onChange={(e) => { setValue(e.target.value); const t = e.currentTarget; t.style.height = "auto"; t.style.height = `${Math.min(t.scrollHeight, 140)}px`; }} />
      {pop && (
        <div className="dl-pop ai-pop" role="listbox" aria-label={pop === "stocks" ? "Stocks" : "Commands"}>
          {pop === "stocks" ? people.map((s, i) => (
            <button key={s.id} role="option" aria-selected={i === hi} className="dl-menu-item" onMouseDown={(e) => { e.preventDefault(); pickStock(s); }}>
              <b style={{ fontWeight: 600 }}>{s.symbol}</b> <span className="mut">· {s.company_name}</span></button>))
            : cmds.map((c, i) => (
            <button key={c.cmd} role="option" aria-selected={i === hi} className="dl-menu-item" onMouseDown={(e) => { e.preventDefault(); pickCmd(c); }}>
              <b style={{ fontWeight: 600 }}>{c.cmd}</b> <span className="mut">· {c.what}</span></button>))}
        </div>)}
      <div className="r" style={{ justifyContent: "space-between", marginTop: 8, gap: 8 }}>
        <div className="r" style={{ gap: 6, flexWrap: "wrap" }}>
          {stocks.map((s) => (
            <span key={s.id} className="ai-mini sel">{Ico.at()}{s.symbol}<button aria-label={`Remove ${s.symbol}`} onClick={() => setStocks(stocks.filter((x) => x.id !== s.id))}>×</button></span>))}
          <button className="ai-mini" onClick={() => { setValue(`${value}${value && !value.endsWith(" ") ? " " : ""}@`); inputRef.current?.focus(); }} title="Name a stock (@)">{Ico.at()}Stock</button>
          <button className="ai-mini" onClick={() => { setValue("/"); inputRef.current?.focus(); }} title="Pick a command (/)">{Ico.slash()}Command</button>
          <span style={{ position: "relative" }}>
            <button className="ai-mini" aria-expanded={uniOpen} onClick={() => setUniOpen(!uniOpen)} title="Which stocks a scan covers">Universe · {UNIVERSES.find((u) => u[0] === universe)?.[1]} {Ico.down()}</button>
            {uniOpen && <div className="dl-pop" role="menu" style={{ bottom: 38, left: 0, minWidth: 200, padding: 6 }}>
              {UNIVERSES.map(([id, l]) => <button key={id} role="menuitemradio" aria-checked={id === universe} className="dl-menu-item" onClick={() => { setUniverse(id); setUniOpen(false); }}>{l}</button>)}</div>}
          </span>
        </div>
        <div className="r" style={{ gap: 8 }}>
          {voice.supported && (
            <button className={`ai-round mic${listening ? " on" : ""}`} onClick={voice.toggle} disabled={reading || busy} aria-label={listening ? "Stop listening" : "Speak"} title={listening ? "Stop listening" : "Speak"}>
              {listening ? <span className="ai-wave" aria-hidden><i /><i /><i /><i /></span> : reading ? <Loader2 className="h-4 w-4 animate-spin" /> : Ico.mic()}
            </button>)}
          {busy
            ? <button className="ai-round go" onClick={onStop} aria-label="Stop the answer (Esc)" title="Stop the answer (Esc)">{Ico.stop()}</button>
            : <button className="ai-round go" onClick={onSend} disabled={!value.trim()} aria-label="Send (Enter)" title="Send (Enter)">{Ico.send()}</button>}
        </div>
      </div>
      {voice.error && <div className="dl-note" style={{ marginTop: 6 }}>{voice.error}</div>}
      {scope}
    </div>
  );
}

// ── the page ─────────────────────────────────────────────────────────────────────────────────────────────────────
type MarketChips = { condition?: string; asOf?: string; adv?: number; dec?: number; nifty?: number | null; preBreakout?: number };

export default function AssistantPage({ onPage, onWatch, onView, active = true, allStocks = [] }: {
  onPage: (page: Section) => void; onWatch: (id: string) => void; onView: (id: string) => void; active?: boolean; allStocks?: Stock[];
}) {
  const tr = useSide().side === "trading";
  const [sure, setSure] = useState<string | null>(null);      // the chat whose deletion was asked once (Trading)
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeId, setActiveId] = useState<string | null>(() => readParam("chat"));
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [liveSteps, setLiveSteps] = useState<AnswerStep[]>([]);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mentions, setMentions] = useState<Stock[]>([]);
  const [focus, setFocus] = useState<{ stock_id: string; symbol: string; company: string; cap: number | null; cls: string | null } | null>(null);
  const [universe, setUniverseState] = useState(() => { try { return localStorage.getItem(UNIVERSE_KEY) ?? "all_stocks"; } catch { return "all_stocks"; } });
  const [search, setSearch] = useState("");
  const [market, setMarket] = useState<MarketChips>({});
  const abort = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const setUniverse = (u: string) => { setUniverseState(u); try { localStorage.setItem(UNIVERSE_KEY, u); } catch { /* private window */ } };

  const follow = useCallback((a: AssistantAction) => {
    if (a.type === "page" && a.page) onPage(a.page);
    else if (a.type === "watch" && a.analysis_id) onWatch(a.analysis_id);
    else if (a.type === "view" && a.analysis_id) onView(a.analysis_id);
  }, [onPage, onWatch, onView]);

  const loadSessions = useCallback(() => listChatSessionsMany(100).then(setSessions).catch(() => setSessions([])), []);
  useEffect(() => { void loadSessions(); }, [loadSessions]);
  // a chat made by sending its first message already holds that message here: loading it would race the answer
  const fresh = useRef<string | null>(null);
  useEffect(() => {
    if (!activeId) { setMessages([]); return; }
    if (fresh.current === activeId) { fresh.current = null; return; }
    getChatMessages(activeId).then(setMessages).catch(() => setMessages([]));
  }, [activeId]);
  useEffect(() => { if (active) writeParams({ chat: activeId }); }, [activeId, active]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, sending, liveSteps]);

  // the stock in focus: the last one an answer showed (follow-ups use it until cleared)
  useEffect(() => {
    const last = [...messages].reverse().find((m) => m.blocks?.some((b) => b.type === "stock_card"));
    const card = last?.blocks?.find((b): b is Extract<AnswerBlock, { type: "stock_card" }> => b.type === "stock_card");
    if (card) setFocus({ stock_id: card.stock_id, symbol: card.symbol, company: card.company, cap: card.market_cap_cr, cls: card.research_class });
  }, [messages]);

  // live chips for the empty state, each from an existing endpoint; a chip whose call fails is not shown
  useEffect(() => {
    if (!active) return;
    req<{ condition: string; as_of: string; breadth: { advances: number; declines: number } }>("/market/overview?benchmark=Nifty%2050")
      .then((o) => setMarket((m) => ({ ...m, condition: o.condition, asOf: o.as_of, adv: o.breadth?.advances, dec: o.breadth?.declines }))).catch(() => {});
    req<{ quotes: Record<string, { chg_pct: number | null }> }>(`/technical/chart/quotes?symbols=${encodeURIComponent("IDX:Nifty 50")}`)
      .then((q) => setMarket((m) => ({ ...m, nifty: q.quotes["IDX:Nifty 50"]?.chg_pct ?? null }))).catch(() => {});
    req<{ statuses: Record<string, number> }>("/trendlines/overview?timeframe=1W")
      .then((t) => setMarket((m) => ({ ...m, preBreakout: t.statuses?.PRE_BREAKOUT }))).catch(() => {});
  }, [active]);

  // ⌘J searches the chats; Esc stops an answer
  useEffect(() => {
    if (!active) return;
    const key = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.code === "KeyJ") { e.preventDefault(); searchRef.current?.focus(); }
      if (e.key === "Escape" && abort.current) stop();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });

  const stop = () => { abort.current?.abort(); abort.current = null; setSending(false); setRunning(null); setLiveSteps([]); if (activeId) setTimeout(() => getChatMessages(activeId).then(setMessages).catch(() => {}), 1500); };

  const newChat = () => { stop(); setActiveId(null); setMessages([]); setFocus(null); setMentions([]); setInput(""); inputRef.current?.focus(); };
  const removeChat = async (id: string) => {
    await deleteChatSession(id);
    setSessions((prev) => prev.filter((s) => s.id !== id));
    if (activeId === id) newChat();
  };

  const send = async (override?: string, stock?: string) => {
    const raw = (override ?? input).trim();
    if (!raw || sending) return;
    const cmd = COMMANDS.find((c) => raw === c.cmd || raw.startsWith(`${c.cmd} `));
    const text = cmd ? cmd.ask(raw.slice(cmd.cmd.length).trim() || (mentions.map((m) => m.symbol).join(" and ") || focus?.symbol || "")) : raw;
    const stocks = [...new Set([...mentions.map((m) => m.symbol), ...(stock ? [stock] : []), ...(focus && !mentions.length && !stock ? [focus.symbol] : [])])];
    let sessionId = activeId;
    if (!sessionId) {
      const s = await createChatSession();
      setSessions((prev) => [s, ...prev]);
      fresh.current = s.id;
      setActiveId(s.id);
      sessionId = s.id;
    }
    const temp: ChatMessage = { id: `tmp-${Date.now()}`, session_id: sessionId, role: "user", content: text, llm_intent_type: null, created_at: new Date().toISOString() };
    setMessages((prev) => [...prev, temp]);
    setInput(""); setMentions([]); setSending(true); setError(null); setLiveSteps([]); setRunning(null);
    if (inputRef.current) inputRef.current.style.height = "auto";
    const ctl = new AbortController(); abort.current = ctl;
    try {
      await streamChatMessage(sessionId, { message: text, stocks, universe }, (e) => {
        if (e.type === "step_start") setRunning(e.label);
        else if (e.type === "step_done") { setRunning(null); setLiveSteps((s) => [...s, { tool: e.tool, label: e.label, ms: e.ms, ok: e.ok }]); }
        else if (e.type === "error") setError(e.detail);
        else if (e.type === "done") {
          const reply = { ...e.message, id: `a-${Date.now()}`, llm_intent_type: null, created_at: new Date().toISOString() } as ChatMessage;
          setMessages((prev) => [...prev, reply]);
          reply.actions?.filter((a) => a.type === "page" || a.go).forEach(follow);
        }
      }, ctl.signal);
      void loadSessions();
    } catch (e) {
      if (!(e instanceof DOMException && e.name === "AbortError")) setError(e instanceof Error ? e.message : "Failed to send message");
    } finally {
      if (abort.current === ctl) abort.current = null;
      setSending(false); setRunning(null); setLiveSteps([]);
    }
  };
  const sendLatest = useRef(send);
  sendLatest.current = send;
  const voice = useVoiceInput(useCallback((text: string) => void sendLatest.current(text), []));

  const session = sessions.find((s) => s.id === activeId);
  const lastUser = [...messages].reverse().find((m) => m.role === "user");
  const lastAnswer = [...messages].reverse().find((m) => m.role === "assistant");
  const used = messages.reduce((n, m) => n + readingsUsed(m), 0);
  const followUps = useMemo(() => {
    if (!lastAnswer || sending) return [];
    const card = lastAnswer.blocks?.find((b): b is Extract<AnswerBlock, { type: "stock_card" }> => b.type === "stock_card");
    if (card) return [`Is ${card.symbol}'s full analysis done?`, `Live price of ${card.symbol}`, "Show the top Pre-Breakout stocks"];
    if (lastAnswer.blocks?.some((b) => b.type === "table")) return ["What is the market condition now?", "Top CANSLIM scores"];
    return [];
  }, [lastAnswer, sending]);
  const groups = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = sessions.filter((s) => !q || (s.title ?? "New chat").toLowerCase().includes(q));
    return (["Today", "Yesterday", "Earlier"] as const).map((g) => ({ g, items: list.filter((s) => dayGroup(s.last_active_at ?? s.created_at) === g) })).filter((x) => x.items.length);
  }, [sessions, search]);
  const exportChat = () => {
    const md = [`# ${session?.title ?? "Chat"}`, "", ...messages.map((m) => `**${m.role === "user" ? "You" : "Assistant"}:** ${m.content}`)].join("\n\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
    a.download = `${(session?.title ?? "chat").replace(/[^\w]+/g, "-").slice(0, 40)}.md`; a.click(); URL.revokeObjectURL(a.href);
  };
  const [linked, setLinked] = useState(false);
  const copyLink = () => { if (!activeId) return; void navigator.clipboard?.writeText(`${location.origin}/?section=assistant&chat=${activeId}`); setLinked(true); window.setTimeout(() => setLinked(false), 1500); };

  // what the next question covers, said before it is asked
  const about = mentions.length ? mentions.map((m) => m.symbol).join(", ") : focus ? `${focus.symbol}, from this chat` : "none named yet";
  const scope = (
    <dl className="ai-scope" aria-label="What the next question covers">
      <div><dt>Stock</dt><dd>{about}</dd></div>
      <div><dt>Scans cover</dt><dd>{UNIVERSES.find((u) => u[0] === universe)?.[1]}</dd></div>
      <div><dt>Prices to</dt><dd>{market.asOf ? `${shortDay(market.asOf)} ${market.asOf.slice(0, 4)}` : "date not read yet"}</dd></div>
      <div><dt>Asks an AI</dt><dd>only when you send</dd></div>
    </dl>);
  const composer = (large: boolean) => (
    <Composer value={input} setValue={setInput} onSend={() => void send()} onStop={stop} busy={sending} stocks={mentions} setStocks={setMentions} allStocks={allStocks}
              universe={universe} setUniverse={setUniverse} voice={voice} inputRef={inputRef} large={large} scope={tr ? scope : undefined}
              placeholder={large ? "Ask about a stock, a screen or a reading…  @ for a stock, / for a command" : "Ask a follow-up…"} />
  );
  const showEmpty = !activeId && messages.length === 0 && !sending;
  const asked = (text: string) => void send(text);

  return (
    <>
      {active && <>
        <Slot name="top"><span className="mut" style={{ fontSize: 12.5, whiteSpace: "nowrap", padding: "0 6px" }}>{market.asOf ? `Prices to ${shortDay(market.asOf)} · ` : ""}a research tool, not buy or sell calls</span></Slot>
        <Slot name="info"><p className="mut" style={{ marginTop: 8 }}>It reads the app's own scores and screens, runs scans and full analyses, and opens pages. Every reading shows its own date.
          It cannot place, change or cancel orders. Speech by Whisper, on Groq.</p></Slot>
        <Slot name="right" label="Chats">
          {activeId && focus && (
            <div className="dl-card" style={{ padding: "16px 18px" }} aria-label="In focus">
              <div className="r" style={{ justifyContent: "space-between" }}><span className="t">In focus</span><button className="mut" style={{ fontSize: 12 }} onClick={() => setFocus(null)}>Clear</button></div>
              <div className="r" style={{ gap: 10, marginTop: 12 }}>
                <span className="dl-av" aria-hidden>{focus.symbol.slice(0, 1)}</span>
                <div style={{ flex: 1, minWidth: 0 }}><div style={{ fontWeight: 600 }}>{focus.symbol}</div>
                  <div className="mut" style={{ fontSize: 11, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>NSE{focus.cap != null ? ` · market cap ₹${Math.round(focus.cap).toLocaleString("en-IN")} Cr` : ` · ${focus.company}`}</div></div>
                {focus.cls && <Tag tone={focus.cls === "High Priority" || focus.cls === "Strong Candidate" || focus.cls === "Watchlist" ? "blue" : undefined}>{focus.cls}</Tag>}
              </div>
              <div className="dl-note" style={{ marginTop: 10 }}>Follow-ups use this stock until you clear it or mention another with @.</div>
            </div>)}
          <div className="dl-card ai-chats" aria-label="Chats">
            <div className="r" style={{ justifyContent: "space-between", padding: "0 6px" }}><span className="t">Chats</span>
              <button className="dl-btn dark" style={{ height: 32, padding: "0 12px", fontSize: 12 }} onClick={() => { newChat(); if (tr) showPicked(); }}>{Ico.plus()}New chat</button></div>
            <label className="dl-field" style={{ margin: "12px 6px 0" }}><NavIcon.search />
              <input ref={searchRef} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search chats" aria-label="Search chats" />
              <span style={{ background: "var(--kbd)", borderRadius: 6, padding: "1px 6px", fontSize: 11 }}>⌘J</span></label>
            <div className="ai-hist">
              {!sessions.length && <div className="mut" style={{ padding: "12px 10px", fontSize: 12 }}>No chats yet</div>}
              {tr && sessions.length > 0 && !groups.length && <div className="mut" style={{ padding: "12px 10px", fontSize: 13 }}>No chat has “{search.trim()}” in its name. <button className="dl-link" onClick={() => setSearch("")}>Show all</button></div>}
              {groups.map(({ g, items }) => (
                <div key={g}><div className="mut" style={{ fontSize: 11, margin: "12px 10px 4px" }}>{g}</div>
                  {items.map((s) => (
                    <div key={s.id} className={`ai-h${s.id === activeId ? " on" : ""}`}>
                      <button aria-current={tr && s.id === activeId ? "true" : undefined} onClick={() => { if (s.id !== activeId) { stop(); setActiveId(s.id); } if (tr) showPicked(); }} title={s.title ?? "New chat"}>{s.title ?? "New chat"}</button>
                      {tr && sure === s.id
                        ? <button className="sure" autoFocus onBlur={() => setSure(null)} onClick={() => { setSure(null); void removeChat(s.id); }}>Delete?</button>
                        : <button className="del" aria-label={`Delete ${s.title ?? "chat"}`} title="Delete" onClick={() => (tr ? setSure(s.id) : void removeChat(s.id))}>×</button>}
                    </div>))}
                </div>))}
            </div>
          </div>
          {!activeId && (
            <div className="dl-card" aria-label="Commands">
              <div className="t" style={{ marginBottom: 8 }}>Commands</div>
              {COMMANDS.map((c) => (
                <button key={c.cmd} className="r ai-cmd" onClick={() => { if (tr) showPicked(); setInput(`${c.cmd} `); inputRef.current?.focus(); }}>
                  <span className="dl-hc q4" style={{ minWidth: 74, justifyContent: "start" }}>{c.cmd}</span><span className="mut" style={{ fontSize: 12 }}>{c.what}</span></button>))}
            </div>)}
        </Slot>
      </>}

      <div className="ai-panel">
        {activeId && (
          <div className="ai-title">
            <div className="r" style={{ gap: 10, minWidth: 0 }}><span style={{ fontWeight: 600, fontSize: 14, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{session?.title ?? "New chat"}</span>
              <span className="mut" style={{ fontSize: 11, whiteSpace: "nowrap" }}>{messages.length} message{messages.length === 1 ? "" : "s"}{used ? ` · ${used} readings used` : ""}</span></div>
            <div className="r" style={{ gap: 4 }}>
              <button className="dl-ic" title="Download the chat" aria-label="Download the chat" onClick={exportChat}>{Ico.download()}</button>
              <button className="dl-ic" title={linked ? "Link copied" : "Copy a link to this chat"} aria-label="Copy a link to this chat" onClick={copyLink}>{linked ? Ico.check() : Ico.link()}</button>
            </div>
          </div>)}

        {showEmpty ? (
          <div className="ai-empty">
            <span className="ai-badge big" aria-hidden>{Ico.spark(26)}</span>
            <div className="ai-h1">What should we look at?</div>
            <div className="mut" style={{ fontSize: 14, marginTop: 6, textAlign: "center" }}>I read the app's own scores and screens, and show the date of every reading I use.</div>
            <div className="r" style={{ gap: 8, marginTop: 16, flexWrap: "wrap", justifyContent: "center" }}>
              {market.condition && <span className="ai-chip"><i />Market: {market.condition.toLowerCase()}</span>}
              {market.nifty != null && <span className="ai-chip">Nifty 50 <b style={{ fontWeight: 600, color: market.nifty >= 0 ? "var(--up-t)" : "var(--dn-t)" }}>{market.nifty >= 0 ? "+" : ""}{market.nifty.toFixed(2)}%</b></span>}
              {market.adv != null && market.dec != null && <span className="ai-chip">{market.adv.toLocaleString("en-IN")} up · {market.dec.toLocaleString("en-IN")} down</span>}
              {market.preBreakout != null && <span className="ai-chip">{market.preBreakout} Pre-Breakouts{market.asOf ? ` · ${shortDay(market.asOf)}` : ""}</span>}
            </div>
            <div style={{ width: "100%", marginTop: 26 }}>{composer(true)}</div>
            {tr && <p className="dl-note ai-hint">Or choose a question. It is sent as soon as you choose it.</p>}
            <div className="ai-caps">
              {CAPABILITIES.map((c) => (
                <div key={c.title} className="ai-cap">
                  <div className="r" style={{ gap: 10 }}><span className="ai-badge sm" aria-hidden>{c.icon()}</span>
                    <div><div style={{ fontWeight: 600 }}>{c.title}</div><div className="mut" style={{ fontSize: 11 }}>{c.sub}</div></div></div>
                  {c.examples.map((x) => <button key={x} className="ai-ex" onClick={() => asked(x)}><span>{x}</span><span className="mut">›</span></button>)}
                </div>))}
            </div>
            <div className="mut" style={{ fontSize: 11, marginTop: 18 }}>Answers can be wrong. Check the linked reading before you act on it.</div>
          </div>
        ) : (
          <>
            <div className="ai-scroll">
              {messages.map((m, i) => m.role === "user"
                ? <div key={m.id ?? i} style={{ display: "flex", justifyContent: "flex-end", marginTop: i ? 18 : 0 }}><span className="ai-bub">{m.content}</span></div>
                : <Answer key={m.id ?? i} m={m} tr={tr} last={m === lastAnswer} onAction={follow} onAsk={(t, s) => void send(t, s)}
                          onRegenerate={lastUser ? () => void send(lastUser.content) : undefined} />)}
              {sending && <Working steps={liveSteps} running={running} />}
              {error && <div className="dl-card" role="alert" style={{ marginTop: 14, color: "var(--dn-t)", background: "var(--dn-soft)", padding: "10px 14px" }}>{error}{tr && lastUser && !sending && <button className="dl-link" style={{ marginLeft: 10 }} onClick={() => void send(lastUser.content)}>Ask again</button>}</div>}
              <div ref={bottomRef} style={{ height: 8 }} />
            </div>
            <div className="ai-bottom">
              {followUps.length > 0 && <div className="r" style={{ gap: 8, marginBottom: 10, flexWrap: "wrap" }}>
                {followUps.map((f) => <button key={f} className="ai-chip btn" onClick={() => asked(f)}>{f}</button>)}</div>}
              {composer(false)}
            </div>
          </>
        )}
      </div>
    </>
  );
}
