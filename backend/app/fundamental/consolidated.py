"""The one way to read a company's statement figures: consolidated, unless standalone is explicitly asked for.

User's rule (23 Sep 2026, again on 26 Dec 2026): "all general values use consolidated data from Screener and not standalone unless
explicitly asked". It used to live in two metric_store readers only; other modules chose for themselves, and on 23 Dec 2026 an
exception was added that sent a company with a short group history to its standalone accounts. Lohia Corp, with one consolidated
year, was shown its parent's ROCE. Hence:

  * consolidated, however short its history: a rate that needs more years is "not measured", never filled from the parent;
  * standalone only when `standalone=True`, or when there are no current group accounts: the company never filed any, or stopped
    (Colgate-Palmolive after FY10). `Reading.reason` says which;
  * one basis for every figure of one reading. A line the group accounts lack is left empty.

Every module goes through `read`, `read_many`, `basis_of` or `choose`; tests/platform/test_consolidated_only.py fails for one that
does not, unless it is listed there with its reason.

    uv run python -m app.fundamental.consolidated LCL pnl_sales bs_ratio_roce_percent
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

CONSOLIDATED, STANDALONE = "CONSOLIDATED", "STANDALONE"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
# A company's own half-year balance sheet comes out months before the group's next one; that does not make the group's accounts old.
_NEXT_YEAR_DAYS = 300


def _latest(periods) -> date | None:
    return max((date.fromisoformat(p) for p in periods or () if p and _DAY.fullmatch(p)), default=None)


def choose(periods_by_type: dict[str, list[str]], quarterly: bool = False) -> str:
    """The side to read, from the period ends on file for each: consolidated, unless there is none or the company has since published
    a later year (or quarter, with `quarterly`) of its own accounts only. How many periods there are plays no part."""
    group, own = _latest(periods_by_type.get(CONSOLIDATED)), _latest(periods_by_type.get(STANDALONE))
    if own is None or group is not None and (own - group).days < (1 if quarterly else _NEXT_YEAR_DAYS):
        return CONSOLIDATED
    return STANDALONE


def why(periods_by_type: dict[str, list[str]], quarterly: bool = False) -> str:
    """The choice in words."""
    group, own = _latest(periods_by_type.get(CONSOLIDATED)), _latest(periods_by_type.get(STANDALONE))
    if group is None and own is None:
        return "Nothing on file"
    if choose(periods_by_type, quarterly) == CONSOLIDATED:
        return f"Consolidated, to {group:%b %Y}"
    return ("Standalone: no consolidated accounts on file" if group is None
            else f"Standalone: the last consolidated accounts are for {group:%b %Y}, the company's own run to {own:%b %Y}")


def is_quarterly(metric_key: str) -> bool:
    return metric_key.startswith("qtr_")


def _accounts(metric_key: str) -> str:
    return "qtr_sales" if is_quarterly(metric_key) else "pnl_sales"


def stored_periods(db: Session, company_id: str, metric_key: str = "pnl_sales") -> dict[str, list[str]]:
    """{"CONSOLIDATED": [...], "STANDALONE": [...]}: the ISO period ends on file, only the sides that have any."""
    periods: dict[str, list[str]] = {}
    for basis, period in db.execute(text(
            "select distinct statement_type, period from fa_metric_data_points where company_id = :c and metric_key = :k "
            "and value is not null and period ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'"), {"c": company_id, "k": metric_key}):
        periods.setdefault(basis, []).append(period)
    return periods


def basis_of(db: Session, company_id: str, metric_key: str = "pnl_sales") -> str:
    """The side for one Screener figure, decided by the company's accounts (its sales) and not by where that figure happens to be on
    file: 38 groups in their first year have a yearly ROCE for the parent only, and it was shown as theirs. A company without a sales
    line on file is read by the figure's own dates."""
    of_quarters = is_quarterly(metric_key)
    return choose(stored_periods(db, company_id, _accounts(metric_key)) or stored_periods(db, company_id, metric_key), of_quarters)


@dataclass
class Reading:
    basis: str
    reason: str
    values: dict[str, dict[str, float]] = field(default_factory=dict)      # {metric key: {period end or "TTM": value}}, oldest first

    def latest(self, key: str) -> float | None:
        """The last dated figure (TTM left out)."""
        dated = {p: v for p, v in self.values.get(key, {}).items() if _DAY.fullmatch(p)}
        return dated[max(dated)] if dated else None


def read_many(db: Session, company_ids: list[str] | None, keys: list[str] | tuple[str, ...], standalone: bool = False) -> dict[str, Reading]:
    """{company: Reading} of Screener's stored figures, the newest read of each. `company_ids` None: every company. Annual and quarterly
    keys are read apart, since the two can stop at different times."""
    quarterly = {is_quarterly(k) for k in keys}
    if len(quarterly) != 1:
        raise ValueError("read annual and quarterly figures separately")
    of_quarters, anchor = quarterly.pop(), _accounts(keys[0])
    rows = db.execute(text(
        "select distinct on (company_id, statement_type, metric_key, period) company_id, statement_type, metric_key, period, value "
        "from fa_metric_data_points where source = 'SCREENER' and metric_key = any(:k) and value is not null "
        "and statement_type in ('CONSOLIDATED', 'STANDALONE') and (period = 'TTM' or period ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$') "
        + ("" if company_ids is None else "and company_id = any(:ids) ")
        + "order by company_id, statement_type, metric_key, period, retrieved_at desc nulls last"),
        {"k": list({*keys, anchor}), "ids": company_ids}).all()
    tables: dict[str, dict[str, dict[str, dict[str, float]]]] = {}
    for cid, basis, key, period, value in rows:
        tables.setdefault(cid, {}).setdefault(basis, {}).setdefault(key, {})[period] = float(value)
    out = {}
    for cid, sides in tables.items():
        # the accounts decide; a company with none on file is read by the dates of the figures asked for
        ends = {b: list(t[anchor]) for b, t in sides.items() if anchor in t} or {b: [p for s in t.values() for p in s] for b, t in sides.items()}
        basis, reason = (STANDALONE, "Standalone, as asked") if standalone else (choose(ends, of_quarters), why(ends, of_quarters))
        out[cid] = Reading(basis, reason, {k: s for k, s in sides.get(basis, {}).items() if k in keys})
    return out


def read(db: Session, company_id: str, *keys: str, standalone: bool = False) -> Reading:
    """One company's stored Screener figures on one basis, with the reason. `standalone=True` only where a person asked for it."""
    return read_many(db, [company_id], keys, standalone).get(company_id) or Reading(STANDALONE if standalone else CONSOLIDATED, "Nothing on file")


def main(argv: list[str] | None = None) -> None:
    import argparse

    from app.infrastructure.database.client import get_db

    p = argparse.ArgumentParser(description="A company's consolidated figures as stored from Screener (₹ crore unless a ratio).")
    p.add_argument("symbol", help="LCL or NSE:LCL")
    p.add_argument("figures", nargs="*", default=["pnl_sales", "pnl_net_profit", "bs_ratio_roce_percent", "borrowings", "cf_operating_cash_flow"])
    p.add_argument("--standalone", action="store_true", help="the company's own accounts, only when explicitly asked for")
    a = p.parse_args(argv)
    company, db = a.symbol.upper() if ":" in a.symbol else f"NSE:{a.symbol.upper()}", get_db()
    try:
        for keys in ([k for k in a.figures if not is_quarterly(k)], [k for k in a.figures if is_quarterly(k)]):
            if keys:
                got = read(db, company, *keys, standalone=a.standalone)
                print(f"{company}: {got.reason}")
                for k in keys:
                    print(f"  {k}: " + (", ".join(f"{p} {v:g}" for p, v in got.values.get(k, {}).items()) or "not on file"))
    finally:
        db.close()


if __name__ == "__main__":
    main()
