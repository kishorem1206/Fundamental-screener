"""app/fundamental/validation/grounding.py, on snippets taken from the batch-2 pilot documents."""
from __future__ import annotations

import pytest

from app.fundamental.validation.grounding import CONVERSIONS, PERCENT, amount_unit, declared_units, find_numbers, ground, is_grounded, locate, to_crore

INFY_GEO = ("North America 1,00,167(56.1%) Europe 51,454 (28.8%) Rest of the World 15,927(8.9%) "
            "India 5,102 (2.9%) Total 1,78,650")


@pytest.mark.parametrize("value, text, ok, scales", [
    (3105251, "Deposits 31,05,251 crore", True, None),          # Indian grouping
    (3105251, "Deposits 3,105,251", True, None),                # western grouping
    (79362.78, "Interest earned 79362,78", True, None),         # OCR decimal comma
    (1.15, "Gross NPA 1,15%", True, None),
    (-348.34, "Other adjustments (348.34)", True, None),        # bracketed negative
    (5082, "Revenues US$ 5.082 billion", True, CONVERSIONS),  # the prompt asks for US$ bn as mn
    (5082, "Revenues US$ 5.082 billion", False, None),   # ... and nowhere else
    (1.17, "PercentageOfGrossNpa 0.0117", True, PERCENT),
    (162723, INFY_GEO, False, CONVERSIONS),                            # total minus domestic: computed, not printed
    (1.07, "slippages 31,246.58 on advances 26,08,288.19", False, PERCENT),
    (12.273, "Power and fuel 12,273", False, None),   # an unrequested unit change
])
def test_grounding(value, text, ok, scales):
    assert is_grounded(value, text, **({"scales": scales} if scales else {})) is ok


def test_ground_drops_only_ungrounded_numbers():
    kept, dropped = ground({"domestic_revenue": 15927.0, "export_revenue": 162723.0, "period_label": "FY26",
                            "single_customer_max_pct": None}, INFY_GEO)
    assert kept == {"domestic_revenue": 15927.0, "export_revenue": None, "period_label": "FY26",
                    "single_customer_max_pct": None}
    assert dropped == {"export_revenue": 162723.0}


@pytest.mark.parametrize("text, value, unit", [
    ("Particulars (J crores) FY 2025-26 FY 2024-25 Cost of materials consumed 342.64 89.05", 342.64, "crore"),
    ("(All amounts in H lakhs, unless stated otherwise) Power and fuel 1,714.67 1,647.36", 1714.67, "lakh"),
    ("Exports accounted for about 82%, with export sales of H493.73 crores.", 493.73, "crore"),
    ("(All amounts in I million, unless otherwise stated) Cost of materials consumed 1,116,633", 1116633, "million"),
    ("(In ` crore) Particulars 2026 2025 Deferred revenue 9,493 8,912", 9493, "crore"),
    ("(₹ in crores) Turnover 64,468", 64468, "crore"),
    ("Cost of materials consumed 342.64", 342.64, None),
])
def test_amount_unit_from_its_position(text, value, unit):
    hit = locate(value, find_numbers(text))
    assert hit is not None and amount_unit(text, hit) == unit


def test_nearest_statement_wins_when_a_page_changes_unit():
    text = ("(All amounts in H lakhs, unless stated otherwise) Power and fuel 1,714.67 "
            "Materials Particulars (J crores) Cost of materials consumed 342.64")
    assert amount_unit(text, locate(1714.67, find_numbers(text))) == "lakh"
    assert amount_unit(text, locate(342.64, find_numbers(text))) == "crore"


def test_report_wide_default_and_conversion():
    assert declared_units("(All amounts in I million) ... (in I million, unless ...) (In ` crore)").most_common(1)[0][0] == "million"
    assert to_crore(1116633, "million") == pytest.approx(111663.3)
    assert to_crore(1714.67, "lakh") == pytest.approx(17.1467)
    assert to_crore(5.5, "billion") == pytest.approx(550)
