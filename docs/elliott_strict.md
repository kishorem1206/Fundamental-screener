# Strict Elliott screening

The screener uses the latest confirmed pivot as the endpoint. A stock qualifies on a timeframe only after a full impulse or a full impulse followed by ABC. A completed impulse can show while the first correction leg develops. Once a later pivot confirms, the scanner does not search backward to keep that impulse on the list.

## What each line means

Each endpoint is a completed candle's high or low. The reversal must confirm on a later candle. The evidence shows both dates. Every parent leg must start and end at the identical finer pivots, use consecutive swings and contain every wick in its range, including boundary candles. A developing leg, an invalidated count or a score cannot supply a missing pivot.

The resolution limit is one observed child degree on the same timeframe. The intermediate count uses the existing minor zigzag. The minor count uses half the minor ATR multiple, half the percentage floor and a one-bar minimum. See `backend/app/technical/elliott/settings.py` for the timeframe parameters. This is a conservative selection convention. Valid patterns may be missed when the selected sensitivity produces extra or missing swings.

- Standard impulses require 5–3–5–3–5. Wave 2 must stay inside Wave 1. Wave 3 must pass Wave 1. Wave 4 cannot touch Wave 1 territory. Wave 5 must pass Wave 3. The same rules apply to child fives. A three requires a retracement inside its first swing and a final swing beyond the first.
- Compare Wave 3 with the shorter of Waves 1 and 5 in both price and percentage travel from each wave's own start. A shortest Wave 3 fails. Ties at the minimum and conflicting measures go to Review. Wave 3 need not be longest.
- A starts at 5. Zigzags require 5–3–5 with B inside A. Flats require 3–3–5 with B retracing at least 90% of A. B beyond 100% is expanded. C must pass A in either pattern. Running flats, diagonals, truncations, triangles and combinations are excluded.
- Downward counts mirror upward counts. For a cycle the direction arrow refers to ABC. Scores describe the final pattern and its context. Momentum, including divergence, only affects ranking.
- Watchlist requires a verified prefix through Wave 2, 3 or 4. Review also covers competing complete paths. Neither receives a rank. Rejected paths are available through the stock reading's reason. Historical outcome statistics use the earlier exploratory setups.

## Refresh and check

After deploying both services, run the following from the configured backend directory against a populated database.

```sh
.venv/bin/python -m app.technical.elliott.scan
.venv/bin/python -m app.technical.elliott.inspect BPCL --tf 1D
.venv/bin/python -m pytest -q tests/technical/test_elliott_strict.py
```

The scan writes profile `strict-1` into existing JSON readings. Old rows are excluded until refreshed. The matrix endpoint defaults to verified counts. The UI also requests unranked cells with `include_pending=true` for its separate tabs. Check the scan timestamp and candle coverage before interpreting an empty result. A missing session with no source row cannot always be distinguished from a non-trading day.

The BPCL fixture contains only the 207 low/high pairs supplied in the audit. Its test uses midpoint bodies except for the reported last close and separately checks the four reported anchors. This is a structural regression test, not a reconstruction of the original market feed or a prediction benchmark.
