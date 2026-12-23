"""One line per F&O name for the screener, by monthly expiry. Pure calculation, no I/O.

The rules are the ones Sensibull states on its screener, read and tested against its 23 Dec 2026 figures:
- Implied volatility and max pain are those of the chosen monthly expiry. The percentile sets that volatility against the past
  year of the nearest expiry's.
- PCR adds up the two nearest monthly expiries and, for an index with weekly ones, the two nearest of any kind. Of the ways to read
  its "2 nearest monthly and weekly expiries", this is the one that gives its 0.87 for NIFTY.
- The change in open interest adds up the first three futures, so that positions moving to the next month cancel out.
- An open interest action needs the future to move 1% and the open interest of this month and the next to move 3%.
- Volume is against the average of the last 200 days.
- Liquid stocks are the 50 with the most money traded in the cash market on either of the last two days.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from ..marketdata.models import INDICES
from .history import YEAR, buildup, split_factors

MIN_HISTORY = 60
PCR_DAYS = 45  # how far ahead the expiries listed one by one reach
VOLUME_DAYS = 200
LIQUID = 50  # stocks counted as liquid on each of the last two days
MIN_MOVE, MIN_OI_MOVE = 0.01, 0.03  # smaller changes than these say nothing about what traders did
INTERNAL = ("ivs", "ois", "turnover")  # needed to work out a line, not shown


def pain(options: list[tuple[float, str, int]]) -> float | None:
    """The expiry price at which (strike, side, open interest) pay their holders the least, in one pass over the strikes."""
    held: dict[float, list[int]] = defaultdict(lambda: [0, 0])
    for strike, side, oi in options:
        held[strike][side == "PE"] += oi
    strikes = sorted(held)
    if not any(sum(v) for v in held.values()):
        return None
    ce = ce_value = 0.0  # of the strikes at or below the level
    pe, pe_value = sum(held[k][1] for k in strikes), sum(held[k][1] * k for k in strikes)  # of those above it
    best = None
    for k in strikes:
        ce, ce_value = ce + held[k][0], ce_value + held[k][0] * k
        pe, pe_value = pe - held[k][1], pe_value - held[k][1] * k
        cost = ce * k - ce_value + pe_value - pe * k
        if best is None or cost < best[0]:
            best = cost, k
    return best[1] if best else None


def nearest_ivs(by_expiry: list[tuple]) -> list[tuple[str, float]]:
    """(day, at-the-money volatility of the nearest expiry after it), oldest first."""
    out: dict[str, tuple[str, float]] = {}
    for day, expiry, _, _, iv, *_ in by_expiry:
        if expiry > day and iv and (day not in out or expiry < out[day][0]):
            out[day] = expiry, iv
    return [(d, iv) for d, (_, iv) in sorted(out.items())]


def percentile(iv: float | None, past: list[float]) -> float | None:
    return sum(v < iv for v in past) / len(past) if iv and len(past) >= MIN_HISTORY else None


def pcrs(by_expiry: list[tuple], day: str) -> tuple[float | None, list[tuple[str, float | None, bool]]]:
    """PE over CE open interest of the two nearest and the two nearest monthly expiries together, which for shares are the same.
    Then of each expiry of the coming weeks, and whether it is counted."""
    held = {x[1]: (x[6] or 0, x[7] or 0) for x in by_expiry if x[0] == day and x[1] > day}
    monthly = sorted({e[:7]: e for e in sorted(held)}.values())  # the last one of each month
    counted, until = {*monthly[:2], *sorted(held)[:2]}, (date.fromisoformat(day) + timedelta(days=PCR_DAYS)).isoformat()
    ce, pe = (sum(held[e][i] for e in counted) for i in (0, 1))
    return pe / ce if ce else None, [(e, p / c if c else None, e in counted) for e, (c, p) in sorted(held.items()) if e in counted or e <= until]


def usual_volume(volumes: dict[str, int], factors: dict[str, float], before: str) -> float | None:
    """Average daily shares over the last 200 days, on today's share count."""
    past = [n / factors.get(d, 1) for d, n in volumes.items() if d < before and n][-VOLUME_DAYS:]
    return sum(past) / len(past) if len(past) >= MIN_HISTORY else None


def oi_changes(now: dict[str, int], was: dict[str, int]) -> tuple[float | None, float | None]:
    """Change in open interest of the first three futures together, and of the first two. The same contracts are added up on
    both days: otherwise every month would seem to lose what its expired contract held."""
    def of(n: int) -> float | None:
        first = sorted(now)[:n]
        total, before = sum(now[e] for e in first), sum(was.get(e, 0) for e in first)
        return total / before - 1 if total and before else None
    return of(3), of(2)


def action(price_change: float | None, oi_change: float | None) -> str | None:
    """What traders seem to have done, if both changes are big enough to say so."""
    if price_change is None or oi_change is None or abs(price_change) < MIN_MOVE or abs(oi_change) < MIN_OI_MOVE:
        return None
    return buildup(price_change, oi_change)


def mark_liquid(rows: list[dict]) -> int:
    """Set `liquid` on every line, and give the number of stocks that are. Indices always are, and so is
    everything while no volumes are stored: the answer is then 0."""
    days = sorted({d for r in rows for d in r["turnover"]})[-2:]
    busiest = {s for d in days for _, s in sorted(((r["turnover"][d], r["symbol"]) for r in rows if r["turnover"].get(d)), reverse=True)[:LIQUID]}
    for r in rows:
        r["liquid"] = not busiest or r["symbol"] in busiest or r["symbol"] in INDICES
    return len(busiest)


def refreshed(row: dict, day: dict | None, month: dict | None, iv: float | None) -> dict:
    """The same line at live prices: `day` from KiteData.days and `month` from KiteData.month. PCR and max pain stay as at the
    close, because they would need every option of every name. `oi_live` says whether the open interest is Kite's running count or the
    exchange's final one, which can be far lower."""
    out, stored = dict(row), row["day"]
    today = day["day"] if day else month["at"].date().isoformat() if month else stored
    new = today > stored  # otherwise the stored close is already of this day
    if day:
        price, before = day["bar"][3], day["before"]
        out |= {"close": price, "change": price / before - 1 if before else None}
        if row["usual_volume"] and day["volume"]:
            out["volume_ratio"] = day["volume"] / row["usual_volume"]
        if row["turnover"] and day["volume"]:
            out["turnover"] = row["turnover"] | {today: price * day["volume"]}
    if month:
        oi_change = month["oi"] / row["future_oi"] - 1 if new and row["future_oi"] and month["oi"] else row["month_oi_change"]
        change = month["price"] / month["before"] - 1 if month["before"] else None
        out |= {"future": month["price"], "future_change": change, "month_oi_change": oi_change}
        three, two = oi_changes(month["ois"], row["ois"]) if new else (row["oi_change"], row["near_oi_change"])
        out |= {"oi_change": three, "near_oi_change": two, "oi_action": action(change, two), "oi_live": new}
    if iv:
        was = row["atm_iv"] if new else row["atm_iv"] - row["atm_iv_change"] if row["atm_iv"] and row["atm_iv_change"] is not None else None
        out |= {"atm_iv": iv, "atm_iv_change": iv - was if was else None, "ivp": percentile(iv, row["ivs"])}
    return out


def months(futures: dict[str, dict[str, dict]]) -> list[str]:
    """Months with futures still running, such as 2026-12."""
    return sorted({e[:7] for by_day in futures.values() for e in by_day[max(by_day)] if e > max(by_day)})


def rows(month: str, base: list[dict], daily: dict[str, list[tuple]], by_expiry: dict[str, list[tuple]], futures: dict[str, dict[str, dict]],
         contracts: dict[str, list[tuple]], volumes: dict[str, dict[str, int]]) -> list[dict]:
    """`base` is what history.screen gives. The rest are as stored. Names without a future in `month` are left out."""
    out = []
    for r in base:
        symbol = r["symbol"]
        days = futures.get(symbol, {})
        if not days:
            continue
        last = max(days)
        expiry = next((e for e in sorted(days[last]) if e[:7] == month and e > last), None)
        if not expiry:
            continue
        before = days.get(min(days), {}) if len(days) > 1 else {}
        price, oi = days[last][expiry]
        was_price, was_oi = before.get(expiry, (None, None))
        options = {x[0]: x for x in by_expiry.get(symbol, []) if x[1] == expiry}
        own, prior = options.get(last), options.get(min(days)) if len(days) > 1 else None
        iv, was_iv = own and own[4], prior and prior[4]
        factors = dict(zip((d[0] for d in daily[symbol]), split_factors(daily[symbol], by_expiry.get(symbol, []))))
        if (f := factors.get(min(days), 1.0)) != 1 and len(days) > 1:  # a split or bonus since the close before
            was_price, was_oi = was_price and was_price * f, was_oi and was_oi / f
        ois = {e: held for e, (_, held) in days[last].items() if held is not None}
        three, two = oi_changes(ois, {e: (held or 0) / f for e, (_, held) in before.items()})
        change, oi_change = price / was_price - 1 if was_price and price else None, oi / was_oi - 1 if was_oi and oi else None
        traded, past = volumes.get(symbol, {}), [v for _, v in nearest_ivs(by_expiry.get(symbol, []))][-YEAR:]
        usual, closes = usual_volume(traded, factors, last), {d: c for d, c, *_ in daily[symbol][-2:]}
        near_pcr, each_pcr = pcrs(by_expiry.get(symbol, []), last)
        out.append({**r, "expiry": expiry, "future": price or None, "future_before": was_price, "future_change": change, "future_oi": oi, "month_oi_change": oi_change,
                    "oi_change": three, "near_oi_change": two, "oi_action": action(change, two), "oi_live": False, "ois": {e: held for e, held in ois.items() if e > last},
                    "turnover": {d: c * traded[d] for d, c in closes.items() if traded.get(d) and c}, "atm_iv": iv, "atm_iv_change": iv - was_iv if iv and was_iv else None,
                    "ivp": percentile(iv, past), "ivs": past,
                    "near_pcr": near_pcr, "pcrs": each_pcr, "month_pcr": own[7] / own[6] if own and own[6] else None,
                    "max_pain": pain([(k, side, held) for e, k, side, _, _, held, _ in contracts.get(symbol, []) if e == expiry]),
                    "usual_volume": usual, "volume_ratio": traded[last] / usual if usual and traded.get(last) else None})
    mark_liquid(out)
    return out
