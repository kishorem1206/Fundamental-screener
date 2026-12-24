"""Rules for the Portfolio pages. All of them are private: fixed sentences, nothing sent anywhere. Amounts are written as on the page
and always start with ₹, so the panel can hide them when the person hides values."""
from __future__ import annotations

from collections import Counter
from datetime import date

from .. import render as say
from ..contract import Finding, Gap, Reading, Row
from ..registry import RULES
from ..registry_portfolio import FROM_TRADES

BIGGEST, FEW = 3, 7
FUNDS, NO_SECTOR = ("ETF", "Equity funds (diversified)"), ("Others", "Unclassified")
GROUPS = {"PERIOD": "the holding periods", "SECTOR": "the sectors"}
KINDS = {"UNMATCHED_SELL": "stock{s} sold without a recorded purchase", "HELD_NOT_BOUGHT": "stock{s} held without a recorded purchase", "NOT_AT_BROKER": "stock{s} the broker no longer lists",
         "TRANSFER_UNCOVERED": "transfer{s} without a purchase", "PENDING_COST": "opening lot{s} without a cost"}


def _add(r: Reading, rule: str, cls: str, part: str, weight: str = "medium", values: dict | None = None, words: dict | None = None, rows: list[Row] | None = None, about: str = "") -> None:
    r.findings.append(Finding(rule, cls, part, weight, RULES[rule].grade, values or {}, words or {}, rows or [], about=about))


def money(v: float) -> str:
    """As the page writes it: ₹12,345, ₹1.23L, ₹1.23Cr."""
    a = abs(v)
    text = f"{a / 1e7:.2f}Cr" if a >= 1e7 else f"{a / 1e5:.2f}L" if a >= 1e5 else say.grouped(a)
    return (say.MINUS if v < 0 and text != "0" else "") + "₹" + text


def of(v: float, d: int = 1) -> str:
    """A share already in %."""
    return say.pct(v / 100, d)


def moved(v: float, d: int = 2) -> str:
    return say.signed(v, d) + "%"


def count(n: int, one: str, many: str = "") -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def _way(v: float) -> str:
    return "a gain of" if v >= 0 else "a loss of"


# ── The trade record ──────────────────────────────────────────────────────────

def record(r: Reading, missing: dict, exceptions: list[dict], to_review: int) -> bool:
    """Whether something is still open. Runs last, because what it finds lowers the grade of what the trades gave. What is still held
    (about "open") comes from the broker, not from the trades."""
    r.asked.append("trade record")
    names, rows = [], []
    if n := missing.get("count"):
        names.append(count(n, "trading day") + " not read from Kite or a tradebook")
        rows.append(Row("Days not read", str(n), say.day(missing["first"]) if n == 1 else f"{say.day(missing['first'])} to {say.day(missing['last'])}"))
    for kind, n in Counter(e["kind"] for e in exceptions).most_common():
        text = KINDS[kind].format(s="" if n == 1 else "s")
        names.append(f"{n} {text}")
        rows.append(Row(text[:1].upper() + text[1:], str(n), ", ".join(sorted({e["symbol"] for e in exceptions if e["kind"] == kind})[:6])))
    if to_review:
        names.append(count(to_review, "proposal") + " to review")
    if not names:
        _add(r, "PF_DATA_GAPS_001", "COMPLETE", "record", "low")
        return False
    _add(r, "PF_DATA_GAPS_001", "GAPS", "record", "medium", {"names": say.listed(names)}, {}, rows)
    for f in r.findings:
        if f.rule in FROM_TRADES and f.about != "open":
            f.grade = {"A": "B", "B": "C"}.get(f.grade, f.grade)
    return True


def jumps(r: Reading, found: list[dict]) -> None:
    r.asked.append("price jumps")
    odd = [a for a in found if a["type"] != "negative_inventory"]
    if not odd:
        return _add(r, "PF_DATA_GAPS_001", "NO_JUMPS", "record", "low", about="jumps")
    _add(r, "PF_DATA_GAPS_001", "JUMPS", "record", "high", {"count": count(len(odd), "large price jump")}, {}, [Row(a["symbol"], a["description"].split("(")[-1].split(")")[0]) for a in odd[:8]], "jumps")


# ── What is held ──────────────────────────────────────────────────────────────

def _priced(holdings: list[dict]) -> list[dict]:
    return [h for h in holdings if h["priced"] and h["current_value"] > 0]


def together(holdings: list[dict]) -> list[dict]:
    """One row for each stock, with all its accounts."""
    out: dict[str, dict] = {}
    for h in holdings:
        if own := out.get(h["symbol"]):
            for k in ("current_value", "invested_value", "total_pnl"):
                own[k] += h[k]
        else:
            out[h["symbol"]] = dict(h)
    return list(out.values())


def concentration(r: Reading, holdings: list[dict], cfg: dict, only: str | None = None) -> None:
    if not holdings:
        return
    r.asked.append("weights")
    held = sorted(_priced(together(holdings)), key=lambda h: -h["current_value"])
    if not held:
        return r.gaps.append(Gap("PF_CONCENTRATION_001", "weights", "no holding has a price"))
    total = sum(h["current_value"] for h in held)
    share = lambda some: sum(h["current_value"] for h in some) / total * 100  # noqa: E731
    if only:
        mine = [h for h in held if h["symbol"] == only]
        if not mine:
            return _add(r, "PF_CONCENTRATION_001", "NOT_HELD", "weights", "low", {}, {"name": only})
        return _add(r, "PF_CONCENTRATION_001", "ONE", "weights", "medium", {"weight": of(share(mine))}, {"name": only}, [Row("Limit for one stock", of(cfg["max_stock_pct"]))])
    limit, first = cfg["max_stock_pct"], held[0]
    over = [h for h in held if h["current_value"] / total * 100 > limit]
    rows = [Row(h["symbol"], of(share([h])), "above the limit" if h in over else "") for h in held[:5]] + [Row("Limit for one stock", of(limit))]
    _add(r, "PF_CONCENTRATION_001", "ABOVE_LIMIT" if over else "WITHIN_LIMIT", "weights", "high" if over else "medium", {"weight": of(share([first])), "limit": of(limit)}, {"name": first["symbol"]}, rows, "largest")
    if len(held) > 10:
        _add(r, "PF_CONCENTRATION_001", "TOP", "weights", "medium", {"five": of(share(held[:5])), "ten": of(share(held[:10]))}, {}, [Row("Holdings with a price", str(len(held)))], "top")


def sectors(r: Reading, shares: list[tuple[str, float]], cfg: dict, whole: str) -> None:
    """`shares` are (sector, % of the whole at today's values)."""
    if not shares:
        return
    r.asked.append("sectors")
    limit, named = cfg["max_sector_pct"], sorted((s for s in shares if s[0] not in (*FUNDS, *NO_SECTOR)), key=lambda s: -s[1])
    rows = [Row(name, of(v)) for name, v in sorted(shares, key=lambda s: -s[1])[:6]] + [Row("Limit for one sector", of(limit))]
    over = [s for s in named if s[1] > limit]
    for name, v in over or named[:1]:
        _add(r, "PF_SECTOR_001", "ABOVE_LIMIT" if over else "WITHIN_LIMIT", "sectors", "high" if over else "medium", {"share": of(v), "limit": of(limit)}, {"sector": name, "whole": whole}, rows, name)
    if (none := sum(v for name, v in shares if name in NO_SECTOR)) > limit:
        _add(r, "PF_SECTOR_001", "UNCLASSIFIED_LARGE", "sectors", "medium", {"share": of(none)}, {"whole": whole}, rows, "none")


def breadth(r: Reading, holdings: list[dict]) -> None:
    priced = [h for h in holdings if h["priced"]]
    if not priced:
        return
    r.asked.append("holdings in profit")
    up, down = [h for h in priced if h["total_pnl"] > 0.005], [h for h in priced if h["total_pnl"] < -0.005]
    cost = sum(h["invested_value"] for h in priced)
    rows = [Row("Above cost", str(len(up))), Row("Below cost", str(len(down)))]
    if same := len(priced) - len(up) - len(down):
        rows.append(Row("At cost", str(same)))
    if cost > 0:
        rows.append(Row("Cost of those below", of(sum(h["invested_value"] for h in down) / cost * 100), "of the cost of all"))
    if len(priced) < len(holdings):
        rows.append(Row("Without a price", str(len(holdings) - len(priced)), "counted apart"))
    _add(r, "PF_BREADTH_001", "SOME", "breadth", "medium", {"up": str(len(up)), "priced": str(len(priced))}, {}, rows)


def contribution(r: Reading, results: list[tuple[str, float]], what: str = "holdings") -> None:
    """`results` are (name, gain or loss). Each side by itself; quiet with so few that three are half of them anyway."""
    for side, way in (("GAINS", 1), ("LOSSES", -1)):
        some = sorted(((n, v * way) for n, v in results if v * way > 0.005), key=lambda x: -x[1])
        if len(some) < FEW:
            continue
        r.asked.append(side.lower())
        share = sum(v for _, v in some[:BIGGEST]) / sum(v for _, v in some) * 100
        few = share >= 50
        words = {"what": what} if few else {}
        _add(r, "PF_CONTRIBUTION_001", f"{side}_{'FEW' if few else 'SPREAD'}", "makes", "medium" if few else "low", {"share": of(share), "count": str(len(some))}, words, [Row(n, money(v * way)) for n, v in some[:BIGGEST]], side)


# ── Results ───────────────────────────────────────────────────────────────────

def booked(r: Reading, amount: float, sales: int, range_: str, rows: list[Row] | None = None) -> None:
    """`range_` reads after "booked": "since the first trade", or "between ... and ..."."""
    if not sales:
        return _add(r, "PF_REALISED_UNREALISED_001", "NO_SALES", "result", "medium", {"range": range_}, {}, [], "booked")
    _add(r, "PF_REALISED_UNREALISED_001", "BOOKED", "result", "high", {"range": range_, "amount": money(abs(amount))}, {"way": _way(amount)}, [Row("Sales", str(sales)), *(rows or [])], "booked")


def open_result(r: Reading, pnl: float, cost: float, end: str, rows: list[Row] | None = None) -> None:
    if cost > 0:
        _add(r, "PF_REALISED_UNREALISED_001", "OPEN", "result", "high", {"end": say.day(end), "amount": money(abs(pnl)), "share": of(pnl / cost * 100)}, {"way": _way(pnl)}, [Row("Cost", money(cost)), Row("Value", money(cost + pnl)), *(rows or [])], "open")


def day(r: Reading, mine: float | None, nifty: float | None, on: str | None, cfg: dict[str, float], undated: float = 0, rows: list[Row] | None = None) -> None:
    """`undated` is the share of the holdings' value whose last price has no day, in %."""
    r.asked.append("day against the Nifty")
    if mine is None or nifty is None or on is None:
        return r.gaps.append(Gap("PF_TODAY_001", "day against the Nifty", "a change is missing on one side"))
    if undated > 50:
        return _add(r, "PF_TODAY_001", "DATES_DIFFER", "day", "low", {"day": say.day(on)}, {}, [Row("Value without a dated price", of(undated))], "day")
    gap = mine - nifty
    cls = "SAME" if abs(gap) < cfg["pf_today_same"] else "AHEAD" if gap > 0 else "BEHIND"
    values = {"day": say.day(on), "mine": moved(mine), "nifty": moved(nifty)} | ({} if cls == "SAME" else {"gap": f"{abs(gap):.2f}"})
    more = [Row("Value without a dated price", of(undated), "may be of another day")] if undated > 0.05 else []
    _add(r, "PF_TODAY_001", cls, "day", "medium", values, {}, [Row("Holdings", moved(mine)), Row("Nifty", moved(nifty)), *more, *(rows or [])], "day")


def days(r: Reading, summary: dict, scored: int) -> None:
    if scored > 1:
        rows = [Row(name, moved(v), "over all these days") for name, v in (("Holdings", summary["portfolio_return_pct"]), ("Nifty", summary["nifty_return_pct"])) if v is not None]
        _add(r, "PF_TODAY_001", "PERIOD", "day", "medium", {"won": str(summary["days_beating_nifty"]), "days": str(scored)}, {}, rows, "period")


def index(r: Reading, d: dict, first: str, cfg: dict[str, float]) -> None:
    r.asked.append("return against the index")
    mine, every = d["portfolio_xirr"], d["benchmarks"]
    if mine is None:
        return r.gaps.append(Gap("PF_BENCHMARK_001", "return against the index", "the trades give no yearly return"))
    fair = [b for b in every if b["xirr"] is not None and b["from"] <= first]
    rows = [Row(b["name"], moved(b["xirr"]) if b["xirr"] is not None else "no rate", f"prices from {say.day(b['from'])}") for b in every]
    for b in every[:1] + [b for b in every[1:] if b["from"] > first]:
        if b["from"] > first:
            _add(r, "PF_BENCHMARK_001", "NOT_COMPARABLE", "index", "medium", {"start": say.day(b["from"])}, {"index": b["name"]}, [Row("First trade", say.day(first))], b["name"])
        elif b["xirr"] is not None:
            gap = mine - b["xirr"]
            cls = "SAME" if abs(gap) < cfg["pf_index_same"] else "AHEAD" if gap > 0 else "BEHIND"
            _add(r, "PF_BENCHMARK_001", cls, "index", "high", {"mine": moved(mine), "theirs": moved(b["xirr"])} | ({} if cls == "SAME" else {"gap": f"{abs(gap):.2f}"}), {"index": b["name"]}, [Row("Trades", moved(mine)), *rows], b["name"])
    if len(fair) > 1:
        beaten, values = sum(mine > b["xirr"] for b in fair), {"count": str(len(fair))}
        cls = "MORE_THAN_ALL" if beaten == len(fair) else "LESS_THAN_ALL" if not beaten else "COUNT"
        _add(r, "PF_BENCHMARK_001", cls, "index", "medium", values | ({"beaten": str(beaten)} if cls == "COUNT" else {}), {}, rows, "count")


# ── Closed trades ─────────────────────────────────────────────────────────────

def payoff(r: Reading, n: int, rate: float, win: float, loss: float, cfg: dict[str, float], what: str = "trade") -> None:
    """`rate` in %, `win` and `loss` as average sizes without a sign."""
    if not n:
        return
    r.asked.append("win rate")
    values, words = {"count": str(n)}, {"what": what + ("" if n == 1 else "s")}
    if n < cfg["test_trades"]:
        return _add(r, "PF_PAYOFF_001", "TOO_FEW", "trades", "low", values, words)
    rows = [Row("Average gain", money(win))] * (win > 0) + [Row("Average loss", money(loss))] * (loss > 0)
    if win <= 0 or rate <= 0:
        return _add(r, "PF_PAYOFF_001", "NO_WINS", "trades", "high", values, words, rows)
    if loss <= 0:
        return _add(r, "PF_PAYOFF_001", "NO_LOSSES" if rate >= 100 else "ABOVE_BREAKEVEN", "trades", "high", values if rate >= 100 else values | {"rate": of(rate), "even": of(0)}, words, rows)
    even = loss / (win + loss) * 100
    rows = [Row("Trades in profit", of(rate)), Row("Needed to break even", of(even)), *rows, Row("Average gain against average loss", f"{win / loss:.2f} times")]
    _add(r, "PF_PAYOFF_001", "ABOVE_BREAKEVEN" if rate >= even else "BELOW_BREAKEVEN", "trades", "high", values | {"rate": of(rate), "even": of(even)}, words, rows)


def fall(r: Reading, size: float | None, peak: str | None, low: str | None, limit: float | None, why: str = "", mix: bool = False, rows: list[Row] | None = None) -> None:
    r.asked.append("largest fall")
    if size is None:
        return r.gaps.append(Gap("PF_DRAWDOWN_001", "largest fall", why or "there are too few days"))
    if not peak or not low:
        return None  # the value never fell
    if limit is None:  # one stock: the limit is for all holdings together
        return _add(r, "PF_DRAWDOWN_001", "PLAIN", "falls", "medium", {"fall": of(size), "peak": say.day(peak), "low": say.day(low)}, {}, [Row("Fall", of(size))])
    over = size > limit
    cls = ("MIX_ABOVE" if over else "MIX_WITHIN") if mix else "ABOVE_TOLERANCE" if over else "WITHIN_TOLERANCE"
    _add(r, "PF_DRAWDOWN_001", cls, "falls", "high" if over else "medium", {"fall": of(size), "peak": say.day(peak), "low": say.day(low), "limit": of(limit)}, {}, [Row("Fall", of(size)), Row("Limit for falls", of(limit)), *(rows or [])])


def charges(r: Reading, gross: float, parts: dict, traded: float, range_: str) -> None:
    if traded <= 0 or not parts.get("total"):
        return
    r.asked.append("charges")
    names = {"brokerage": "Brokerage", "stt": "Securities transaction tax", "transaction": "Exchange charges", "sebi": "SEBI fee", "stamp": "Stamp duty", "gst": "GST", "dp": "Depository charges"}
    rows = [Row(names[k], money(v), of(v / parts["total"] * 100) + " of all charges") for k, v in sorted(((k, parts[k]) for k in names), key=lambda x: -x[1]) if v > 0]
    turn = of(parts["total"] / traded * 100, 2)
    if gross <= 0:
        return _add(r, "PF_CHARGES_001", "NOT_MEANINGFUL", "charges", "medium", {"range": range_, "turn": turn}, {}, rows)
    _add(r, "PF_CHARGES_001", "SHARE", "charges", "medium", {"share": of(parts["total"] / gross * 100), "turn": turn}, {}, [Row("Charges", money(parts["total"])), Row("Gross profit", money(gross)), *rows])


def exemption(r: Reading, d: dict) -> None:
    r.asked.append("exemption")
    free, left = d["ltcg_exemption"], max(0.0, d["net_ltcg"] - d["short_term_loss_set_off"])
    rows = [Row("Long-term, net", money(d["net_ltcg"])), Row("Short-term, net", money(d["net_stcg"]), "intraday sales included"), Row("Short-term loss set off", money(d["short_term_loss_set_off"])), Row("Exemption", money(free))]
    values = {"year": d["financial_year"]}
    if left <= 0:
        _add(r, "PF_TAX_001", "UNUSED", "exemption", "medium", values, {}, rows)
    elif left >= free:
        _add(r, "PF_TAX_001", "ALL", "exemption", "high", values, {}, rows)
    else:
        _add(r, "PF_TAX_001", "SOME", "exemption", "medium", values | {"share": of(left / free * 100)}, {}, rows)
    if waiting := d.get("pending_cost"):
        _add(r, "PF_TAX_001", "PENDING", "exemption", "medium", {"count": count(len(waiting), "sale")}, {}, [Row("Stocks", ", ".join(sorted({p["symbol"] for p in waiting})[:8]))], "pending")


def period_name(label: str) -> str:
    """"<7 Days" -> "under 7 days"."""
    return label.lower().replace("<", "under ").replace(">", "over ").replace("-", "–")


def bucket(r: Reading, kind: str, rows: list[dict], cfg: dict[str, float], largest: dict[str, float] | None = None) -> None:
    """`largest` is the largest single gain in each group."""
    live = [b for b in rows if b["trade_count"]]
    if len(live) < 2:
        return
    r.asked.append(GROUPS[kind])
    name = period_name if kind == "PERIOD" else str
    shown = [Row(name(b["label"])[:1].upper() + name(b["label"])[1:], money(b["profit"]), count(b["trade_count"], "trade")) for b in sorted(live, key=lambda b: -b["profit"])[:6]]
    best = max(live, key=lambda b: b["profit"])
    if best["profit"] <= 0:
        return _add(r, "PF_BUCKET_001", "NONE", "groups", "medium", {}, {"groups": GROUPS[kind][4:]}, shown, kind)
    if best["trade_count"] < cfg["test_trades"]:
        return _add(r, "PF_BUCKET_001", "TOO_FEW", "groups", "low", {"name": name(best["label"]), "count": count(best["trade_count"], "trade")}, {"groups": GROUPS[kind]}, shown, kind)
    if top := (largest or {}).get(best["label"]):
        shown.append(Row("Largest single gain in it", of(top / best["profit"] * 100), "of the total"))
    _add(r, "PF_BUCKET_001", kind, "groups", "medium", {"name": name(best["label"]), "share": of(best["profit"] / sum(b["profit"] for b in live if b["profit"] > 0) * 100), "count": str(best["trade_count"])}, {}, shown, kind)


# ── Review, foreign assets, projection, positions ─────────────────────────────

def moves_together(r: Reading, pairs: list[tuple[str, str, float | None]], values: dict[str, float], equity: float, cfg: dict) -> None:
    """`pairs` are (stock, stock, correlation or None under 60 common days)."""
    if not pairs:
        return
    r.asked.append("stocks that move together")
    known = [p for p in pairs if p[2] is not None]
    if not known:
        return r.gaps.append(Gap("PF_CORRELATION_001", "stocks that move together", "no two stocks have 60 days in common"))
    close = sorted((p for p in known if p[2] > cfg["max_correlation"]), key=lambda p: -p[2])
    rows = [Row(f"{a} and {b}", f"{c:.2f}") for a, b, c in close[:8]] + [Row("Pairs compared", str(len(known)), f"{len(pairs) - len(known)} more have under 60 common days" if len(known) < len(pairs) else "")]
    if not close:
        return _add(r, "PF_CORRELATION_001", "NONE", "together", "low", {}, {}, rows)
    weight = sum(values[s] for s in {s for a, b, _ in close for s in (a, b)}) / equity * 100
    _add(r, "PF_CORRELATION_001", "PAIRS", "together", "medium", {"pairs": count(len(close), "pair"), "weight": of(weight)}, {}, rows)


def reviewed(r: Reading, rows: list[dict], cfg: dict) -> None:
    """`rows` are the holdings of the review page; a stock in two accounts counts once."""
    stocks = {h["stock_id"]: h for h in rows if h.get("stock_id") and h["asset_class"] == "EQUITY"}
    if not stocks:
        return
    r.asked.append("stocks reviewed")
    some = list(stocks.values())
    groups = [("above the limit for one stock", [h for h in some if h.get("stock_pct_of_equity", 0) > cfg["max_stock_pct"]]), ("slow to exit", [h for h in some if any("slow to exit" in n for n in h.get("notes") or [])]),
              ("without a score", [h for h in some if h.get("framework") is None])]
    found = [(what, hs) for what, hs in groups if hs]
    if not found:
        return _add(r, "PF_REVIEW_COUNTS_001", "NONE", "review", "medium", {"all": str(len(some))})
    names = say.listed([f"{len(hs)} {'is' if len(hs) == 1 else 'are'} {what}" for what, hs in found])
    _add(r, "PF_REVIEW_COUNTS_001", "SOME", "review", "high", {"all": str(len(some)), "names": names}, {}, [Row(what[:1].upper() + what[1:], str(len(hs)), ", ".join(h["symbol"] for h in hs[:8])) for what, hs in found])


def foreign(r: Reading, d: dict) -> None:
    lines, total = d["holdings"], sum(h["value"] for h in d["holdings"])
    if not lines or total <= 0:
        return
    r.asked.append("shares and crypto")
    crypto = d["totals"]["CRYPTO"]["value"]
    rows = [Row("Foreign shares", money(total - crypto)), Row("Crypto", money(crypto))]
    if crypto <= 0 or crypto >= total:
        _add(r, "PF_GLOBAL_001", "ONLY_CRYPTO" if crypto > 0 else "ONLY_SHARES", "split", "medium", {}, {}, rows)
    else:
        _add(r, "PF_GLOBAL_001", "SPLIT", "split", "high", {"share": of(crypto / total * 100)}, {}, rows)
    if typed := [h for h in lines if h["as_entered"]]:
        _add(r, "PF_GLOBAL_001", "TYPED", "split", "medium", {"typed": str(len(typed)), "lines": str(len(lines))}, {}, [Row(h["name"], money(h["value"])) for h in typed[:6]], "typed")


def projection(r: Reading, start: float, rate: float, years: int, monthly: float, lumps: list[tuple[int, float]], assumed: bool) -> None:
    """The page's own arithmetic. `lumps` are (month it is added, amount)."""
    months, step = years * 12, (1 + rate / 100) ** (1 / 12) - 1
    paid_monthly = monthly * (((1 + step) ** months - 1) / step) * (1 + step) if step > 0 else monthly * months
    end = start * (1 + step) ** months + paid_monthly + sum(a * (1 + step) ** (months - m) for m, a in lumps if m <= months)
    put = start + monthly * months + sum(a for _, a in lumps)
    if put <= 0 or end <= 0:
        return
    r.asked.append("projection")
    rows = [Row("Years", str(years)), Row("Money put in", money(put)), Row("End figure", money(end))]
    if end >= put:
        _add(r, "PF_PROJECTION_001", "GROWTH", "growth", "high", {"rate": moved(rate), "share": of((end - put) / end * 100)}, {}, rows)
    else:
        _add(r, "PF_PROJECTION_001", "LOSS", "growth", "high", {"rate": moved(rate)}, {}, rows)
    if assumed:
        _add(r, "PF_PROJECTION_001", "RATE_ASSUMED", "growth", "medium", {}, {}, [Row("Rate used", moved(rate))], "rate")


def positions(r: Reading, quantities: list[float], at: str | None, today: date) -> None:
    r.asked.append("positions")
    if not quantities or at is None:
        return _add(r, "PF_POSITIONS_001", "NONE", "positions", "medium")
    live = sum(q != 0 for q in quantities)
    old = date.fromisoformat(at[:10]) < today
    _add(r, "PF_POSITIONS_001", "OLD_SNAPSHOT" if old else "NOW", "positions", "high", {"open": str(live), "closed": str(len(quantities) - live), "time": say.moment(at)}, {}, [Row("Time of the import", say.moment(at))])
