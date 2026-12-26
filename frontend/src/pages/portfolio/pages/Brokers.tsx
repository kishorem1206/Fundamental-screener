// Broker settings: each person's own Kite Connect app (key, secret, the day's session), their
// Dhan / Upstox / Groww token, and their tradebook (Zerodha console CSV or a Google Sheet).
// Keys and tokens go to the backend once and are never sent back; only their last characters are shown.
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { api, type BrokerConnection, type Connections, type TradebookSummary } from "../../../api";
import { invalidatePortfolio, openPfPage, pfPost, usePf } from "../shared";

const box = { border: "1px solid var(--pf-border)" };
const input = { background: "var(--pf-bg)", border: "1px solid var(--pf-border)", color: "var(--pf-text)" };
const when = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "");

// Zerodha and INDmoney send the person back with ?broker=kite_ok|kite_failed|indmoney_ok|indmoney_failed&message=…
function brokerReturn(): { ok: boolean; text: string } | null {
  const params = new URLSearchParams(window.location.search);
  const outcome = params.get("broker");
  if (!outcome) return null;
  const ok = outcome.endsWith("_ok"), who = outcome.startsWith("indmoney") ? "INDmoney" : "Kite";
  const text = params.get("message") || (ok ? `Connected ${who} and imported.` : `${who} sign-in did not complete.`);
  // only the broker's own parameters go; ?section=portfolio stays so a reload comes back here
  params.delete("broker"); params.delete("message");
  const rest = params.toString();
  window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : ""));
  return { ok, text };
}

/** The saved connections and one way to change them: used here and by the F&O side's own page (pages/fno/Brokers.tsx). */
export function useConnections(first: { ok: boolean; text: string } | null = null, after?: () => void) {
  const [data, setData] = useState<Connections | null>(null);
  const [msg, setMsg] = useState(first);
  const [busy, setBusy] = useState(false);
  const done = useRef(after); done.current = after;

  const load = useCallback(() => {
    api.connections().then(setData).catch((e) => setMsg({ ok: false, text: String(e.message ?? e) }));
    done.current?.();
  }, []);
  useEffect(load, [load]);

  const run = async (work: () => Promise<string | void>) => {
    setBusy(true);
    setMsg(null);
    try {
      const text = await work();
      if (text) setMsg({ ok: true, text });
      invalidatePortfolio();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setBusy(false);
      load();
    }
  };

  const conn = (kind: string): BrokerConnection => data?.connections.find((c) => c.kind === kind) ?? { kind, saved: false };
  return { data, msg, busy, run, conn };
}

export function BrokerMessage({ msg }: { msg: { ok: boolean; text: string } | null }) {
  return msg && (
        <div role={msg.ok ? "status" : "alert"} className="rounded-xl px-4 py-3 text-sm"
             style={{ background: `rgb(${msg.ok ? "var(--pf-green-rgb)" : "var(--pf-red-rgb)"} / 0.1)`, border: `1px solid rgb(${msg.ok ? "var(--pf-green-rgb)" : "var(--pf-red-rgb)"} / 0.3)`, color: msg.ok ? "var(--pf-text)" : "var(--pf-red)" }}>
          {msg.text}
        </div>
  );
}

export default function Brokers() {
  const [notice] = useState(brokerReturn);
  const [book, setBook] = useState<TradebookSummary | null>(null);
  const { data, msg, busy, run, conn } = useConnections(notice, () => { api.tradebook().then(setBook).catch(() => undefined); });
  return (
    <div className="space-y-5">
      <BrokerMessage msg={msg} />
      {data && <KiteCard row={conn("KITE")} redirect={data.kite_redirect_url} busy={busy} run={run} />}
      <SecondaryDematCard busy={busy} run={run} />
      <TradebookCard book={book} sheet={conn("GSHEET")} busy={busy} run={run} />
      {data && <IndmoneyCard row={conn("INDMONEY")} busy={busy} run={run} />}
      {data && (
        <section className="pf-card p-6">
          <p className="text-xs uppercase tracking-widest text-slate-500 mb-1">Other brokers · read only</p>
          <p className="text-sm mb-4" style={{ color: "var(--pf-text-2)" }}>Holdings from Dhan, Upstox or Groww with your own access token. Only the holdings endpoint is ever called.</p>
          <div className="grid gap-3 lg:grid-cols-3">
            {Object.entries(data.brokers).map(([kind, b]) => <TokenCard key={kind} kind={kind} label={b.label} help={b.help} row={conn(kind)} busy={busy} run={run} />)}
          </div>
        </section>
      )}
    </div>
  );
}

/** `login`: where the login starts, when it should come back to another page than this one. */
export function KiteCard({ row, redirect, busy, run, login = "/api/portfolio/broker/kite/login" }: { row: BrokerConnection; redirect: string; busy: boolean; run: (w: () => Promise<string | void>) => void; login?: string }) {
  const [key, setKey] = useState("");
  const [secret, setSecret] = useState("");
  const [copied, setCopied] = useState(false);
  const saved = row.saved && row.api_key && row.secret_saved;
  const imported = row.last_import as { holdings?: number; funds?: number; positions?: number } | null | undefined;
  return (
    <section className="pf-card p-6 sm:p-8">
      <p className="text-xs uppercase tracking-widest text-slate-500 mb-3">Broker settings · Zerodha Kite</p>
      <p className="text-sm" style={{ color: "var(--pf-text-2)" }}>
        Import your holdings straight from Zerodha. You use your own Kite Connect app, so the key and secret are yours and nobody else's.
      </p>
      <ol className="mt-5 space-y-3 text-sm list-decimal pl-5" style={{ color: "var(--pf-text)" }}>
        <li>Open <a href="https://developers.kite.trade/apps" target="_blank" rel="noreferrer" className="underline" style={{ color: "var(--pf-green)" }}>developers.kite.trade</a> and create an app (or open an existing one).</li>
        <li>
          Set its <b>Redirect URL</b> to exactly:
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <code className="font-mono text-[13px] break-all" style={{ color: "var(--pf-text)" }}>{redirect}</code>
            <button onClick={() => { navigator.clipboard?.writeText(redirect); setCopied(true); setTimeout(() => setCopied(false), 1500); }}
                    className="px-4 py-1.5 rounded-full text-xs font-semibold" style={{ background: "rgb(255 255 255 / 0.06)", color: "var(--pf-text)", ...box }}>
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <p className="text-xs mt-2" style={{ color: "var(--pf-muted)" }}>A Kite app has a single redirect URL. If your existing app already uses another one (for example a local tool), create a separate app for this site.</p>
        </li>
        <li>{row.from_env ? <>Your <b>API key</b> and <b>API secret</b> are read from <code>backend/.env</code>. To change them, edit them there and restart the backend.</> : <>Paste the app's <b>API key</b> and <b>API secret</b> below and save.</>}</li>
        <li>Press <b>Login with Kite &amp; import holdings</b>, once a day: Zerodha ends every login at 6 am. You sign in on Zerodha's own page; this site never sees your Zerodha password or PIN.</li>
      </ol>

      <div className="mt-6 flex flex-wrap items-center gap-2 text-sm" style={{ color: "var(--pf-text-2)" }}>
        {saved ? (
          <>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold" style={{ background: "rgb(var(--pf-green-rgb) / 0.14)", color: "var(--pf-green)" }}>Saved</span>
            <span style={{ color: "var(--pf-text)" }}>API key {row.api_key} · secret stored (not shown) · {row.from_env ? "from backend/.env" : `saved ${when(row.saved_at)}`}</span>
            {row.last_import_at && <span>· last import {when(row.last_import_at)}{imported?.holdings !== undefined ? ` (${imported.holdings} holdings)` : ""}</span>}
          </>
        ) : <span>No key saved yet.</span>}
      </div>
      {row.session_live ? (
        <p className="text-sm mt-2" style={{ color: "var(--pf-green)" }}>
          Logged in to Kite{row.account_id ? ` as ${row.account_name ?? ""} (${row.account_id})` : ""} until {when(row.session_ends_at)}.
        </p>
      ) : saved && row.last_error ? <p className="text-sm mt-2" style={{ color: "var(--pf-amber)" }}>{row.last_error}</p> : null}

      {!row.from_env && <div className="mt-5 grid gap-4 md:grid-cols-2 max-w-3xl">
        <Labelled label="API key"><input value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" spellCheck={false}
          placeholder={saved ? "Enter a new key to replace the saved one" : "Your Kite app's API key"} className="w-full rounded-xl px-4 py-3 text-sm" style={input} /></Labelled>
        <Labelled label="API secret"><input value={secret} onChange={(e) => setSecret(e.target.value)} type="password" autoComplete="new-password"
          placeholder={saved ? "Enter a new secret to replace the saved one" : "Your Kite app's API secret"} className="w-full rounded-xl px-4 py-3 text-sm" style={input} /></Labelled>
      </div>}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        {!row.from_env && <button disabled={busy || (!key && !secret) || (!saved && (!key || !secret))}
                onClick={() => run(async () => { await api.saveKiteKeys({ api_key: key || undefined, api_secret: secret || undefined }); setKey(""); setSecret(""); return "Saved. Your key and secret are encrypted on the server."; })}
                className="px-5 py-2.5 rounded-full text-sm font-semibold disabled:opacity-50" style={{ background: "var(--pf-green)", color: "#ffffff" }}>
          {saved ? "Replace key & secret" : "Save key & secret"}
        </button>}
        {row.session_live ? (
          <>
            <button disabled={busy} onClick={() => run(async () => { const r = await api.kiteImport(); return `Imported ${r.holdings} holdings, ${r.funds} funds, ${r.positions} positions and ${r.trades_today} of today's trades.`; })}
                    className="px-5 py-2.5 rounded-full text-sm font-semibold" style={{ background: "rgb(255 255 255 / 0.06)", color: "var(--pf-text)", ...box }}>Import again</button>
            <button disabled={busy} onClick={() => run(async () => { await api.kiteLogout(); return "Logged out of Kite. Your key and secret are still saved."; })}
                    className="text-sm underline" style={{ color: "var(--pf-text-2)" }}>Log out of Kite</button>
          </>
        ) : (
          <a href={saved ? login : undefined} aria-disabled={!saved}
             className="px-5 py-2.5 rounded-full text-sm font-semibold" style={{ background: "rgb(255 255 255 / 0.06)", color: "var(--pf-text)", ...box, opacity: saved ? 1 : 0.5, pointerEvents: saved ? "auto" : "none" }}>
            Login with Kite &amp; import holdings
          </a>
        )}
        {row.saved && !row.from_env && (
          <button disabled={busy} onClick={() => window.confirm("Remove your Kite key and secret? This also logs you out of Kite.") && run(async () => { await api.removeConnection("KITE"); return "Your Kite key and secret are removed."; })}
                  className="text-sm underline" style={{ color: "var(--pf-text-2)" }}>Remove my key &amp; secret</button>
        )}
      </div>

      <div className="mt-7 rounded-2xl p-5" style={box}>
        <p className="text-sm font-semibold mb-2" style={{ color: "var(--pf-text)" }}>What this site does with your Kite access</p>
        <ul className="list-disc pl-5 space-y-1.5 text-sm" style={{ color: "var(--pf-text-2)" }}>
          <li>Your API key and secret are encrypted on the server, tied to your account, and never sent back to your browser or shown to other users or admins.</li>
          <li>The Kite session is kept, encrypted, only until Kite ends it at 6 am the next morning, so you can import again during the day without logging in. "Log out of Kite" ends it at once.</li>
          <li>This site only reads holdings, positions, funds and today's trades. It never places, changes or cancels an order.</li>
          <li>{row.from_env ? "The key and secret come from backend/.env on this computer; remove them there." : "You can remove the saved key and secret at any time here."}</li>
          <li>Treat the secret like a password: if you ever think it leaked, regenerate it in your Kite developer console.</li>
        </ul>
      </div>
    </section>
  );
}

// Zerodha's secondary demat: same client ID, but its holdings are shown only on Console, so Kite's API
// cannot read them. Console's holdings download is uploaded here; they count everywhere with an "S".
function SecondaryDematCard({ busy, run }: { busy: boolean; run: (w: () => Promise<string | void>) => void }) {
  const { data } = usePf<{ holdings: number; value: number; uploaded_at: string | null; symbols: string[] }>("/secondary");
  return (
    <section className="pf-card p-6">
      <div className="flex flex-wrap items-center gap-2 mb-1">
        <p className="text-xs uppercase tracking-widest text-slate-500">Zerodha secondary demat · from Console</p>
        <span className="px-1.5 py-0.5 rounded text-[10px] font-bold" style={{ background: "rgb(var(--pf-blue-rgb) / 0.15)", color: "var(--pf-blue)" }}>S</span>
      </div>
      <p className="text-sm max-w-3xl" style={{ color: "var(--pf-text-2)" }}>
        Your secondary demat is under the same client ID, but Zerodha shows its holdings only on Console, so Kite (and its API) cannot read them.
        Download them from Console and upload the file here; they are added to your portfolio with a small <b style={{ color: "var(--pf-blue)" }}>S</b> beside them
        and priced with the app's daily prices. Upload again after you move shares between the demats.</p>
      <ol className="mt-3 text-sm list-decimal pl-5 space-y-1" style={{ color: "var(--pf-text)" }}>
        <li>Open <a href="https://console.zerodha.com/portfolio/holdings" target="_blank" rel="noreferrer" className="underline" style={{ color: "var(--pf-green)" }}>Console → Portfolio → Holdings</a> and switch to the <b>secondary</b> demat.</li>
        <li>Download the holdings (Excel or CSV) and upload the file below.</li>
      </ol>
      <div className="mt-4 flex flex-wrap items-center gap-3 text-sm" style={{ color: "var(--pf-text-2)" }}>
        <label className="px-5 py-2.5 rounded-full text-sm font-semibold cursor-pointer" style={{ background: "var(--pf-green)", color: "#ffffff" }}>
          {data?.holdings ? "Upload a newer file" : "Upload secondary holdings"}
          <input type="file" accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" className="hidden" onChange={(e) => {
            const f = e.target.files?.[0]; e.target.value = ""; if (!f) return;
            run(async () => {
              const r = await fetch("/api/portfolio/secondary", { method: "POST", body: await f.arrayBuffer(), headers: { "Content-Type": "application/octet-stream" } });
              const b = await r.json(); if (!r.ok) throw new Error(b.detail ?? "Upload failed");
              return `Secondary demat: read ${b.rows} holdings (${b.matched_stocks} matched to listed stocks${b.skipped ? `, ${b.skipped} rows skipped` : ""}).`;
            });
          }} />
        </label>
        {data?.holdings ? <>
          <span style={{ color: "var(--pf-text)" }}>{data.holdings} holdings · ₹{Math.round(data.value).toLocaleString("en-IN")} at upload</span>
          {data.uploaded_at && <span>· uploaded {when(data.uploaded_at)}</span>}
          <button disabled={busy} onClick={() => window.confirm("Remove the secondary demat's holdings from your portfolio?") && run(async () => {
            await pfPost("/secondary", undefined, "DELETE"); return "Secondary demat holdings removed."; })} className="text-sm underline" style={{ color: "var(--pf-muted)" }}>Remove</button>
        </> : <span>Not uploaded yet.</span>}
      </div>
      {data?.symbols?.length ? <p className="text-xs mt-2" style={{ color: "var(--pf-muted)" }}>{data.symbols.join(", ")}</p> : null}
    </section>
  );
}

function TradebookCard({ book, sheet, busy, run }: { book: TradebookSummary | null; sheet: BrokerConnection; busy: boolean; run: (w: () => Promise<string | void>) => void }) {
  const [url, setUrl] = useState(sheet.url ?? "");
  const [tab, setTab] = useState(sheet.tab ?? "");
  useEffect(() => { setUrl(sheet.url ?? ""); setTab(sheet.tab ?? ""); }, [sheet.url, sheet.tab]);
  const added = (r: { added: number; already_stored: number; total_trades: number; unreadable: number }) =>
    `Added ${r.added} trades (${r.already_stored} were already stored${r.unreadable ? `, ${r.unreadable} lines unreadable` : ""}). ${r.total_trades} trades in all.`;
  return (
    <section className="pf-card p-6">
      <p className="text-xs uppercase tracking-widest text-slate-500 mb-1">Tradebook</p>
      <p className="text-sm" style={{ color: "var(--pf-text-2)" }}>
        Every buy and sell, for P&amp;L, XIRR, tax and the journal. Your broker is the first source: Dhan and Upstox send your whole history
        (Upstox keeps three financial years), and Kite adds each day's trades at every import and every night you are logged in.
        Kite's API keeps only the current day, so Zerodha trades from before you connected come once from Console's tradebook.
        The Google Sheet is a backup for anything the broker cannot give. The same trade is stored once, and the broker's own record wins.
      </p>
      <p className="text-sm mt-3" style={{ color: "var(--pf-text)" }}>
        {book && book.trades ? <>{book.trades.toLocaleString("en-IN")} trades in {book.symbols} stocks, {book.first} to {book.last}
          <span style={{ color: "var(--pf-muted)" }}> · {Object.entries(book.by_source).map(([s, n]) => `${SOURCE[s] ?? s} ${n}`).join(" · ")}</span></> : "No trades loaded yet."}
      </p>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl p-4" style={box}>
          <p className="text-sm font-medium mb-2" style={{ color: "var(--pf-text)" }}>Zerodha Console CSV <span className="text-xs font-normal" style={{ color: "var(--pf-muted)" }}>· earlier years</span></p>
          <button onClick={() => openPfPage("tradebook")} className="inline-block px-4 py-2 rounded-full text-sm font-semibold"
                  style={{ background: "rgb(255 255 255 / 0.06)", color: "var(--pf-text)", ...box }}>Import on the Tradebook page</button>
          <p className="text-xs mt-2" style={{ color: "var(--pf-muted)" }}>Upload Kite's tradebook CSV as it downloads: you see what is new, already stored or rejected before anything is added, and an import can be undone.</p>
        </div>
        <div className="rounded-xl p-4" style={box}>
          <p className="text-sm font-medium mb-2" style={{ color: "var(--pf-text)" }}>Google Sheet <span className="text-xs font-normal" style={{ color: "var(--pf-muted)" }}>· backup</span></p>
          <div className="flex flex-wrap gap-2">
            <input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://docs.google.com/spreadsheets/d/…" className="flex-1 min-w-[220px] rounded-lg px-3 py-2 text-sm" style={input} />
            <input value={tab} onChange={(e) => setTab(e.target.value)} placeholder="Tab name (optional)" className="w-40 rounded-lg px-3 py-2 text-sm" style={input} />
          </div>
          <div className="flex flex-wrap items-center gap-3 mt-2">
            <button disabled={busy || !url} onClick={() => run(async () => { await api.saveSheet(url, tab || undefined); return added(await api.importSource("GSHEET")); })}
                    className="px-4 py-1.5 rounded-full text-xs font-semibold disabled:opacity-50" style={{ background: "var(--pf-green)", color: "#ffffff" }}>
              {sheet.saved ? "Save and sync" : "Save and read"}
            </button>
            {sheet.saved && <button disabled={busy} onClick={() => run(async () => { await api.removeConnection("GSHEET"); return "Sheet link removed (its trades stay)."; })} className="text-xs underline" style={{ color: "var(--pf-text-2)" }}>Forget the link</button>}
            {sheet.last_import_at && <span className="text-xs" style={{ color: "var(--pf-muted)" }}>last read {when(sheet.last_import_at)}</span>}
          </div>
          {sheet.last_error && <p className="text-xs mt-2" style={{ color: "var(--pf-amber)" }}>{sheet.last_error}</p>}
          <p className="text-xs mt-2" style={{ color: "var(--pf-muted)" }}>Share the sheet as "Anyone with the link can view". Columns as in Console's tradebook.</p>
        </div>
      </div>
      {book && book.trades > 0 && (
        <button disabled={busy} onClick={() => window.confirm(`Delete all ${book.trades} stored trades? You can load them again from the CSV or sheet.`) && run(async () => { const r = await api.clearTradebook(); return `Deleted ${r.deleted} trades.`; })}
                className="mt-4 text-xs underline" style={{ color: "var(--pf-muted)" }}>Delete all my stored trades</button>
      )}
    </section>
  );
}

const SOURCE: Record<string, string> = { KITE: "Kite", DHAN: "Dhan", UPSTOX: "Upstox", TRADEBOOK_CSV: "Console CSV", GSHEET: "Google Sheet", OLD_DASHBOARD: "earlier dashboard", INDMONEY: "INDmoney" };

/** `only`: the token is saved without importing holdings (the F&O side needs it for prices). */
export function TokenCard({ kind, label, help, row, busy, run, only }: { kind: string; label: string; help: string; row: BrokerConnection; busy: boolean; run: (w: () => Promise<string | void>) => void; only?: boolean }) {
  const [token, setToken] = useState("");
  const imported = row.last_import as { rows?: number } | null | undefined;
  return (
    <div className="rounded-xl p-4 flex flex-col gap-2" style={box}>
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold" style={{ color: "var(--pf-text)" }}>{label}</span>
        {row.saved && <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold" style={{ background: "rgb(var(--pf-green-rgb) / 0.14)", color: "var(--pf-green)" }}>Saved {row.token}</span>}
      </div>
      <p className="text-xs" style={{ color: "var(--pf-muted)" }}>{help}</p>
      <input value={token} onChange={(e) => setToken(e.target.value)} type="password" autoComplete="off" placeholder={row.saved ? "Paste a new token to replace it" : "Access token"}
             className="rounded-lg px-3 py-2 text-sm" style={input} />
      <div className="flex flex-wrap items-center gap-3">
        <button disabled={busy || token.length < 8} onClick={() => run(async () => { await api.saveBrokerToken(kind, token); setToken(""); if (only) return `${label} token saved. It is encrypted on the server.`; return brokerSummary(label, await api.importSource(kind)); })}
                className="px-4 py-1.5 rounded-full text-xs font-semibold disabled:opacity-50" style={{ background: "var(--pf-green)", color: "#ffffff" }}>{only ? "Save token" : "Save and import"}</button>
        {row.saved && !only && <button disabled={busy} onClick={() => run(async () => brokerSummary(label, await api.importSource(kind)))} className="text-xs underline" style={{ color: "var(--pf-text-2)" }}>Import again</button>}
        {row.saved && <button disabled={busy} onClick={() => run(async () => { await api.removeConnection(kind); return `${label} token removed.`; })} className="text-xs underline" style={{ color: "var(--pf-muted)" }}>Remove</button>}
      </div>
      {row.last_error ? <p className="text-xs" style={{ color: "var(--pf-amber)" }}>{row.last_error}</p>
        : row.last_import_at && <p className="text-xs" style={{ color: "var(--pf-muted)" }}>last import {when(row.last_import_at)}{imported?.rows !== undefined ? ` · ${imported.rows} holdings` : ""}</p>}
    </div>
  );
}

function IndmoneyCard({ row, busy, run }: { row: BrokerConnection; busy: boolean; run: (w: () => Promise<string | void>) => void }) {
  const last = row.last_import as { us_shares?: number; crypto?: number; value?: number } | null | undefined;
  return (
    <section className="pf-card p-6">
      <div className="flex flex-wrap items-center gap-2 mb-1">
        <p className="text-xs uppercase tracking-widest text-slate-500">INDmoney · US shares and crypto · read only</p>
        {row.connected && <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold" style={{ background: "rgb(var(--pf-green-rgb) / 0.14)", color: "var(--pf-green)" }}>Connected</span>}
      </div>
      <p className="text-sm mb-4 max-w-3xl" style={{ color: "var(--pf-text-2)" }}>
        Sign in on INDmoney's own page and allow read access to your portfolio. The app reads only your US shares and crypto (Indian stocks
        come from Kite, so they are not counted twice), updates them every night, and never sees your INDmoney password. They show on US &amp; Crypto.</p>
      <div className="flex flex-wrap items-center gap-3">
        <a href="/api/portfolio/broker/indmoney/login" className="px-4 py-1.5 rounded-full text-xs font-semibold" style={{ background: "var(--pf-green)", color: "#ffffff" }}>
          {row.connected ? "Sign in to INDmoney again" : "Connect INDmoney"}</a>
        {row.connected && <button disabled={busy} onClick={() => run(async () => { const r = await api.indmoneyImport();
          return `Read ${r.us_shares} US holdings and ${r.crypto} crypto lines from INDmoney (₹${Math.round(r.value).toLocaleString("en-IN")}).`
            + (r.not_priced_by_yahoo.length ? ` Yahoo has no price for ${r.not_priced_by_yahoo.join(", ")}, so INDmoney's value is used.` : ""); })}
          className="text-xs underline" style={{ color: "var(--pf-text-2)" }}>Import again</button>}
        {row.saved && <button disabled={busy} onClick={() => run(async () => { await api.removeConnection("INDMONEY"); return "Disconnected INDmoney and removed the holdings it brought."; })}
          className="text-xs underline" style={{ color: "var(--pf-muted)" }}>Disconnect</button>}
      </div>
      {row.last_error ? <p className="text-xs mt-3" style={{ color: "var(--pf-amber)" }}>{row.last_error}</p>
        : row.last_import_at && <p className="text-xs mt-3" style={{ color: "var(--pf-muted)" }}>last import {when(row.last_import_at)}
            {last?.us_shares !== undefined ? ` · ${last.us_shares} US holdings, ${last.crypto} crypto` : ""}</p>}
    </section>
  );
}

function brokerSummary(label: string, r: { rows: number; trades_read?: number; trades_added?: number; history_from?: string }) {
  return `Read ${r.rows} holdings from ${label}` + (r.trades_read !== undefined ? ` and ${r.trades_read} trades since ${r.history_from} (${r.trades_added} new).` : ".");
}

function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block"><span className="block text-sm mb-1.5" style={{ color: "var(--pf-text-2)" }}>{label}</span>{children}</label>;
}
