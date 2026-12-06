"""Pattern recognition for the chart workspace (roadmap Phase 8): candlestick patterns (candles.py) and chart patterns
(charts.py, built on the screeners' existing pivots, resistance zones and trendline engine). Computed on request from
the stored candles; nothing is stored. A detected pattern is a description of past candles, never a forecast."""

NOTE = ("Patterns describe what the candles did; they are not a forecast and not a recommendation. Many patterns fail. "
        "Treat each as something to check by eye, with its confirmation, volume and the wider trend.")
