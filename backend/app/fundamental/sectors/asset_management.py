"""Asset managers: HDFC AMC, Nippon Life AMC, ICICI Prudential AMC, UTI AMC, Aditya Birla Sun Life AMC (added 23 Dec 2026).

They were read with the general framework, in which every measure said "N/A". The business is a fee on other people's money: what
matters is how much is managed, how fast that grows, the share of the industry it is, the fee earned on it and how little of the fee
is spent. There is hardly any capital in it, so returns on equity are high and borrowings are nil.

The amount managed (quarterly average, QAAUM) and the market share come from the company's quarterly presentation
(`reported_figures.py`); the fee yield is the quarter's sales on that average, a year's worth. Scored with the general weights
(`scoring.UNIVERSAL_WEIGHTS`), as before: only the measures shown and their levels are new."""
from __future__ import annotations

from app.fundamental.sectors.base import SectorFramework, SectorMetric, SectorRedFlag


class AssetManagementSector(SectorFramework):
    sector_name = "Asset Management"
    sector_aliases = ["Asset Management Company", "Asset Management", "Mutual Fund"]

    def key_metrics(self) -> list[SectorMetric]:
        return [
            SectorMetric("revenue_cagr_3y", "Revenue CAGR (3Y)", 0.12, "high", "higher_is_better", "%",
                         "Growth in fees a year, over three years",
                         thresholds=[(0, 10), (5, 30), (10, 52), (15, 70), (20, 85), (25, 94), (30, 100)]),
            SectorMetric("pat_cagr_3y", "PAT CAGR (3Y)", 0.10, "high", "higher_is_better", "%",
                         "Growth in net profit a year, over three years",
                         thresholds=[(0, 10), (5, 30), (10, 52), (15, 68), (20, 82), (30, 95), (40, 100)]),
            SectorMetric("aum_growth_yoy", "Assets Managed, Growth over a Year", 0.14, "high", "higher_is_better", "%",
                         "Quarterly average assets managed against the same quarter a year ago: next year's fees",
                         thresholds=[(-10, 0), (0, 20), (6, 40), (12, 58), (18, 74), (25, 88), (35, 100)], available_from_yfinance=False,
                         na_message="The company's presentation does not give this quarter's average assets beside last year's"),
            SectorMetric("market_share", "Share of Industry Assets", 0.10, "medium", "higher_is_better", "%",
                         "Share of all mutual fund assets in India",
                         thresholds=[(1, 15), (3, 35), (5, 52), (8, 70), (11, 85), (14, 95), (18, 100)], available_from_yfinance=False,
                         na_message="The company does not state its share of the industry's assets"),
            SectorMetric("revenue_yield_bps", "Fees as a Share of Assets", 0.08, "medium", "higher_is_better", "bps",
                         "The quarter's sales, a year's worth, on the average assets managed. 100 bps is 1%",
                         thresholds=[(10, 10), (20, 30), (30, 50), (40, 68), (50, 82), (65, 94), (80, 100)], available_from_yfinance=False,
                         na_message="Needs the quarter's average assets from the company's presentation"),
            SectorMetric("ebitda_margin", "Operating Margin", 0.14, "high", "higher_is_better", "%",
                         "What is left of the fees after staff, distribution and other costs",
                         thresholds=[(20, 5), (35, 28), (45, 45), (55, 62), (65, 78), (75, 91), (82, 100)]),
            SectorMetric("pat_margin", "PAT Margin", 0.08, "medium", "higher_is_better", "%",
                         "Net profit as a share of the fees",
                         thresholds=[(10, 8), (20, 28), (30, 46), (40, 63), (50, 80), (60, 92), (70, 100)]),
            SectorMetric("roe", "ROE", 0.14, "high", "higher_is_better", "%",
                         "Return on the owners' equity. The business needs little capital, so 25% and more is usual",
                         thresholds=[(5, 5), (10, 22), (15, 42), (20, 58), (25, 73), (32, 88), (40, 100)]),
            SectorMetric("pe_ratio", "Price-to-Earnings (P/E)", 0.06, "low", "neutral", "x",
                         "Price against Screener's earnings for the last four quarters",
                         thresholds=[(0, 45), (15, 80), (25, 78), (35, 62), (45, 45), (60, 25), (90, 5)]),
        ]

    def red_flag_rules(self) -> list[SectorRedFlag]:
        return [
            SectorRedFlag("aum_growth_yoy < 0", "MEDIUM", "Assets Managed Are Shrinking",
                          "The quarter's average assets are below those of a year ago, and fees follow assets."),
            SectorRedFlag("revenue_cagr_3y < 5", "MEDIUM", "Weak Fee Growth", "Fees grew by less than 5% a year over three years."),
            SectorRedFlag("ebitda_margin < 35", "MEDIUM", "Low Operating Margin for an Asset Manager",
                          "Costs take more than 65% of the fees; large managers keep well over half."),
        ]
