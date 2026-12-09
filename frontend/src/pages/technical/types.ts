export interface ChatSession {
  id: string;
  title: string | null;
  llm_provider: string | null;
  llm_model: string | null;
  message_count: number;
  last_active_at: string;
  created_at: string;
}

export interface AssistantAction { type: "page" | "watch" | "view"; label: string; page?: import("../../app/TopBar").Section; analysis_id?: string; go?: boolean }

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  llm_intent_type: string | null;
  created_at: string;
  actions?: AssistantAction[];
  // Daylight phase 12: the structured side of an answer, built from the tool results (never from the model's text)
  blocks?: AnswerBlock[];
  steps?: AnswerStep[];
  ms?: number;
}

export interface AnswerStep { tool: string; label: string; ms: number; ok: boolean }
export interface ReadingRow { label: string; value: string; note: string | null; as_of: string | null; section: string }
export type AnswerBlock =
  | { type: "stock_card"; stock_id: string; symbol: string; company: string; sector: string | null; price: number | null; chg: number | null; chg_pct: number | null;
      price_date: string | null; combined: number | null; research_class: string | null; action: string | null; combined_as_of: string | null; market_cap_cr: number | null;
      vs_nifty: { period: string; pts: number | null }[] }
  | { type: "readings"; symbol: string; rows: ReadingRow[] }
  | { type: "table"; title: string; columns: string[]; rows: { symbol: string; company: string | null; cells: string[] }[]; total: number; link: { section: string; tab?: string } }
  | { type: "sources"; items: { section: string; page: string; as_of: string | null; symbol: string | null }[] };
export type StreamEvent =
  | { type: "step_start"; tool: string; label: string }
  | ({ type: "step_done" } & AnswerStep)
  | { type: "done"; message: ChatMessage }
  | { type: "error"; detail: string };
