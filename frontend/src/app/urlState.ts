// Where the user is, kept in the address bar so a reload (or a bookmark) opens the same page (user, 2026-12-07):
// ?section=technical&tab=chart&symbol=RELIANCE&tf=1D, ?section=explore&analysis=<id>. replaceState only, so the
// browser's history is not filled with every tab click.

export function readParam(name: string): string | null {
  return new URLSearchParams(window.location.search).get(name);
}

/** Set (or, with null/undefined, remove) query parameters, keeping the others. */
export function writeParams(values: Record<string, string | null | undefined>) {
  const q = new URLSearchParams(window.location.search);
  for (const [k, v] of Object.entries(values)) {
    if (v == null || v === "") q.delete(k);
    else q.set(k, v);
  }
  const s = q.toString();
  const url = `${window.location.pathname}${s ? `?${s}` : ""}${window.location.hash}`;
  if (url !== `${window.location.pathname}${window.location.search}${window.location.hash}`) window.history.replaceState(window.history.state, "", url);
}
