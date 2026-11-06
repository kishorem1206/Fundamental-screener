// The door: sign in, ask for an account, choose a new password, or see why the app is closed.
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { authCall, type Account, type AuthConfig } from "../auth";

type Mode = "signin" | "request" | "requested";

const OUTCOMES: Record<string, string> = {
  pending: "Your request has reached the admin. You can sign in once it is approved.",
  blocked: "This account has been switched off. Contact the admin.",
  locked: "The app is locked by the admin right now.",
  signups_closed: "New sign-ups are paused by the admin.",
  google_failed: "Google sign-in didn't complete. Try again.",
};

const input = { background: "var(--bg-input)", border: "1px solid var(--border-subtle)", color: "var(--text-primary)" };

export default function SignIn({ config, me, onSignedIn, onSignOut }: {
  config: AuthConfig | null;
  me: { user: Account; locked: boolean } | null;
  onSignedIn: () => void;
  onSignOut: () => void;
}) {
  const [mode, setMode] = useState<Mode>("signin");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const outcome = params.get("auth");
    if (outcome) {
      setNote(OUTCOMES[outcome] ?? "");
      params.delete("auth");
      const rest = params.toString();
      window.history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : ""));
    }
  }, []);

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  if (me?.locked) {
    return (
      <Shell title="The app is locked" subtitle="The admin has paused access for everyone except admins. Try again later.">
        <button onClick={onSignOut} className="w-full py-2.5 rounded-lg text-sm" style={{ border: "1px solid var(--border-subtle)", color: "var(--text-secondary)" }}>
          Sign out
        </button>
      </Shell>
    );
  }

  if (me?.user.must_change_password) {
    return <ChangePassword email={me.user.email} onDone={onSignedIn} onSignOut={onSignOut} />;
  }

  if (mode === "requested") {
    return (
      <Shell title="Request sent" subtitle="The admin will review it. Once approved, sign in with the same email and password.">
        <button onClick={() => { setMode("signin"); setNote(""); }} className="w-full py-2.5 rounded-lg text-sm font-medium"
                style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}>Back to sign in</button>
      </Shell>
    );
  }

  return (
    <Shell title={mode === "signin" ? "Sign in" : "Request access"}
           subtitle={mode === "signin" ? "Research, screens and your own portfolio, in one place." : "The admin approves every new account before it can be used."}>
      {note && <Banner tone="info">{note}</Banner>}
      {config && !config.has_admin && (
        <Banner tone="info">
          No admin account yet. In the terminal, run <span className="font-mono">cd backend &amp;&amp; uv run python -m app.auth.cli create-admin you@example.com</span>
        </Banner>
      )}
      {config?.google && (
        <>
          <a href="/api/auth/google/start" className="w-full flex items-center justify-center gap-2.5 py-2.5 rounded-lg text-sm font-medium"
             style={{ border: "1px solid var(--border-subtle)", color: "var(--text-primary)", background: "var(--bg-card)" }}>
            <GoogleMark /> Continue with Google
          </a>
          <div className="flex items-center gap-3 text-[11px] uppercase tracking-wider" style={{ color: "var(--text-dim)" }}>
            <span className="flex-1 h-px" style={{ background: "var(--border-subtle)" }} /> or <span className="flex-1 h-px" style={{ background: "var(--border-subtle)" }} />
          </div>
        </>
      )}
      {mode === "signin" ? (
        <CredentialsForm busy={busy} submit="Sign in" onSubmit={(f) => run(async () => {
          await authCall("/signin", { email: f.email, password: f.password });
          onSignedIn();
        })} />
      ) : (
        <CredentialsForm busy={busy} withName submit="Send request" minLength={10} onSubmit={(f) => run(async () => {
          await authCall("/signup", { name: f.name, email: f.email, password: f.password });
          setMode("requested");
        })} />
      )}
      {error && <Banner tone="error">{error}</Banner>}
      <p className="text-xs text-center" style={{ color: "var(--text-dim)" }}>
        {mode === "signin" ? (
          config?.signups_open === false ? "New sign-ups are paused." :
            <>No account? <button className="underline" style={{ color: "var(--accent-gold)" }} onClick={() => { setMode("request"); setError(""); }}>Request access</button></>
        ) : (
          <>Already approved? <button className="underline" style={{ color: "var(--accent-gold)" }} onClick={() => { setMode("signin"); setError(""); }}>Sign in</button></>
        )}
      </p>
    </Shell>
  );
}

function CredentialsForm({ busy, submit, withName, minLength, onSubmit }: {
  busy: boolean; submit: string; withName?: boolean; minLength?: number;
  onSubmit: (f: { name: string; email: string; password: string }) => void;
}) {
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const go = (e: FormEvent) => { e.preventDefault(); onSubmit(f); };
  return (
    <form onSubmit={go} className="space-y-3">
      {withName && <Field label="Your name"><input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} autoComplete="name" className="w-full rounded-lg px-3 py-2 text-sm" style={input} /></Field>}
      <Field label="Email"><input required type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} autoComplete="email" className="w-full rounded-lg px-3 py-2 text-sm" style={input} /></Field>
      <Field label={minLength ? `Password (at least ${minLength} characters)` : "Password"}>
        <input required type="password" minLength={minLength} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })}
               autoComplete={withName ? "new-password" : "current-password"} className="w-full rounded-lg px-3 py-2 text-sm" style={input} />
      </Field>
      <button disabled={busy} className="w-full py-2.5 rounded-lg text-sm font-medium disabled:opacity-60" style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}>
        {busy ? "One moment…" : submit}
      </button>
    </form>
  );
}

function ChangePassword({ email, onDone, onSignOut }: { email: string; onDone: () => void; onSignOut: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const go = async (e: FormEvent) => {
    e.preventDefault();
    if (next !== again) { setError("The new passwords don't match."); return; }
    setBusy(true);
    setError("");
    try {
      await authCall("/password", { current, new: next });
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Shell title="Choose your password" subtitle={`${email} was given a one-time password. Pick your own before going on.`}>
      <form onSubmit={go} className="space-y-3">
        <Field label="One-time password"><input required type="password" value={current} onChange={(e) => setCurrent(e.target.value)} autoComplete="current-password" className="w-full rounded-lg px-3 py-2 text-sm" style={input} /></Field>
        <Field label="New password (at least 10 characters)"><input required type="password" minLength={10} value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" className="w-full rounded-lg px-3 py-2 text-sm" style={input} /></Field>
        <Field label="New password again"><input required type="password" minLength={10} value={again} onChange={(e) => setAgain(e.target.value)} autoComplete="new-password" className="w-full rounded-lg px-3 py-2 text-sm" style={input} /></Field>
        <button disabled={busy} className="w-full py-2.5 rounded-lg text-sm font-medium disabled:opacity-60" style={{ background: "var(--accent-gold)", color: "var(--on-accent)" }}>
          {busy ? "Saving…" : "Save and continue"}
        </button>
      </form>
      {error && <Banner tone="error">{error}</Banner>}
      <button onClick={onSignOut} className="text-xs underline mx-auto block" style={{ color: "var(--text-dim)" }}>Sign out</button>
    </Shell>
  );
}

function Shell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-12" style={{ background: "var(--bg-base)" }}>
      <div className="w-full max-w-sm">
        <div className="flex items-center gap-3 mb-8 justify-center">
          <div className="w-9 h-9 rounded-lg flex items-center justify-center"
               style={{ background: "rgba(var(--accent-gold-rgb),0.15)", border: "1px solid rgba(var(--accent-gold-rgb),0.3)" }}>
            <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="var(--accent-gold)" strokeWidth="2"><path d="M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z"/></svg>
          </div>
          <div className="text-lg font-semibold" style={{ color: "var(--text-primary)", fontFamily: "var(--font-display)" }}>Kishore Stock Screener</div>
        </div>
        <div className="card-rich p-6 space-y-4">
          <div>
            <h1 className="text-xl font-semibold" style={{ color: "var(--text-primary)", fontFamily: "var(--font-display)" }}>{title}</h1>
            <p className="text-sm mt-1" style={{ color: "var(--text-secondary)" }}>{subtitle}</p>
          </div>
          {children}
        </div>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block"><span className="block text-xs mb-1" style={{ color: "var(--text-secondary)" }}>{label}</span>{children}</label>;
}

function Banner({ tone, children }: { tone: "info" | "error"; children: ReactNode }) {
  const rgb = tone === "error" ? "var(--accent-red-rgb)" : "var(--accent-gold-rgb)";
  return (
    <div className="rounded-lg px-3 py-2 text-xs leading-relaxed" role={tone === "error" ? "alert" : "status"}
         style={{ background: `rgba(${rgb},0.1)`, border: `1px solid rgba(${rgb},0.3)`, color: tone === "error" ? "var(--accent-red)" : "var(--text-primary)" }}>
      {children}
    </div>
  );
}

function GoogleMark() {
  return (
    <svg width="16" height="16" viewBox="0 0 48 48" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>
      <path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/>
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/>
    </svg>
  );
}
