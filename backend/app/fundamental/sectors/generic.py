"""The framework for an industry that has none of its own: brokers, exchanges, holding and other financial companies, education and
trading companies. General measures, judged against general levels.

Until 23 Dec 2026 the measures had no levels, so every one of them read "N/A" beside its value."""
from app.fundamental.sectors.base import SectorFramework, SectorMetric

# Client money and margin funding sit on these balance sheets: borrowings, cash flow and current ratio do not mean what they
# mean for a company that makes or sells things.
_FINANCIAL = ["Stockbroking & Allied", "Financial Institution", "Financial Products Distributor", "Investment Company", "Other Financial Services",
              "Exchange and Data Platform", "Depositories, Clearing Houses and Other Intermediaries", "Other Capital Market related Services"]


class GenericSector(SectorFramework):
    sector_name = "Generic"
    sector_aliases = []

    def key_metrics(self) -> list[SectorMetric]:
        return [
            SectorMetric("revenue_cagr_3y", "Revenue CAGR (3Y)", 0.12, "high", "higher_is_better", "%",
                         "Growth in sales a year, over three years",
                         thresholds=[(0, 10), (5, 30), (10, 55), (15, 72), (20, 86), (25, 95), (30, 100)]),
            SectorMetric("ebitda_margin", "EBITDA Margin", 0.15, "high", "higher_is_better", "%",
                         "Operating profit as a share of sales",
                         thresholds=[(0, 5), (5, 25), (10, 45), (15, 60), (20, 74), (28, 88), (35, 100)]),
            SectorMetric("pat_margin", "PAT Margin", 0.10, "high", "higher_is_better", "%",
                         "Net profit as a share of sales",
                         thresholds=[(0, 5), (3, 28), (6, 48), (10, 66), (15, 82), (20, 92), (25, 100)]),
            SectorMetric("roce", "ROCE", 0.15, "high", "higher_is_better", "%",
                         "Screener's return on capital employed",
                         thresholds=[(0, 5), (6, 25), (10, 42), (15, 62), (20, 78), (25, 90), (32, 100)]),
            SectorMetric("roe", "ROE", 0.10, "high", "higher_is_better", "%",
                         "Return on the owners' equity",
                         thresholds=[(0, 5), (6, 25), (10, 42), (14, 60), (18, 76), (22, 88), (28, 100)]),
            SectorMetric("debt_to_equity", "D/E", 0.10, "high", "lower_is_better", "x",
                         "Borrowings against the owners' equity",
                         thresholds=[(0, 100), (0.3, 88), (0.6, 74), (1.0, 56), (1.5, 38), (2.5, 16), (4.0, 0)], not_for=_FINANCIAL),
            SectorMetric("fcf_to_pat", "FCF/PAT", 0.10, "high", "higher_is_better", "%",
                         "Cash left after capital spending, against net profit",
                         thresholds=[(-50, 0), (0, 22), (30, 45), (60, 66), (90, 84), (120, 100)], not_for=_FINANCIAL),
            SectorMetric("cfo_to_pat", "CFO/PAT", 0.08, "medium", "higher_is_better", "%",
                         "Cash from operations, against net profit",
                         thresholds=[(0, 5), (40, 28), (70, 52), (90, 70), (110, 86), (140, 100)], not_for=_FINANCIAL),
            SectorMetric("current_ratio", "Current Ratio", 0.05, "medium", "higher_is_better", "x",
                         "Short-term assets against short-term dues",
                         thresholds=[(0.6, 10), (0.9, 32), (1.2, 55), (1.5, 72), (2.0, 88), (3.0, 100)], not_for=_FINANCIAL),
            SectorMetric("interest_coverage", "Interest Coverage", 0.05, "medium", "higher_is_better", "x",
                         "Times the year's profit covers the interest",
                         thresholds=[(1, 5), (2, 28), (3.5, 50), (6, 70), (10, 86), (20, 100)], not_for=_FINANCIAL),
        ]
