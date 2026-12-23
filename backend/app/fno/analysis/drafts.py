"""What saved draft trades are worth now: net positions, booked and unbooked P&L, and Greeks.

A draft is a list of pretend orders. Positions are worked out from them at average cost, so a part
exit books its share and leaves the average alone. P&L is before charges; charges are given separately
and cover only the orders in the draft, not a future exit.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, fields
from datetime import date, datetime

from ..config import CostConfig
from ..costs import CostBreakdown
from ..instruments import Side
from ..marketdata.models import DataUnavailable, Future
from ..marketdata.service import MarketService
from .chain import ChainAnalysis, OptionView, analyse
from .payoff import FUTURE, order_costs
from .pricing import IST, MARKET_CLOSE, intrinsic

GREEKS = ("delta", "gamma", "theta", "vega")


@dataclass(frozen=True)
class Order:
    symbol: str
    right: str  # "CE" | "PE" | "FUT"
    strike: float  # 0 for a future
    expiry: date
    side: str  # "BUY" | "SELL"
    lots: int
    lot_size: int
    price: float
    at: datetime

    @property
    def contract(self) -> tuple[str, date, str, float]:
        return self.symbol, self.expiry, self.right, self.strike


@dataclass
class Net:
    contract: tuple[str, date, str, float]
    lot_size: int
    qty: int = 0  # shares; negative when sold
    avg: float = 0.0
    booked: float = 0.0
    charges: float = 0.0


def net_positions(orders: Iterable[Order], cfg: CostConfig) -> list[Net]:
    held: dict[tuple, Net] = {}
    for o in sorted(orders, key=lambda o: o.at):
        n = held.setdefault(o.contract, Net(o.contract, o.lot_size))
        shares = o.lots * o.lot_size * (1 if o.side == "BUY" else -1)
        n.lot_size = o.lot_size
        n.charges += order_costs(o.symbol, o.right, o.at.astimezone(IST).date(), Side(o.side), o.price, abs(shares), cfg).total
        if n.qty * shares < 0:
            closed = min(abs(shares), abs(n.qty)) * (1 if n.qty > 0 else -1)
            n.booked += (o.price - n.avg) * closed
            n.qty -= closed
            shares += closed
        if shares:
            n.avg = (n.avg * n.qty + o.price * shares) / (n.qty + shares)
            n.qty += shares
    return list(held.values())


class Prices:
    """Current prices, asking for each chain once. A name that fails is reported, not fatal."""

    def __init__(self, service: MarketService, now: datetime) -> None:
        self.service, self.now = service, now
        self.errors: list[str] = []
        self.chains: dict[tuple[str, date], ChainAnalysis | None] = {}
        self._futures: dict[str, list[Future]] = {}

    def _note(self, e: DataUnavailable) -> None:
        if str(e) not in self.errors:
            self.errors.append(str(e))

    def expired(self, expiry: date) -> bool:
        return self.now >= datetime.combine(expiry, MARKET_CLOSE, IST)

    def chain(self, symbol: str, expiry: date) -> ChainAnalysis | None:
        key = symbol, expiry
        if key not in self.chains:
            try:
                r = self.service.chain(symbol, expiry)
                self.chains[key] = analyse(r.chain, r.oi_baseline)
            except DataUnavailable as e:
                self._note(e)
                self.chains[key] = None
        return self.chains[key]

    def futures(self, symbol: str) -> list[Future]:
        if symbol not in self._futures:
            try:
                self._futures[symbol] = self.service.futures(symbol)
            except DataUnavailable as e:
                self._note(e)
                self._futures[symbol] = []
        return self._futures[symbol]

    def quote(self, contract: tuple[str, date, str, float]) -> dict:
        """price, the close before, a note if it needs one, iv, open interest and Greeks per share."""
        symbol, expiry, right, strike = contract
        blank = {"price": None, "before": None, "note": None, "iv": None, "oi": None, **dict.fromkeys(GREEKS)}
        if self.expired(expiry):
            close = self.service.eod.close_on(symbol, expiry)
            if close is None:
                return {**blank, "note": f"No closing price is stored for {symbol} on {expiry:%d %b %Y}, the expiry day."}
            worth = close if right == FUTURE else intrinsic(right, close, strike)
            return {**blank, "price": worth, "note": f"Settled: {symbol} closed at {close:,.2f} on {expiry:%d %b %Y}."}
        if right == FUTURE:
            f = next((f for f in self.futures(symbol) if f.expiry == expiry), None)
            return {**blank, "price": f.ltp, "note": f.note, "before": f.prev_close, "oi": f.oi, "delta": 1.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0} if f \
                else {**blank, "note": "No price is available for this future."}
        a = self.chain(symbol, expiry)
        row = a and next((r for r in a.rows if r.strike == strike), None)
        v: OptionView | None = row and (row.call if right == "CE" else row.put)
        if not a or not v:
            return {**blank, "note": "No price is available for this option."}
        other = row.put if right == "CE" else row.call
        note = None
        if v.price is None:
            note = "Last traded price. There is no recent or usable quote." if v.quote.ltp else "This option has not traded."
        return {"price": v.price if v.price is not None else v.quote.ltp, "before": v.quote.prev_close, "oi": v.quote.oi, "note": note,
                "iv": v.iv or (other and other.iv) or a.atm_iv,
                **{k: getattr(v.greeks, k) if v.greeks else None for k in GREEKS}}

    def underlying(self, symbol: str) -> dict | None:
        """The name's own price, with what a payoff needs, from any chain already read for it."""
        found = {e: a for (s, e), a in self.chains.items() if s == symbol and a}
        if not found:
            try:
                nearest = self.service.expiries(symbol)[0]
            except (DataUnavailable, IndexError) as e:
                if isinstance(e, DataUnavailable):
                    self._note(e)
                return None
            if not (a := self.chain(symbol, nearest)):
                return None
            found = {nearest: a}
        c = max((a.snapshot for a in found.values()), key=lambda c: c.captured_at)
        return {"spot": c.spot, "prev_close": c.prev_close, "captured_at": c.captured_at, "live": c.live, "source": c.source,
                "forwards": {e: a.forward for e, a in found.items()}, "atm_iv": {e: a.atm_iv for e, a in found.items()}}


def _row(n: Net, q: dict, expired: bool) -> dict:
    symbol, expiry, right, strike = n.contract
    p = q["price"]
    return {
        "key": f"{symbol}|{expiry}|{right}|{strike:g}", "symbol": symbol, "expiry": expiry, "right": right, "strike": strike,
        "lot_size": n.lot_size, "qty": n.qty, "avg": n.avg if n.qty else None, "price": p, "note": q["note"], "iv": q["iv"],
        "expired": expired, "booked": n.booked, "charges": n.charges,
        "unbooked": 0.0 if not n.qty else None if p is None else (p - n.avg) * n.qty,
        **{k: 0.0 if not n.qty else None if q[k] is None else q[k] * n.qty for k in GREEKS}}


def held(positions: dict, service: MarketService, now: datetime, cfg: CostConfig) -> dict:
    """The broker's own positions, as `KiteData.positions(closed=True)` gives them, valued like drafts but at the broker's
    last price. Charges are an estimate for today, with everything bought counted as one order and everything sold as another."""
    prices, rows = Prices(service, now), []
    for p in positions["rows"]:
        contract = p["symbol"], p["expiry"], p["right"], p["strike"]
        costs = [order_costs(p["symbol"], p["right"], now.astimezone(IST).date(), side, value / shares, shares, cfg)
                 for side, (shares, value) in ((Side.BUY, p["today"]["buy"]), (Side.SELL, p["today"]["sell"])) if shares]
        q = prices.quote(contract) if p["quantity"] else {"price": None, "note": None, "iv": None, **dict.fromkeys(GREEKS)}
        row = _row(Net(contract, p["lot_size"], p["quantity"], p["average"], p["booked"], sum(c.total for c in costs)), {**q, "price": p["last"] or q["price"], "note": None if p["last"] else q["note"]}, False)
        rows.append({**row, "key": f"{row['key']}|{p['product']}", "product": p["product"],
                     "parts": {f.name: sum(getattr(c, f.name) for c in costs) for f in fields(CostBreakdown)}})
    symbols = sorted({r["symbol"] for r in rows})
    return {"rows": rows, "others": positions["others"], "shares": positions["shares"], "underlyings": {s: u for s in symbols if (u := prices.underlying(s))}, "errors": prices.errors}


def value(strategies: dict[str, list[Order]], service: MarketService, now: datetime, cfg: CostConfig) -> dict:
    """`strategies` maps a strategy's id to its orders."""
    prices, positions = Prices(service, now), {}
    for sid, orders in strategies.items():
        rows = []
        for n in sorted(net_positions(orders, cfg), key=lambda n: (n.contract[0], n.contract[1], n.contract[3], n.contract[2])):
            rows.append(_row(n, prices.quote(n.contract), prices.expired(n.contract[1])))
        positions[sid] = rows
    symbols = sorted({r["symbol"] for rows in positions.values() for r in rows})
    return {"positions": positions, "underlyings": {s: u for s in symbols if (u := prices.underlying(s))}, "errors": prices.errors}
