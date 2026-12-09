import type { ChatSession, ChatMessage, StreamEvent } from "./types";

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

/** Daylight phase 12: the answer as a stream of tool steps, then the message. `signal` stops reading (the server still saves it). */
export async function streamChatMessage(
  sessionId: string, body: { message: string; stocks?: string[]; universe?: string }, onEvent: (e: StreamEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const r = await fetch(`${BASE}/chat/sessions/${sessionId}/messages/stream`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
  });
  if (!r.ok || !r.body) {
    const detail = await r.json().catch(() => ({}));
    throw new Error((detail as { detail?: string; message?: string }).detail ?? (detail as { message?: string }).message ?? `HTTP ${r.status}`);
  }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let cut;
    while ((cut = buf.indexOf("\n\n")) >= 0) {
      const line = buf.slice(0, cut).trim();
      buf = buf.slice(cut + 2);
      if (line.startsWith("data: ")) onEvent(JSON.parse(line.slice(6)) as StreamEvent);
    }
  }
}

export async function listChatSessionsMany(limit = 100): Promise<ChatSession[]> {
  const r = await fetch(`${BASE}/chat/sessions?limit=${limit}`);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return ((await r.json()) as { sessions: ChatSession[] }).sessions;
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
