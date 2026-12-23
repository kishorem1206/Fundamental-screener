"""Does an industrial group consolidate a lending business? Its borrowings then fund loans to customers, so debt/equity and
net debt describe the lender, not the factory (TVS Motor with TVS Credit, L&T with L&T Finance, Mahindra with Mahindra
Finance, Godrej Industries with Godrej Capital). The report showed such a debt/equity as "Weak" and did not say why.

Read from Screener's balance sheet: loans given out are at least a quarter of what the group has borrowed and at least a
tenth of its assets. The subsidiary's name comes from the company's own list of group entities, where the deep report has
read it. A figure to explain others with; it changes no score."""
from __future__ import annotations

import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations import screener_statements
from app.fundamental.calculations.money import crore

_LENDER_NAME = re.compile(r"\b(finance|credit services|financial services|housing finance|capital finance|capital limited|fincorp|finserv)\b", re.I)
_NOT_LENDER = re.compile(r"technolog|consultan|insurance|software|solutions", re.I)
MIN_OF_BORROWINGS, MIN_OF_ASSETS = 0.25, 0.10


def find(db: Session, company_id: str, stmts: dict | None = None) -> dict | None:
    """{"loans_cr", "borrowings_cr", "share_of_borrowings_pct", "date", "names"} or None."""
    stmts = stmts or screener_statements.load(db, company_id)
    if not stmts or not stmts["balance_date"]:
        return None
    # Screener files these loans under "loans and advances" at the half-year and partly elsewhere at the year end, so the last
    # two balance sheets are looked at
    dates = sorted(p for p, r in stmts["rows"].items() if "reserves" in r)[-2:]
    found = [(d, r["loans"], r["borrowings"]) for d in dates if (r := stmts["rows"][d]).get("loans") and r.get("borrowings") and r.get("total_assets")
             and r["loans"] >= MIN_OF_BORROWINGS * r["borrowings"] and r["loans"] >= MIN_OF_ASSETS * r["total_assets"]]
    if not found:
        return None
    on, loans, owed = found[-1]
    names = [re.sub(r"[\s*$#^]+$", "", n) for (n,) in db.execute(text(
        "select distinct dimension from bie_facts where company_id = :c and fact_type = 'group_entity' and value_text = 'Subsidiary' "
        "and dimension is not null"), {"c": company_id}) if _LENDER_NAME.search(n) and not _NOT_LENDER.search(n)]
    return {"loans_cr": loans, "borrowings_cr": owed, "share_of_borrowings_pct": round(100 * loans / owed), "date": on,
            "names": sorted(names, key=len)[:2]}


def sentence(arm: dict) -> str:
    who = f" ({' and '.join(arm['names'])})" if arm["names"] else ""
    return (f"The group includes a lending business{who}: {crore(arm['loans_cr'])} of loans to customers stand against borrowings of "
            f"{crore(arm['borrowings_cr'])} ({arm['date']}), so debt/equity and net debt are not those of the manufacturing or services business alone.")
