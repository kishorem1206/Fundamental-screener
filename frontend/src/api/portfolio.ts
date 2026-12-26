import { req } from "./client";

/** One source of a person's holdings, as the backend may show it: never a secret, only its last characters. */
export type BrokerConnection = {
  kind: string; saved: boolean; saved_at?: string; last_import_at?: string | null; last_import?: Record<string, unknown> | null; last_error?: string | null;
  api_key?: string | null; from_env?: boolean; secret_saved?: boolean; session_live?: boolean; session_ends_at?: string | null; account_id?: string | null;
  account_name?: string | null; connected_at?: string | null; url?: string | null; tab?: string | null; token?: string | null; connected?: boolean;
};
export type Connections = { connections: BrokerConnection[]; kite_redirect_url: string; brokers: Record<string, { label: string; help: string }> };
export type TradebookSummary = { trades: number; symbols: number; first: string | null; last: string | null; by_source: Record<string, number> };

export const portfolioApi = {
  connections: () => req<Connections>(`/portfolio/connections`),
  saveKiteKeys: (body: { api_key?: string; api_secret?: string }) => req<BrokerConnection>(`/portfolio/broker/kite/keys`, { method: "PUT", body: JSON.stringify(body) }),
  kiteImport: () => req<{ holdings: number; funds: number; positions: number; trades_today: number; trades_added: number }>(`/portfolio/broker/kite/import`, { method: "POST" }),
  kiteLogout: () => req<{ ended: boolean }>(`/portfolio/broker/kite/session`, { method: "DELETE" }),
  saveBrokerToken: (kind: string, token: string) => req<BrokerConnection>(`/portfolio/broker/${kind}/token`, { method: "PUT", body: JSON.stringify({ token }) }),
  saveSheet: (url: string, tab?: string) => req<BrokerConnection>(`/portfolio/broker/gsheet`, { method: "PUT", body: JSON.stringify({ url, tab }) }),
  importSource: (kind: string) => req<{ rows: number; added: number; already_stored: number; total_trades: number; unreadable: number; trades_read?: number; trades_added?: number; history_from?: string }>(`/portfolio/broker/${kind}/import`, { method: "POST" }),
  indmoneyImport: () => req<{ us_shares: number; crypto: number; value: number; not_priced_by_yahoo: string[] }>(`/portfolio/broker/indmoney/import`, { method: "POST" }),
  removeConnection: (kind: string) => req<{ removed: boolean }>(`/portfolio/broker/${kind}`, { method: "DELETE" }),
  tradebook: () => req<TradebookSummary>(`/portfolio/tradebook`),
  clearTradebook: () => req<{ deleted: number }>(`/portfolio/tradebook`, { method: "DELETE" }),
};
