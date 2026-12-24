"""Price breaks: days a stock's stored prices stop being comparable with the ones before, and nothing explains it.

NSE's widest price band is 20%, so a stock cannot open much further than that from its last close on an ordinary day.
When it does, a split, bonus, demerger or special dividend happened that the prices were not adjusted for: H.E.G. opened
at 260 on 7 Sep 2026 after closing at 728.25, and NSE's action list has no line for it. A crash looks different: PB
Fintech closed 36% down on 24 Sep 2026 but opened only 10% down. So the rule reads the OPENING gap, not the day's move.

A break is a session that both opened and closed more than GAP away from the last close, in the same direction. Left out:
  * a last close under MIN_PRICE: there a 5-paise tick is a big move
  * a gap of more than MAX_DAYS between the two sessions: a suspended stock comes back with no price band
  * rights entitlements (-RE), which have no price band

Everything that compares prices over time starts a stock's history on the day of its last break (`starts`, `start`,
`clean`). The stock then counts as listed too recently, is left out by the usual "too little history" rules, and comes
back by itself once it has enough sessions, or as soon as NSE lists the action and the prices are adjusted
(nse_stocks.update looks again on every run). Price charts still show the whole history.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

GAP = 0.25
MIN_PRICE = 2.0
MAX_DAYS = 15
_KEEP = 600                # seconds a process keeps what it found

_SQL = """
with p as (select stock_id, bar_date, open, close, lag(close) over w as last_close, lag(bar_date) over w as last_day
           from price_bars_daily where stock_id like 'NSE:%' and stock_id not like '%-RE' {one}
           window w as (partition by stock_id order by bar_date))
select stock_id, last_day, bar_date, last_close, open, close,
       (select string_agg(a.purpose, '; ') from nse_corporate_actions a where a.stock_id = p.stock_id and a.ex_date > p.last_day and a.ex_date <= p.bar_date) as listed
from p where last_close >= :min and open > 0 and bar_date - last_day <= :days
  and ((open < last_close * (1 - :gap) and close < last_close * (1 - :gap)) or (open > last_close * (1 + :gap) and close > last_close * (1 + :gap)))
order by stock_id, bar_date"""


@dataclass(frozen=True)
class Break:
    stock_id: str
    last_day: date
    day: date              # the first session on the new basis
    last_close: float
    open: float
    close: float
    listed: str | None     # what NSE lists for that day, when it lists anything (a special dividend is not adjusted for)

    @property
    def move_pct(self) -> float:
        return round((self.open / self.last_close - 1) * 100, 1)

    @property
    def text(self) -> str:
        way = "below" if self.move_pct < 0 else "above"
        why = f"NSE lists: {self.listed}." if self.listed else "No split, bonus or demerger is on record here for it."
        return (f"Opened {abs(self.move_pct):.0f}% {way} its last close on {self.day.day} {self.day:%b %Y} ({self.last_close:,.2f} to {self.open:,.2f}). "
                f"{why} Earlier prices cannot be compared, so they are not used.")

    def as_dict(self) -> dict:
        return {"stock_id": self.stock_id, "last_day": self.last_day.isoformat(), "day": self.day.isoformat(), "last_close": self.last_close,
                "open": self.open, "close": self.close, "move_pct": self.move_pct, "listed": self.listed, "text": self.text}


_found: dict[str, tuple[float, dict[str, Break]]] = {}


def find(db: Session, stock_id: str | None = None) -> list[Break]:
    """Every break in the stored prices (about 3 seconds), or one stock's."""
    q = text(_SQL.format(one="and stock_id = :s" if stock_id else ""))
    p = {"min": MIN_PRICE, "days": MAX_DAYS, "gap": GAP, **({"s": stock_id} if stock_id else {})}
    return [Break(r.stock_id, r.last_day, r.bar_date, float(r.last_close), float(r.open), float(r.close), r.listed) for r in db.execute(q, p)]


def _key(db: Session) -> str:
    return str(db.get_bind().engine.url)


def latest(db: Session) -> dict[str, Break]:
    """{stock_id: its last break}. Kept for ten minutes, so a job or a page reads it once."""
    key, hit = _key(db), _found.get(_key(db))
    if hit and time.monotonic() - hit[0] < _KEEP:
        return hit[1]
    out = {b.stock_id: b for b in find(db)}                 # oldest first, so the last one stays
    _found[key] = (time.monotonic(), out)
    return out


def forget() -> None:
    """After prices were rewritten in this process."""
    _found.clear()


def starts(db: Session) -> dict[str, date]:
    """{stock_id: first day its prices can be used from}, for the stocks with a break."""
    return {sid: b.day for sid, b in latest(db).items()}


def start(db: Session, stock_id: str) -> date | None:
    """One stock's first usable day, or None when all of its history is. Quick: it reads that stock only, unless
    `latest` was already read (a scan of every stock calls that first)."""
    hit = _found.get(_key(db))
    if hit and time.monotonic() - hit[0] < _KEEP:
        b = hit[1].get(stock_id)
        return b.day if b else None
    if not stock_id.startswith("NSE:"):
        return None
    got = find(db, stock_id)
    return got[-1].day if got else None


def clean(db: Session, stock_id: str, rows: list, day=lambda r: r.bar_date) -> list:
    """`rows` from the last break on; all of them when there is none."""
    first = start(db, stock_id) if rows else None
    return [r for r in rows if day(r) >= first] if first else rows


def clean_frame(db: Session, df, stock: str = "stock_id", day: str = "bar_date"):
    """The same for a table of many stocks."""
    first = starts(db)
    if df.empty or not first:
        return df
    since = df[stock].map(first)
    return df[since.isna() | (df[day] >= since.where(since.notna(), df[day]))]
