// Admin: the kill switches, who is waiting for approval, every account and what it may do, and the audit log.
import { Fragment, useCallback, useEffect, useState, type ReactNode } from "react";
import { errorText, useAuth } from "../../app/auth";

type Row = {
  id: number; email: string; name: string | null; avatar_url: string | null; role: "admin" | "member";
  status: "pending" | "active" | "disabled" | "rejected"; can_use_ai: boolean; must_change_password: boolean;
  signup_method: "google" | "password" | "admin"; email_verified: boolean; created_at: string; approved_at: string | null;
  last_login_at: string | null; sessions: number; last_seen_at: string | null; brokers: string[];
};
type UsagePerson = {
  id: number; email: string; name: string | null; role: string; status: string; today: number; week: number; period: number; all_time: number;
  active_days: number; average_active_day: number; first_day: string | null; last_day: string | null; daily: number[]; hours: number[];
  sections: { section: string; seconds: number }[];
};
type Usage = { days: number; start: string; end: string; people: UsagePerson[] };
type Switches = { lockdown: boolean; signups_open: boolean; active_sessions: number };
type Event = { at: string; event: string; email: string | null; actor: string | null; ip: string | null; detail: Record<string, unknown> | null };

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api/admin${path}`, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorText(data, "Request failed"));
  return data as T;
}

const box = { border: "1px solid var(--border-subtle)" };
const input = { background: "var(--bg-input)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" };
const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");

const EVENT_LABEL: Record<string, string> = {
  signin: "Signed in", signin_failed: "Failed sign-in", signout: "Signed out", signup: "Asked for an account", google_linked: "Linked Google",
  password_changed: "Changed password", password_reset: "Password reset", user_created: "Account created", user_approved: "Approved",
  user_rejected: "Rejected", user_disabled: "Switched off", user_enabled: "Switched back on", user_changed: "Access changed",
  user_signed_out: "Signed out everywhere", user_deleted: "Account deleted", lockdown_on: "App locked", lockdown_off: "App unlocked",
  signups_open_on: "Sign-ups opened", signups_open_off: "Sign-ups paused", everyone_signed_out: "Everyone signed out", admin_created: "Admin created",
  broker_sessions_ended: "Every Kite session ended", broker_session_ended: "Kite session ended",
};

export default function AdminPage() {
  const { user: me } = useAuth();
  const [rows, setRows] = useState<Row[]>([]);
  const [switches, setSwitches] = useState<Switches | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [error, setError] = useState("");
  const [secret, setSecret] = useState<{ email: string; password: string } | null>(null);
  const [creating, setCreating] = useState(false);

  const load = useCallback(() => {
    call<{ users: Row[] }>("/users").then((r) => setRows(r.users)).catch((e) => setError(e.message));
    call<Switches>("/switches").then(setSwitches).catch(() => undefined);
    call<{ events: Event[] }>("/events?limit=150").then((r) => setEvents(r.events)).catch(() => undefined);
  }, []);
  useEffect(load, [load]);

  const act = async (work: () => Promise<unknown>, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setError("");
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    }
    load();
  };

  const pending = rows.filter((r) => r.status === "pending");
  const others = rows.filter((r) => r.status !== "pending");

  return (
    <div className="space-y-6">
      <div>
        <p className="eyebrow">Admin</p>
        <h1 className="text-2xl font-semibold mt-1" style={{ color: "var(--text-primary)", fontFamily: "var(--font-display)" }}>Accounts and access</h1>
        <p className="text-sm mt-1" style={{ color: "var(--text-secondary)" }}>
          Nobody can use the app until you approve them. Changes apply on their next click, not at their next sign-in.
        </p>
      </div>

      {error && <div role="alert" className="rounded-lg px-4 py-3 text-sm" style={{ background: "rgba(var(--accent-red-rgb),0.1)", border: "1px solid rgba(var(--accent-red-rgb),0.3)", color: "var(--accent-red)" }}>{error}</div>}

      {switches && (
        <section className="card-rich p-5" style={switches.lockdown ? { borderColor: "rgba(var(--accent-red-rgb),0.5)" } : undefined}>
          <p className="eyebrow mb-3">Kill switches</p>
          <div className="grid gap-3 md:grid-cols-3">
            <Toggle on={switches.lockdown} danger title={switches.lockdown ? "App is locked" : "Lock the app"}
                    detail={switches.lockdown ? "Only admins can use it. Everyone else is stopped on their next click." : "Stops every non-admin at once, without deleting anything."}
                    onClick={() => act(() => call("/switches", "PUT", { lockdown: !switches.lockdown }),
                      switches.lockdown ? undefined : "Lock the app? Everyone except admins is stopped immediately.")} />
            <Toggle on={switches.signups_open} title={switches.signups_open ? "Sign-ups open" : "Sign-ups paused"}
                    detail={switches.signups_open ? "People can ask for an account; you still approve each one." : "Nobody new can ask for an account."}
                    onClick={() => act(() => call("/switches", "PUT", { signups_open: !switches.signups_open }))} />
            <div className="rounded-xl p-4 flex flex-col gap-2" style={box}>
              <div className="text-sm font-medium" style={{ color: "var(--text-primary)" }}>{switches.active_sessions} signed-in {switches.active_sessions === 1 ? "browser" : "browsers"}</div>
              <div className="text-xs" style={{ color: "var(--text-secondary)" }}>Ends every session except yours. People can sign in again unless you also lock the app.</div>
              <div className="mt-auto flex flex-wrap gap-2">
                <button className="px-3 py-1.5 rounded-lg text-xs" style={{ ...box, color: "var(--accent-red)" }}
                        onClick={() => act(() => call("/signout-everyone", "POST"), "Sign everyone out (except you)?")}>Sign out everyone</button>
                <button className="px-3 py-1.5 rounded-lg text-xs" style={{ ...box, color: "var(--accent-red)" }} title="Ends every person's Kite session for the day; their saved keys stay"
                        onClick={() => act(() => call("/end-broker-sessions", "POST"), "End every person's Kite session now? They can log in to Kite again.")}>End all Kite sessions</button>
              </div>
            </div>
          </div>
        </section>
      )}

      {secret && (
        <div className="card-rich p-4 text-sm" style={{ borderColor: "rgba(var(--accent-gold-rgb),0.5)" }}>
          <p style={{ color: "var(--text-primary)" }}>One-time password for <b>{secret.email}</b>. It is shown only now; they choose their own when they sign in.</p>
          <div className="mt-2 flex items-center gap-2">
            <code className="px-2 py-1 rounded font-mono" style={{ background: "var(--bg-input)", color: "var(--text-primary)" }}>{secret.password}</code>
            <button className="px-2 py-1 rounded text-xs" style={box} onClick={() => navigator.clipboard?.writeText(secret.password)}>Copy</button>
            <button className="px-2 py-1 rounded text-xs ml-auto" style={box} onClick={() => setSecret(null)}>Done</button>
          </div>
        </div>
      )}

      <section className="card-rich p-5">
        <p className="eyebrow mb-3">Waiting for approval {pending.length > 0 && <span style={{ color: "var(--accent-gold)" }}>· {pending.length}</span>}</p>
        {pending.length === 0 ? (
          <p className="text-sm" style={{ color: "var(--text-dim)" }}>No requests right now.</p>
        ) : (
          <div className="space-y-2">{pending.map((r) => <PendingRow key={r.id} row={r} act={act} />)}</div>
        )}
      </section>

      <section className="card-rich p-5">
        <div className="flex items-center mb-3">
          <p className="eyebrow">Accounts · {others.length}</p>
          <button className="ml-auto px-3 py-1.5 rounded-lg text-xs" style={box} onClick={() => setCreating(!creating)}>{creating ? "Cancel" : "Create an account"}</button>
        </div>
        {creating && <CreateForm onCreated={(email, password) => { setCreating(false); setSecret({ email, password }); load(); }} />}
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="text-xs text-left" style={{ color: "var(--text-dim)" }}>
              <th className="py-2 pr-3 font-medium">Person</th><th className="py-2 px-2 font-medium">Status</th><th className="py-2 px-2 font-medium">Role</th>
              <th className="py-2 px-2 font-medium">AI</th><th className="py-2 px-2 font-medium">Last seen</th><th className="py-2 px-2 font-medium text-right">Actions</th>
            </tr></thead>
            <tbody>
              {others.map((r) => (
                <tr key={r.id} style={{ borderTop: "1px solid var(--border-subtle)" }}>
                  <td className="py-2.5 pr-3"><Person row={r} you={r.id === me.id} />
                    {r.brokers.length > 0 && <div className="text-[11px] mt-1 ml-[38px]" style={{ color: "var(--text-dim)" }}>Linked: {r.brokers.join(", ")}</div>}</td>
                  <td className="py-2.5 px-2"><Status status={r.status} /></td>
                  <td className="py-2.5 px-2 text-xs" style={{ color: r.role === "admin" ? "var(--accent-gold)" : "var(--text-secondary)" }}>{r.role === "admin" ? "Admin" : "Member"}</td>
                  <td className="py-2.5 px-2 text-xs" style={{ color: r.can_use_ai || r.role === "admin" ? "var(--accent-green)" : "var(--text-dim)" }}>{r.role === "admin" ? "Always" : r.can_use_ai ? "On" : "Off"}</td>
                  <td className="py-2.5 px-2 text-xs tabular-nums" style={{ color: "var(--text-secondary)" }} title={`${r.sessions} signed-in ${r.sessions === 1 ? "browser" : "browsers"}`}>
                    {when(r.last_seen_at ?? r.last_login_at)}{r.sessions > 0 && <span style={{ color: "var(--text-dim)" }}> · {r.sessions}</span>}
                  </td>
                  <td className="py-2.5 px-2"><Actions row={r} you={r.id === me.id} act={act} onSecret={setSecret} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <UsageSection />

      <section className="card-rich p-5">
        <p className="eyebrow mb-3">Audit log · last 90 days</p>
        <div className="overflow-x-auto max-h-[420px] overflow-y-auto">
          <table className="w-full text-xs">
            <tbody>
              {events.map((e, i) => (
                <tr key={i} style={{ borderTop: i ? "1px solid var(--border-subtle)" : undefined }}>
                  <td className="py-1.5 pr-3 tabular-nums whitespace-nowrap" style={{ color: "var(--text-dim)" }}>{when(e.at)}</td>
                  <td className="py-1.5 pr-3 whitespace-nowrap" style={{ color: e.event.includes("failed") || e.event.includes("lockdown_on") ? "var(--accent-red)" : "var(--text-primary)" }}>{EVENT_LABEL[e.event] ?? e.event}</td>
                  <td className="py-1.5 pr-3" style={{ color: "var(--text-secondary)" }}>{e.email ?? ""}{e.actor && e.actor !== e.email ? <span style={{ color: "var(--text-dim)" }}> · by {e.actor}</span> : null}</td>
                  <td className="py-1.5 font-mono" style={{ color: "var(--text-dim)" }}>{e.ip ?? ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function Toggle({ on, danger, title, detail, onClick }: { on: boolean; danger?: boolean; title: string; detail: string; onClick: () => void }) {
  const tint = danger ? "var(--accent-red)" : "var(--accent-green)";
  return (
    <button onClick={onClick} role="switch" aria-checked={on} className="rounded-xl p-4 text-left flex flex-col gap-2"
            style={{ ...box, background: on && danger ? "rgba(var(--accent-red-rgb),0.08)" : undefined }}>
      <span className="flex items-center gap-2 text-sm font-medium" style={{ color: "var(--text-primary)" }}>
        <span className="relative inline-block w-8 h-[18px] rounded-full transition-colors" style={{ background: on ? tint : "var(--border-subtle)" }}>
          <span className="absolute top-[2px] w-[14px] h-[14px] rounded-full transition-all" style={{ left: on ? 16 : 2, background: "var(--bg-base)" }} />
        </span>
        {title}
      </span>
      <span className="text-xs" style={{ color: "var(--text-secondary)" }}>{detail}</span>
    </button>
  );
}

function Person({ row, you }: { row: Row; you?: boolean }) {
  const initials = (row.name || row.email).split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");
  return (
    <div className="flex items-center gap-2.5 min-w-0">
      {row.avatar_url
        ? <img src={row.avatar_url} alt="" referrerPolicy="no-referrer" className="w-7 h-7 rounded-full flex-shrink-0" />
        : <span className="w-7 h-7 rounded-full flex items-center justify-center text-[11px] font-semibold flex-shrink-0" style={{ background: "rgba(var(--accent-gold-rgb),0.15)", color: "var(--accent-gold)" }}>{initials}</span>}
      <div className="min-w-0">
        <div className="truncate" style={{ color: "var(--text-primary)" }}>{row.name || row.email}{you && <span className="text-xs" style={{ color: "var(--text-dim)" }}> (you)</span>}</div>
        <div className="text-xs truncate" style={{ color: "var(--text-dim)" }}>
          {row.email} · {row.signup_method === "google" ? "Google" : row.signup_method === "admin" ? "added by admin" : "email and password"}
          {!row.email_verified && <span title="Signed up with a password: nobody has checked this person owns the address" style={{ color: "var(--accent-yellow)" }}> · email not verified</span>}
        </div>
      </div>
    </div>
  );
}

function Status({ status }: { status: Row["status"] }) {
  const map = { active: ["Active", "var(--accent-green)"], disabled: ["Switched off", "var(--accent-red)"], rejected: ["Rejected", "var(--text-dim)"], pending: ["Waiting", "var(--accent-gold)"] } as const;
  const [label, color] = map[status];
  return <span className="text-xs inline-flex items-center gap-1.5" style={{ color }}><span className="w-1.5 h-1.5 rounded-full" style={{ background: color }} />{label}</span>;
}

function PendingRow({ row, act }: { row: Row; act: (w: () => Promise<unknown>, c?: string) => void }) {
  const [role, setRole] = useState<"member" | "admin">("member");
  const [ai, setAi] = useState(true);
  return (
    <div className="rounded-xl p-3 flex flex-wrap items-center gap-3" style={box}>
      <div className="flex-1 min-w-[240px]"><Person row={row} /><div className="text-[11px] mt-1 ml-[38px]" style={{ color: "var(--text-dim)" }}>asked {when(row.created_at)}</div></div>
      <select value={role} onChange={(e) => setRole(e.target.value as "member" | "admin")} className="rounded-lg px-2 py-1.5 text-xs" style={input}>
        <option value="member">Member</option><option value="admin">Admin</option>
      </select>
      <label className="flex items-center gap-1.5 text-xs" style={{ color: "var(--text-secondary)" }} title="Full analyses, deep reports, explanations, the assistant and voice spend LLM credits">
        <input type="checkbox" checked={ai} onChange={(e) => setAi(e.target.checked)} /> Allow AI features
      </label>
      <button className="px-3 py-1.5 rounded-lg text-xs font-medium" style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}
              onClick={() => act(() => call(`/users/${row.id}/approve`, "POST", { role, can_use_ai: ai }), role === "admin" ? `Approve ${row.email} as an ADMIN, with full control?` : undefined)}>Approve</button>
      <button className="px-3 py-1.5 rounded-lg text-xs" style={{ ...box, color: "var(--text-secondary)" }}
              onClick={() => act(() => call(`/users/${row.id}/reject`, "POST"), `Reject ${row.email}?`)}>Reject</button>
    </div>
  );
}

function Actions({ row, you, act, onSecret }: { row: Row; you: boolean; act: (w: () => Promise<unknown>, c?: string) => void; onSecret: (s: { email: string; password: string }) => void }) {
  const items: [string, () => void, boolean?][] = [];
  if (row.status === "active") {
    if (!you) items.push([row.role === "admin" ? "Make member" : "Make admin", () => act(() => call(`/users/${row.id}`, "PATCH", { role: row.role === "admin" ? "member" : "admin" }),
      row.role === "admin" ? undefined : `Give ${row.email} full admin control?`)]);
    if (row.role !== "admin") items.push([row.can_use_ai ? "Turn AI off" : "Turn AI on", () => act(() => call(`/users/${row.id}`, "PATCH", { can_use_ai: !row.can_use_ai }))]);
    if (row.sessions > 0) items.push([you ? "Sign out my other browsers" : "Sign out everywhere", () => act(() => call(`/users/${row.id}/signout`, "POST"))]);
    if (row.brokers.some((b) => b.includes("logged in today"))) items.push(["End Kite session", () => act(() => call(`/users/${row.id}/end-broker-session`, "POST"))]);
    items.push(["Reset password", () => act(async () => {
      const r = await call<{ temporary_password: string }>(`/users/${row.id}/reset-password`, "POST");
      onSecret({ email: row.email, password: r.temporary_password });
    }, `Reset the password for ${row.email}? They are signed out and get a one-time password from you.`)]);
    if (!you) items.push(["Switch off", () => act(() => call(`/users/${row.id}/disable`, "POST"), `Switch off ${row.email}? They are stopped immediately.`), true]);
  } else if (row.status === "disabled" || row.status === "rejected") {
    items.push([row.status === "rejected" ? "Approve" : "Switch back on", () => act(() => call(row.status === "rejected" ? `/users/${row.id}/approve` : `/users/${row.id}/enable`, "POST", row.status === "rejected" ? { role: "member", can_use_ai: true } : undefined))]);
  }
  if (!you) items.push(["Delete", () => act(() => call(`/users/${row.id}`, "DELETE"), `Delete ${row.email} and everything private to it? This cannot be undone.`), true]);
  return (
    <div className="flex flex-wrap justify-end gap-1.5">
      {items.map(([label, run, danger]) => (
        <button key={label} onClick={run} className="px-2 py-1 rounded-md text-[11px] whitespace-nowrap"
                style={{ ...box, color: danger ? "var(--accent-red)" : "var(--text-secondary)" }}>{label}</button>
      ))}
    </div>
  );
}

function CreateForm({ onCreated }: { onCreated: (email: string, password: string) => void }) {
  const [f, setF] = useState({ name: "", email: "", role: "member", can_use_ai: true });
  const [error, setError] = useState("");
  const go = async () => {
    setError("");
    try {
      const r = await call<{ temporary_password: string }>("/users", "POST", f);
      onCreated(f.email, r.temporary_password);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    }
  };
  return (
    <div className="rounded-xl p-3 mb-3 flex flex-wrap items-center gap-2" style={box}>
      <Labelled label="Name"><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} className="rounded-lg px-2.5 py-1.5 text-sm w-44" style={input} /></Labelled>
      <Labelled label="Email"><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} className="rounded-lg px-2.5 py-1.5 text-sm w-60" style={input} /></Labelled>
      <Labelled label="Role">
        <select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })} className="rounded-lg px-2 py-1.5 text-sm" style={input}>
          <option value="member">Member</option><option value="admin">Admin</option>
        </select>
      </Labelled>
      <label className="flex items-center gap-1.5 text-xs self-end pb-2" style={{ color: "var(--text-secondary)" }}>
        <input type="checkbox" checked={f.can_use_ai} onChange={(e) => setF({ ...f, can_use_ai: e.target.checked })} /> Allow AI features
      </label>
      <button disabled={!f.name || !f.email} onClick={go} className="self-end px-3 py-1.5 rounded-lg text-xs font-medium disabled:opacity-50" style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}>Create</button>
      {error && <span className="text-xs w-full" style={{ color: "var(--accent-red)" }}>{error}</span>}
    </div>
  );
}

function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return <label className="flex flex-col"><span className="text-[11px] mb-1" style={{ color: "var(--text-dim)" }}>{label}</span>{children}</label>;
}

// ── Usage ─────────────────────────────────────────────────────────────────────

const dur = (s: number) => {
  if (!s) return "—";
  if (s < 60) return "<1 m";
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h} h ${String(m).padStart(2, "0")} m` : `${m} m`;
};

function UsageSection() {
  const [days, setDays] = useState(30);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => { call<Usage>(`/usage?days=${days}`).then(setUsage).catch(() => setUsage(null)); }, [days]);
  return (
    <section className="card-rich p-5">
      <div className="flex flex-wrap items-center gap-3 mb-1">
        <p className="eyebrow">Usage · active time</p>
        <div className="ml-auto flex gap-1" role="group" aria-label="Period">
          {[7, 30, 90].map((d) => (
            <button key={d} onClick={() => setDays(d)} aria-pressed={days === d} className="px-2.5 py-1 rounded-md text-xs"
                    style={{ ...box, color: days === d ? "var(--text-primary)" : "var(--text-dim)", background: days === d ? "var(--bg-card-hover)" : undefined }}>{d} days</button>
          ))}
        </div>
      </div>
      <p className="text-xs mb-3" style={{ color: "var(--text-dim)" }}>
        Counted only while the app is on screen and the person has moved, typed, clicked or scrolled in the last two minutes; an idle open tab adds nothing.
        Times are IST. An active day is one with at least a minute of use. Click a person for days, hours and pages.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-xs text-right" style={{ color: "var(--text-dim)" }}>
            <th className="py-2 pr-3 font-medium text-left">Person</th><th className="py-2 px-2 font-medium">Today</th><th className="py-2 px-2 font-medium">Last 7 days</th>
            <th className="py-2 px-2 font-medium">Last {days} days</th><th className="py-2 px-2 font-medium">All time</th>
            <th className="py-2 px-2 font-medium">Active days</th><th className="py-2 px-2 font-medium">Per active day</th><th className="py-2 pl-2 font-medium">Last active</th>
          </tr></thead>
          <tbody className="tabular-nums">
            {usage?.people.map((p) => (
              <Fragment key={p.id}>
                <tr onClick={() => setOpen(open === p.id ? null : p.id)} className="cursor-pointer text-right" style={{ borderTop: "1px solid var(--border-subtle)" }} aria-expanded={open === p.id}>
                  <td className="py-2 pr-3 text-left" style={{ color: "var(--text-primary)" }}>
                    <span className="inline-block w-3 text-xs" style={{ color: "var(--text-dim)" }}>{open === p.id ? "▾" : "▸"}</span> {p.name || p.email}
                    {p.status !== "active" && <span className="text-xs" style={{ color: "var(--text-dim)" }}> · {p.status}</span>}
                  </td>
                  <td className="py-2 px-2">{dur(p.today)}</td><td className="py-2 px-2">{dur(p.week)}</td><td className="py-2 px-2">{dur(p.period)}</td>
                  <td className="py-2 px-2">{dur(p.all_time)}</td>
                  <td className="py-2 px-2">{p.active_days} <span style={{ color: "var(--text-dim)" }}>of {days}</span></td>
                  <td className="py-2 px-2">{dur(p.average_active_day)}</td>
                  <td className="py-2 pl-2" style={{ color: "var(--text-secondary)" }}>{p.last_day ? new Date(p.last_day).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "never"}</td>
                </tr>
                {open === p.id && usage && (
                  <tr><td colSpan={8} className="pb-4 pt-1">
                    <div className="grid gap-4 lg:grid-cols-[2fr_1.4fr_1fr] rounded-xl p-4" style={box}>
                      <Bars title={`Active time per day · ${days} days`} values={p.daily}
                            label={(i) => new Date(new Date(usage.start).getTime() + i * 86400000).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })}
                            ticks={[0, Math.floor((days - 1) / 2), days - 1].map((i) => [i, new Date(new Date(usage.start).getTime() + i * 86400000).toLocaleDateString("en-IN", { day: "numeric", month: "short" })])} />
                      <Bars title={`By hour of day (IST) · ${days} days`} values={p.hours} label={(i) => `${String(i).padStart(2, "0")}:00–${String(i + 1).padStart(2, "0")}:00`}
                            ticks={[[0, "00"], [6, "06"], [12, "12"], [18, "18"], [23, "23"]]} />
                      <div>
                        <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>Pages used · {days} days</p>
                        {p.sections.length === 0 ? <p className="text-xs" style={{ color: "var(--text-dim)" }}>No use in this period.</p> : (
                          <table className="w-full text-xs"><tbody>
                            {p.sections.slice(0, 8).map((s) => (
                              <tr key={s.section}>
                                <td className="py-1 pr-2" style={{ color: "var(--text-primary)" }}>{s.section}</td>
                                <td className="py-1 w-24"><span className="block h-1.5 rounded-full" style={{ width: `${Math.max(4, (s.seconds / p.sections[0].seconds) * 100)}%`, background: "var(--accent-gold)" }} /></td>
                                <td className="py-1 pl-2 text-right tabular-nums" style={{ color: "var(--text-secondary)" }}>{dur(s.seconds)}</td>
                              </tr>
                            ))}
                          </tbody></table>
                        )}
                        {p.first_day && <p className="text-[11px] mt-3" style={{ color: "var(--text-dim)" }}>First use {new Date(p.first_day).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}</p>}
                      </div>
                    </div>
                  </td></tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// One series of active time as thin bars on a zero baseline; each bar has a hover label.
function Bars({ title, values, label, ticks }: { title: string; values: number[]; label: (i: number) => string; ticks: [number, string][] }) {
  const max = Math.max(...values, 1);
  return (
    <div>
      <p className="text-xs mb-2" style={{ color: "var(--text-secondary)" }}>{title} <span style={{ color: "var(--text-dim)" }}>· peak {dur(Math.max(...values))}</span></p>
      <div className="flex items-end h-24 gap-[2px]" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        {values.map((v, i) => (
          <div key={i} className="flex-1 h-full flex items-end group" title={`${label(i)}: ${dur(v)}`}>
            <div className="w-full rounded-t-[4px] group-hover:opacity-80" style={{ height: v ? `${Math.max(3, (v / max) * 100)}%` : 0, background: "var(--accent-gold)" }} />
          </div>
        ))}
      </div>
      <div className="relative h-4 mt-1 text-[10px]" style={{ color: "var(--text-dim)" }}>
        {ticks.map(([i, t]) => (
          <span key={i} className={`absolute whitespace-nowrap tabular-nums ${i === 0 ? "" : i === values.length - 1 ? "-translate-x-full" : "-translate-x-1/2"}`}
                style={{ left: i === 0 ? 0 : i === values.length - 1 ? "100%" : `${((i + 0.5) / values.length) * 100}%` }}>{t}</span>
        ))}
      </div>
    </div>
  );
}
