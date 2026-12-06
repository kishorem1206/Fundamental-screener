"""The checks that run on a company, in order. Each takes (db, company_id) and returns a list of CheckResult."""
from __future__ import annotations

from app.fundamental.validation.checks import prices, statements

CHECKS = (("statements", statements.run), ("prices", prices.run))
