export interface ChatSession {
  id: string;
  title: string | null;
  llm_provider: string | null;
  llm_model: string | null;
  message_count: number;
  last_active_at: string;
  created_at: string;
}

export interface AssistantAction { type: "page" | "watch" | "view"; label: string; page?: import("../components/TopBar").Section; analysis_id?: string; go?: boolean }

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  llm_intent_type: string | null;
  created_at: string;
  actions?: AssistantAction[];
}
