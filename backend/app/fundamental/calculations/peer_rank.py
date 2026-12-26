"""Where a company stands among its peers, the same way for every metric.

Until 26 Dec 2026 a rank was "position ÷ count" with the company itself counted: the lowest P/E of six printed as "17th percentile",
the lowest debt of six as 83rd and the highest margin of six as 100th. Now `percentile` is the share of the **peers** the company
stands ahead of (a tie counts half), 0 to 100 in both directions, and the words say the place itself, which is what a handful of
peers can support.

Direction is per metric. A multiple (P/E, P/B, EV/EBITDA, PEG, EV/sales) has none here: a low one is low, not better, since it may
stand for slower growth, higher risk or a one-off profit. For those the percentile is the share of peers the company stands above."""
from __future__ import annotations

from typing import Literal

Direction = Literal["higher_is_better", "lower_is_better", "none"]

VALUATION = frozenset({"pe_ratio", "pb_ratio", "ev_to_ebitda", "ev_to_sales", "peg_ratio", "price_to_sales", "p_ev", "price_to_embedded_value"})
LOWER = frozenset({"debt_to_equity", "net_debt_to_ebitda", "net_debt_to_equity", "working_capital_days", "attrition_rate"})
# A multiple of a loss, or of equity that has been lost, is not a low multiple, and growth from next to nothing is not growth:
# Vodafone Idea's negative equity made the telecom peers' median debt/equity -0.76x and their P/B -0.02x, and a peer of TVS
# with a 3-year growth of 3,442% flattened every other bar of the chart (23 Dec 2026).
_ABOVE_ZERO = {"pe_ratio", "pb_ratio", "ev_to_ebitda", "ev_to_sales", "peg_ratio"}
_HIGHEST_GROWTH = 300.0
MIN_PEERS = 3       # below this a place among them says nothing


def direction_of(metric: str, framework_direction: str | None = None) -> Direction:
    if metric in VALUATION:
        return "none"
    if framework_direction == "neutral":
        return "none"
    return "lower_is_better" if metric in LOWER or framework_direction == "lower_is_better" else "higher_is_better"


def comparable(key: str, value):
    """The value when it can be set beside other companies', else None."""
    if not isinstance(value, (int, float)):
        return value
    if key in _ABOVE_ZERO and value <= 0 or key == "debt_to_equity" and value < 0 or "cagr" in key and value > _HIGHEST_GROWTH:
        return None
    return value


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def rank(value: float | None, peers: list[float | None], direction: Direction) -> dict:
    """{"percentile", "place", "of", "peers", "direction", "status", "text"}. `status`: OK, NO_VALUE (the company has no usable figure),
    TOO_FEW_PEERS. `peers` holds only figures that can be compared (no multiple of a loss: the caller's `_comparable`)."""
    known = [float(p) for p in peers if isinstance(p, (int, float)) and p == p]
    out = {"percentile": None, "place": None, "of": len(known) + 1, "peers": len(known), "direction": direction, "status": "OK", "text": None}
    if not isinstance(value, (int, float)) or value != value:
        return {**out, "status": "NO_VALUE"}
    if len(known) < MIN_PEERS:
        return {**out, "status": "TOO_FEW_PEERS", "text": f"only {len(known)} peer{'' if len(known) == 1 else 's'} with this figure" if known else "no peer has this figure"}
    below, same = sum(p < value for p in known), sum(p == value for p in known)
    above = len(known) - below - same
    ahead = above if direction == "lower_is_better" else below
    n = len(known) + 1
    from_top, from_bottom = above + 1, below + 1
    if direction == "none":
        place = from_bottom
        text = (f"level with all {n - 1} peers" if same == n - 1 else f"highest of {n}" if from_top == 1 else f"lowest of {n}" if from_bottom == 1
                else f"{_ordinal(from_top)} highest of {n}" if from_top <= from_bottom else f"{_ordinal(from_bottom)} lowest of {n}")
    else:
        place = (below if direction == "lower_is_better" else above) + 1
        text = f"{_ordinal(place)} of {n}"
    return {**out, "percentile": round((ahead + same / 2) / len(known) * 100), "place": place, "text": text}


_NEUTRAL_WORDS = {"EXCELLENT": "LOW", "GOOD": "MODERATE", "FAIR": "HIGH", "POOR": "VERY HIGH"}


def status_label(metric: str, status: str | None, value: float | None = None) -> str | None:
    """The word printed for a framework's grade. A low multiple is LOW, not EXCELLENT: cheap against what, and why, is not something
    the grade knows. Working capital days nets customers' advances and short loans, so a low figure is LOW too."""
    if status not in _NEUTRAL_WORDS:
        return status
    if metric in VALUATION or metric == "working_capital_days":
        return "NEGATIVE" if isinstance(value, (int, float)) and value < 0 else _NEUTRAL_WORDS[status]
    return status


def fill(sector_analysis: dict | None, peers: dict | None) -> tuple[dict | None, dict | None]:
    """The ranks and words of this module for a report stored before 26 Dec 2026, worked out from the peer figures it holds.
    Used when a report is read; the stored row is not changed. New dicts are returned, never the ones passed in."""
    declared = {m.get("name"): m.get("direction") for m in (sector_analysis or {}).get("key_metrics") or []}
    if peers and peers.get("peers") and not peers.get("company_ranks"):
        own, special, ranks = peers.get("company_metrics") or {}, set(peers.get("sector_metric_ids") or []), {}
        for key, value in own.items():
            theirs = [(p.get("sector_metrics") or {}).get(key) if key in special else p.get(key) for p in peers["peers"]]
            ranks[key] = rank(comparable(key, value), [comparable(key, v) for v in theirs if v is not None], direction_of(key, declared.get(key)))
        peers = {**peers, "company_ranks": ranks, "company_percentiles": {k: r["percentile"] for k, r in ranks.items()}}
    if sector_analysis and sector_analysis.get("key_metrics"):
        ranks, rows = (peers or {}).get("company_ranks") or {}, []
        for m in sector_analysis["key_metrics"]:
            new = {**m, "status_label": m.get("status_label") or status_label(m.get("name"), m.get("status"), m.get("value"))}
            if m.get("sector_median") is not None and ranks.get(m.get("name")) and not m.get("sector_rank"):
                new.update(sector_rank=ranks[m["name"]], sector_percentile=ranks[m["name"]]["percentile"])
            rows.append(new)
        sector_analysis = {**sector_analysis, "key_metrics": rows}
    return sector_analysis, peers
