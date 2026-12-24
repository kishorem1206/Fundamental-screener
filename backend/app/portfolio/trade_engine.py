"""Trade analytics arithmetic, ported from the earlier Zerodha dashboard (lib/fifo.ts, lib/xirr.ts,
the charge calculator and the insight rules) so the same trades give the same numbers.

No database here: every function takes trades and returns plain values.

One way of matching a sale to its purchases, everywhere: first in, first out, lot by lot (fifo), as
Zerodha's P&L reports and the Income Tax Act match them. Realised P&L, the journal, tax and the stored
FIFO ledger all come from it, so they cannot disagree. Its inputs are genuine trades and opening lots
(IPO allotments, holdings from before the tradebook, transfers), kept apart by Trade.kind. A sale with
no lot left is reported as unmatched, never as profit; a lot of unknown cost is matched but its gain is
left out until the cost is entered. A holding's average cost comes from the broker (trade_analytics).

Corporate events the person approved (app/portfolio/review.py) come in as markers (side EVENT, Trade.event):
fifo applies them to the lots held on their date (a demerger splits each lot's cost and keeps its buy date
and trade, a merger moves the lots, a delisting or buyback disposes of them), and covered turns them into
the equivalent cash-neutral moves for XIRR and the daily value. A rename is applied earlier, by symbol.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, datetime

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PERIODS = ["<7 Days", "7-30 Days", "30-90 Days", "90-180 Days", "180-365 Days", ">365 Days"]


EVENT_ID_BASE = 1_000_000_000    # a marker's id is minus (this + the event's id): apart from opening lots (minus the lot's id)


@dataclass(frozen=True)
class Event:
    """An approved corporate event (pf_corporate_events). RENAME never reaches the engine (load renames the rows)."""
    id: int
    type: str                     # DEMERGER | MERGER | DELISTING | BUYBACK
    symbol: str                   # the stock held before it
    day: date                     # effective (ex) date: applied before that day's trades
    new_symbol: str | None = None  # DEMERGER: the new company; MERGER: the company merged into
    ratio: float = 1.0            # new shares per share held
    cost_share: float = 1.0       # DEMERGER: the fraction of each lot's cost the parent keeps
    price: float = 0.0            # DELISTING: exit price (0 = written off); BUYBACK: the price paid
    qty: float | None = None      # BUYBACK: shares accepted; DELISTING: None = everything held


@dataclass(frozen=True)
class Trade:
    id: int
    symbol: str
    day: date
    side: str          # BUY | SELL
    qty: float
    price: float
    isin: str | None = None
    stock_id: str | None = None
    adjusted: str | None = None   # the corporate action the quantity and price were restated for
    at: datetime | None = None    # execution time, when the source gives it
    ref: str | None = None        # the exchange's trade ID, when the source gives it
    kind: str = "TRADE"           # TRADE; OPENING: an opening lot entered by hand (IPO allotment, older holding), never a trade;
                                  # TRANSFER: shares that left by off-market transfer (side SELL), at cost, never a sale
    pending: bool = False         # an opening lot whose cost is not known yet: matched, but left out of realised P&L and tax
    exchange: str | None = None   # NSE | BSE, when the source gives it (the transaction charge differs)
    event: Event | None = None    # a marker (side EVENT); or a lot or disposal that came through this event


def marker(e: Event) -> Trade:
    """The trade-list form of an approved event."""
    return Trade(-(EVENT_ID_BASE + e.id), e.symbol, e.day, "EVENT", 0.0, 0.0, kind=e.type, event=e)


def is_marker(t: Trade) -> bool:
    return t.side == "EVENT"


@dataclass
class Match:
    """One sale against the purchases it closed, first in, first out (the slices of one sale together)."""
    symbol: str
    buy_date: date
    sell_date: date
    holding_days: int
    qty: float
    buy_price: float
    sell_price: float
    invested: float
    exit_value: float
    profit: float
    return_pct: float
    sell_trade_id: int
    trade_cost: float = 0.0       # the part of `invested` bought in genuine trades (opening lots carry no broker charges)


@dataclass
class OpenLot:
    symbol: str
    buy_date: date
    qty: float
    avg_price: float
    opening_qty: float = 0.0      # of qty, the shares from opening lots (IPO allotment, older holding), not bought in a trade

    @property
    def cost(self) -> float:
        return self.qty * self.avg_price


@dataclass
class Realised:
    matches: list[Match] = field(default_factory=list)
    open_lots: list[OpenLot] = field(default_factory=list)            # per symbol, the costed quantity still held
    unmatched_sells: list[Trade] = field(default_factory=list)         # the part of a sale with no lot to match
    negative_inventory: list[str] = field(default_factory=list)        # symbols with an unmatched sale
    pending_cost: list[tuple[Trade, float]] = field(default_factory=list)   # sale quantity matched to a lot whose cost is unknown
    pending_held: dict[str, float] = field(default_factory=dict)       # quantity still held in lots whose cost is unknown


def chronological(trades: list[Trade]) -> list[Trade]:
    """By date, buys before sells on the same day (an intraday pair then closes cleanly), then by
    execution time and trade ID, so the order is the same on every run."""
    return sorted(trades, key=lambda t: (t.day, _SIDE_ORDER.get(t.side, 1), t.at.timestamp() if t.at else 0.0, t.ref or "", t.id))


_SIDE_ORDER = {"EVENT": -1, "BUY": 0}   # an event applies at the start of its day


def realise(trades: list[Trade]) -> Realised:
    """Realised P&L, first in, first out: each sale's slices (fifo) together as one Match, at the cost of
    the lots it consumed. Slices matched to a lot of unknown cost are kept out and listed; the part of a
    sale with no lot at all is an unmatched sale, never profit."""
    r = fifo(trades)
    out = Realised()
    by_sale: dict[int, list[TaxLot]] = defaultdict(list)
    for lot in r.lots:
        if not lot.transfer:                 # a transfer out is not a sale: no realised gain or loss
            by_sale[lot.sell_id].append(lot)
    sales = {t.id: t for t in trades if t.side == "SELL"} | r.sales
    for sell_id, slices in by_sale.items():
        t = sales[sell_id]
        pending = sum(x.qty for x in slices if x.pending)
        if pending > 1e-9:
            out.pending_cost.append((t, pending))
        costed = [x for x in slices if not x.pending]
        qty = sum(x.qty for x in costed)
        if qty <= 1e-9:
            continue
        cost = sum(x.buy_value for x in costed)
        buy_day = date.fromordinal(round(sum(x.buy_date.toordinal() * x.qty for x in costed) / qty))
        exit_value = qty * t.price
        out.matches.append(Match(t.symbol, buy_day, t.day, (t.day - buy_day).days, qty, cost / qty, t.price, cost, exit_value, exit_value - cost,
                                 (exit_value - cost) / cost * 100 if cost > 0 else 0.0, t.id, sum(x.buy_value for x in costed if x.buy_kind == "TRADE")))
    out.matches.sort(key=lambda m: (m.sell_date, m.sell_trade_id))
    for t, left in r.unmatched:
        if t.kind == "TRANSFER":
            continue                         # listed by the reconciliation, not a sale
        out.unmatched_sells.append(replace(t, qty=left))
        if t.symbol not in out.negative_inventory:
            out.negative_inventory.append(t.symbol)
    for symbol, held in r.held.items():
        costed = [(trade, q) for trade, q in held if not trade.pending]
        pend = sum(q for trade, q in held if trade.pending)
        if pend > 1e-9:
            out.pending_held[symbol] = pend
        qty = sum(q for _, q in costed)
        if qty > 1e-4:
            avg = sum(trade.price * q for trade, q in costed) / qty
            day = date.fromordinal(round(sum(trade.day.toordinal() * q for trade, q in costed) / qty))
            out.open_lots.append(OpenLot(symbol, day, qty, avg, sum(q for trade, q in costed if trade.kind == "OPENING")))
    return out


@dataclass
class TaxLot:
    """One slice of a sale matched to one purchase lot, first in, first out."""
    symbol: str
    buy_date: date
    sell_date: date
    qty: float
    buy_value: float
    sell_value: float
    sell_id: int = 0              # the sale's trade
    buy_id: int = 0               # the purchase's trade, or minus the opening lot's id
    buy_kind: str = "TRADE"       # TRADE | OPENING
    pending: bool = False         # matched to an opening lot of unknown cost: no gain can be stated
    transfer: bool = False        # taken by a transfer out, not a sale: no gain or loss, not taxed
    intraday: bool = False        # a sale matched to a purchase of the same day
    sale_kind: str = "SALE"       # SALE | TRANSFER | DELISTING | BUYBACK (a disposal through an approved event)
    event_id: int | None = None   # the event the lot came through (a demerger, a merger) or, for a disposal, the event itself

    @property
    def holding_days(self) -> int:
        return (self.sell_date - self.buy_date).days

    @property
    def profit(self) -> float:
        return self.sell_value - self.buy_value


@dataclass
class FifoResult:
    lots: list[TaxLot] = field(default_factory=list)                 # matched slices
    open: dict[str, list[list]] = field(default_factory=dict)        # {symbol: [[buy_date, qty, price], …]} still held (costed lots)
    unmatched: list[tuple[Trade, float]] = field(default_factory=list)   # sells (and the quantity) with no lot left to match
    held: dict[str, list[tuple[Trade, float]]] = field(default_factory=dict)   # {symbol: [(buy or opening lot, quantity left)]}
    sales: dict[int, Trade] = field(default_factory=dict)            # the disposals made by events (delisting, buyback), by id


def fifo(trades: list[Trade]) -> FifoResult:
    """Sales matched lot by lot, as Zerodha's P&L matches them. Day by day:
      0. the day's approved events apply to the lots held (apply_event), before any trade of the day;
    then for each stock:
      1. opening lots of the day join the queue (an allotment credited that day);
      2. each sale is matched first to that day's purchases (intraday), then to the earliest lot held;
      3. transfers out take the earliest lots held, at cost (no gain or loss);
      4. the day's purchases left over join the queue.
    A sale or transfer larger than what is held is never matched against a made-up purchase: the rest
    is reported as unmatched."""
    lots: dict[str, list[list]] = defaultdict(list)   # [quantity left, buy or opening lot]
    out = FifoResult()

    def take(t: Trade, left: float, queue: list[list], intraday: bool = False) -> float:
        disposal = t.kind in ("DELISTING", "BUYBACK")
        while left > 1e-9 and queue:
            qty, buy = queue[0]
            used = min(qty, left)
            out.lots.append(TaxLot(t.symbol, buy.day, t.day, used, used * buy.price, used * (buy.price if t.kind == "TRANSFER" else t.price),
                                   t.id, buy.id, buy.kind, buy.pending, t.kind == "TRANSFER", intraday,
                                   t.kind if disposal or t.kind == "TRANSFER" else "SALE",
                                   t.event.id if disposal and t.event else buy.event.id if buy.event else None))
            left -= used
            if qty - used <= 1e-9:
                queue.pop(0)
            else:
                queue[0][0] = qty - used
        return left

    days: dict[tuple[date, str], list[Trade]] = defaultdict(list)
    events = [t for t in chronological(trades) if is_marker(t)]
    for t in chronological(trades):
        if not is_marker(t):
            days[(t.day, t.symbol)].append(t)
    keys = sorted(days)
    k = 0
    for day, symbol in keys + [(date.max, "")]:
        while k < len(events) and events[k].day <= day:     # every stock's events of the day before any of its trades
            for sale in apply_event(events[k], lots):
                out.sales[sale.id] = sale
                left = take(sale, sale.qty, lots[sale.symbol])
                if left > 1e-6:
                    out.unmatched.append((sale, left))
            k += 1
        if day == date.max:
            break
        rows = days[(day, symbol)]
        queue = lots[symbol]
        queue.extend([abs(t.qty), t] for t in rows if t.side == "BUY" and t.kind != "TRADE")
        today = [[abs(t.qty), t] for t in rows if t.side == "BUY" and t.kind == "TRADE"]
        for t in rows:
            if t.side == "SELL" and t.kind == "TRADE":
                left = take(t, take(t, abs(t.qty), today, intraday=True), queue)
                if left > 1e-6:
                    out.unmatched.append((t, left))
        for t in rows:
            if t.side == "SELL" and t.kind == "TRANSFER":
                left = take(t, abs(t.qty), queue)
                if left > 1e-6:
                    out.unmatched.append((t, left))
        queue.extend(today)
    out.held = {s: [(b, q) for q, b in queue] for s, queue in lots.items() if queue}
    out.open = {s: [[b.day, q, b.price] for b, q in held if not b.pending] for s, held in out.held.items()}
    out.open = {s: v for s, v in out.open.items() if v}
    return out


def apply_event(m: Trade, lots: dict[str, list[list]]) -> list[Trade]:
    """Apply an approved event to the lots held ({symbol: [[quantity, buy or opening lot], …]}, oldest first).
    DEMERGER: each lot of the parent keeps `cost_share` of its cost, and a lot of the new company is added at
      quantity x ratio for the rest of the cost, with the same buy date and trade (holding period and cost of
      acquisition run from the original purchase: Income Tax Act s.2(42A), s.49(2C)/(2D)).
    MERGER: the lots move to the company merged into at quantity x ratio, cost and dates kept.
    DELISTING, BUYBACK: returned as a sale (side SELL) for the caller to match, first in, first out."""
    e = m.event
    held = lots.get(e.symbol, [])
    if e.type == "DEMERGER" and e.new_symbol and e.ratio > 0:
        child = lots[e.new_symbol]
        for entry in held:
            q, buy = entry
            child.append([q * e.ratio, replace(buy, symbol=e.new_symbol, qty=buy.qty * e.ratio, price=buy.price * (1 - e.cost_share) / e.ratio, event=e)])
            entry[1] = replace(buy, price=buy.price * e.cost_share, event=e)
        child.sort(key=lambda x: x[1].day)
        return []
    if e.type == "MERGER" and e.new_symbol and e.ratio > 0:
        target = lots[e.new_symbol]
        target.extend([q * e.ratio, replace(buy, symbol=e.new_symbol, qty=buy.qty * e.ratio, price=buy.price / e.ratio, event=e)] for q, buy in held)
        target.sort(key=lambda x: x[1].day)
        lots[e.symbol] = []
        return []
    if e.type in ("DELISTING", "BUYBACK"):
        total = sum(q for q, _ in held)
        qty = total if e.qty is None else e.qty
        if qty <= 1e-9:
            return []
        return [Trade(m.id, e.symbol, e.day, "SELL", qty, e.price, kind=e.type, event=e)]
    return []


def run_fifo(trades: list[Trade]) -> tuple[list[TaxLot], dict[str, list[list]]]:
    """Sales matched lot by lot to the earliest purchase still held. Returns the matched slices
    and the lots still open ({symbol: [[buy_date, qty, price], …]})."""
    r = fifo(trades)
    return r.lots, r.open


# ── XIRR and CAGR (bisection, Actual/365) ─────────────────────────────────────

def xirr_solve(flows: list[tuple[date, float]]) -> float | None:
    """Annualised rate in % that makes the flows' NPV zero; None if there is no sign change."""
    if len(flows) < 2:
        return None
    day0 = flows[0][0]

    def npv(r: float) -> float:
        return sum(a / (1 + r) ** ((d - day0).days / 365) for d, a in flows)

    lo, hi = -0.9999, 50.0
    try:
        flo, fhi = npv(lo), npv(hi)
    except OverflowError:
        return None
    if not (math.isfinite(flo) and math.isfinite(fhi)):
        return None
    if flo * fhi > 0:
        hi = 1000.0
        fhi = npv(hi)
        if flo * fhi > 0:
            return None
    mid = 0.0
    for _ in range(200):
        mid = (lo + hi) / 2
        fmid = npv(mid)
        if abs(fmid) < 1e-6:
            break
        if (flo < 0) == (fmid < 0):
            lo, flo = mid, fmid
        else:
            hi = mid
    return mid * 100


def cagr(start_value: float, end_value: float, years: float) -> float | None:
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return None
    return ((end_value / start_value) ** (1 / years) - 1) * 100


class _Lots:
    def __init__(self) -> None:
        self.by_symbol: dict[str, list[list[float]]] = defaultdict(list)

    def add(self, symbol: str, qty: float, price: float) -> None:
        self.by_symbol[symbol].append([qty, price])

    def take(self, symbol: str, qty: float) -> None:
        queue = self.by_symbol.get(symbol)
        if queue is not None:
            self.consume(queue, qty)
        if queue == []:
            self.by_symbol.pop(symbol, None)

    @staticmethod
    def consume(queue: list[list[float]], qty: float) -> None:
        while queue and qty > 1e-9:
            if queue[0][0] <= qty + 1e-9:
                qty -= queue[0][0]
                queue.pop(0)
            else:
                queue[0][0] -= qty
                qty = 0

    def cost(self) -> float:
        return sum(q * p for lots in self.by_symbol.values() for q, p in lots)

    def value(self, prices: dict[str, float]) -> float:
        return sum(q * prices.get(s, p) for s, lots in self.by_symbol.items() for q, p in lots)


def covered(trades: list[Trade], symbol: str | None = None) -> tuple[list[Trade], dict[str, float]]:
    """The trades as cash flows: each sale cut to the quantity a costed purchase or opening lot covers.
    A sale of shares with no known cost (nothing bought, or an opening lot of unknown cost, which callers
    leave out) would be money in with no money out, so it is left out of XIRR, CAGR and the daily value
    until it is reconciled, rather than counted as pure gain. Approved events become trades (event_moves).
    With `symbol`, only that stock's rows are returned (its linked companies are still needed to compute them).
    Returns the trades and {symbol: quantity left out}."""
    lots: dict[str, list[list]] = defaultdict(list)   # [quantity, price], oldest first: what an event acts on
    out: list[Trade] = []
    left_out: dict[str, float] = defaultdict(float)

    def sell(t: Trade) -> None:
        queue = lots[t.symbol]
        take = min(t.qty, max(sum(q for q, _ in queue), 0.0))
        if t.qty - take > 1e-9:
            left_out[t.symbol] += t.qty - take
        if take > 1e-9:
            _Lots.consume(queue, take)
            out.append(t if take >= t.qty - 1e-9 else replace(t, qty=take))

    for t in chronological(trades):
        if t.kind == "TRANSFER":
            continue                         # shares moved to another demat are still owned: not money in
        if is_marker(t):
            for row in event_moves(t, lots[t.symbol]):
                sell(row) if row.side == "SELL" else (lots[row.symbol].append([row.qty, row.price]), out.append(row))
            continue
        if t.side == "BUY":
            lots[t.symbol].append([t.qty, t.price])
            out.append(t)
            continue
        sell(t)
    if symbol:
        s = symbol.upper()
        return [t for t in out if t.symbol == s], {k: v for k, v in left_out.items() if k == s}
    return out, dict(left_out)


def event_moves(m: Trade, held: list[list]) -> list[Trade]:
    """An approved event as trades for the cash-flow measures (covered): a demerger or merger is each lot sold
    at its own cost and bought back across the companies at the same total cost (kind EVENT, no money in or
    out on the day, no gain or loss); a delisting or buyback is a sale at its price (money in)."""
    e = m.event
    rows: list[Trade] = []
    if e.type in ("DEMERGER", "MERGER") and e.new_symbol and e.ratio > 0:
        snapshot = [(q, p) for q, p in held if q > 1e-9]
        rows += [Trade(m.id, e.symbol, e.day, "SELL", q, p, kind="EVENT", event=e) for q, p in snapshot]
        if e.type == "DEMERGER":
            rows += [Trade(m.id, e.symbol, e.day, "BUY", q, p * e.cost_share, kind="EVENT", event=e) for q, p in snapshot]
            rows += [Trade(m.id, e.new_symbol, e.day, "BUY", q * e.ratio, p * (1 - e.cost_share) / e.ratio, kind="EVENT", event=e) for q, p in snapshot]
        else:
            rows += [Trade(m.id, e.new_symbol, e.day, "BUY", q * e.ratio, p / e.ratio, kind="EVENT", event=e) for q, p in snapshot]
    elif e.type in ("DELISTING", "BUYBACK"):
        total = sum(q for q, _ in held)
        qty = total if e.qty is None else e.qty
        if qty > 1e-9:
            rows.append(Trade(m.id, e.symbol, e.day, "SELL", qty, e.price, kind=e.type, event=e))
    return rows


def windowed_xirr(trades: list[Trade], start: date | None, end: date, prices: dict[str, float] | None = None, symbol: str | None = None) -> dict:
    """XIRR, CAGR and gain for a period. Positions open at the start are one outflow at their
    cost on the start date; buys (and opening lots, at their cost on their date: the one time that
    money went in) are outflows and sells inflows on their dates; what is still held at the end is one
    inflow at the end date's price (cost when no price is known). Sales with no known cost are left out (covered).
    An event's cost moves (kind EVENT) carry no money; with `symbol`, only that stock's rows count (a demerged
    company's cost then comes in on the demerger date, and leaves the parent the same day)."""
    prices = prices or {}
    rows, left_out = covered(trades, symbol)
    if not rows:
        return {"na": True}
    start = start or rows[0].day
    lots = _Lots()
    for t in rows:
        if t.day >= start:
            break
        lots.add(t.symbol, t.qty, t.price) if t.side == "BUY" else lots.take(t.symbol, t.qty)
    start_value = lots.cost()
    flows: list[tuple[date, float]] = [(start, -start_value)] if start_value > 1e-6 else []
    new_capital = 0.0
    for t in rows:
        if t.day < start or t.day > end:
            continue
        value = t.qty * t.price
        cash = t.kind != "EVENT" or symbol is not None
        if t.side == "BUY":
            lots.add(t.symbol, t.qty, t.price)
            if cash:
                new_capital += value
                flows.append((t.day, -value))
        else:
            lots.take(t.symbol, t.qty)
            if cash:
                flows.append((t.day, value))
    end_value = lots.value(prices)
    if end_value > 1e-6:
        flows.append((end, end_value))
    if len(flows) < 2 or not any(a > 0 for _, a in flows) or not any(a < 0 for _, a in flows):
        return {"na": True}
    years = (end - start).days / 365
    invested = start_value + new_capital
    return {"na": False, "xirr": xirr_solve(flows), "cagr": cagr(invested, end_value, years) if invested > 0 else None,
            "gain": end_value - start_value - new_capital, "start_value": start_value, "end_value": end_value, "new_capital": new_capital,
            "left_out": left_out}


def portfolio_cagr(trades: list[Trade], realised: float, unrealised: float, today: date, symbol: str | None = None) -> float:
    """Net cash put in (buys less sale proceeds) grown to that cash plus every profit, from the first trade to today.
    Sales with no known cost are left out, as in XIRR."""
    trades, _ = covered(trades, symbol)
    if symbol is None:
        trades = [t for t in trades if t.kind != "EVENT"]
    buys = sum(t.qty * t.price for t in trades if t.side == "BUY")
    sells = sum(t.qty * t.price for t in trades if t.side == "SELL")
    net = buys - sells
    if net <= 0 or not trades:
        return 0.0
    ending = net + realised + unrealised
    years = (today - min(t.day for t in trades)).days / 365.25
    if ending <= 0 or years <= 0:
        return 0.0
    return ((ending / net) ** (1 / years) - 1) * 100


# ── Ratios ────────────────────────────────────────────────────────────────────

def sharpe(returns: list[float], risk_free: float = 0.065) -> float:
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    sd = math.sqrt(sum((r - mean) ** 2 for r in returns) / (len(returns) - 1))
    return 0.0 if sd == 0 else (mean * 252 - risk_free) / (sd * math.sqrt(252))


def sortino(returns: list[float], risk_free: float = 0.065) -> float:
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    down = [r for r in returns if r < 0]
    if not down:
        return 10.0
    dsd = math.sqrt(sum(r * r for r in down) / len(down)) * math.sqrt(252)
    return (mean * 252 - risk_free) / dsd


def max_drawdown(curve: list[float]) -> tuple[float, int]:
    """Largest fall from a peak in %, and how many points it lasted."""
    if len(curve) < 2:
        return 0.0, 0
    peak, worst, start, duration = curve[0], 0.0, 0, 0
    for i in range(1, len(curve)):
        if curve[i] > peak:
            peak, start = curve[i], i
        dd = (peak - curve[i]) / peak if peak else 0.0
        if dd > worst:
            worst, duration = dd, i - start
    return worst * 100, duration


def profit_factor(matches: list[Match]) -> float:
    gross_profit = sum(m.profit for m in matches if m.profit > 0)
    gross_loss = abs(sum(m.profit for m in matches if m.profit < 0))
    return (999.0 if gross_profit > 0 else 0.0) if gross_loss == 0 else gross_profit / gross_loss


def expectancy(matches: list[Match]) -> float:
    if not matches:
        return 0.0
    wins = [m for m in matches if m.profit > 0]
    losses = [m for m in matches if m.profit <= 0]
    rate = len(wins) / len(matches)
    avg_win = sum(m.profit for m in wins) / len(wins) if wins else 0.0
    avg_loss = abs(sum(m.profit for m in losses) / len(losses)) if losses else 0.0
    return rate * avg_win - (1 - rate) * avg_loss


def kelly(matches: list[Match]) -> float:
    if not matches:
        return 0.0
    wins = [m for m in matches if m.profit > 0]
    losses = [m for m in matches if m.profit <= 0]
    rate = len(wins) / len(matches)
    avg_win = sum(m.return_pct for m in wins) / len(wins) if wins else 0.0
    avg_loss = abs(sum(m.return_pct for m in losses) / len(losses)) if losses else 1.0
    if avg_loss == 0:
        return 0.0
    b = avg_win / avg_loss
    return 0.0 if b == 0 else (b * rate - (1 - rate)) / b * 100


def risk_of_ruin(returns_pct: list[float], stake: float, trades: int = 100, runs: int = 2000, ruin: float = 0.5, seed: int = 7) -> float | None:
    """Chance, in %, of losing `ruin` of the capital within the next `trades` trades: sequences are
    drawn at random from the person's own past trade returns, each trade putting `stake` of the
    current capital at risk. (The textbook ((1 - p) / p) ^ n assumes wins and losses of equal size.)"""
    import random

    if len(returns_pct) < 10 or stake <= 0:
        return None
    rnd = random.Random(seed)
    floor, hit = 1 - ruin, 0
    for _ in range(runs):
        capital = 1.0
        for _ in range(trades):
            capital *= 1 + min(stake, 1.0) * rnd.choice(returns_pct) / 100
            if capital <= floor:
                hit += 1
                break
    return hit / runs * 100


def time_weighted(day_returns_pct: list[float], days: int) -> tuple[float | None, float | None]:
    """Chained daily returns: the total and its annual rate, money added or taken out left aside."""
    if not day_returns_pct:
        return None, None
    growth = 1.0
    for r in day_returns_pct:
        growth *= 1 + r / 100
    annual = (growth ** (365 / days) - 1) * 100 if days > 0 and growth > 0 else None
    return (growth - 1) * 100, annual


def period_bucket(days: int) -> str:
    for limit, label in ((7, "<7 Days"), (30, "7-30 Days"), (90, "30-90 Days"), (180, "90-180 Days"), (365, "180-365 Days")):
        if days < limit:
            return label
    return ">365 Days"


def bucket(matches: list[Match]) -> dict:
    n = len(matches)
    return {"profit": sum(m.profit for m in matches), "return_pct": sum(m.return_pct for m in matches) / n if n else 0.0,
            "trade_count": n, "win_rate": sum(1 for m in matches if m.profit > 0) / n * 100 if n else 0.0,
            "turnover": sum(m.exit_value for m in matches)}


# ── Charges (Zerodha's published rates for equity, from the earlier dashboard's Charges.md) ──

DP_CHARGE = 15.34   # Zerodha's depository charge, ₹13 + 18% GST, per stock per day shares leave the demat (delivery sales)


NSE_TXN, BSE_TXN = 0.0000297, 0.0000375   # exchange transaction charges (NSE from 1 Oct 2024; BSE group A/B)


def period_charges(trades: list[Trade], start: date | None = None, end: date | None = None) -> dict:
    """Charges the way a contract note adds them up: on each trade, in the period it happened (a
    purchase's charges fall in the year of the purchase, not of the sale). Per stock per day, the
    quantity both bought and sold is intraday (0.03% or ₹20 brokerage, 0.025% STT on the sale, 0.003%
    stamp); the rest is delivery (no brokerage, 0.1% STT both sides, 0.015% stamp on the buy, and the
    DP charge once per stock per day shares are sold). ETFs and other fund units (ISIN INF…) carry no
    STT here: none on gold, liquid or debt ETFs, and a negligible 0.001% on an equity ETF's sale.
    Estimates: the broker's contract notes are the record."""
    rows = [t for t in trades if t.kind == "TRADE" and (start is None or t.day >= start) and (end is None or t.day <= end)]
    day: dict[tuple[str, date], dict[str, float]] = defaultdict(lambda: {"BUY": 0.0, "SELL": 0.0})
    for t in rows:
        day[(t.symbol, t.day)][t.side] += t.qty
    out = {"brokerage": 0.0, "stt": 0.0, "transaction": 0.0, "sebi": 0.0, "stamp": 0.0, "gst": 0.0, "dp": 0.0}
    intraday_value: dict[tuple[str, date, str], float] = defaultdict(float)
    for t in rows:
        d = day[(t.symbol, t.day)]
        both = min(d["BUY"], d["SELL"])
        value = t.qty * t.price
        iv = value * (both / d[t.side]) if d[t.side] else 0.0
        dv = value - iv
        fund = (t.isin or "").upper().startswith("INF")
        if t.side == "BUY":
            out["stt"] += 0.0 if fund else dv * 0.001
            out["stamp"] += dv * 0.00015 + iv * 0.00003
        else:
            out["stt"] += 0.0 if fund else dv * 0.001 + iv * 0.00025
        out["transaction"] += value * (BSE_TXN if t.exchange == "BSE" else NSE_TXN)
        out["sebi"] += value * 0.000001   # ₹10 a crore
        intraday_value[(t.symbol, t.day, t.side)] += iv
    out["brokerage"] = sum(min(v * 0.0003, 20.0) for v in intraday_value.values() if v > 0)
    out["gst"] = (out["brokerage"] + out["transaction"] + out["sebi"]) * 0.18
    out["dp"] = DP_CHARGE * sum(1 for d in day.values() if d["SELL"] - min(d["BUY"], d["SELL"]) > 1e-9)
    out["total"] = sum(out.values())
    return out


def charges(buy_value: float, sell_value: float, intraday: bool) -> dict:
    """Brokerage, STT, exchange transaction charge, SEBI fee, stamp duty and GST on one closed trade.
    Delivery: no brokerage, 0.1% STT both sides, 0.015% stamp on the buy. Intraday: 0.03% or ₹20 per
    order whichever is lower, 0.025% STT on the sell, 0.003% stamp. NSE 0.00307%, SEBI ₹10 a crore, GST 18%."""
    brokerage = (min(buy_value * 0.0003, 20) + min(sell_value * 0.0003, 20)) if intraday else 0.0
    stt = sell_value * 0.00025 if intraday else (buy_value + sell_value) * 0.001
    txn = (buy_value + sell_value) * NSE_TXN
    sebi = (buy_value + sell_value) * 0.000001   # ₹10 a crore
    stamp = buy_value * (0.00003 if intraday else 0.00015)
    gst = (brokerage + sebi + txn) * 0.18
    return {"brokerage": brokerage, "stt": stt, "transaction": txn, "sebi": sebi, "stamp": stamp, "gst": gst,
            "total": brokerage + stt + txn + sebi + stamp + gst}


# ── Tax (listed equity, STT paid) ─────────────────────────────────────────────

_NEW_RATES_FROM = date(2024, 7, 23)   # Finance (No. 2) Act 2024


def tax_rate(kind: str, sold: date) -> float:
    """Section 111A (short term) and 112A (long term) rates in %, by the date of sale."""
    if kind == "STCG":
        return 20.0 if sold >= _NEW_RATES_FROM else 15.0
    return 12.5 if sold >= _NEW_RATES_FROM else 10.0


def ltcg_exemption(fy_start_year: int) -> float:
    return 125000.0 if fy_start_year >= 2024 else 100000.0


def tax_kind(holding_days: int, buy: date | None = None, sell: date | None = None) -> str:
    """Long term when held for more than twelve months (listed shares)."""
    if buy and sell:
        anniversary = buy.replace(year=buy.year + 1) if not (buy.month == 2 and buy.day == 29) else date(buy.year + 1, 3, 1)
        return "LTCG" if sell > anniversary else "STCG"
    return "LTCG" if holding_days > 365 else "STCG"


def financial_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"FY {start}-{str(start + 1)[2:]}"


def fy_start(label: str) -> int:
    return int(label.split()[1].split("-")[0])


# ── Intraday sessions ─────────────────────────────────────────────────────────

def intraday_sessions(trades: list[Trade]) -> list[dict]:
    """A symbol bought and sold on the same day is one session; its P&L is the matched quantity
    at the day's average sell price less the average buy price."""
    days: dict[tuple[str, date], dict[str, list[Trade]]] = defaultdict(lambda: {"BUY": [], "SELL": []})
    for t in trades:
        if t.kind == "TRADE":          # an IPO allotment sold on listing day is not an intraday trade
            days[(t.symbol, t.day)][t.side].append(t)
    out = []
    for (symbol, day), sides in days.items():
        buys, sells = sides["BUY"], sides["SELL"]
        if not buys or not sells:
            continue
        bq, sq = sum(t.qty for t in buys), sum(t.qty for t in sells)
        bv, sv = sum(t.qty * t.price for t in buys), sum(t.qty * t.price for t in sells)
        pnl = min(bq, sq) * ((sv / sq if sq else 0) - (bv / bq if bq else 0))
        out.append({"symbol": symbol, "date": day.isoformat(), "buy_qty": bq, "sell_qty": sq, "buy_value": bv, "sell_value": sv,
                    "turnover": bv + sv, "pnl": pnl, "won": pnl > 0})
    return sorted(out, key=lambda s: s["date"], reverse=True)


# ── Anomalies ─────────────────────────────────────────────────────────────────

def anomalies(trades: list[Trade], wac: Realised) -> list[dict]:
    """Sales with no stock to sell (a missing buy, a demerger, a transfer in), and price jumps of
    ten times between consecutive trades that no recorded split or bonus explains."""
    out = []
    for symbol in wac.negative_inventory:
        short = sum(t.qty for t in wac.unmatched_sells if t.symbol == symbol)
        out.append({"type": "negative_inventory", "severity": "critical", "symbol": symbol, "confidence": 99,
                    "description": f"Sells exceed buys for {symbol} by {short:g} shares: a buy is missing, or the shares came from a corporate action or a transfer",
                    "impact": "Realised P&L for this stock leaves out the shares sold without a matching buy",
                    "action": "Load the older tradebook year, or add an opening lot (IPO allotment, older holding, transfer) on the Reconciliation page"})
    by_symbol: dict[str, list[Trade]] = defaultdict(list)
    for t in trades:
        if t.side in ("BUY", "SELL") and t.kind in ("TRADE", "OPENING"):
            by_symbol[t.symbol].append(t)
    for symbol, rows in by_symbol.items():
        rows = sorted(rows, key=lambda t: t.day)
        for prev, cur in zip(rows, rows[1:]):
            ratio = cur.price / prev.price if prev.price else 1
            if ratio < 0.1 or ratio > 10:
                out.append({"type": "stock_split" if ratio < 0.1 else "bonus_issue", "severity": "warning", "symbol": symbol, "confidence": 75,
                            "description": f"Large price change for {symbol}: ₹{prev.price:,.2f} on {prev.day} to ₹{cur.price:,.2f} on {cur.day} "
                                           f"({(ratio - 1) * 100:+.1f}%), with no split or bonus on record in between",
                            "impact": "The cost of the earlier shares may need restating for a corporate action",
                            "action": "Check for a split, bonus or symbol change between these dates"})
    return out


# ── Insights (rules over the person's own closed trades) ──────────────────────

def insights(matches: list[Match], negative_inventory: list[str]) -> dict:
    out: dict[str, list[dict]] = {"insights": [], "recommendations": [], "warnings": [], "opportunities": []}
    n = 0

    def add(kind: str, title: str, description: str, priority: str, metric: str, value: str) -> None:
        nonlocal n
        n += 1
        out[kind].append({"id": n, "type": kind.rstrip("s"), "title": title, "description": description, "priority": priority, "metric": metric, "value": value})

    if not matches:
        if negative_inventory:
            add("warnings", "Possible corporate actions detected", f"{', '.join(negative_inventory)}: shares were sold without a recorded buy.",
                "high", "Affected symbols", ", ".join(negative_inventory))
        return out
    wins = [m for m in matches if m.profit > 0]
    win_rate = len(wins) / len(matches) * 100
    total = sum(m.profit for m in matches)
    long = [m for m in matches if m.holding_days > 45]
    if long and total > 0:
        share = sum(m.profit for m in long) / total * 100
        kept = sum(m.profit for m in long)
        title = "Trades held longer than 45 days made most of the profit" if share > 50 else "Trades held up to 45 days made most of the profit"
        text = f"{share:.0f}% of your net profit comes from trades held longer than 45 days ({len(long)} trades)" if 0 <= share <= 100 else \
            f"Trades held longer than 45 days ({len(long)}) made ₹{kept:,.0f} and the shorter ones ₹{total - kept:,.0f}, so they pull apart"
        add("insights", title, text, "high", "Holding period impact", f"{share:.0f}%")
    by_symbol: dict[str, float] = defaultdict(float)
    for m in matches:
        by_symbol[m.symbol] += m.profit
    ranked = sorted(by_symbol.items(), key=lambda x: -x[1])
    top = ranked[0]
    add("insights", f"{top[0]} is your top performer", f"{top[0]} has contributed ₹{top[1]:,.0f} in realised gains", "medium", "Top symbol", top[0])
    add("insights", f"Your win rate is {win_rate:.1f}%",
        f"You have {len(wins)} winning trades and {len(matches) - len(wins)} losing trades out of {len(matches)} closed positions",
        "low" if win_rate >= 50 else "high", "Win rate", f"{win_rate:.1f}%")
    short = [m for m in matches if m.holding_days <= 5]
    short_profit = sum(m.profit for m in short)
    if short and short_profit < 0:
        add("warnings", "Short-term trading has negative expectancy",
            f"Trades exited within 5 days show a net loss of ₹{abs(short_profit):,.0f} across {len(short)} trades", "high", "5-day trades P&L", f"₹{short_profit:,.0f}")
    turnover = sum(m.exit_value for m in matches)
    if turnover > 0 and total > 0 and turnover / total > 20:
        add("warnings", "Portfolio turnover is high relative to gains",
            f"Your turnover-to-profit ratio is {turnover / total:.1f}x, so transaction costs may be eroding returns", "medium", "Turnover ratio", f"{turnover / total:.1f}x")
    if len(ranked) >= 3:
        names = ", ".join(s for s, _ in ranked[:3])
        add("opportunities", "Top performing symbols", f"Your best performers are {names}.", "medium", "Top 3 symbols", names)
    groups = [("<7 days", lambda d: d < 7), ("7-30 days", lambda d: 7 <= d < 30), ("30-90 days", lambda d: 30 <= d < 90),
              ("90-365 days", lambda d: 90 <= d < 365), (">365 days", lambda d: d >= 365)]
    best = None
    for label, test in groups:
        ms = [m for m in matches if test(m.holding_days)]
        if len(ms) >= 3:
            avg = sum(m.profit for m in ms) / len(ms)
            if best is None or avg > best[1]:
                best = (label, avg)
    if best:
        add("recommendations", f"Holding {best[0]} has worked best for you", f"Your {best[0]} trades have the highest average profit per trade.",
            "medium", "Best holding period", best[0])
    if negative_inventory:
        add("warnings", "Possible corporate actions detected", f"{', '.join(negative_inventory)}: shares were sold without a recorded buy.",
            "high", "Affected symbols", ", ".join(negative_inventory))
    return out

