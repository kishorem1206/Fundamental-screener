# Chart workspace — data contracts (Phase 2)

6 Dec 2026.
- **Engine:** TradingView Lightweight Charts **5.3.0** (npm `lightweight-charts`, Apache-2.0). The TradingView
  attribution stays visible (`layout.attributionLogo: true`).
- **Routes:** all new, under `/api/technical/chart`, behind the app's normal sign-in. No existing route changes.

## Common
- **`symbol`:** an NSE symbol or a `stocks.id` (`NSE:XYZ`), resolved like the Bollinger route
  (`app/glance.py::resolve`).
- **Time `t`:** the candle start as **Unix seconds of the IST wall-clock time written as if it were UTC**. Lightweight
  Charts has no time zones, so 09:15 IST is sent as 09:15 "UTC" and the axis then reads in IST. Daily, weekly and
  monthly candles use 00:00 of their start date.
- **Timeframes (`tf`):** `5M 10M 15M 30M 45M 1H 2H 4H 1D 1W 1M`. 5M is the finest (decision 6 Dec).
- **Prices:**
  - daily: the stored open/high/low/close (split/bonus-adjusted);
  - intraday: stored bars × NSE split/bonus factors at read time;
  - never `adj_close`, never dividends.

## GET `/candles`
`GET /api/technical/chart/{symbol}/candles?tf=1D&limit=1500&to=<t>&since=<t>`
- `limit`: the newest N candles before `to` (default 1500, max 5000).
- `since`: only candles at or after `t`. Used by the 60-second live refresh; `limit` and `to` are ignored.

```json
{
  "stock_id": "NSE:INFY", "symbol": "INFY", "name": "Infosys Ltd.", "tf": "15M",
  "adjusted": "split_bonus", "intraday": true, "fetched_intraday": null,
  "candles": [{"t": 1764926100, "o": 1612.4, "h": 1615.0, "l": 1610.2, "c": 1613.9, "v": 182345,
               "done": true, "partial": false, "src": "NSE"}],
  "sources": {"NSE": 120, "YAHOO": 1380},
  "has_more": true,
  "corporate_actions": [{"date": "2024-06-14", "type": "BONUS", "factor": 0.5}],
  "live": {"running": true, "market_open": false, "updated_at": "…"}
}
```

- **`done`:** false while the candle is still forming (the forming 5M bar or the live daily row).
- **`partial`:** some 5M parts are missing, or the volume is unknown.
- **`src`:** `NSE`, `YAHOO`, `NSE+YAHOO` (an aggregate holding both), or `NSE (live)`.
- **`intraday`:** false when the stock has no intraday bars.
- **First open:** asking for an intraday `tf` on a stock with no intraday bars runs the existing step used by the
  Bollinger route: backfill about 60 days from Yahoo, then `watch(…, "opened")`. `fetched_intraday` reports the result.

## GET `/indicators`
`GET /api/technical/chart/{symbol}/indicators?tf=1D&limit=1500&to=<t>&specs=<json>`
- `specs`: `[{"key": "a1", "id": "ema", "params": {"length": 20}}, …]`.
- Each indicator is computed on the same candles as `/candles` (same `tf`, `limit`, `to`), plus its warm-up. Only the
  requested window is returned.

```json
{"series": {"a1": {"id": "ema", "pane": "price", "lines": {"ema": [{"t": 1764926100, "v": 1608.3}]}},
            "b2": {"id": "macd", "pane": "own", "lines": {"macd": […], "signal": […]}, "histogram": {"hist": […]}}},
 "errors": {"c3": "unknown indicator"}}
```

- `GET /api/technical/chart/indicators/catalog` lists every id with its inputs, defaults, pane and outputs.

## Drawings (per user)
- `GET /api/technical/chart/drawings?symbol=` returns `{"drawings": [Drawing]}`.
- `PUT /api/technical/chart/drawings` creates or updates a Drawing. A stale `version` gets 409 Conflict.
- `DELETE /api/technical/chart/drawings/{id}`.

```
Drawing = {id: uuid, stock_id, tf_scope: "all" | "<tf>", kind, points: [{t, p}], style: {color, width, dash, fill},
           text?: string, locked: bool, version: int, updated_at}
kind ∈ trendline, ray, hline, vline, channel, rect, fib_retracement, fib_extension, text, arrow, measure, freehand
```

Points are candle time plus price, never pixels.

## Layouts and indicator templates (per user)
- `GET /api/technical/chart/layouts`, `PUT /api/technical/chart/layouts` (`{name, state}`),
  `DELETE /api/technical/chart/layouts/{name}`.
- `GET|PUT|DELETE /api/technical/chart/templates[/{name}]` (`{name, specs}`).
- `state` = `{charts: [{symbol, tf, type, specs}], grid: "1" | "2h" | "2v" | "4", sync: {tf, crosshair, symbol}}`.

## Live refresh
- While `live.market_open && live.running` (`GET /api/prices/live`), the chart calls
  `/candles?tf=&since=<t of last candle>` every 60 s and replaces or appends the returned candles.
- Indicators are refetched with the same window.
- Nothing is written by the chart.
