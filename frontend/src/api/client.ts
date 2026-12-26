export const BASE = "/api";

export async function req<T>(path: string, options?: RequestInit): Promise<T> {
  // Standalone export build: every GET the dashboard needs was pre-fetched
  // and embedded by html_export_service.py, keyed by this exact path string.
  // No section component needs to know this — same call, same path, either
  // build. See frontend/src/vite-env.d.ts + main.tsx.
  const bundle = window.__EXPORT_BUNDLE__;
  if (bundle) {
    if (path in bundle) return bundle[path] as T;
    throw new Error("Not kept in this saved copy of the report. It is in the app.");
  }
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ message: res.statusText }));
    throw new Error(err.message || err.detail || "Request failed");
  }
  return res.json() as Promise<T>;
}
