// Who is signed in (backend app/auth). The whole app sits behind <AuthGate>; any API call that
// comes back "sign in first", "locked" or "change your password" sends the gate back to /api/auth/me.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import SignIn from "./components/SignIn";

export type Account = {
  id: number; email: string; name: string | null; role: "admin" | "member"; status: string;
  can_use_ai: boolean; must_change_password: boolean; avatar_url: string | null;
};
export type AuthConfig = { google: boolean; signups_open: boolean; lockdown: boolean; has_admin: boolean };

type AuthState = { user: Account; refresh: () => void; signOut: () => Promise<void> };
const Ctx = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthGate");
  return v;
}

/** The message in an API error body: auth routes answer {detail: {error, message}}, the rest {message} or {detail}. */
export function errorText(body: unknown, fallback: string): string {
  const b = body as { message?: string; detail?: string | { message?: string } } | null;
  if (!b) return fallback;
  if (typeof b.detail === "object" && b.detail?.message) return b.detail.message;
  return b.message || (typeof b.detail === "string" ? b.detail : "") || fallback;
}

export async function authCall<T>(path: string, body?: unknown, method = "POST"): Promise<T> {
  const res = await fetch(`/api/auth${path}`, {
    method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw Object.assign(new Error(errorText(data, "Something went wrong")), { status: res.status, code: data?.detail?.error ?? data?.error });
  return data as T;
}

// One wrapper around fetch for the whole app, so no page needs to know about sessions.
let onAccessLost: (() => void) | null = null;
let installed = false;
function guardFetch() {
  if (installed) return;
  installed = true;
  const original = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const res = await original(input, init);
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    if ((res.status === 401 || res.status === 403) && url.includes("/api/") && !url.includes("/api/auth/")) {
      const code = await res.clone().json().then((b) => b?.error).catch(() => null);
      if (code === "UNAUTHENTICATED" || code === "LOCKED" || code === "CHANGE_PASSWORD") onAccessLost?.();
    }
    return res;
  };
}

type Me = { user: Account; locked: boolean };

export function AuthGate({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null | undefined>(undefined);   // undefined = still asking
  const [config, setConfig] = useState<AuthConfig | null>(null);

  const refresh = useCallback(() => {
    fetch("/api/auth/me").then(async (r) => setMe(r.ok ? await r.json() : null)).catch(() => setMe(null));
    fetch("/api/auth/config").then((r) => r.json()).then(setConfig).catch(() => undefined);
  }, []);

  useEffect(() => {
    guardFetch();
    onAccessLost = refresh;
    refresh();
    return () => { onAccessLost = null; };
  }, [refresh]);

  const signOut = useCallback(async () => {
    await authCall("/signout").catch(() => undefined);
    setMe(null);
    refresh();
  }, [refresh]);

  if (me === undefined) return <div className="min-h-screen" style={{ background: "var(--bg-base)" }} />;
  if (!me || me.locked || me.user.must_change_password) {
    return <SignIn config={config} me={me} onSignedIn={refresh} onSignOut={signOut} />;
  }
  return <Ctx.Provider value={{ user: me.user, refresh, signOut }}>{children}</Ctx.Provider>;
}
