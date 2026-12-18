"""One function per page of the trade analytics, each the earlier dashboard's /analytics answer
for one person (same rules, this app's data). `start` and `end` limit a report to sales (or
trades) in that period; the weighted average cost always runs over the whole history first,
so a sale in the period is matched against buys made before it.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy.orm import Session

from app.portfolio import trade_analytics as ta
from app.portfolio import trade_engine as te


def _period(matches: list[te.Match], start: date | None, end: date | None) -> list[te.Match]:
    return [m for m in matches if ta.in_range(m.sell_date, start, end)]


def _intraday(m: te.Match) -> bool:
    return m.holding_days == 0 and m.trade_cost >= m.invested - 0.005


def _dp_days(matches: list[te.Match]) -> set[int]:
    """The sales that carry the depository charge: one per stock per day shares left the demat
    (the first delivery sale of that stock that day); intraday sales carry none."""
    seen: set[tuple[str, date]] = set()
    out: set[int] = set()
    for m in sorted(matches, key=lambda m: (m.sell_date, m.sell_trade_id)):
        if not _intraday(m) and (m.symbol, m.sell_date) not in seen:
            seen.add((m.symbol, m.sell_date))
            out.add(m.sell_trade_id)
    return out


def _match(m: te.Match, n: int | None = None, dp: bool = False) -> dict:
    intraday = _intraday(m)
    c = te.charges(m.trade_cost, m.exit_value, intraday)   # no buy-side charges on shares from an opening lot
    if dp:
        c = {**c, "dp": te.DP_CHARGE, "total": c["total"] + te.DP_CHARGE}
    return {**({"id": n} if n is not None else {}), "symbol": m.symbol, "buy_date": m.buy_date.isoformat(), "sell_date": m.sell_date.isoformat(),
            "holding_days": m.holding_days, "quantity": m.qty, "buy_price": m.buy_price, "sell_price": m.sell_price, "invested_value": m.invested,
            "exit_value": m.exit_value, "profit": m.profit, "return_pct": m.return_pct, "intraday": intraday, "charges": c["total"],
            "net_profit": m.profit - c["total"], "from_opening_lot": m.trade_cost < m.invested - 0.005, "reference": f"FIFO-SELL-{m.sell_trade_id}"}


def overview(db: Session, user_id: int, start: date | None = None, end: date | None = None, symbol: str | None = None) -> dict:
    trades = ta.load(db, user_id, symbol)
    if not trades:
        return {"empty": True, "total_trades": 0}
    wac = ta.realised(db, user_id, symbol)
    matches = _period(wac.matches, start, end)
    prices, held = ta.current_prices(db, user_id)
    if symbol:
        held = [h for h in held if h["symbol"] == symbol.upper()]
    realised = sum(m.profit for m in matches)
    parts = split(db, user_id, trades, start, end, symbol, held)
    unreal = parts["unrealised"]["pnl"]
    x = {"na": True} if (start or end) else te.windowed_xirr(trades, None, ta.today(), prices, symbol)   # the whole portfolio: all time only
    own = _own(trades, symbol)
    period_trades = [t for t in own if ta.in_range(t.day, start, end) and t.kind == "TRADE"]
    wins = [m for m in matches if m.profit > 0]
    return {
        "empty": False, "realised_pnl": realised, "unrealised_pnl": unreal, "total_pnl": realised + unreal, **_split_fields(parts),
        "open_positions": len(held) if held else len(wac.open_lots), "invested": sum(h["invested_value"] for h in held),
        "current_value": sum(h["current_value"] for h in held), "today_pnl": sum(h["today_pnl"] or 0 for h in held),
        "win_rate": len(wins) / len(matches) * 100 if matches else 0.0, "profit_factor": te.profit_factor(matches),
        "xirr": None if x["na"] else x["xirr"], "xirr_left_out": {} if x["na"] else x["left_out"],
        "opening_lots": sum(1 for t in own if t.kind == "OPENING"), "pending_cost_sales": len(wac.pending_cost),
        "total_trades": len(period_trades), "total_symbols": len({t.symbol for t in period_trades}),
        "avg_holding_days": sum(m.holding_days for m in matches) / len(matches) if matches else 0.0,
        "largest_win": max((m.profit for m in matches), default=0.0), "largest_loss": min(min((m.profit for m in matches), default=0.0), 0.0),
        "first_trade": own[0].day.isoformat() if own else None, "last_trade": own[-1].day.isoformat() if own else None,
    }


def _xirr(flows: dict[date, float]) -> float | None:
    f = sorted((d, a) for d, a in flows.items() if abs(a) > 1e-9)
    if not any(a > 0 for _, a in f) or not any(a < 0 for _, a in f):
        return None
    x = te.xirr_solve(f)
    return None if x is None or abs(x) >= 100000 else x


def _open_lots(trades: list[te.Trade], end: date) -> dict[str, list[list]]:
    """What was held at the close of `end`: each purchase still open, first in, first out (as the daily value
    and Zerodha match them): {symbol: [[buy date, quantity, price], …]}. Shares moved to another demat stay
    (still owned); an event's cost move opens its lot on the event date."""
    rows, _ = te.covered(trades)
    held: dict[str, list[list]] = defaultdict(list)
    for t in rows:
        if t.day > end:
            break
        if t.side == "BUY":
            held[t.symbol].append([t.day, t.qty, t.price])
            continue
        lots, left = held[t.symbol], t.qty
        while lots and left > 1e-9:
            take = min(lots[0][1], left)
            lots[0][1] -= take
            left -= take
            if lots[0][1] <= 1e-9:
                lots.pop(0)
    return {s: lots for s, lots in held.items() if lots}


def split(db: Session, user_id: int, trades: list[te.Trade], start: date | None, end: date | None, symbol: str | None,
          held_now: list[dict]) -> dict:
    """Realised and unrealised, each with its own P&L and XIRR.
      Realised    the shares sold in the range (sale date), first in, first out: each slice's cost goes out on
                  its purchase date and the sale's money comes in on the sale date. Also without intraday.
      Unrealised  what is held at the range's end. To today: the Holdings page (the broker's quantity, cost and
                  today's price), each stock's cost spread over its open purchases by date for the XIRR. A past
                  end: the open purchases at that day's close (the daily value)."""
    today = ta.today()
    s = symbol.upper() if symbol else None
    slices = [x for x in te.fifo(trades).lots if not x.transfer and not x.pending and ta.in_range(x.sell_date, start, end)
              and (s is None or x.symbol == s)]
    out: dict = {}
    for key, part in (("realised", slices), ("realised_delivery", [x for x in slices if not x.intraday])):
        flows: dict[date, float] = defaultdict(float)
        for x in part:
            flows[x.buy_date] -= x.buy_value
            flows[x.sell_date] += x.sell_value
        cost = sum(x.buy_value for x in part)
        pnl = sum(x.sell_value for x in part) - cost
        out[key] = {"pnl": pnl, "cost": cost, "return_pct": pnl / cost * 100 if cost else 0.0, "xirr": _xirr(flows), "slices": len(part)}
    to_today = end is None or end >= today
    as_of = today if to_today else end
    lots = _open_lots(trades, as_of)
    if s:
        lots = {k: v for k, v in lots.items() if k == s}
    flows = defaultdict(float)
    if to_today:
        rows = [h for h in held_now if s is None or h["symbol"] == s]
        cost = sum(h["invested_value"] for h in rows)
        value = sum(h["current_value"] for h in rows)
        for h in rows:                       # the broker's cost, on the dates of the purchases still open
            open_lots = lots.get(h["symbol"], [])
            book = sum(q * p for _, q, p in open_lots)
            if book > 0:
                for d, q, p in open_lots:
                    flows[d] -= h["invested_value"] * (q * p / book)
            elif h["buy_date"]:
                flows[date.fromisoformat(h["buy_date"])] -= h["invested_value"]
        pnl = sum(h["total_pnl"] for h in rows if h["priced"])
        positions = len(rows)
    else:
        days = [d for d in ta.daily(db, user_id, trades)["days"] if d["date"] <= end.isoformat()]
        last = days[-1] if days else None
        value, cost = (last["portfolio_value"], last["invested_value"]) if last else (0.0, 0.0)
        pnl = value - cost
        as_of = date.fromisoformat(last["date"]) if last else end
        for open_lots in lots.values():
            for d, q, p in open_lots:
                flows[d] -= q * p
        positions = len(lots)
    if value > 0:
        flows[as_of] += value
    out["unrealised"] = {"pnl": pnl, "cost": cost, "value": value, "return_pct": pnl / cost * 100 if cost else 0.0,
                         "xirr": _xirr(flows), "as_of": as_of.isoformat(), "positions": positions}
    return out


def _split_fields(parts: dict) -> dict:
    r, d, u = parts["realised"], parts["realised_delivery"], parts["unrealised"]
    return {"realised_xirr": r["xirr"], "realised_cost": r["cost"], "realised_return_pct": r["return_pct"],
            "realised_pnl_delivery": d["pnl"], "realised_xirr_delivery": d["xirr"],
            "unrealised_xirr": u["xirr"], "unrealised_cost": u["cost"], "unrealised_value": u["value"], "unrealised_return_pct": u["return_pct"],
            "unrealised_as_of": u["as_of"]}


def _own(trades: list[te.Trade], symbol: str | None) -> list[te.Trade]:
    """The trades themselves (no event markers), of `symbol` only when given: a per-stock load also carries the
    companies the stock's lots came from (trade_analytics.load)."""
    s = symbol.upper() if symbol else None
    return [t for t in trades if not te.is_marker(t) and (s is None or t.symbol == s)]


def holdings(db: Session, user_id: int, sector: str | None = None, show: str | None = None, by: str | None = None) -> dict:
    """`by="account"`: the secondary demat's shares in rows of their own (the Holdings page)."""
    out = ta.holdings(db, user_id, by_account=by == "account")
    rows = out["holdings"]
    if sector:
        rows = [r for r in rows if r["sector"].lower() == sector.lower()]
    if show == "gainers":
        rows = [r for r in rows if r["total_pnl"] >= 0]
    elif show == "losers":
        rows = [r for r in rows if r["total_pnl"] < 0]
    return {**out, "holdings": rows, "distribution": ta.distribution(out["holdings"])}


def journal(db: Session, user_id: int, start: date | None = None, end: date | None = None, symbol: str | None = None,
            result: str | None = None, period: str | None = None, page: int = 1, limit: int = 50) -> dict:
    matches = _period(ta.realised(db, user_id).matches, start, end)
    if symbol:
        matches = [m for m in matches if m.symbol == symbol.upper()]
    if result == "winners":
        matches = [m for m in matches if m.profit > 0]
    elif result == "losers":
        matches = [m for m in matches if m.profit <= 0]
    if period == "short":
        matches = [m for m in matches if m.holding_days < 30]
    elif period == "medium":
        matches = [m for m in matches if 30 <= m.holding_days < 180]
    elif period == "long":
        matches = [m for m in matches if m.holding_days >= 180]
    matches.sort(key=lambda m: m.sell_date, reverse=True)
    limit = max(1, min(limit, 5000))
    offset = (max(page, 1) - 1) * limit
    dp = _dp_days(matches)
    rows = [_match(m, offset + i + 1, m.sell_trade_id in dp) for i, m in enumerate(matches[offset:offset + limit])]
    totals = [_match(m, dp=m.sell_trade_id in dp) for m in matches]
    # the period's charges as the contract notes add them: on the trades made in the period (an entry's own
    # figure is that sale's share, including its purchase's charges whenever the purchase was)
    breakdown = te.period_charges(_own(ta.load(db, user_id, symbol), symbol), start, end)
    gross = sum(r["profit"] for r in totals)
    return {"entries": rows, "total": len(matches), "page": page, "limit": limit,
            "gross_profit": gross, "charges": breakdown, "net_profit": gross - breakdown["total"],
            "intraday_count": sum(1 for r in totals if r["intraday"]), "delivery_count": sum(1 for r in totals if not r["intraday"])}


def performance(db: Session, user_id: int, start: date | None = None, end: date | None = None, symbol: str | None = None) -> dict:
    trades = ta.load(db, user_id, symbol)
    period_trades = [t for t in _own(trades, symbol) if ta.in_range(t.day, start, end)]
    if not period_trades:
        return {"empty": True}
    wac = ta.realised(db, user_id, symbol)
    matches = _period(wac.matches, start, end) if (start or end) else wac.matches
    realised = sum(m.profit for m in matches)
    wins = [m for m in matches if m.profit > 0]
    losses = [m for m in matches if m.profit <= 0]
    # Risk measures from the portfolio's own daily value (rebuilt from the trades), not from realised P&L
    days = [d for d in ta.daily(db, user_id, trades)["days"] if ta.in_range(date.fromisoformat(d["date"]), start, end)]
    daily_returns = [d["day_return_pct"] for d in days[1:]]
    wealth, level = [], 1.0
    for r in daily_returns:
        level *= 1 + r / 100
        wealth.append(level)
    dd, dd_len = te.max_drawdown([1.0, *wealth])
    span = (date.fromisoformat(days[-1]["date"]) - date.fromisoformat(days[0]["date"])).days if len(days) > 1 else 0
    twr, twr_annual = te.time_weighted(daily_returns, span)
    prices, held = ta.current_prices(db, user_id)
    if symbol:
        held = [h for h in held if h["symbol"] == symbol.upper()]
    parts = split(db, user_id, trades, start, end, symbol, held)
    unreal = parts["unrealised"]["pnl"]
    # the whole portfolio's XIRR and CAGR run from the first trade, so they are for all time only
    ranged = bool(start or end)
    x = {"na": True} if ranged else te.windowed_xirr(trades, None, ta.today(), prices, symbol)
    xirr = None if x["na"] or x["xirr"] is None or abs(x["xirr"]) >= 100000 else x["xirr"]
    cagr = None if ranged else te.portfolio_cagr(trades, sum(m.profit for m in wac.matches), unreal, ta.today(), symbol)
    rate = len(wins) / len(matches) if matches else 0.0
    stake = (sum(m.invested for m in matches) / len(matches)) / (sum(h["invested_value"] for h in held) or sum(lot.cost for lot in wac.open_lots) or 1) if matches else 0
    return {
        "empty": False, "realised_pnl": realised, "unrealised_pnl": unreal, "total_pnl": realised + unreal, **_split_fields(parts),
        "profit_factor": te.profit_factor(matches), "sharpe": te.sharpe([r / 100 for r in daily_returns]), "sortino": te.sortino([r / 100 for r in daily_returns]),
        "calmar": twr_annual / dd if dd > 0 and twr_annual is not None else None, "max_drawdown": dd, "max_drawdown_days": dd_len,
        "time_weighted_return": twr, "time_weighted_annual": twr_annual, "win_rate": rate * 100,
        "avg_winner": sum(m.profit for m in wins) / len(wins) if wins else 0.0,
        "avg_loser": abs(sum(m.profit for m in losses) / len(losses)) if losses else 0.0,
        "expectancy": te.expectancy(matches), "cagr": cagr, "xirr": xirr, "kelly": te.kelly(matches),
        "risk_of_ruin": te.risk_of_ruin([m.return_pct for m in matches], stake), "average_stake_pct": stake * 100, "closed_trades": len(matches),
    }


_BUYBACK_AS_DIVIDEND = date(2024, 10, 1)


def tax(db: Session, user_id: int, fy: str | None = None) -> dict:
    """Capital gains on listed shares by financial year: each sale matched to its purchases first
    in, first out; long term when held more than twelve months; at the rate in force on the
    sale date; losses set off against gains of the same kind, a net short-term loss also against
    long-term gains; the long-term exemption once a year. An estimate, not tax advice.
    Approved events (review.py): a delisting is a disposal at its exit price (a loss when written off at ₹0).
    A buyback from 1 Oct 2024 is taxed as a dividend on the whole amount received, and the shares' cost
    becomes a capital loss (Finance (No. 2) Act 2024); before that the company paid the tax and the shareholder
    had no gain (s.10(34A)), so it is left out."""
    matched = te.fifo(ta.load(db, user_id, pending=True))
    lots = [lot for lot in matched.lots if not lot.pending and not lot.transfer]   # unknown cost: no gain yet; a transfer: no sale
    pending = [lot for lot in matched.lots if lot.pending and not lot.transfer]
    buyback_dividend: dict[str, float] = defaultdict(float)
    entries = []
    for lot in lots:
        sell_value, note = lot.sell_value, None
        if lot.sale_kind == "BUYBACK":
            if lot.sell_date < _BUYBACK_AS_DIVIDEND:
                continue
            buyback_dividend[te.financial_year(lot.sell_date)] += lot.sell_value
            sell_value, note = 0.0, "buyback: the amount received is taxed as a dividend; the cost is a capital loss"
        elif lot.sale_kind == "DELISTING":
            note = "delisting: disposed at the exit price" if lot.sell_value else "delisting: written off"
        entries.append({"symbol": lot.symbol, "buy_date": lot.buy_date.isoformat(), "sell_date": lot.sell_date.isoformat(), "holding_days": lot.holding_days,
                        "quantity": lot.qty, "buy_value": lot.buy_value, "sell_value": sell_value, "profit": sell_value - lot.buy_value,
                        "tax_type": te.tax_kind(lot.holding_days, lot.buy_date, lot.sell_date), "financial_year": te.financial_year(lot.sell_date),
                        "rate": None, "kind": lot.sale_kind, "note": note})
    for e in entries:
        e["rate"] = te.tax_rate(e["tax_type"], date.fromisoformat(e["sell_date"]))
    years = sorted({e["financial_year"] for e in entries} | set(buyback_dividend))
    fy = fy or (years[-1] if years else None)
    chosen = [e for e in entries if e["financial_year"] == fy]
    st = [e for e in chosen if e["tax_type"] == "STCG"]
    lt = [e for e in chosen if e["tax_type"] == "LTCG"]

    def side(rows: list[dict]) -> tuple[float, float, float, float]:
        gain = sum(e["profit"] for e in rows if e["profit"] > 0)
        loss = abs(sum(e["profit"] for e in rows if e["profit"] <= 0))
        gainers = [e for e in rows if e["profit"] > 0]
        rate = sum(e["profit"] * e["rate"] for e in gainers) / gain if gain else (rows[-1]["rate"] if rows else 0.0)
        return gain, loss, gain - loss, rate

    st_gain, st_loss, net_st, st_rate = side(st)
    lt_gain, lt_loss, net_lt, lt_rate = side(lt)
    set_off = 0.0
    if net_st < 0 and net_lt > 0:
        set_off = min(-net_st, net_lt)
    taxable_st = max(0.0, net_st)
    exemption = te.ltcg_exemption(te.fy_start(fy)) if fy else 0.0
    taxable_lt = max(0.0, net_lt - set_off - exemption)
    return {"financial_years": years, "financial_year": fy,
            "stcg_profit": st_gain, "stcg_loss": st_loss, "net_stcg": net_st, "stcg_rate": st_rate,
            "ltcg_profit": lt_gain, "ltcg_loss": lt_loss, "net_ltcg": net_lt, "ltcg_rate": lt_rate,
            "short_term_loss_set_off": set_off, "ltcg_exemption": exemption, "taxable_stcg": taxable_st, "taxable_ltcg": taxable_lt,
            "tax": taxable_st * st_rate / 100 + taxable_lt * lt_rate / 100,
            "pending_cost": [{"symbol": lot.symbol, "sell_date": lot.sell_date.isoformat(), "quantity": lot.qty, "sell_value": lot.sell_value}
                             for lot in pending if te.financial_year(lot.sell_date) == fy],
            "carried_forward_loss": {"short_term": max(0.0, -net_st - set_off), "long_term": max(0.0, -net_lt)},
            "buyback_dividend": round(buyback_dividend.get(fy, 0.0), 2),
            "event_disposals": {k: sum(1 for e in chosen if e["kind"] == k) for k in ("DELISTING", "BUYBACK")},
            "entries": sorted(chosen, key=lambda e: e["sell_date"], reverse=True)}


def anomalies(db: Session, user_id: int) -> list[dict]:
    trades = ta.load(db, user_id)
    return te.anomalies(trades, ta.realised(db, user_id))


def behaviour(db: Session, user_id: int) -> dict:
    matches = ta.realised(db, user_id).matches
    if not matches:
        return {"empty": True}
    by_day = {i: [] for i in range(7)}
    by_month = {i: [] for i in range(12)}
    by_period = {p: [] for p in te.PERIODS}
    by_symbol: dict[str, float] = defaultdict(float)
    for m in matches:
        by_day[m.sell_date.weekday()].append(m)
        by_month[m.sell_date.month - 1].append(m)
        by_period[te.period_bucket(m.holding_days)].append(m)
        by_symbol[m.symbol] += m.profit
    days = [{"label": te.DAY_NAMES[i], **te.bucket(ms)} for i, ms in by_day.items()]
    months = [{"label": te.MONTHS[i], **te.bucket(ms)} for i, ms in by_month.items()]
    periods = [{"label": p, **te.bucket(by_period[p])} for p in te.PERIODS]

    def best(rows: list[dict], worst: bool = False) -> str:
        live = [r for r in rows if r["trade_count"]]
        return (min if worst else max)(live, key=lambda r: r["profit"])["label"] if live else "N/A"
    ranked = sorted(by_symbol.items(), key=lambda x: -x[1])
    return {"empty": False, "best_holding_period": best(periods), "worst_holding_period": best(periods, True),
            "best_day": best(days), "worst_day": best(days, True), "best_month": best(months), "worst_month": best(months, True),
            "most_profitable_stock": ranked[0][0], "most_expensive_mistake": ranked[-1][0],
            "largest_gain": max(m.profit for m in matches), "largest_loss": min(m.profit for m in matches),
            "by_day": days, "by_month": months, "by_holding_period": periods}


def alpha(db: Session, user_id: int) -> dict:
    trades = ta.load(db, user_id)
    matches = ta.realised(db, user_id).matches
    cls = ta.classify(db, trades)
    groups: dict[str, dict[str, list[te.Match]]] = {"sector": defaultdict(list), "market_cap": defaultdict(list), "period": {p: [] for p in te.PERIODS}}
    for m in matches:
        c = cls.get(m.symbol, {})
        groups["sector"][c.get("sector", "Others")].append(m)
        groups["market_cap"][c.get("market_cap", "Small Cap")].append(m)
        groups["period"][te.period_bucket(m.holding_days)].append(m)
    return {"by_sector": sorted(({"label": k, **te.bucket(v)} for k, v in groups["sector"].items()), key=lambda r: -r["profit"]),
            "by_market_cap": [{"label": k, **te.bucket(v)} for k, v in groups["market_cap"].items()],
            "by_holding_period": [{"label": p, **te.bucket(groups["period"][p])} for p in te.PERIODS]}


def market_comparison(db: Session, user_id: int) -> dict:
    """Your XIRR against the XIRR the same cash would have earned in each index (real closes)."""
    trades = ta.load(db, user_id)
    if not trades:
        return {"empty": True}
    prices, held = ta.current_prices(db, user_id)
    x = te.windowed_xirr(trades, None, ta.today(), prices)
    port_xirr = None if x["na"] else x["xirr"]
    wac = ta.realised(db, user_id)
    port_cagr = te.portfolio_cagr(trades, sum(m.profit for m in wac.matches), ta.unrealised(held), ta.today())
    days = ta.daily(db, user_id, trades)["days"]
    return {"empty": False, "portfolio_xirr": port_xirr, "portfolio_cagr": port_cagr, "portfolio_value_now": None if x["na"] else x["end_value"],
            "benchmarks": ta.benchmarks(db, trades, port_xirr, days),
            "basis": "Each benchmark is the same cash, on the same dates, put into the index at its close; its value today is the end point."}


def strategy(db: Session, user_id: int) -> dict:
    matches = ta.realised(db, user_id).matches
    if not matches:
        return {"empty": True}
    ranked = sorted(matches, key=lambda m: -m.profit)
    pick = lambda m: {"symbol": m.symbol, "profit": m.profit, "return_pct": m.return_pct, "holding_days": m.holding_days,  # noqa: E731
                      "buy_date": m.buy_date.isoformat(), "sell_date": m.sell_date.isoformat()}
    wins = [m for m in matches if m.profit > 0]
    losses = [m for m in matches if m.profit <= 0]
    avg_win = sum(m.profit for m in wins) / len(wins) if wins else 0.0
    avg_loss = abs(sum(m.profit for m in losses) / len(losses)) if losses else 0.0
    perf = performance(db, user_id)
    return {"empty": False, "top_winners": [pick(m) for m in ranked[:10]], "top_losers": [pick(m) for m in ranked[-10:][::-1]],
            "avg_winner": avg_win, "avg_loser": avg_loss, "risk_reward": avg_win / avg_loss if avg_loss else 0.0,
            "profit_factor": te.profit_factor(matches), "expectancy": te.expectancy(matches), "kelly": te.kelly(matches),
            "risk_of_ruin": perf.get("risk_of_ruin"), "average_stake_pct": perf.get("average_stake_pct")}


def stocks(db: Session, user_id: int, sort: str = "profit", limit: int | None = None) -> list[dict]:
    trades = ta.load(db, user_id)
    wac = ta.realised(db, user_id)
    _, held = ta.current_prices(db, user_id)
    held_by = {h["symbol"]: h for h in held}
    cls = ta.classify(db, trades)
    agg: dict[str, dict] = {}
    for t in _own(trades, None):
        a = agg.setdefault(t.symbol, {"bought": 0.0, "opening": 0.0, "opening_value": 0.0, "sold": 0.0, "buy_value": 0.0, "sell_value": 0.0, "trades": 0,
                                      "isin": t.isin, "first": t.day, "last": t.day})
        a["first"], a["last"] = min(a["first"], t.day), max(a["last"], t.day)
        if t.kind == "OPENING":            # acquired outside the tradebook: part of the cost basis, not a trade
            a["opening"] += t.qty
            a["opening_value"] += t.qty * t.price
            a["buy_value"] += t.qty * t.price
            continue
        a["trades"] += 1
        if t.side == "BUY":
            a["bought"] += t.qty
            a["buy_value"] += t.qty * t.price
        else:
            a["sold"] += t.qty
            a["sell_value"] += t.qty * t.price
    by_symbol: dict[str, list[te.Match]] = defaultdict(list)
    for m in wac.matches:
        by_symbol[m.symbol].append(m)
    open_qty = {lot.symbol: lot.qty for lot in wac.open_lots}
    rows = []
    for sym, a in agg.items():
        ms = by_symbol.get(sym, [])
        realised = sum(m.profit for m in ms)
        h = held_by.get(sym)
        unreal = h["total_pnl"] if h and h["priced"] else 0.0
        rows.append({"symbol": sym, "name": cls.get(sym, {}).get("name", sym), "isin": a["isin"], "stock_id": cls.get(sym, {}).get("stock_id"),
                     "sector": cls.get(sym, {}).get("sector"), "bought_qty": a["bought"], "opening_qty": a["opening"], "opening_value": a["opening_value"], "sold_qty": a["sold"],
                     "remaining_qty": h["quantity"] if h else open_qty.get(sym, 0.0), "buy_value": a["buy_value"], "sell_value": a["sell_value"],
                     "realised_pnl": realised, "unrealised_pnl": unreal, "total_pnl": realised + unreal, "turnover": a["buy_value"] + a["sell_value"],
                     "avg_holding_days": sum(m.holding_days for m in ms) / len(ms) if ms else 0.0,
                     "win_rate": sum(1 for m in ms if m.profit > 0) / len(ms) * 100 if ms else 0.0, "trade_count": a["trades"], "closed": len(ms),
                     "return_pct": (realised + unreal) / a["buy_value"] * 100 if a["buy_value"] else 0.0,
                     "avg_buy_price": a["buy_value"] / (a["bought"] + a["opening"]) if a["bought"] + a["opening"] else None,
                     "first_trade": a["first"].isoformat(), "last_trade": a["last"].isoformat()})
    key = {"turnover": "turnover", "win_rate": "win_rate", "trades": "trade_count", "total": "total_pnl", "return": "return_pct"}.get(sort, "realised_pnl")
    rows.sort(key=lambda r: -r[key])
    return rows[:limit] if limit else rows


def equity_curve(db: Session, user_id: int, start: date | None = None, end: date | None = None, symbol: str | None = None) -> list[dict]:
    wac = ta.realised(db, user_id, symbol)
    matches = sorted(_period(wac.matches, start, end), key=lambda m: m.sell_date)
    invested = sum(lot.cost for lot in wac.open_lots)
    out, cum, peak = [], 0.0, 0.0
    for m in matches:
        cum += m.profit
        peak = max(peak, cum)
        out.append({"date": m.sell_date.isoformat(), "portfolio_value": invested + cum, "invested_value": invested, "pnl": cum,
                    "drawdown": (peak - cum) / peak * 100 if peak > 0 else 0.0})
    return out


def monthly_pnl(db: Session, user_id: int, start: date | None = None, end: date | None = None, symbol: str | None = None) -> list[dict]:
    matches = _period(ta.realised(db, user_id, symbol).matches, start, end)
    months: dict[tuple[int, int], list[te.Match]] = defaultdict(list)
    for m in matches:
        months[(m.sell_date.year, m.sell_date.month)].append(m)
    return [{"year": y, "month": mo, "label": f"{te.MONTHS[mo - 1]} {y}", "realised_pnl": sum(m.profit for m in ms), "trade_count": len(ms),
             "win_rate": sum(1 for m in ms if m.profit > 0) / len(ms) * 100} for (y, mo), ms in sorted(months.items())]


def intraday(db: Session, user_id: int) -> dict:
    sessions = te.intraday_sessions(ta.load(db, user_id))
    if not sessions:
        return {"total_sessions": 0, "sessions": [], "monthly": []}
    months: dict[str, list[dict]] = defaultdict(list)
    for s in sessions:
        months[s["date"][:7]].append(s)
    return {"total_sessions": len(sessions), "total_pnl": sum(s["pnl"] for s in sessions), "total_turnover": sum(s["turnover"] for s in sessions),
            "win_rate": sum(1 for s in sessions if s["won"]) / len(sessions) * 100, "largest_win": max(0.0, *(s["pnl"] for s in sessions)),
            "largest_loss": min(0.0, *(s["pnl"] for s in sessions)), "sessions": sessions,
            "monthly": [{"month": m, "pnl": sum(s["pnl"] for s in ss), "sessions": len(ss), "turnover": sum(s["turnover"] for s in ss),
                         "win_rate": sum(1 for s in ss if s["won"]) / len(ss) * 100} for m, ss in sorted(months.items(), reverse=True)]}


def daily_log(db: Session, user_id: int, start: date | None = None, end: date | None = None) -> dict:
    """The daily log (and the Beat Nifty curve): every trading day's value, rebuilt from the trades."""
    out = ta.daily(db, user_id)
    days = [d for d in out["days"] if ta.in_range(date.fromisoformat(d["date"]), start, end)]
    scored = [d for d in days if d["beat_nifty"] is not None]
    return {"days": days, "dividends": out["dividends"], "price_basis_corrected": out["price_basis_corrected"],
            "summary": {"days": len(days), "days_beating_nifty": sum(1 for d in scored if d["beat_nifty"]),
                        "beat_rate": sum(1 for d in scored if d["beat_nifty"]) / len(scored) * 100 if scored else None,
                        "portfolio_return_pct": _chain([d["day_return_pct"] for d in days[1:]]),
                        "nifty_return_pct": (days[-1]["nifty_close"] / days[0]["nifty_close"] - 1) * 100 if len(days) > 1 else None}}


def _chain(pcts: list[float]) -> float | None:
    if not pcts:
        return None
    total = 1.0
    for p in pcts:
        total *= 1 + p / 100
    return (total - 1) * 100


def insights(db: Session, user_id: int) -> dict:
    trades = ta.load(db, user_id)
    wac = ta.realised(db, user_id)
    if not trades:
        return {"insights": [], "recommendations": [{"id": 1, "type": "recommendation", "title": "Load your trades",
                "description": "Import from your broker in Broker settings, or upload Console's tradebook, to see what your own trades say.",
                "priority": "high", "metric": None, "value": None}], "warnings": [], "opportunities": []}
    return te.insights(wac.matches, wac.negative_inventory)

