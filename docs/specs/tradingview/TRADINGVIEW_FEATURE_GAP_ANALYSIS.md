# TradingView-style workspace — feature gap analysis

6 Dec 2026. Status: **Exists** (works today), **Partial** (some of it, or only on one screen), **Missing**.

- Evidence is from `TRADINGVIEW_AUDIT_CURRENT_STATE.md` ([R] repository, [M] measured).
- Complexity is relative: Low / Medium / High.
- No time estimates are given.

Paths: `frontend/src/…`, `backend/app/…`.

## 1. Feature inventory

| Feature | Existing implementation | Frontend | Backend / API | Data source | Status | Gap | Complexity |
|---|---|---|---|---|---|---|---|
| Candlestick chart | SVG candles | `BollingerChart.tsx`, `MtfChart.tsx`, `StageChart.tsx`, `TrendlineChart.tsx` | `/api/technical/{bollinger,mtf}/chart`, `/api/stages/stock`, `/api/trendlines/stock` | `price_bars_daily`, `intraday_bars` | Partial | One fixed view per screen; no zoom or pan | Medium |
| Zoom / pan | — | — | — | — | Missing | Engine needed | Low with Lightweight Charts |
| Crosshair + OHLC readout | Hover line and readout | same four charts | — | — | Exists (per chart) | Reuse the behaviour in the new engine | Low |
| Chart types (hollow, Heikin Ashi, OHLC, line, area, baseline) | — | — | — | Derivable from OHLCV | Missing | Frontend derivation | Low |
| Renko | — | — | — | Derivable (brick rules) | Missing | Brick-size rule; later | Medium |
| Timeframes 5M–1M (10 timeframes) | `TIMEFRAMES` buttons (5 copies) | `bollingerApi.ts:4`, Bollinger/MTF pages and details | `bollinger/candles.py` | 5m NSE/Yahoo, 60m Yahoo, daily NSE | Exists (Bollinger/MTF only) | One shared selector | Low |
| 1M, 2M, 3M | — | — | — | No source [T] | **Out of scope** (decision 6 Dec: 5M is the finest) | — | — |
| Forming candle in real time | Forming candle drawn hollow; recorder upserts the 5M bar each minute; live provisional daily row | `BollingerChart.tsx` | `technical/bollinger/recorder.py`, `prices/live.py`, `bollinger/candles.py` (`complete`, `partial`) | NSE minute feed | Partial (Bollinger chart only) | 60-second refresh in the workspace on any timeframe; nothing new stored | Low |
| 45M | — | — | `sessions.py` rules extendable | 5M | Missing | Bucket rule | Low |
| Volume pane | Volume bars | Bollinger, Stage, Trendline charts | — | as above | Exists | — | Low |
| Indicator panes (fixed) | RSI, MACD, OBV, RS panes | MtfChart, TrendlineChart, StageChart | engines | — | Partial | Not user-configurable | Medium |
| Indicator library: add, remove, configure, templates | — | — | — | — | Missing | Registry, UI, per-user templates | High |
| SMA / EMA | Several copies | — | `opportunities/structure.py` L60-68, trendlines route, stages | daily | Exists (backend) | One definition for charts | Low |
| RSI, MACD, Bollinger | Plugins and engines | — | `technical/indicators/plugins/`, `mtf/`, `bollinger/engine.py` | all timeframes | Exists | Expose as chart series | Low |
| ATR, pivots | `atr`, `pivots` | — | `opportunities/structure.py` L76-81, `trendlines/engine.py` | daily | Exists (backend) | One definition | Low |
| OBV, volume average, relative volume | in routes or engines | TrendlineChart | `routes/technical/trendlines.py` L273, `bollinger/engine.py` | — | Exists (backend) | Expose | Low |
| VWAP, Supertrend, ADX, Stochastic, Stoch RSI, CCI, ROC, Williams %R, Ichimoku, PSAR, WMA, Keltner, Donchian, StdDev, MFI, CMF, A/D, Anchored VWAP | — (VWAP/Donchian/MFI only as TradingView scanner field names) | — | `technical/tradingview_screener/*` | — | Missing | New plugins, one each | Medium (many, each simple) |
| Volume Profile | — | — | — | 5M volume (approximate: unknown on `partial` bars) | Missing | Volume by 5M bar, not by trade price; labelled approximate | High |
| Relative strength vs index | RS pane; RS-Ratio rotation | StageChart, RotationChart | `stages/indicators.py`, `markets/structure/rs.py` | `index_bars_daily` | Exists | Comparison overlay in the workspace | Low |
| Multi-timeframe matrix | RSI/MACD confluence across 10 timeframes | `MtfPage`, `MtfDetail` | `technical/mtf/confluence.py` | — | Partial | Add trend (MA), Bollinger position, Supertrend, ADX, volume, breakout per timeframe; freshness per timeframe | Medium |
| Drawing: trendline | Manual line, two handles, saved | `TrendlineChart.tsx` L99-112 | `PUT/DELETE /api/trendlines/manual`; `trendline_manual` | — | Partial (one line, shared, Trendline page only) | General drawing layer, per user | High |
| Drawing: horizontal/vertical, channels, rectangles, Fibonacci, arrows, text, freehand, regression | — | — | — | — | Missing | Primitives and persistence | High |
| Measurement (price, %, bars, sessions, date range, drawdown) | — | — | — | candle data | Missing | Measure tool on candle values | Medium |
| Detected levels (support, resistance, breakouts) | Detected resistance lines, breakout markers, stage bands | TrendlineChart, StageChart | `trendlines/engine.py`, `stages/` | — | Exists (own charts) | Show as overlays in the workspace | Low |
| Candlestick patterns | — | — | — | — | Missing | New rule set | Medium |
| Chart patterns | Partly: falling resistance, VCP, Stage bases, breakout and breakdown | TrendlineChart, StageChart | `trendlines/engine.py`, `stages/classify.py` | — | Partial | H&S, double top/bottom, triangles, flags, cup and handle: new, reusing pivots | High |
| Sector charts | Market Structure index pages, rotation | `pages/markets/structure/*` | `/api/market/*`, `index_bars_daily` | NSE index file | Partial | Sector candles in the workspace; daily only | Medium |
| Sector breadth (above 20/50/200, A/D) | breadth by universe | Market Structure | `markets/structure/breadth.py` L55-59 | daily | Exists (universe level) | Per sector, if constituents are mapped | Medium |
| Stock vs sector / Nifty 50 / Nifty 500 | Stage RS vs Nifty 500; MCP `get_stock_vs_index` | StageChart | `stages/`, `prices/benchmarks.py` | `index_bars_daily` | Partial | Overlay and ratio line | Low |
| Multi-chart layouts, sync | — | — | — | — | Missing | Layout manager | High |
| Saved layouts / chart settings | — (only screener settings in localStorage) | `OpportunityDashboard` L12, `TVScreenerPage` L8 | — | — | Missing | Per-user tables | Medium |
| Replay | — | — | — | needs stored candles | Missing | Later | Medium |
| Real 1-minute OHLCV | — | — | — | No provider today [T] | **Out of scope** (decision 6 Dec) | — | — |
| Intraday history | 5M bars, NSE-recorded (2 days so far) and Yahoo (70 days) | — | `intraday_bars`, `bollinger/candles.py` | NSE first, Yahoo gaps (decision 6 Dec) | Exists | Show the source per candle; no new storage | Low |
| Open chart from any page | Glance drawer, `openOnPage` | `StockGlance.tsx` L145-183, `App.tsx:97-132` | — | — | Exists (mechanism) | Add "Open chart" later | Low |

## 2. Reusable pieces
- **Candles:**
  - `technical/bollinger/candles.py` (`candles`, `aggregate`, `_adjust`)
  - `technical/bollinger/sessions.py` (`bucket`, `session_bounds`, `in_session`, `complete`)
  - `markets/daily/session.py` (trading sessions)
- **Indicators:**
  - `technical/indicators/plugins/{rsi,macd,bollinger,rsi_momentum,volume_strength}.py`
  - `technical/mtf/*`, `technical/divergence/engine.py`, `technical/macd/engine.py`
  - `technical/bollinger/engine.py`, `technical/stages/indicators.py`, `technical/trendlines/engine.py`
- **Levels and structure:** `technical/opportunities/structure.py` (pivots, resistance, breaks, reward/risk).
- **Relative strength:** `markets/structure/rs.py`, `prices/benchmarks.py`, `index_constituents`.
- **Live:** `prices/live.py` (minute readings; `done`/`partial` flags carried in Bollinger candles).
- **Frontend:**
  - the crosshair/readout and manual-line drag patterns in `TrendlineChart.tsx` and `BollingerChart.tsx`;
  - the `TIMEFRAMES` list;
  - the `openGlance` / `openOnPage` navigation.

## 3. What is not built at all (decisions 6 Dec)
- No 1-, 2- or 3-minute timeframes, and no broker data API.
- No new stored market values: no candle tables, no indicator or pattern caches, no retention change.
- Every candle, indicator, pattern, breadth figure and matrix cell is computed when requested.
- Only drawings, layouts and indicator templates are saved, per user.

## 4. What not to build twice
- Candle aggregation and session rules: reuse `candles.py` and `sessions.py`; extend for 45M (5M is the finest timeframe).
- RSI, MACD and Bollinger: reuse the plugins and engines; never a second formula in TypeScript.
- Breakouts, resistance lines, Stage bases: reuse the engines and show their output as overlays; do not write a
  separate pattern engine for them.
