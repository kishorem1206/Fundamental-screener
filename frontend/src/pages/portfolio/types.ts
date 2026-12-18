// Shapes of /api/portfolio/analytics/* (backend app/portfolio/trade_reports.py).

/** Realised (the shares sold in the range) and unrealised (what is held at its end), each with its own P&L and XIRR (trade_reports.split). */
export type SplitFields = {
  realised_xirr: number | null; realised_cost: number; realised_return_pct: number; realised_pnl_delivery: number; realised_xirr_delivery: number | null;
  unrealised_xirr: number | null; unrealised_cost: number; unrealised_value: number; unrealised_return_pct: number; unrealised_as_of: string;
};
export type OverviewData = SplitFields & {
  empty: boolean; realised_pnl: number; unrealised_pnl: number; total_pnl: number; open_positions: number; invested: number;
  current_value: number; today_pnl: number; win_rate: number; profit_factor: number; xirr: number | null; total_trades: number;
  total_symbols: number; avg_holding_days: number; largest_win: number; largest_loss: number; first_trade: string; last_trade: string;
  xirr_left_out?: Record<string, number>; opening_lots?: number; pending_cost_sales?: number;
};

export type Holding = {
  symbol: string; account?: "SECONDARY" | null; name: string; isin: string | null; stock_id: string | null; accounts?: Record<string, number> | null; quantity: number; avg_cost: number; invested_value: number;
  current_value: number; ltp: number | null; day_change_pct: number | null; today_pnl: number | null; total_pnl: number; pnl_pct: number;
  cagr: number | null; sector: string; industry: string | null; market_cap: string; kind: string | null; buy_date: string | null; priced: boolean;
  weight: number; weight_now: number; opening_qty?: number; pending_cost_qty?: number;
};
export type Slice = { label: string; invested_value: number; current_value: number; weight: number; weight_now: number };
export type HoldingsResponse = { holdings: Holding[]; source: "broker" | "tradebook"; as_of: string | null; distribution: { by_sector: Slice[]; by_market_cap: Slice[] } };

export type StockRow = {
  symbol: string; name: string; isin: string | null; stock_id: string | null; sector: string | null; bought_qty: number; opening_qty?: number; opening_value?: number; sold_qty: number;
  remaining_qty: number; buy_value: number; sell_value: number; realised_pnl: number; unrealised_pnl: number; total_pnl: number; turnover: number;
  avg_holding_days: number; win_rate: number; trade_count: number; closed: number; return_pct: number; avg_buy_price: number | null;
  first_trade: string; last_trade: string;
};

export type JournalEntry = {
  id: number; symbol: string; buy_date: string; sell_date: string; holding_days: number; quantity: number; buy_price: number; sell_price: number;
  invested_value: number; exit_value: number; profit: number; return_pct: number; intraday: boolean; charges: number; net_profit: number; reference: string;
};
export type Charges = { brokerage: number; stt: number; transaction: number; sebi: number; stamp: number; gst: number; dp: number; total: number };
export type Journal = { entries: JournalEntry[]; total: number; page: number; limit: number; gross_profit: number; charges: Charges; net_profit: number;
  intraday_count: number; delivery_count: number };

export type PerformanceData = SplitFields & {
  empty: boolean; realised_pnl: number; unrealised_pnl: number; total_pnl: number; profit_factor: number; sharpe: number; sortino: number;
  calmar: number | null; max_drawdown: number; max_drawdown_days: number; time_weighted_return: number | null; time_weighted_annual: number | null;
  win_rate: number; avg_winner: number; avg_loser: number; expectancy: number; cagr: number | null; xirr: number | null; kelly: number;
  risk_of_ruin: number | null; average_stake_pct: number; closed_trades: number;
};

export type CurvePoint = { date: string; portfolio_value: number; invested_value: number; pnl: number; drawdown: number };
export type MonthRow = { year: number; month: number; label: string; realised_pnl: number; trade_count: number; win_rate: number };

export type TaxEntry = { symbol: string; buy_date: string; sell_date: string; holding_days: number; quantity: number; buy_value: number; sell_value: number;
  profit: number; tax_type: "STCG" | "LTCG"; financial_year: string; rate: number };
export type TaxData = {
  financial_years: string[]; financial_year: string | null; stcg_profit: number; stcg_loss: number; net_stcg: number; stcg_rate: number;
  ltcg_profit: number; ltcg_loss: number; net_ltcg: number; ltcg_rate: number; short_term_loss_set_off: number; ltcg_exemption: number;
  taxable_stcg: number; taxable_ltcg: number; tax: number; carried_forward_loss: { short_term: number; long_term: number }; entries: TaxEntry[];
  pending_cost?: { symbol: string; sell_date: string; quantity: number; sell_value: number }[];
};

export type Anomaly = { type: string; severity: "critical" | "warning" | "info"; symbol: string; description: string; confidence: number; impact: string; action: string };

export type Bucket = { label: string; profit: number; return_pct: number; trade_count: number; win_rate: number; turnover: number };
export type BehaviourData = {
  empty: boolean; best_holding_period: string; worst_holding_period: string; best_day: string; worst_day: string; best_month: string; worst_month: string;
  most_profitable_stock: string; most_expensive_mistake: string; largest_gain: number; largest_loss: number; by_day: Bucket[]; by_month: Bucket[]; by_holding_period: Bucket[];
};
export type AlphaData = { by_sector: Bucket[]; by_market_cap: Bucket[]; by_holding_period: Bucket[] };

export type Benchmark = { name: string; xirr: number | null; cagr: number | null; value_now: number; alpha: number | null; beta: number | null; tracking_error: number | null; from: string; to: string };
export type MarketComparison = { empty: boolean; portfolio_xirr: number | null; portfolio_cagr: number; portfolio_value_now: number | null; benchmarks: Benchmark[]; basis: string };

export type TradeLine = { symbol: string; profit: number; return_pct: number; holding_days: number; buy_date: string; sell_date: string };
export type StrategyData = { empty: boolean; top_winners: TradeLine[]; top_losers: TradeLine[]; avg_winner: number; avg_loser: number; risk_reward: number;
  profit_factor: number; expectancy: number; kelly: number; risk_of_ruin: number | null; average_stake_pct: number | null };

export type Session = { symbol: string; date: string; buy_qty: number; sell_qty: number; buy_value: number; sell_value: number; turnover: number; pnl: number; won: boolean };
export type IntradayData = { total_sessions: number; total_pnl?: number; total_turnover?: number; win_rate?: number; largest_win?: number; largest_loss?: number;
  sessions: Session[]; monthly: { month: string; pnl: number; sessions: number; turnover: number; win_rate: number }[] };

export type DayRow = { date: string; portfolio_value: number; invested_value: number; pnl: number; realised: number; dividends: number; nifty_close: number;
  day_return_pct: number; nifty_day_pct: number | null; alpha: number | null; beat_nifty: boolean | null; total_pnl: number; total_return_pct: number };
export type DailyData = { days: DayRow[]; dividends: { total: number; by_symbol: Record<string, number>; by_year: Record<string, number> };
  price_basis_corrected: string[]; summary: { days: number; days_beating_nifty: number; beat_rate: number | null; portfolio_return_pct: number | null; nifty_return_pct: number | null } };

export type Fund = { name: string; isin: string | null; source: string; asset_class: string; quantity: number | null; avg_price: number | null; last_price: number | null;
  invested: number | null; value: number; pnl: number | null; as_of: string; nav_date: string | null };
export type Funds = { funds: Fund[]; invested: number; value: number; pnl: number | null };

export type Insight = { id: number; type: string; title: string; description: string; priority: "high" | "medium" | "low"; metric: string | null; value: string | null };
export type Insights = { insights: Insight[]; recommendations: Insight[]; warnings: Insight[]; opportunities: Insight[] };

// The review of what is owned (backend app/portfolio/analysis.py, GET /api/portfolio).
type Scores = Record<string, number | null>;
export interface ReviewHolding {
  id: string; source: string; name: string; symbol: string | null; asset_class: string; class_basis: string | null;
  quantity: number | null; last_price: number | null; value: number; pct_of_total: number; pct_of_equity?: number;
  framework?: (Scores & { classification: string | null; action: string | null; size: string | null; matrix: string | null }) | null;
  sector?: string; sector_pct_of_equity?: number; size_after_checks?: string | null; target_band_pct?: [number, number] | null;
  add_value_to_band_mid?: number | null; notes?: string[]; correlation_with_rest?: number | null;
  comparison?: { candidate: string; candidate_classification: string; candidate_action: string; clearly_better: boolean; why: string;
    better_company: boolean; better_opportunity: boolean; scores: Record<string, { held: number | null; candidate: number | null }> } | null;
  final_action?: string; final_reason?: string;
}
export interface PortfolioResponse {
  empty: boolean; total: number; equity_book?: number; prices_as_of?: string;
  allocation?: { asset_class: string; value: number; pct: number; target_pct: number | null; status: string | null }[];
  sectors?: { sector: string; value: number; pct_of_equity: number | null; over_limit: boolean }[];
  holdings: ReviewHolding[];
  risk?: { volatility_pct?: number; max_fall_1y_pct?: number; return_1y_pct?: number; within_drawdown_tolerance?: boolean; basis?: string; reason?: string };
  candidates?: (Scores & { symbol: string; company_name: string; sector: string; basic_industry: string | null; classification: string; action: string; size: string | null;
    vs_weakest_holding_in_industry: { holding: string; clearly_better: boolean; why: string } | null })[];
  settings: { max_stock_pct: number; max_sector_pct: number; drawdown_tolerance_pct: number; targets: Record<string, number> };
}


// US shares and crypto (backend app/portfolio/global_assets.py, GET /api/portfolio/global).
export type GlobalRow = { id: string; kind: "US" | "CRYPTO"; symbol: string; name: string; yahoo: string | null; quantity: number | null; avg_cost: number | null;
  cost_currency: "USD" | "INR" | null; as_entered: boolean; note: string | null; source: "GLOBAL" | "INDMONEY" | "MANUAL";
  price_usd: number | null; value_usd: number | null; value: number; invested: number | null; pnl: number | null; pnl_pct: number | null; pnl_usd: number | null;
  day_change_pct: number | null; price_date: string | null };
export type GlobalTotals = { value: number; invested: number; pnl: number | null; count: number };
export type GlobalData = { holdings: GlobalRow[]; totals: Record<"US" | "CRYPTO", GlobalTotals>; usd_inr: number | null; source: string };
