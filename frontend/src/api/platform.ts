import { BASE, req } from "./client";

export const platformApi = {
  transcribeAudio: async (audio: Blob) => {
    const form = new FormData();
    form.append("audio", audio, audio.type.includes("mp4") ? "speech.m4a" : "speech.webm");
    const res = await fetch(`${BASE}/voice/transcribe`, { method: "POST", body: form });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "Could not read that recording");
    }
    return res.json() as Promise<{ text: string }>;
  },
  stockGlance: (key: string) => req<import("../shared/components/StockGlance").Glance>(`/stocks/glance/${encodeURIComponent(key)}`),
};
