"""The cross-check lists places on the page; here the page is drawn and each place is looked up in its block (user, 26 Dec 2026)."""
from __future__ import annotations

from collections import defaultdict

import pytest

pytest.importorskip("playwright")
from app.reporting import consistency  # noqa: E402
from scripts.report_ui import parity  # noqa: E402
from tests.reporting.test_report_ui_parity import FIXTURES, _draw  # noqa: E402

NAMES = ("LCL", "HDFCBANK", "TANLA")


def test_every_place_of_the_cross_check_is_printed_where_it_says():
    payloads = [parity.read(FIXTURES / f"{n}.payload.json.gz") for n in NAMES]
    payloads = [{**p, "analysis": consistency.put_in(p["analysis"], p["bundle"])} for p in payloads]
    for name, payload, drawn in zip(NAMES, payloads, _draw(*payloads), strict=True):
        by: dict[str, str] = defaultdict(str)
        for t in drawn["text"]:
            by[t["section"]] += " " + t["text"].replace("-", "−")
        audit = payload["analysis"]["consistency"]
        places = [(r["figure"], p) for r in audit["rows"] for p in r["places"] if p["shown"]]
        assert len(places) > 15, name
        assert [(f, p["block"], p["place"], p["shown"]) for f, p in places if p["shown"].replace("-", "−") not in by[p["block"]]] == [], name
        assert consistency.said(audit).replace("-", "−") in " ".join(by.values()), name           # the reliability table and the cross-check: one count
