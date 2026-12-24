"""Rules for the F&O pages: what option prices allow for, volatility, straddles, lists, payoffs, tests and the person's own positions.
Volatility comes as a fraction (0.12 is 12%), as the pages hold it."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from math import sqrt

from app.fno.analysis import verdicts

from .. import render as say
from ..contract import Finding, Gap, Reading, Row
from ..registry import RULES

SAME = 0.005  # half a point of volatility
SPAN, MOVED_DAYS, FEW, FEW_CASES = 30, 20, verdicts.FEW, 10  # days of the standard volatility and of the actual one; expiries or trades; past cases of a signal
SPIKE, IVP = 1.5, (0.20, 0.80)
MOST_NAMES = 5
ACTIONS = ("Long build-up", "Short covering", "Short build-up", "Long unwinding")


def add(r: Reading, rule: str, cls: str, part: str, weight: str = "medium", values: dict | None = None, words: dict | None = None, rows: list[Row] | None = None, about: str = "") -> None:
    r.findings.append(Finding(rule, cls, part, weight, RULES[rule].grade, values or {}, words or {}, rows or [], about=about))


def iv(v: float) -> str:
    return say.pct(v)


def points(v: float) -> str:
    return f"{abs(v) * 100:.1f}"


def money(v: float) -> str:
    """Rupees, whole from 100 up. A loss has its minus before the sign."""
    text = say.grouped(abs(v), 0)
    return f"{'−' if v < 0 and text != '0' else ''}₹{text}"


def price(v: float) -> str:
    return say.grouped(v, 2)


def level(v: float, of: float | None = None) -> str:
    """A price that need not lie on a strike, as fine as the price `of` it belongs to needs."""
    return say.grouped(v, 0 if (of or v) >= 5000 else 1)


def some(names: list[str]) -> str:
    rest = len(names) - MOST_NAMES
    return say.listed([*names[:MOST_NAMES], f"{rest} more"] if rest > 0 else names)


# ── what option prices allow for ──

def expected_move(r: Reading, move: float | None, forward: float, atm_iv: float | None, expiry: str, weight: str = "high") -> None:
    r.asked.append("the expected move")
    if not move or not atm_iv:
        return r.gaps.append(Gap("DV_EXPECTED_MOVE_001", "expected move", "no option at the money has a usable price"))
    add(r, "DV_EXPECTED_MOVE_001", "VALUE", "move", weight, {"move": level(move, forward), "expiry": say.short_day(expiry), "low": level(forward - move, forward), "high": level(forward + move, forward)}, {},
        [Row("Forward price", price(forward)), Row("Volatility at the money", iv(atm_iv)), Row("Size of the move", say.pct(move / forward), "of the forward price")])


def standing(r: Reading, s: dict | None, weight: str = "high") -> None:
    """`s` is history.standing()."""
    r.asked.append("volatility against its past")
    if not s:
        return r.gaps.append(Gap("DV_IV_STANDING_001", "volatility against its past", "fewer than 60 closes are stored"))
    rows = [Row("30-day volatility", iv(s["iv"]), f"close of {say.short_day(s['day'])}"), Row("Percentile", f"{s['percentile'] * 100:.0f}", f"{s['days']} closes"),
            Row("Lowest and highest", f"{iv(s['low'])} and {iv(s['high'])}")]
    if s["rank"] is not None:
        rows.append(Row("Rank between the two", f"{s['rank'] * 100:.0f}", "of 100"))
    add(r, "DV_IV_STANDING_001", s["place"], "volatility", weight, {"span": str(SPAN), "iv": iv(s["iv"]), "percentile": say.pct(s["percentile"], 0), "days": str(s["days"])}, {}, rows)


def gap(r: Reading, s: dict | None) -> None:
    r.asked.append("implied against actual volatility")
    if not s or s["rv"] is None:
        return r.gaps.append(Gap("DV_IV_GAP_001", "implied against actual volatility", "one of the two is not known"))
    d = s["iv"] - s["rv"]
    cls = "ABOUT_THE_SAME" if abs(d) < SAME else "IV_ABOVE" if d > 0 else "IV_BELOW"
    values = {"iv": iv(s["iv"]), "actual": iv(s["rv"]), "n": str(MOVED_DAYS)} | ({} if cls == "ABOUT_THE_SAME" else {"gap": points(d)})
    add(r, "DV_IV_GAP_001", cls, "volatility", "medium", values, {}, [Row("Implied, 30 days", iv(s["iv"])), Row("Actual, last 20 days", iv(s["rv"])), Row("Difference", say.signed(d * 100, 1), "points")])


def iv_range(r: Reading, days: list[tuple[str, float]]) -> None:
    """At-the-money volatility of the nearest expiry on each day shown."""
    r.asked.append("volatility over the days shown")
    if not days:
        return r.gaps.append(Gap("DV_IV_STANDING_001", "volatility over the days shown", "none is stored for them"))
    if len(days) == 1:
        return add(r, "DV_IV_STANDING_001", "RANGE_ONE", "volatility", "high", {"last": iv(days[0][1])}, {}, [Row(say.short_day(days[0][0]), iv(days[0][1]))])
    low, high = min(days, key=lambda d: d[1]), max(days, key=lambda d: d[1])
    add(r, "DV_IV_STANDING_001", "RANGE", "volatility", "high", {"first": iv(days[0][1]), "last": iv(days[-1][1]), "low": iv(low[1]), "high": iv(high[1])}, {},
        [Row("First day", iv(days[0][1]), say.short_day(days[0][0])), Row("Last day", iv(days[-1][1]), say.short_day(days[-1][0])), Row("Lowest", iv(low[1]), say.short_day(low[0])), Row("Highest", iv(high[1]), say.short_day(high[0]))], "range")


def term(r: Reading, expiries: list[tuple[str, int, float]]) -> None:
    """`expiries`: expiry, days to it, at-the-money volatility."""
    r.asked.append("volatility by expiry")
    usable = [e for e in expiries if e[1] > 2]
    if len(usable) < 2:
        return r.gaps.append(Gap("DV_TERM_SKEW_001", "near against far volatility", "fewer than two expiries more than two days away have a price", False))
    near = usable[0]
    far = min(usable[1:], key=lambda e: abs(e[1] - SPAN))
    d = near[2] - far[2]
    add(r, "DV_TERM_SKEW_001", "FLAT" if abs(d) < SAME else "NEAR_HIGHER" if d > 0 else "FAR_HIGHER", "shape", "medium", {"near_iv": iv(near[2]), "far_iv": iv(far[2]), "near": say.short_day(near[0]), "far": say.short_day(far[0])}, {},
        [Row(say.short_day(e), iv(v), f"{n} days") for e, n, v in expiries], "term")


def skew(r: Reading, options: list[tuple[str, float, float, float]]) -> None:
    """`options`: right, strike, delta and volatility of each priced option. The two nearest a delta of 0.25 are compared."""
    r.asked.append("PE against CE volatility")
    best = {}
    for right in ("CE", "PE"):
        near = [(abs(abs(d) - 0.25), k, v, d) for side, k, d, v in options if side == right and 0.15 <= abs(d) <= 0.35]
        if not near:
            return r.gaps.append(Gap("DV_TERM_SKEW_001", "PE against CE volatility", "one side has no priced option far enough from the price", False))
        best[right] = min(near)
    (_, ce, ce_iv, ce_d), (_, pe, pe_iv, pe_d) = best["CE"], best["PE"]
    d = pe_iv - ce_iv
    values = {"pe": say.strike(pe), "ce": say.strike(ce)} | ({} if abs(d) < SAME else {"gap": points(d)})
    add(r, "DV_TERM_SKEW_001", "EVEN" if abs(d) < SAME else "PE_HIGHER" if d > 0 else "CE_HIGHER", "shape", "medium", values, {},
        [Row(f"{say.strike(pe)} PE", iv(pe_iv), f"delta {abs(pe_d):.2f}"), Row(f"{say.strike(ce)} CE", iv(ce_iv), f"delta {ce_d:.2f}")], "skew")


def straddle_record(r: Reading, scorecard: list[dict]) -> None:
    if not scorecard:
        return
    won, diffs = sum(x["move"] > x["cost"] for x in scorecard), [x["move"] - x["cost"] for x in scorecard]
    add(r, "DV_STRADDLE_RECORD_001", "TOO_FEW" if len(scorecard) < FEW else "COUNT", "record", "medium", {"wins": str(won), "expiries": str(len(scorecard))}, {},
        [Row("Move larger than the cost", str(won), f"of {len(scorecard)}"), Row("Average of move less cost", say.signed(sum(diffs) / len(diffs), 1), "points, before charges")])


@dataclass(frozen=True)
class Watched:
    """A set of options over the period shown, per share."""
    name: str
    now: float
    before: float | None
    average: float | None
    high: float
    low: float
    strikes: tuple[float, float] | None = None  # of a straddle that follows the price, at both ends


def straddle_price(r: Reading, x: Watched, weight: str = "medium") -> None:
    change = None if x.before is None else x.now - x.before
    cls = "NO_CLOSE" if change is None else "SAME" if not round(change, 2) else "ROSE" if change > 0 else "FELL"
    rows = [Row("Now", price(x.now)), *([Row("Close before", price(x.before))] if x.before is not None else []), *([Row("Average price of the day", price(x.average))] if x.average is not None else []),
            Row("Lowest and highest of the period", f"{price(x.low)} and {price(x.high)}")]
    add(r, "DV_STRADDLE_PRICE_001", cls, "sets", weight, {"name": x.name, "price": price(x.now)} | ({"change": price(abs(change))} if cls in ("ROSE", "FELL") else {}), {}, rows, x.name)
    if x.strikes and x.strikes[0] != x.strikes[1]:
        add(r, "DV_STRADDLE_PRICE_001", "MOVED_STRIKE", "conflicts", "medium", {"a": say.strike(x.strikes[0]), "b": say.strike(x.strikes[1])}, {}, [Row("Strike at the start", say.strike(x.strikes[0])), Row("Strike at the end", say.strike(x.strikes[1]))], f"{x.name} strike")


def charts(r: Reading, lines: list[tuple[str, str, str, str, str]]) -> None:
    """One line per chart: name, first and last value as text, and their times."""
    for name, first, last, a, b in lines:
        rows = [Row(say.moment(a), first), Row(say.moment(b), last)] if a != b else [Row(say.moment(b), last)]
        add(r, "DV_LIVE_CHARTS_001", "LAST" if a == b else "SAME" if first == last else "MOVED", "charts", "medium", {"name": name, "last": last} | ({"first": first} if a != b and first != last else {}), {}, rows, name)


@dataclass(frozen=True)
class Quotes:
    """The options within five strikes of the price."""
    live: bool
    source: str
    at: str
    old: int = 0
    unusable: int = 0  # no bid and ask, or too far apart
    poor: int = 0  # either of the two
    all: int = 0
    widest: float | None = None


def quality(r: Reading, q: Quotes, cfg: dict[str, float]) -> None:
    if not q.live:
        return add(r, "DV_CHAIN_QUALITY_001", "CLOSING_PRICES", "data", "medium", {"day": say.day(q.at[:10])}, {}, [Row("Source", q.source), Row("Close of", say.day(q.at[:10]))])
    if not q.all:
        return
    thin = q.poor * 100 >= cfg["dv_thin_pct"] * q.all
    rows = [Row("Options near the price", str(q.all), "five strikes each side"), Row("Old last trade", str(q.old)), Row("No usable bid and ask", str(q.unusable)), *([Row("Widest gap between bid and ask", say.pct(q.widest), "of the price")] if q.widest is not None else [])]
    add(r, "DV_CHAIN_QUALITY_001", "THIN" if thin else "GOOD", "data", "high" if thin else "low", {"source": q.source, "time": say.moment(q.at)} | ({"poor": str(q.poor), "all": str(q.all)} if thin else {}), {}, rows)


# ── lists ──

def moves(r: Reading, changes: list[float | None], part: str = "list", rows: list[Row] | None = None) -> None:
    """Change of every name shown since the close before; None where there is no price."""
    if not changes:
        return add(r, "DV_LIST_COUNTS_001", "NONE", part, "high")
    known = [c for c in changes if c is not None]
    if len(known) < len(changes):
        r.gaps.append(Gap("DV_LIST_COUNTS_001", "change of every name", f"{len(changes) - len(known)} {'has' if len(changes) - len(known) == 1 else 'have'} no price for both days", False))
    if known:
        up, down = sum(c > 0 for c in known), sum(c < 0 for c in known)
        add(r, "DV_LIST_COUNTS_001", "MOVES", part, "high", {"up": str(up), "down": str(down), "shown": str(len(known))}, {}, [Row("Up", str(up)), Row("Down", str(down)), Row("Unchanged", str(len(known) - up - down)), *(rows or [])], "moves")


def screen(r: Reading, rows: list[dict]) -> None:
    """Rows of the screener that pass the page's filters."""
    moves(r, [x["future_change"] for x in rows])
    if not rows:
        return
    traded = [x["volume_ratio"] for x in rows if x["sector"] != "Index" and x["volume_ratio"] is not None]
    if traded:
        n = sum(v >= SPIKE for v in traded)
        add(r, "DV_LIST_COUNTS_001", "VOLUME", "list", "medium", {"spikes": str(n), "shown": str(len(traded)), "times": f"{SPIKE}"}, {}, [Row("At least 1.5 times", str(n), f"of {len(traded)} shares with a usual volume")], "volume")
    ranked = [x["ivp"] for x in rows if x["ivp"] is not None]
    if ranked:
        low, high = sum(v <= IVP[0] for v in ranked), sum(v >= IVP[1] for v in ranked)
        add(r, "DV_LIST_COUNTS_001", "IVP", "volatility", "medium", {"low": f"{IVP[0] * 100:.0f}", "high": f"{IVP[1] * 100:.0f}", "low_n": str(low), "high_n": str(high)}, {},
            [Row("20 or less", str(low)), Row("Between", str(len(ranked) - low - high)), Row("80 or more", str(high)), Row("Without a figure", str(len(rows) - len(ranked)))], "ivp")
    acted = Counter(x["oi_action"] for x in rows if x["oi_action"])
    a, b, c, d = (acted.get(k, 0) for k in ACTIONS)
    if a + b + c + d:
        add(r, "DV_LIST_COUNTS_001", "PRICE_OI", "interest", "medium", {"count": str(a + b + c + d), "a": str(a), "b": str(b), "c": str(c), "d": str(d)}, {}, [Row(k, str(acted.get(k, 0)), "the page’s name for it") for k in ACTIONS], "oi")


def signals(r: Reading, rows: list[dict]) -> None:
    """Rows of the technical signals that pass the page's filters."""
    if not rows:
        return add(r, "DV_LIST_COUNTS_001", "NO_SIGNALS", "list", "high")
    averages, up = sum(x["kind"] == "ma" for x in rows), sum(x["kind"] == "candle" and x["side"] > 0 for x in rows)
    by_name = Counter(f"{x['name']} average" if x["kind"] == "ma" else x["name"] for x in rows).most_common(8)
    unfinished = sum(bool(x["so_far"]) for x in rows)
    add(r, "DV_LIST_COUNTS_001", "SIGNALS", "list", "high", {"count": say.grouped(len(rows)), "names": str(len({x["symbol"] for x in rows})), "averages": say.grouped(averages), "up": say.grouped(up), "down": say.grouped(len(rows) - averages - up)}, {},
        [*(Row(n, say.grouped(c)) for n, c in by_name), *([Row("In a week or month that is not over", say.grouped(unfinished))] if unfinished else [])])


def signal_record(r: Reading, symbol: str, name: str, unit: str, x: dict, cfg: dict[str, float]) -> None:
    """`x` is signals.record(): what the price did after earlier cases."""
    r.asked.append("the signal that is open")
    rose, usual, times = x["rose"], x["usual"], x["times"]
    values = {"signal": name, "symbol": symbol, "times": str(times)}
    if rose is None or usual is None or times < FEW_CASES:
        return add(r, "DV_SIGNAL_RECORD_001", "TOO_FEW", "record", "medium", values, {}, [Row("Past cases", str(times))])
    error = sqrt(usual * (1 - usual) / times)
    cls = "ABOUT_USUAL" if abs(rose - usual) < cfg["ew_errors"] * error else "ABOVE_USUAL" if rose > usual else "BELOW_USUAL"
    add(r, "DV_SIGNAL_RECORD_001", cls, "record", "medium", values | {"rose": say.pct(rose, 0), "usual": say.pct(usual, 0), "after": f"{x['after']} {unit}"}, {},
        [Row("Higher afterwards", say.pct(rose, 0), f"of {times} cases"), Row("After any candle", say.pct(usual, 0)), Row("What chance alone can give", f"{say.pct(max(usual - 2 * error, 0), 0)} to {say.pct(min(usual + 2 * error, 1), 0)}")])


def one_name(r: Reading, row: dict | None, at: str | None = None) -> None:
    """The screener's figures of the one name on Stock data. They can be of an earlier day than the price above them, so each
    sentence names its day. `at` is the time of live prices, or None when the last close is shown."""
    if not row:
        return r.gaps.append(Gap("DV_LIST_COUNTS_001", "futures open interest and volume", "the name has no monthly future in the screener"))
    when = lambda live: f"up to {say.moment(live)}" if live else f"on {say.short_day(row['day'])}"  # noqa: E731
    if row["volume_ratio"] is not None and row["sector"] != "Index":
        add(r, "DV_LIST_COUNTS_001", "ONE_VOLUME", "interest", "medium", {"ratio": f"{row['volume_ratio']:.1f}", "when": when(at)}, {}, [Row("Shares traded against the 200-day average", f"{row['volume_ratio']:.2f}×")], "volume")
    if row["oi_change"] is not None and row["future_change"] is not None:
        add(r, "DV_LIST_COUNTS_001", "ONE_OI", "interest", "high" if row["oi_action"] else "low", {"change": say.signed_pct(row["oi_change"]), "price": say.signed_pct(row["future_change"], 2), "when": when(at if row["oi_live"] else None)}, {},
            [Row("Open interest", say.signed_pct(row["oi_change"])), Row("Future", say.signed_pct(row["future_change"], 2)), Row("The page’s name for it", row["oi_action"] or "none, one of the two is too small")], "oi")


# ── payoffs and tests ──

def payoff(r: Reading, p: object, spot: float) -> None:
    """`p` is a PayoffResult. Losses are minus there."""
    when, evens = say.short_day(p.horizon.isoformat()), p.breakevens
    cls = ("LIMITED" if p.max_profit is not None else "OPEN_PROFIT") if p.max_loss is not None else "OPEN_LOSS" if p.max_profit is not None else "OPEN_BOTH"
    values = {"when": when} | ({"loss": money(max(-p.max_loss, 0))} if p.max_loss is not None else {}) | ({"profit": money(max(p.max_profit, 0))} if p.max_profit is not None else {})
    rows = [Row("You pay" if p.net_premium >= 0 else "You receive", money(abs(p.net_premium)), "premium, before charges"), Row("Most it can make", "no limit" if p.max_profit is None else money(p.max_profit)), Row("Most it can lose", "no limit" if p.max_loss is None else money(abs(p.max_loss)))]
    add(r, "DV_STRATEGY_001", cls, "limits_of", "high", values, {}, rows)
    away = lambda b: say.signed_pct(b / spot - 1)  # noqa: E731
    given = [Row(level(b, spot), away(b), "from the price now") for b in evens]
    if len(evens) == 1:
        add(r, "DV_STRATEGY_001", "ONE_EVEN", "evens", "medium", {"even": level(evens[0], spot), "away": away(evens[0])}, {}, given, "evens")
    elif evens:
        add(r, "DV_STRATEGY_001", "EVENS", "evens", "medium", {"evens": say.listed([level(b, spot) for b in evens])}, {}, given, "evens")
    else:
        add(r, "DV_STRATEGY_001", "NEVER_EVEN", "evens", "medium", {"when": when}, {}, [Row("Price now", price(spot))], "evens")


def chance(r: Reading, p: object, spot: float) -> None:
    if p.prob_profit is not None:
        add(r, "DV_STRATEGY_001", "CHANCE", "chance", "medium", {"when": say.short_day(p.horizon.isoformat()), "chance": say.pct(p.prob_profit, 0)}, {}, [Row("Chance by the model", say.pct(p.prob_profit, 0)), Row("One standard deviation of the price by then", level(p.sd, spot), "points")], "chance")


def found(r: Reading, passed: list[dict], everyone: int) -> None:
    """Sets the wizard found, and those left by the page's limits."""
    if not everyone:
        return add(r, "DV_STRATEGY_001", "NONE_FOUND", "found", "high")
    open_, names = sum(t["loss"] is None for t in passed), Counter(t["name"] for t in passed).most_common(6)
    add(r, "DV_STRATEGY_001", "FOUND", "found", "high", {"count": say.grouped(len(passed)), "all": say.grouped(everyone)}, {}, [Row(n, say.grouped(c)) for n, c in names] or [Row("Found", say.grouped(everyone))], "found")
    if open_:
        add(r, "DV_STRATEGY_001", "FOUND_OPEN", "found", "high", {"open": say.grouped(open_)}, {}, [Row("No limit on the loss", say.grouped(open_), f"of {say.grouped(len(passed))}")], "open")


def big_move(r: Reading, s: dict, names: dict[str, str]) -> None:
    """`s` is what the Big moves page shows; `names` its six checks."""
    up, down = (s["checks"][side] for side in ("long", "short"))
    rows = [Row(names[k], " and ".join(w for w, on in (("rise", up[k]), ("fall", down[k])) if on) or "not met") for k in names]
    clock = say.clock(str(s["closed"]))
    add(r, "DV_BIGMOVE_001", "CHECKS", "checks", "high", {"up": str(sum(up.values())), "down": str(sum(down.values())), "all": str(len(names)), "time": f"{clock} on {say.short_day(str(s['closed']))}"}, {}, rows)
    if s["fresh"]:
        f = s["fresh"][0]
        add(r, "DV_BIGMOVE_001", "SIGNAL_UP" if f["side"] > 0 else "SIGNAL_DOWN", "checks", "high", {"all": str(len(names)), "time": say.clock(str(f["at"]))}, {}, [Row("Close", price(f["price"])), Row("Stop by the rules", price(f["stop"]))], "fresh")


def big_move_test(r: Reading, study: dict | None, group: str) -> None:
    told = study and study["verdicts"].get(group)
    if not told:
        return r.gaps.append(Gap("DV_BIGMOVE_001", "result of the test", "the test of these rules has not been run"))
    parts = [study[p][group]["base"] for p in ("dev", "held")]
    as_text = (lambda v: f"{say.signed(v, 1)} points") if group == "NIFTY" else (lambda v: f"{say.signed(v, 3)}%")  # noqa: E731
    names = ("First nine months", "Held-back three")
    rows = [Row(n, as_text(t["mean"]), f"{say.grouped(t['n'])} signals; likely between {as_text(t['range'][0])} and {as_text(t['range'][1])}") for n, t in zip(names, parts)]
    add(r, "DV_BIGMOVE_001", told["average"], "test", "high", {"first": as_text(parts[0]["mean"]), "held": as_text(parts[1]["mean"])}, {}, [*rows, Row("The test’s own bar", {"PASSED": "passed"}.get(told["verdict"], "not passed"))], "test")


def backtest(r: Reading, s: dict | None, verdict: str, cfg: dict[str, float]) -> None:
    if verdict == "NONE" or not s:
        return add(r, "DV_BACKTEST_001", "NONE", "result", "high")
    values = {"trades": say.grouped(s["trades"]), "average": money(s["average"])}
    rows = [Row("Trades", say.grouped(s["trades"])), Row("Average", money(s["average"]), "after charges"), *([Row("Likely range", f"{money(s['range'][0])} to {money(s['range'][1])}", "95%")] if s["range"] else []), Row("Total", money(s["total"]), f"charges {money(s['charges'])}")]
    values |= {"few": str(FEW)} if verdict == "TOO_FEW" else {"low": money(s["range"][0]), "high": money(s["range"][1])}
    add(r, "DV_BACKTEST_001", verdict, "result", "high", values, {}, rows)
    add(r, "DV_BACKTEST_001", "WINNERS", "trades", "medium", {"won": say.pct(s["win_rate"], 0), "worst": money(abs(min(s["worst"], 0)))}, {}, [Row("Worst trade", money(s["worst"])), Row("Best trade", money(s["best"])), Row("Deepest fall of the total", money(s["drawdown"]))], "winners")
    if s["total"] > 0 and s["best"] * 100 >= cfg["bt_best_pct"] * s["total"] and s["trades"] > 1:
        add(r, "DV_BACKTEST_001", "ONE_TRADE", "conflicts", "high", {"best": money(s["best"]), "share": say.pct(s["best"] / s["total"], 0), "total": money(s["total"])}, {}, [Row("Best trade", money(s["best"])), Row("Total", money(s["total"]))], "best")


# ── events ──

@dataclass(frozen=True)
class Event:
    day: str
    name: str
    note: str = ""


def before_expiry(r: Reading, high: list[Event], own: list[Event], shut: list[Event], symbol: str, expiry: str) -> None:
    """Events from today up to the expiry: high-impact releases, the name's own, and days the market is shut."""
    values = {"expiry": say.short_day(expiry)}
    rows = [Row(e.name, say.short_day(e.day), e.note) for e in high[:6]]
    if not high:
        add(r, "CA_EVENTS_001", "NOT_BEFORE", "events", "low", values, {}, [Row("Expiry", say.short_day(expiry))])
    else:
        values |= {"event": high[0].name, "date": say.short_day(high[0].day)}
        add(r, "CA_EVENTS_001", "BEFORE" if len(high) > 1 else "BEFORE_ONE", "events", "medium", values | ({"count": str(len(high))} if len(high) > 1 else {}), {}, rows)
    for e in own[:2]:
        add(r, "CA_EVENTS_001", "OWN", "events", "high", {"symbol": symbol, "kind": e.name, "date": say.short_day(e.day), "expiry": say.short_day(expiry)}, {}, [Row(e.name, say.short_day(e.day), e.note)], f"own {e.day} {e.name}")
    if shut:
        add(r, "CA_EVENTS_001", "SHUT", "events", "medium", {"date": say.short_day(shut[0].day), "name": shut[0].name, "expiry": say.short_day(expiry)}, {}, [Row(e.name, say.short_day(e.day)) for e in shut], "shut")


# ── the person's own ──

@dataclass(frozen=True)
class Held:
    """One name's open contracts and their payoff at the first expiry; `payoff` is a PayoffResult, or None without prices."""
    symbol: str
    spot: float | None
    payoff: object | None
    delivery: str | None = None  # the expiry on which contracts of a share settle in shares


def book(r: Reading, open_: int, names: int, unbooked: float | None, booked: float, theta: float | None, what: str = "contracts") -> None:
    rows = [Row("Open contracts", str(open_)), Row("Unbooked", "not known" if unbooked is None else money(unbooked)), Row("Booked", money(booked))]
    if not open_:
        return add(r, "DK_POSITIONS_001", "CLOSED", "book", "high", {"booked": money(booked)}, {}, rows)
    values = {"count": str(open_), "names": str(names)}
    if unbooked is None:
        r.gaps.append(Gap("DK_POSITIONS_001", "profit or loss together", "at least one contract has no price"))
        add(r, "DK_POSITIONS_001", "BOOK_NO_TOTAL", "book", "high", values, {}, rows)
    else:
        add(r, "DK_POSITIONS_001", "BOOK", "book", "high", values | {"unbooked": money(unbooked), "booked": money(booked)}, {}, rows)
    if theta is not None:
        add(r, "DK_POSITIONS_001", "TIME", "book", "medium", {"theta": money(theta)}, {}, [Row("Change with one day, prices the same", money(theta))], "time")


def held(r: Reading, x: Held, today: date) -> None:
    p = x.payoff
    if p is None or x.spot is None:
        return r.gaps.append(Gap("DK_POSITIONS_001", f"payoff of {x.symbol}", "at least one contract has no price"))
    n = (p.horizon - today).days
    days = "today" if n <= 0 else "tomorrow" if n == 1 else f"in {n} days"
    rows = [Row(level(b, x.spot), say.signed_pct(b / x.spot - 1), "from the price now") for b in p.breakevens]
    if p.breakevens:
        near = min(p.breakevens, key=lambda b: abs(b - x.spot))
        add(r, "DK_POSITIONS_001", "EVEN", "names", "medium", {"symbol": x.symbol, "even": level(near, x.spot), "away": say.pct(abs(near / x.spot - 1)), "days": days}, {}, rows, x.symbol)
    else:
        add(r, "DK_POSITIONS_001", "NO_EVEN", "names", "medium", {"symbol": x.symbol, "days": days}, {}, [Row("Price now", price(x.spot))], x.symbol)
    if p.max_loss is None:
        add(r, "DK_POSITIONS_001", "OPEN_LOSS", "names", "high", {"symbol": x.symbol}, {}, [Row("Most it can lose", "no limit")], f"{x.symbol} loss")
    else:
        add(r, "DK_POSITIONS_001", "LOSS", "names", "medium", {"symbol": x.symbol, "loss": money(abs(p.max_loss))}, {}, [Row("Most it can lose", money(abs(p.max_loss)))], f"{x.symbol} loss")
    if x.delivery:
        add(r, "DK_POSITIONS_001", "DELIVERY", "delivery", "high", {"symbol": x.symbol, "date": say.short_day(x.delivery)}, {}, [Row("Expiry", say.day(x.delivery))], f"{x.symbol} delivery")


def orders(r: Reading, rows: list[dict]) -> None:
    if not rows:
        return add(r, "DK_ORDERS_001", "NONE", "orders", "high")
    n = Counter(x["state"] for x in rows)
    waiting = n["open"] + n["waiting"]
    refused = [Row(x["symbol"], "rejected", x["message"] or "no reason given") for x in rows if x["state"] == "rejected"]
    add(r, "DK_ORDERS_001", "COUNTS", "orders", "high", {"all": str(len(rows)), "done": str(n["done"]), "open": str(waiting), "rejected": str(n["rejected"]), "cancelled": str(n["cancelled"])}, {},
        refused or [Row(k.capitalize(), str(c)) for k, c in n.most_common()])
    if partly := sum(0 < x["filled"] < x["quantity"] for x in rows if x["state"] in ("open", "waiting")):
        add(r, "DK_ORDERS_001", "PARTLY", "orders", "medium", {"count": str(partly)}, {}, [Row(x["symbol"], f"{x['filled']} of {x['quantity']}") for x in rows if 0 < x["filled"] < x["quantity"]], "partly")
