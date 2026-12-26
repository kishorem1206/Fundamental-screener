"""Places among peers: direction per metric, the company never counted as its own peer, and nothing said from fewer than three."""
from __future__ import annotations

import math
import random

import pytest

from app.fundamental.calculations.peer_rank import comparable, direction_of, fill, rank, status_label

FIVE = [10.0, 20.0, 30.0, 40.0, 50.0]


def test_direction_is_the_metrics_own():
    assert direction_of("roce") == "higher_is_better"
    assert direction_of("debt_to_equity") == "lower_is_better"
    assert direction_of("some_cost", "lower_is_better") == "lower_is_better"
    for multiple in ("pe_ratio", "pb_ratio", "ev_to_ebitda", "peg_ratio"):
        assert direction_of(multiple) == direction_of(multiple, "lower_is_better") == "none"


def test_the_same_figure_reads_opposite_ways():
    assert rank(60.0, FIVE, "higher_is_better") | {"direction": ""} == rank(5.0, FIVE, "lower_is_better") | {"direction": ""}
    best = rank(60.0, FIVE, "higher_is_better")
    assert (best["percentile"], best["place"], best["of"], best["peers"], best["text"]) == (100, 1, 6, 5, "1st of 6")
    assert rank(5.0, FIVE, "higher_is_better")["percentile"] == 0


def test_a_multiple_is_low_or_high_and_never_good():
    assert rank(5.0, FIVE, "none")["text"] == "lowest of 6"
    assert rank(60.0, FIVE, "none")["text"] == "highest of 6"
    assert rank(15.0, FIVE, "none")["text"] == "2nd lowest of 6"
    assert rank(7.0, [7.0, 7.0, 7.0], "none")["text"] == "level with all 3 peers"
    assert status_label("pe_ratio", "EXCELLENT") == "LOW" and status_label("pe_ratio", "POOR") == "VERY HIGH"
    assert status_label("working_capital_days", "EXCELLENT", 3.0) == "LOW" and status_label("working_capital_days", "EXCELLENT", -12.0) == "NEGATIVE"
    assert status_label("roce", "EXCELLENT") == "EXCELLENT"


def test_ties_count_half():
    assert rank(30.0, FIVE, "higher_is_better")["percentile"] == 50
    assert rank(7.0, [7.0, 7.0, 7.0, 7.0], "higher_is_better")["percentile"] == 50


@pytest.mark.parametrize("peers", [[], [10.0], [10.0, 20.0], [10.0, None, None, 20.0]])
def test_too_few_peers_have_no_percentile(peers):
    r = rank(15.0, peers, "higher_is_better")
    assert r["percentile"] is None and r["status"] == "TOO_FEW_PEERS"


def test_a_missing_figure_is_not_the_lowest():
    for nothing in (None, math.nan):
        r = rank(nothing, FIVE, "higher_is_better")
        assert r["status"] == "NO_VALUE" and r["percentile"] is None
    assert rank(15.0, [*FIVE, None, math.nan], "higher_is_better")["peers"] == 5


def test_a_multiple_of_a_loss_and_growth_from_nothing_are_left_out():
    assert comparable("pe_ratio", -8.0) is None and comparable("pb_ratio", 0.0) is None and comparable("debt_to_equity", -0.76) is None
    assert comparable("pat_cagr_3y", 3442.0) is None and comparable("pat_cagr_3y", -40.0) == -40.0
    assert comparable("pat_margin", -8.0) == -8.0


def test_one_huge_peer_does_not_move_a_place():
    assert rank(35.0, FIVE, "higher_is_better") == rank(35.0, [*FIVE[:-1], 9e9], "higher_is_better")


def test_any_set_of_peers_keeps_the_rules():
    r = random.Random(26)
    for _ in range(400):
        peers = [r.choice([r.uniform(-50, 200), 5.0, 10.0]) for _ in range(r.randint(3, 12))]
        value = r.choice([r.uniform(-50, 200), 5.0])
        up, down = rank(value, peers, "higher_is_better"), rank(value, peers, "lower_is_better")
        assert 0 <= up["percentile"] <= 100 and 1 <= up["place"] <= up["of"] == len(peers) + 1
        assert abs(up["percentile"] + down["percentile"] - 100) <= 1
        assert rank(value + 1, peers, "higher_is_better")["percentile"] >= up["percentile"]


def test_a_stored_report_gets_todays_ranks_without_being_changed():
    peers = {"company_metrics": {"pe_ratio": 5.0, "roce": 60.0}, "company_percentiles": {"pe_ratio": 17, "roce": 100},
             "peers": [{"pe_ratio": v, "roce": v} for v in FIVE] + [{"pe_ratio": -4.0, "roce": None}]}
    sector = {"key_metrics": [{"name": "pe_ratio", "value": 5.0, "status": "EXCELLENT", "sector_median": 30.0, "direction": "lower_is_better"},
                              {"name": "order_book", "value": 2.0, "status": None, "sector_median": None}]}
    new_sector, new_peers = fill(sector, peers)
    assert new_peers["company_ranks"]["pe_ratio"]["text"] == "lowest of 6" and new_peers["company_percentiles"] == {"pe_ratio": 0, "roce": 100}
    row = new_sector["key_metrics"][0]
    assert row["status_label"] == "LOW" and row["sector_rank"]["peers"] == 5
    assert "sector_rank" not in new_sector["key_metrics"][1]
    assert peers["company_percentiles"]["pe_ratio"] == 17 and "status_label" not in sector["key_metrics"][0]
    assert fill(None, None) == (None, None)
