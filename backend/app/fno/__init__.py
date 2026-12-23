"""F&O: option chains, strategies, open interest and positions for NIFTY, BANKNIFTY, SENSEX and NSE stock options.

Copied on 23 Dec 2026 from the user's own options app (docs/fno/README.md; MIT licence beside this file). `web` and `mount`
serve the pages at /api/fno; `analysis` and `marketdata` do the work. `paper`, `research`, `strategies`, `backtest`, `feed`
and `risk` are the earlier paper-trading bot and its studies: nothing in the app starts them. Read only: no part of this
package can place, change or cancel an order.
"""
import os
from pathlib import Path

# exchange files, candles, drafts and watchlists; never in git. FNO_DATA is another folder for the test database's backend
DATA = Path(os.environ.get("FNO_DATA") or Path(__file__).resolve().parents[2] / "data" / "fno")
