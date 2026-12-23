"""The framework sectors whose statements are a financial company's, in one place. For these, "operating profit" is struck
before the cost of deposits or claims, borrowings and deposits are the raw material, and there is no stock, debtor or
capital-spending cycle: an industrial company's margins, cash conversion, coverage and leverage tests say nothing."""
from __future__ import annotations

LENDERS = frozenset({"Banks", "NBFCs", "Housing Finance", "Microfinance", "Gold Loans"})
FINANCIAL = LENDERS | {"Insurance"}


def framework_sector(stock) -> str:
    """The sector framework a stock is read with ("Banks", "Automobile", "Generic", ...)."""
    from app.fundamental.sectors.registry import get_framework
    return get_framework(stock.sector or "", industry=stock.industry or "", basic_industry=stock.basic_industry or "").sector_name
