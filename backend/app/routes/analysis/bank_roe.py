"""ROE -> P/B diagnostics + precomputed scenarios for lenders (banks/NBFCs/HFCs/MFIs).

Backs the "ROE & Valuation" tab. The slider re-simulation runs client-side
(a TypeScript port of `simulate()`, like the mentor's own page — instant, and
it keeps working in the offline HTML export); this endpoint returns the
company's starting state, diagnostics and the five preset scenarios. All maths lives in
`app/fundamental/calculations/bank_roe_engine.py` (a tested port of the mentor's
IDFC FIRST ROE simulator); this module only assembles inputs from Screener's
statements and quarterly results in the ledger, NSE's close and the historical
valuation table. Compute-on-read, no persistence.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.fundamental.calculations import bank_roe_engine as eng
from app.fundamental.calculations import screener_pe, screener_statements
from app.fundamental.calculations.historical_valuation import past_years
from app.fundamental.sectors.banking_data_bridge import quarterly_owners_profit
from app.fundamental.sectors.plausibility import problem
from app.infrastructure.database import metric_store
from app.infrastructure.database.client import get_db
from app.infrastructure.database.models import Stock
from app.logger import logger
from app.fundamental.sectors.registry import get_framework

router = APIRouter(prefix="/api/bank-roe")

# Lender frameworks whose economics are book-value / ROE driven. Insurance
# is deliberately excluded (embedded-value economics, not this model).
_LENDER_FRAMEWORKS = {"Banks", "NBFCs", "Housing Finance", "Microfinance", "Gold Loans"}
_RATIO_KEYS = ("cost_to_income_ratio", "credit_cost", "roa")


def _assemble_inputs(db, stock: Stock, sector_name: str | None = None) -> dict | None:
    """Profit, equity, assets and book value from Screener's statements, all on one basis; the price is NSE's last close."""
    stmts = screener_statements.load(db, stock.id)
    if stmts is None or not stock.market_cap or not stock.shares_outstanding:
        return None
    market = screener_statements.market_ratios(
        {"market_cap": float(stock.market_cap), "shares_outstanding": float(stock.shares_outstanding)}, stmts, financial_company=True)
    years, rows = stmts["years"][-6:], stmts["rows"]

    def rupees(get) -> dict[str, float]:
        return {f"FY{y[:4]}": v * screener_statements.CR for y in years if (v := get(rows[y])) is not None}

    ratios = {}
    for k in _RATIO_KEYS:
        row = metric_store.get_latest_period_value(db, stock.id, k)
        if row is not None and row.confidence in ("HIGH", "MEDIUM") and problem(db, k, row) is None:
            ratios[k] = float(row.value)

    bvps_by_fy = {
        f"FY{r.period_end[:4]}": float(r.book_value_per_share)
        for r in past_years(db, stock.id)       # on today's share count, so a bonus or a split is not read as new shares
        if r.book_value_per_share is not None
    }

    return {
        "price": round(float(stock.market_cap) / float(stock.shares_outstanding), 2), "bvps": market.get("book_value"),
        "shares": float(stock.shares_outstanding), "payout_ratio": market.get("payout_ratio"), "trailing_eps": market.get("trailing_eps"),
        "pe": screener_pe.for_stock(db, stock.id)["pe"], "basis": stmts["basis"], "company_noun": "bank" if sector_name == "Banks" else "company",
        "equity": rupees(screener_statements.net_worth), "assets": rupees(lambda r: r.get("total_assets")),
        "net_income": rupees(screener_statements.owners_profit), "quarterly_pat_cr": quarterly_owners_profit(db, stock.id, stmts["basis"]),
        "bvps_by_fy": bvps_by_fy, "ratios": ratios,
    }


def _load(company_id: str):
    db = get_db()
    stock = db.query(Stock).filter_by(id=company_id).first()
    if stock is None:
        db.close()
        raise HTTPException(status_code=404, detail=f"Stock {company_id} not found")
    fw = get_framework(stock.sector, stock.industry, stock.basic_industry)
    if fw.sector_name not in _LENDER_FRAMEWORKS:
        db.close()
        return None, None, fw.sector_name
    return db, stock, fw.sector_name


@router.get("/{company_id:path}")
def get_bank_roe(company_id: str):
    db, stock, sector_name = _load(company_id)
    if db is None:
        return {"available": False, "sector_name": sector_name,
                "reason": "ROE/P-B modelling applies to lenders (banks, NBFCs, HFCs, MFIs) only"}
    try:
        inputs = _assemble_inputs(db, stock, sector_name)
        result = eng.compute_bank_roe_analysis(inputs or {})
        result["sector_name"] = sector_name
        return result
    except Exception as e:  # never 500 the tab on a data hiccup
        logger.warning("bank_roe: failed", company_id=company_id, error=str(e))
        return {"available": False, "sector_name": sector_name, "reason": "market/financial data unavailable right now"}
    finally:
        db.close()


def bank_roe_for_stock(db, stock: Stock) -> dict | None:
    """Engine result for a lender, or None for a non-lender / unavailable
    company. Shared by the REST route and the PDF report mapper so both
    surfaces show identical numbers. Never raises."""
    try:
        fw = get_framework(stock.sector, stock.industry, stock.basic_industry)
        if fw.sector_name not in _LENDER_FRAMEWORKS:
            return None
        result = eng.compute_bank_roe_analysis(_assemble_inputs(db, stock, fw.sector_name) or {})
        result["sector_name"] = fw.sector_name
        return result if result.get("available") else None
    except Exception as e:
        logger.warning("bank_roe: report entry failed", company_id=stock.id, error=str(e))
        return None
