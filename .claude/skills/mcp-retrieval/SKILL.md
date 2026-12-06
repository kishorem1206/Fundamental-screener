---
name: mcp-retrieval
description: How to get market data from NSE's official MCP servers in this project (nse-bhavcopy for history, corporate actions and index data; cm-market for live quotes), their quirks, pacing and what each tool is good for. Use before calling any mcp__nse-bhavcopy__ or mcp__cm-market__ tool, or when planning data retrieval for research.
---

# NSE MCP retrieval

Two official NSE servers, no login (configured in `.mcp.json`):
- `nse-bhavcopy` (https://mcp.nseindia.in/bhavcopy/cm/mcp): 5 years of daily OHLCV from the official bhavcopy
  (SME and InvITs included), corporate actions with ex-dates and adjustment factors, bulk quotes, 52-week
  high/low, index history, valuation and breadth.
- `cm-market` (https://mcp.nseindia.in/cmmkt/mcp): live quotes refreshed every minute, live indices,
  gainers and losers, the market wrap. Live only during 09:15-15:30 IST, Monday to Friday.

## Rules
- NSE is the source for anything NSE publishes (user rule). Statements come from Screener through the app,
  not from these servers.
- Prices are **unadjusted**: adjust with the corporate-action factors before comparing across a split or bonus.
- Resolve names first: `nse_lookup_symbol` (or `search_symbols`), then use the symbol.
- Pacing is automatic: the PreToolUse hook (`.claude/hooks/mcp_pretool.py`) keeps at least 1 second between
  calls to each server, across all sessions and subagents. NSE throttles bursts for about a minute (calls
  hang), so prefer one bulk call (`get_bulk_quote`, `compare_stocks`) to many single ones.
- `get_corporate_actions` often hangs; retry once, and for many stocks use the app's NSE website feed instead
  (`backend/app/ingestion/nse_filings.py`). `cm_get_equity_stocks` with a large limit times out.
- The first call for a symbol can hang and then work on retry.

## Which tool
| Need | Tool |
|---|---|
| Close on a date | `get_ltp_by_date` |
| Daily history | `get_stock_history` |
| Splits, bonuses, dividends | `get_corporate_actions` |
| Several symbols at once | `get_bulk_quote`, `compare_stocks` |
| Relative performance | `get_stock_vs_index`, `get_price_performance` |
| Index level, PE, breadth | `get_index_snapshot`, `get_index_valuation`, `get_market_breadth` |
| Live price | `cm_get_stock_quote` (during market hours) |

Record every value with its tool, arguments and as-of date. Never compute or round a value you report as retrieved.
