import yfinance as yf
from app.technical.indicators.plugin import OHLCVBar
from app.logger import logger
from app.technical.shared.errors import DataUnavailableError


_TF_MAP = {
    "1D": ("1d",  "2y"),    # 2y ≈ 500 bars — Wilder's RSI needs many bars to converge after a big crash
    "1W": ("1wk", "5y"),
    "1M": ("1mo", "10y"),   # 10y = 120 monthly bars
    "1H": ("1h",  "730d"),  # max yfinance allows — deeper history = better RSI convergence
    "4H": None,             # synthetic — resampled from 1H (see get_ohlcv)
    "15M": ("15m", "60d"),  # yfinance caps 15m at 60d
    "5M": ("5m",  "5d"),
}

def _resample_bars(bars: list[OHLCVBar], n: int) -> list[OHLCVBar]:
    """Combine n consecutive bars into one (OHLCV aggregation)."""
    out: list[OHLCVBar] = []
    for i in range(0, len(bars), n):
        chunk = bars[i: i + n]
        if not chunk:
            break
        out.append(OHLCVBar(
            date=chunk[0].date,
            open=chunk[0].open,
            high=max(b.high for b in chunk),
            low=min(b.low for b in chunk),
            close=chunk[-1].close,
            volume=sum(b.volume for b in chunk),
        ))
    return out


def _yf_symbol(exchange: str, symbol: str) -> str:
    exchange = exchange.upper()
    if exchange == "NSE":
        return f"{symbol.upper()}.NS"
    if exchange == "BSE":
        return f"{symbol.upper()}.BO"
    return symbol.upper()


def _nse_bars(exchange: str, symbol: str, tf: str) -> list[OHLCVBar]:
    """Daily, weekly or monthly bars from the stored NSE prices (app/prices/nse_stocks.py, split/bonus
    adjusted). [] when the stock has none stored, so the caller falls back to Yahoo. Intraday stays Yahoo:
    NSE publishes no intraday history."""
    if exchange.upper() != "NSE":
        return []
    from datetime import date, timedelta

    from app.infrastructure.database.client import get_db
    from app.infrastructure.database.models import PriceBar
    from app.prices import breaks

    years = {"1D": 2, "1W": 5, "1M": 10}[tf]
    db = get_db()
    try:
        rows = db.query(PriceBar).filter(PriceBar.stock_id == f"NSE:{symbol.upper()}",
                                         PriceBar.bar_date >= date.today() - timedelta(days=365 * years)).order_by(PriceBar.bar_date).all()
        rows = breaks.clean(db, f"NSE:{symbol.upper()}", rows)
    except Exception:  # noqa: BLE001
        return []
    finally:
        db.close()
    daily = [OHLCVBar(date=r.bar_date.isoformat(), open=float(r.open or r.close), high=float(r.high or r.close), low=float(r.low or r.close),
                      close=float(r.close), volume=float(r.volume or 0)) for r in rows]
    if tf == "1D" or not daily:
        return daily
    groups: dict[tuple, list[OHLCVBar]] = {}
    for b in daily:
        d = date.fromisoformat(b.date)
        key = tuple(d.isocalendar()[:2]) if tf == "1W" else (d.year, d.month)
        groups.setdefault(key, []).append(b)
    return [OHLCVBar(date=g[0].date, open=g[0].open, high=max(x.high for x in g), low=min(x.low for x in g), close=g[-1].close,
                     volume=sum(x.volume for x in g)) for _, g in sorted(groups.items())]


def get_ohlcv(exchange: str, symbol: str, timeframe: str = "1D") -> list[OHLCVBar]:
    tf_upper = timeframe.upper()

    # 4H is synthetic: fetch 1H bars and group every 4 consecutive 1H bars
    if tf_upper == "4H":
        bars_1h = get_ohlcv(exchange, symbol, "1H")
        return _resample_bars(bars_1h, 4)

    tf_config = _TF_MAP.get(tf_upper)
    if tf_config is None:
        raise DataUnavailableError(timeframe, f"Unsupported timeframe. Supported: {list(_TF_MAP.keys())}")

    interval, period = tf_config  # type: ignore[misc]
    if tf_upper in ("1D", "1W", "1M"):
        stored = _nse_bars(exchange, symbol, tf_upper)   # NSE first (15 Nov 2026)
        if stored:
            return stored
    yf_sym = _yf_symbol(exchange, symbol)

    logger.debug("Fetching OHLCV", symbol=yf_sym, interval=interval, period=period)

    try:
        ticker = yf.Ticker(yf_sym)
        df = ticker.history(period=period, interval=interval, auto_adjust=True)
    except Exception as e:
        raise DataUnavailableError(yf_sym, f"yfinance fetch failed: {e}")

    if df.empty:
        raise DataUnavailableError(yf_sym, f"No data returned for interval={interval} period={period}")

    bars: list[OHLCVBar] = []
    for ts, row in df.iterrows():
        try:
            date_str = ts.strftime("%Y-%m-%d") if hasattr(ts, "strftime") else str(ts)[:10]
            bars.append(OHLCVBar(
                date=date_str,
                open=float(row["Open"]),
                high=float(row["High"]),
                low=float(row["Low"]),
                close=float(row["Close"]),
                volume=float(row.get("Volume", 0)),
            ))
        except Exception:
            continue

    if not bars:
        raise DataUnavailableError(yf_sym, "Could not parse OHLCV data")

    return bars
