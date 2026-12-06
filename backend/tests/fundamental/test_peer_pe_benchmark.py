"""Peer P/E benchmark: aggregate (total market cap ÷ total earnings) is the headline, median second (user's choice,
6 Dec 2026). TANLA's peers on 6 Dec (FA-2026-000141, NSE TTM P/E, market cap in rupees) are the reference case."""
from __future__ import annotations

import pytest

from app.fundamental.pipeline.orchestrator import pe_benchmark

TANLA_PEERS = [
    {"company_name": "Capillary", "symbol": "CAPILLARY", "pe_ratio": 63.16, "market_cap": 40243522236.8, "pat_margin": 7.07},
    {"company_name": "Subex", "symbol": "SUBEXLTD", "pe_ratio": 27.88, "market_cap": 11408659580.5, "pat_margin": 10.39},
    {"company_name": "Nucleus", "symbol": "NUCLEUS", "pe_ratio": 15.69, "market_cap": 15821508906.0, "pat_margin": 13.36},
    {"company_name": "Quick Heal", "symbol": "QUICKHEAL", "pe_ratio": None, "market_cap": 9189676287.51, "pat_margin": -4.21},
    {"company_name": "Technvision", "symbol": "TECHNVISN", "pe_ratio": 827.5862, "market_cap": 22721147500.0, "pat_margin": 0.0},
    {"company_name": "Ramco", "symbol": "RAMCOSYS", "pe_ratio": 78.63, "market_cap": 22697005516.5, "pat_margin": 5.99},
]


def test_tanla_aggregate_is_47_6_with_median_second():
    b = pe_benchmark(TANLA_PEERS, 63.16)
    assert b["aggregate"] == pytest.approx(47.62, abs=0.01)
    assert b["median"] == 63.16                       # passed through unchanged, shown second
    assert (b["n_used"], b["low"], b["high"]) == (5, 15.69, 827.59)
    assert b["not_meaningful"] == [{"name": "Quick Heal", "symbol": "QUICKHEAL", "why": "loss"}]


def test_no_peer_is_dropped_by_a_cap():
    """Technvision (827.6x) stays in; without it the aggregate would be 38.5."""
    with_t = pe_benchmark(TANLA_PEERS, None)["aggregate"]
    without_t = pe_benchmark([p for p in TANLA_PEERS if p["symbol"] != "TECHNVISN"], None)["aggregate"]
    assert with_t == pytest.approx(47.62, abs=0.01) and without_t == pytest.approx(38.48, abs=0.01)


@pytest.mark.parametrize("peer, why", [
    ({"company_name": "A", "pe_ratio": -12.0, "market_cap": 1e9}, "loss"),
    ({"company_name": "B", "pe_ratio": None, "market_cap": 1e9, "pat_margin": -3.0}, "loss"),
    ({"company_name": "C", "pe_ratio": None, "market_cap": 1e9, "pat_margin": None}, "no P/E"),
    ({"company_name": "D", "pe_ratio": 20.0, "market_cap": None}, "no market cap"),
])
def test_peers_without_a_usable_pe_are_listed_with_the_reason(peer, why):
    b = pe_benchmark([{"company_name": "E", "pe_ratio": 20.0, "market_cap": 1e9}, peer], None)
    assert b["n_used"] == 1 and b["not_meaningful"][0]["why"] == why


def test_no_usable_peer_gives_none():
    assert pe_benchmark([], None) is None
    assert pe_benchmark([{"company_name": "A", "pe_ratio": None, "market_cap": 1e9}], None) is None


def test_one_peer_aggregate_is_its_own_pe():
    assert pe_benchmark([{"company_name": "A", "pe_ratio": 25.0, "market_cap": 5e9}], 25.0)["aggregate"] == 25.0


def test_size_weighting_example_from_the_q2_explanation():
    """One ₹50,000 Cr peer at 80x and four ₹1,000 Cr peers at 20x: the aggregate leans to the large one (65.5x)."""
    peers = [{"company_name": "Big", "pe_ratio": 80.0, "market_cap": 50_000e7}] + [
        {"company_name": f"S{i}", "pe_ratio": 20.0, "market_cap": 1_000e7} for i in range(4)]
    assert pe_benchmark(peers, 20.0)["aggregate"] == pytest.approx(65.45, abs=0.01)
