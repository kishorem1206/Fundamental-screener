import type { ChatSession, ChatMessage } from "./types";

// Served by the merged backend under /api/technical (was the old app's root).
const BASE = "/api/technical";

// ─── Chat API ─────────────────────────────────────────────────────────────────

export async function createChatSession(title?: string): Promise<ChatSession> {
  const r = await fetch(`${BASE}/chat/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: title ?? null }),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json() as Promise<ChatSession>;
}

export async function listChatSessions(): Promise<ChatSession[]> {
  const r = await fetch(`${BASE}/chat/sessions`);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const body = (await r.json()) as { sessions: ChatSession[] };
  return body.sessions;
}

export async function getChatMessages(sessionId: string): Promise<ChatMessage[]> {
  const r = await fetch(`${BASE}/chat/sessions/${sessionId}/messages`);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const body = (await r.json()) as { messages: ChatMessage[] };
  return body.messages;
}

export async function sendChatMessage(
  sessionId: string,
  message: string,
): Promise<ChatMessage> {
  const r = await fetch(`${BASE}/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!r.ok) {
    const detail = await r.json().catch(() => ({}));
    throw new Error((detail as { detail?: string; message?: string }).detail ?? (detail as { message?: string }).message ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<ChatMessage>;
}

export async function deleteChatSession(sessionId: string): Promise<void> {
  await fetch(`${BASE}/chat/sessions/${sessionId}`, { method: "DELETE" });
}

// ─── TradingView screener API ────────────────────────────────────────────────

export interface TVField { name: string; label: string; type: string; timeframes: string[]; value_count: number; values: string[] }
export interface TVMarkets { countries: string[]; other: string[]; operators: Record<string, string>; asset_scopes: string[] }
export interface TVFilterNode { op: string; field?: string; value?: unknown; value2?: unknown; value3?: unknown; children?: TVFilterNode[] }
export interface TVScanRequest {
  markets: string[]; columns: string[]; filters: TVFilterNode | null; sort_by: string | null;
  ascending: boolean; limit: number; offset?: number; tickers?: string[]; index?: string | null; asset_scope?: string;
}
export interface TVScanResult { total: number; columns: string[]; rows: Record<string, unknown>[]; cached: boolean }
export interface TVPreset extends Partial<TVScanRequest> { id: string; name: string; market: string }

async function tvJson<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${BASE}/tv${path}`, init);
  if (!r.ok) {
    const d = await r.json().catch(() => ({})) as { message?: string; detail?: string };
    throw new Error(d.message ?? d.detail ?? `HTTP ${r.status}`);
  }
  return r.json() as Promise<T>;
}
export const getTVMarkets = () => tvJson<TVMarkets>("/markets");
export const getTVFields  = (market: string) => tvJson<TVField[]>(`/fields?market=${encodeURIComponent(market)}`);
export const getTVPresets = () => tvJson<TVPreset[]>("/presets");
export const scanTV = (body: TVScanRequest) =>
  tvJson<TVScanResult>("/scan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
