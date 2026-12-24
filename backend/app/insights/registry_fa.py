"""The rules of phase A4: the Full analysis tabs and the chart page's Financials, Business, Quality and Forecast screens. The classes and
limits are the app's own (fundamental/calculations, fundamental/sectors, fundamental/ratios). Order of authority for a limit: lenders are
exempt, then the industry's own rule, then the sentence about a finance arm, then the general rule."""
from __future__ import annotations

from .rule import Pair, Rule, Threshold

# page -> the rules it uses, in the order a reader needs them
PAGES = {
    "fa.overview": "REVENUE_GROWTH MARGIN_DIRECTION RETURNS VALUATION_PEERS MOAT OWNERSHIP CHANGE_LOG",
    "fa.editorial": "REVENUE_GROWTH PROFIT_VS_REVENUE MARGIN_DIRECTION RETURNS CASH_CONVERSION LEVERAGE QUARTER VALUATION_PEERS OWNERSHIP RISKS",
    "fa.financials": "REVENUE_GROWTH PROFIT_VS_REVENUE RETURNS CASH_CONVERSION LEVERAGE INTEREST_COVER",
    "fa.quarterly": "QUARTER QUARTER_FLAGS",
    "fa.kpis": "COMPANY_KPI",
    "fa.lender": "LENDER_QUALITY",
    "fa.pl": "PROFIT_VS_REVENUE MARGIN_DIRECTION EARNINGS_MIX",
    "fa.balance": "LEVERAGE WORKING_CAPITAL RETURNS BALANCE_FLAGS",
    "fa.cash": "CASH_CONVERSION FCF_PATTERN CASH_PATTERNS",
    "fa.scores": "SCORE_PARTS PIOTROSKI VALUATION_PEERS PE_HISTORY",
    "fa.sector": "INDUSTRY_RULES PEER_POSITION LENDER_QUALITY",
    "fa.peers": "VALUATION_PEERS PEER_POSITION",
    "fa.risks": "RISKS INTEREST_COVER",
    "fa.news": "NEWS_COUNT",
    "fa.calendar": "RESULTS_HISTORY",
    "fa.concall": "GUIDANCE",
    "fa.deep": "DEEP_VALUES RISKS",
    "chart.financials": "REVENUE_GROWTH MARGIN_DIRECTION QUARTER LEVERAGE CASH_CONVERSION",
    "chart.business": "MOAT RETURNS OWNERSHIP",
    "chart.quality": "MOAT PE_HISTORY RETURNS",
    "chart.forecast": "RESULTS_HISTORY",
}
PART = {
    "REVENUE_GROWTH": ("growth", "Growth"), "PROFIT_VS_REVENUE": ("growth", "Growth"), "MARGIN_DIRECTION": ("margins", "Margins"), "RETURNS": ("returns", "Return on capital"),
    "CASH_CONVERSION": ("cash", "Cash"), "FCF_PATTERN": ("cash", "Cash"), "CASH_PATTERNS": ("cash_checks", "The app’s cash checks"), "LEVERAGE": ("debt", "Debt"), "INTEREST_COVER": ("debt", "Debt"),
    "WORKING_CAPITAL": ("working", "Money tied up in the business"), "BALANCE_FLAGS": ("balance_checks", "The app’s balance-sheet checks"), "INDUSTRY_RULES": ("industry", "The industry’s own checks"),
    "PEER_POSITION": ("peers", "Among comparable companies"), "VALUATION_PEERS": ("price", "Price against earnings"), "PE_HISTORY": ("price", "Price against earnings"), "QUARTER": ("quarter", "The latest quarter"),
    "QUARTER_FLAGS": ("quarter_checks", "The app’s quarterly checks"), "EARNINGS_MIX": ("mix", "Where profit comes from"), "LENDER_QUALITY": ("lender", "As a lender"), "SCORE_PARTS": ("score", "The score"),
    "PIOTROSKI": ("nine", "Nine yes-or-no checks"), "MOAT": ("moat", "Signs of a lasting advantage"), "RISKS": ("risks", "Risks and past improvements"), "CHANGE_LOG": ("changes", "Since the analysis before"),
    "GUIDANCE": ("call", "What management said"), "OWNERSHIP": ("owners", "Who holds the shares"), "RESULTS_HISTORY": ("results", "Past results days"), "COMPANY_KPI": ("kpi", "The company’s own measures"),
    "DEEP_VALUES": ("methods", "Valuation methods"), "NEWS_COUNT": ("news", "News"),
}


def part(rule: str) -> str:
    return PART[rule.removeprefix("FA_").removesuffix("_001")][0]


def _rule(key: str, title: str, inputs: str, formula: str, needs: str, thresholds: tuple[Threshold, ...], evidence: str, against: str, missing: str, grade: str, say: dict[str, str], limit: str,
          tests: tuple[str, ...], silent: tuple[str, ...] = ()) -> Rule:
    return Rule(f"FA_{key}_001", 1, title, tuple(p for p, rules in PAGES.items() if key in rules.split()), inputs, formula, needs, thresholds, evidence, against, missing, grade, say, limit, tests, silent=silent)


def _app(why: str, key: str = "") -> Threshold:
    return Threshold(key, "app", why)


_WAYS = {"UP": "rose {%s}", "DOWN": "fell {%s}", "SAME": "did not change"}


def _quarter() -> dict[str, str]:
    """Sales and profit in one sentence, for each pair of directions."""
    start = "In the quarter to {quarter}, {income} "
    out = {f"SALES_{a}_PROFIT_{b}": start + sales.replace("%s", "sales") + " and net profit " + profit.replace("%s", "profit") + " from a year earlier." for a, sales in _WAYS.items() for b, profit in _WAYS.items()}
    return out | {f"SALES_{a}_PROFIT_LOSS": start + sales.replace("%s", "sales") + " from a year earlier. Net profit was {now} against {then}, and a percentage of a loss means nothing." for a, sales in _WAYS.items()}


_SPAN = "over {span}"
_LIMITS = (_app("debt/equity limits in the industry's own rules (fundamental/sectors)"), _app("0.75 and 3.0 where the industry has none (balance_sheet_intelligence/red_flags.py)"))
_DEBT = "Debt is {ratio} times equity on the {date} balance sheet"

RULES = (
    _rule("REVENUE_GROWTH", "Revenue growth", "3-year yearly growth of revenue; the latest year's growth", "latest year − yearly rate over the span", "positive first and last values; the real number of years used",
          (_app("5 points, the band of framework/trend.py", "fa_growth_gap"),), "both rates, revenue of the years", "mergers and demergers in the span", "named, with the reason", "A",
          {"FASTER": "{income} grew {rate} a year " + _SPAN + " and {latest} in the last one, so growth has picked up.", "SLOWER": "{income} grew {rate} a year " + _SPAN + " and {latest} in the last one, so growth has slowed.",
           "STEADY": "{income} grew {rate} a year " + _SPAN + " and {latest} in the last one, about the same pace.", "FELL_LAST": "{income} grew {rate} a year " + _SPAN + ", but fell {latest} in the last one.",
           "GREW_LAST": "{income} shrank {rate} a year " + _SPAN + ", but grew {latest} in the last one.", "SHRINKING": "{income} shrank {rate} a year " + _SPAN + " and {latest} in the last one.",
           "ONE_YEAR": "Only two years are stored. {income} changed by {latest} between them."},
          "Growth can come from buying another company. The figures here do not separate that.", ("two years under a three-year name", "a negative start", "a lender: income, not sales"), silent=("NOT_COMPUTED",)),
    _rule("PROFIT_VS_REVENUE", "Profit growth against revenue growth", "yearly growth of profit and of revenue over the same years", "difference in points", "both rates on one span",
          (_app("1 point, the margin band in pl_intelligence/margin_trends.py", "fa_profit_gap"),), "both rates", "other income, a tax change", "silent, with the reason", "A",
          {"FASTER": "Net profit changed by {profit} a year " + _SPAN + ", against {revenue} for {income}. Profit did better.", "SLOWER": "Net profit changed by {profit} a year " + _SPAN + ", against {revenue} for {income}. Profit did worse.",
           "SAME": "Net profit changed by {profit} a year " + _SPAN + ", about the same as {income} at {revenue}."},
          "Growth out of a loss has no meaning as a percentage and is not given.", ("loss to profit", "a difference of 0.9 and 1.0 point"), silent=("NOT_COMPUTED",)),
    _rule("MARGIN_DIRECTION", "Direction of margins", "operating and net margin of the last four fiscal years", "pl_intelligence/margin_trends.py", "two fiscal years",
          (_app("1 point; up and down at 3 points of spread (margin_trends.py)"),), "margin at both ends", "the latest quarters moving the other way", "silent", "A",
          {"EXPANSION": "{margin} rose from {from_value} to {to_value} between {from_year} and {to_year}.", "COMPRESSION": "{margin} fell from {from_value} to {to_value} between {from_year} and {to_year}.",
           "STABLE": "{margin} stayed about the same: {from_value} in {from_year} and {to_value} in {to_year}.", "VOLATILE": "{margin} went up and down between {from_year} and {to_year}, from {from_value} to {to_value}, without one direction."},
          "Other pages of the app judge margins over other spans, so their words can differ. This one names its years.", ("three years", "a lender: no operating margin", "a change of exactly 1 point")),
    _rule("RETURNS", "Return on capital", "ROCE as Screener prints it, by year", "latest − average of up to five years", "four years", (Threshold("fa_roce_gap", "choice", "three points is more than ordinary rounding and small yearly moves"), Threshold("fa_roce_gap_pct", "choice", "for a low ROCE three points is most of it, so a quarter of the average counts as well")),
          "ROCE of each year", "debt that lifts another ratio, return on equity", "silent for lenders", "A",
          {"ABOVE": "ROCE is {roce}, above its average of {average} over {years} years.", "BELOW": "ROCE is {roce}, below its average of {average} over {years} years.", "NEAR": "ROCE is {roce}, close to its average of {average} over {years} years."},
          "What is a normal level depends on the industry, so none is given here.", ("a lender", "three years only")),
    _rule("CASH_CONVERSION", "Profit turned into cash", "operating cash flow; profit before working-capital changes; three-year sums of cash flow and net profit", "cash_flow_intelligence/conversion.py", "a profit in the year",
          (_app("50 and 90% (conversion.py)"),), "both ratios by their full names", "one weak year inside strong ones", "silent for lenders and insurers, with the reason", "A",
          {k + tail: "Operating cash flow was {share} of profit before working-capital changes in {year}" + word + after for k, word in (("STRONG", ""), ("ADEQUATE", ""), ("WEAK", ", under the {limit} the app asks for"))
           for tail, after in (("", ". Over {span} it was {long} net profit."), ("_ONLY", "."))},
          "The app uses several cash ratios with different limits, so each is given by its full name.", ("a lender", "no profit", "49.9 and 50%")),
    _rule("FCF_PATTERN", "Free cash flow over the years", "sign of free cash flow in each year; capital spending", "cash_flow_intelligence/fcf.py", "two years", (Threshold("", "def", "every year, no year, or some of them"),),
          "years positive; capital spending of the latest year", "heavy capital spending, which can explain negative years", "silent for lenders", "A",
          {"ALL": "Free cash flow was positive in all {years} years on record.", "SOME": "Free cash flow was positive in {positive} of {years} years.", "NONE": "Free cash flow was negative in all {years} years on record."},
          "Negative free cash flow while a company builds capacity is not weakness by itself.", ("a lender", "one year", "all negative")),
    _rule("CASH_PATTERNS", "Cash-flow warnings and patterns", "flags and patterns with their stored evidence", "red_flags.py and forensic_patterns.py in cash_flow_intelligence", "the stored figures", (_app("as in those modules"),),
          "the stored sentence", "a strong conversion beside a warning", "a check without figures is listed as not tested", "B",
          {"FOUND": "{evidence}.", "NONE": "None of the app’s cash-flow warnings and patterns is showing."}, "A pattern is a reason to look closer. None of them shows that figures were changed.", ("none", "a lender", "a check without figures")),
    _rule("LEVERAGE", "Debt against equity", "debt ÷ equity; cash; borrowings one and three years before; a finance arm", "balance_sheet_intelligence", "a balance sheet with its date", _LIMITS, "ratio, limit and where it comes from",
          "interest cover; a finance arm, which explains part of the debt", "silent for lenders, with the reason", "A",
          {"NET_CASH": "Cash is larger than borrowings on the {date} balance sheet. Debt is {ratio} times equity.", "NO_DEBT": "There are no borrowings on the {date} balance sheet.", "WITHIN": _DEBT + ", within {whose} limit of {limit}.", "WITHIN_ITS_OWN": _DEBT + ", within this industry’s limit of {limit} though over the app’s general one of {general}.",
           "ABOVE": _DEBT + ", over {whose} limit of {limit}.", "FAR_ABOVE": _DEBT + ", far over {whose} limit of {limit}.", "NEGATIVE_EQUITY": "Losses have used up all equity on the {date} balance sheet, so debt against equity means nothing.",
           "FINANCE_ARM": "{arm}"},
          "The app holds several limits for this ratio. The one used is named.", ("a lender", "a finance arm", "an industry limit and none", "negative equity")),
    _rule("INTEREST_COVER", "Interest cover", "(profit before tax + interest) ÷ interest", "as stored", "interest above zero", (_app("2 times, and 1 time for a serious one (pipeline/risks_catalysts.py)"),), "the ratio", "large other income in the profit",
          "silent for lenders, with the reason", "A",
          {"LOSS": "The company made a loss even before interest.", "UNDER_ONE": "Profit before interest covers only {cover} times the interest bill, so it does not pay for it.",
           "UNDER_TWO": "Profit before interest covers {cover} times the interest bill, under the {limit} the app asks for.", "COVERED": "Profit before interest covers the interest bill {cover} times."},
          "Other income counts as profit here.", ("no interest", "a lender", "1.99 and 2.0")),
    _rule("WORKING_CAPITAL", "Money tied up in the business", "receivable, inventory and payable days of two years", "cash cycle = receivable + inventory − payable days", "two fiscal years on one basis",
          (Threshold("fa_cycle_pct", "choice", "a tenth of the cycle"), Threshold("fa_cycle_days", "choice", "a change of a day or two is rounding")), "days at both ends", "revenue growing faster", "silent for lenders, with the reason", "B",
          {"LONGER": "The cash cycle went from {from_days} to {to_days} days between {from_year} and {to_year}, so more money is tied up. {item} days moved most.",
           "SHORTER": "The cash cycle went from {from_days} to {to_days} days between {from_year} and {to_year}, so less money is tied up. {item} days moved most.", "SAME": "The cash cycle is about the same: {from_days} days in {from_year} and {to_days} in {to_year}."},
          "Days are worked out from closing balances, so a year-end that is not typical moves them.", ("a lender", "a service company without inventory", "a negative cycle")),
    _rule("BALANCE_FLAGS", "Balance-sheet checks", "the flags with their figures", "balance_sheet_intelligence/red_flags.py", "the stored figures", (_app("as in the module"),), "the stored sentence", "none", "checks that cannot run are listed", "B",
          {"FOUND": "{evidence}.", "NONE": "{tested} could be made, and nothing was found.", "ONLY_DEBT": "Apart from debt, {tested} could be made, and nothing was found.", "ONE_TEST": "For a lender or insurer the app checks only that assets equal liabilities, and they do.", "NOT_TESTED": "Not checked, because the app does not have the figures: {names}."},
          "“Nothing found” covers only the checks that could be made.", ("none, with the untested ones named", "a lender")),
    _rule("INDUSTRY_RULES", "The industry's own checks", "the rules of the company's industry framework, each with the actual figure", "the conditions in fundamental/sectors", "a framework other than the general one", (_app("each framework's own"),),
          "the framework's own sentence, figure and limit", "the same ratio standing well among peers", "a missing figure is not tested, never fine", "B",
          {"UNDER": "{measure} is {actual}, under the {limit} the app uses for this industry.", "OVER": "{measure} is {actual}, over the {limit} the app uses for this industry.", "NAMED": "The app’s check “{title}” is met.",
           "NONE": "{tested} for this industry could be made, and nothing was found.", "NOT_TESTED": "{count} of the industry’s checks could not be made, because the figures are missing: {names}."},
          "A limit is the app’s own rule of thumb for the industry, not a standard.", ("one rule per kind of framework", "a missing figure", "the general framework")),
    _rule("PEER_POSITION", "A ratio among comparable companies", "ratio, median and number of peers", "fundamental/ratios/context.py", "same business model, basis and year-end", (_app("a median needs 4 peers, a place needs 10 and an approved business model"),),
          "ratio, median, number of peers", "a peer with an unusual year", "too few peers: said, with the count", "B",
          {"MEDIAN_ONLY": "{ratio} is {value}, against a median of {median} for {peers} comparable companies.", "LOWER": "{ratio} is {value}, in the lowest third of {peers} comparable companies. Their median is {median}.",
           "MIDDLE": "{ratio} is {value}, in the middle third of {peers} comparable companies. Their median is {median}.", "UPPER": "{ratio} is {value}, in the highest third of {peers} comparable companies. Their median is {median}.",
           "TOO_FEW": "Only {peers} comparable companies have figures for the same year, too few for a median."},
          "Highest and lowest are places, not good and bad.", ("3, 4, 9 and 10 peers", "a model nobody approved")),
    _rule("VALUATION_PEERS", "Price against earnings and peers", "P/E as Screener gives it; the peers' market value ÷ their earnings", "gap to the peers", "a profit; 4 peers with a P/E",
          (Threshold("fa_pe_gap_pct", "choice", "a fifth"), _app("fewer peers than a median needs", "fa_pe_peers")), "P/E, peers' figures, number of peers", "higher growth or returns than the peers", "a loss: said, with the reason", "B",
          {"ABOVE": "The P/E is {pe}, above the {peer} of {count} peers taken together.", "BELOW": "The P/E is {pe}, below the {peer} of {count} peers taken together.", "IN_LINE": "The P/E is {pe}, close to the {peer} of {count} peers taken together.",
           "ABOVE_BOOK": "The price is {pe} times book value, above the peers’ median of {peer}.", "BELOW_BOOK": "The price is {pe} times book value, below the peers’ median of {peer}.", "IN_LINE_BOOK": "The price is {pe} times book value, close to the peers’ median of {peer}.",
           "NOT_MEANINGFUL": "There is no P/E. {reason}.", "FEW_PEERS": "The P/E is {pe}. Too few peers have one to compare with."},
          "A lower figure than the peers’ does not make a share cheap.", ("a loss", "3 peers", "a lender: book value leads")),
    _rule("PE_HISTORY", "P/E against its own past", "weekly P/E of the last three years", "share of the readings that were lower", "104 weeks", (_app("two years of weeks (calculations/valuation_bands.py)"), Threshold("", "def", "lowest and highest quarter")),
          "range, number of readings", "profit that has changed a lot", "weeks after a loss year are left out", "B",
          {k: "On the last yearly profit the P/E is {pe}, higher than {place} of its weekly readings of the past {years} years" + tail for k, tail in (("LOW", ", so it is low for this share."), ("USUAL", ", so it is usual for this share."), ("HIGH", ", so it is high for this share."))},
          "This P/E uses the yearly profit known in each week, so it differs from Screener’s. A changed business makes its own past a poor guide.", ("loss years", "103 and 104 weeks"), silent=("NOT_ENOUGH",)),
    _rule("QUARTER", "The latest quarter", "sales, profit and margin against the same quarter a year ago; four quarters against the four before", "quarterly_intelligence", "five quarters; eight for the four-quarter comparison",
          (_app("1 point for margins (margin_trends.py)", "fa_margin_same"),), "both values", "margins over the years pointing the other way", "a loss: both amounts, no percentage", "A",
          _quarter() | {"MARGIN_UP": "The operating margin was {now}, up from {then} a year earlier.", "MARGIN_DOWN": "The operating margin was {now}, down from {then} a year earlier.", "MARGIN_SAME": "The operating margin was {now}, about the same as {then} a year earlier.",
                        "FOUR": "The last four quarters together: {income} {sales} and net profit {profit} against the four before."},
          "The change from the quarter before depends on the season, so it is not given.", ("a loss a year ago", "a lender", "four quarters only")),
    _rule("QUARTER_FLAGS", "Quarterly checks", "the flags with their stored sentences", "quarterly_intelligence/flags.py", "as in the module", (_app("margin 3 points; other income 25% of profit before tax; tax rate 5 points"),), "the stored sentence", "none", "silent", "B",
          {"FOUND": "{evidence}.", "NONE": "None of the app’s quarterly checks is met in the quarter to {quarter}.", "EARLIER": "Earlier quarters on this page have {count} more."}, "For a lender or insurer only the tax rate is checked.", ("each flag", "a lender")),
    _rule("EARNINGS_MIX", "Where profit comes from", "other income ÷ profit before tax; the parent company's share of group revenue", "earnings_quality.py and standalone_consolidated.py", "a profit before tax", (_app("25% (quarterly_intelligence/flags.py)"),),
          "the shares", "a one-off gain", "silent for lenders and insurers, with the reason", "B",
          {"MOSTLY_CORE": "Other income made up {share} of profit before tax in {year}.", "LEANS": "Other income made up {share} of profit before tax in {year}. The app flags anything from {limit}.", "PARENT_SHARE": "The parent company alone earned {share} of the group’s revenue.",
           "STANDALONE": "The company files no group accounts, so these are its own figures."}, "One-off gains are part of other income and are not separated here.", ("24.9 and 25%", "a company without group accounts")),
    _rule("LENDER_QUALITY", "Banks and lenders", "return on assets and equity, bad loans, payout, growth of the balance sheet", "bank_roe_engine.py; the framework's stored figures", "a lender", (Threshold("", "def", "growth against return on equity × share of profit kept"),), "each ratio",
          "return on equity lifted by borrowing", "a missing ratio is left out", "B",
          {"BOTH": "Return on assets is {roa} and {gnpa} of loans are bad (gross NPA).", "ROA": "Return on assets is {roa}. No bad-loan ratio is stored.", "FUNDED": "At this return and payout, profit alone can fund growth of {self} a year. The balance sheet grew {growth}, less than that.",
           "NEEDS_CAPITAL": "At this return and payout, profit alone can fund growth of {self} a year. The balance sheet grew {growth}, more than that."},
          "The return here is one quarter times four. The page’s ten-year simulation is your own scenario, so it is not summarised.", ("a bank", "a finance company", "an insurer: silent")),
    _rule("SCORE_PARTS", "What the score is made of", "six parts and their weights; points taken off", "calculations/scoring.py", "the stored scores", (Threshold("", "def", "highest and lowest part"),), "each part and its weight", "none", "a part without figures is named", "B",
          {"PARTS": "The score is {score} of {most}. Its strongest part is {best}, at {best_score}, and its weakest {weak}, at {weak_score}.", "NO_DATA": "{names} had no figures. The app puts {neutral} in its place, which says nothing about the company.", "DEDUCTED": "The app cut the score by {points}: {reasons}."},
          "The weights depend on the industry, so scores of two industries are not alike.", ("a part at 50 with and without figures", "a lender")),
    _rule("PIOTROSKI", "Nine yes-or-no checks", "Piotroski's checks passed and available", "calculations/engine.py", "two fiscal years", (_app("7 and 4 of 9, the page's colours"),), "each check", "none", "a check without figures is not counted as failed", "B",
          {"ALL": "All {available} checks that could be made pass.", "SOME": "{passed} of {available} checks pass. Not passed: {failed}."}, "Made for industrial companies, so it is left out for lenders and insurers.", ("7 of 7 available", "a lender"), silent=("NOT_ENOUGH",)),
    _rule("MOAT", "Signs of a lasting advantage", "seven tests with their evidence", "calculations/capital_quality.py", "five points that could be tested", (_app("as in the module"),), "each test's figures", "the tests not passed", "silent", "C",
          {"WIDE": "{passed} of {tested} tests for a lasting advantage pass, which the app calls wide.", "SOME": "{passed} of {tested} tests for a lasting advantage pass, which the app calls some evidence.", "LITTLE": "{passed} of {tested} tests for a lasting advantage pass, which the app calls little evidence."},
          "Based on past figures only. One test counts double, so the app’s word does not follow from the count alone.", ("4 and 5 points", "a lender"), silent=("NOT_ENOUGH",)),
    _rule("RISKS", "Risks and past improvements", "stored risks and catalysts", "pipeline/risks_catalysts.py; bie/editorial.py", "a stored analysis", (_app("as in the modules"),), "the stored sentence", "none", "an empty list is said", "B",
          {"RISK": "{title}: {text}", "IMPROVED": "Past improvement. {title}: {text}", "NONE": "The app lists no risk. That does not mean the risk is low."}, "“Catalyst” on this page means a past improvement, not a coming event.", ("an empty list", "the same risk from two sources", "a lender")),
    _rule("CHANGE_LOG", "What changed since the analysis before", "two stored analyses", "reporting/change_log.py", "two analyses", (_app("1 point for scores, 3% for figures"),), "each change", "a changed method", "says when there is only one", "A",
          {"CHANGED": "Since the analysis of {date}: {changes}.", "UNCHANGED": "Nothing that the app tracks has changed since the analysis of {date}.", "METHOD": "The app worked its figures out differently in the analysis of {date}, so part of any difference is the method, not the company.",
           "NEW_RISK": "Listed as a risk now and not then: {names}.", "GONE_RISK": "Listed as a risk then and not now: {names}.", "FIRST": "This is the first stored analysis, so there is nothing to compare it with."},
          "A risk that is no longer listed may only have lost its figures.", ("a changed method", "one analysis")),
    _rule("GUIDANCE", "What management said", "figures given on the latest call, with period and quote", "interpretation/concall_report_data.py", "a transcript; two for a change", (Threshold("", "def", "as the stored status"),), "the quote", "a later quarter that already differs", "says when there is no transcript", "B",
          {k + tail: "On {topic}, management said {figure}" + when + how for k, how in (("RAISED", ", higher than on the call before."), ("LOWERED", ", lower than on the call before."), ("REPEATED", ", as on the call before."), ("NEW", ".")) for tail, when in (("", " for {period}"), ("_UNDATED", ""))}
          | {"NO_FIGURE": "The stored call holds no target with a figure.", "TONE": "Against the call before: {changes}.", "NO_TRANSCRIPT": "No earnings call is stored for this company."},
          "The app does not check whether such targets were met later.", ("one transcript", "a target without a period")),
    _rule("OWNERSHIP", "Who holds the shares", "promoter, foreign and domestic institution holding by quarter", "change over four quarters", "two quarters", (Threshold("fa_holding_pts", "choice", "one point of all shares"),), "holding in each quarter", "a share issue in between", "silent", "A",
          {"ROSE": "{holder} went from {from_share} to {to_share} between {from_quarter} and {to_quarter}.", "FELL": "{holder} went from {from_share} down to {to_share} between {from_quarter} and {to_quarter}.", "SAME": "{holder} hold {to_share}, about the same as in {from_quarter}."},
          "Why a holding changed is not known.", ("a new issue", "one quarter only")),
    _rule("RESULTS_HISTORY", "How the share moved on past results days", "move against the Nifty on the last 12 results days", "fundamental/results/reaction.py", "four results days", (_app("four"),), "typical and largest moves", "none", "says when there are too few", "C",
          {"COUNT": "On its last {count} results days the share did better than the Nifty {ahead} times. Its typical move against the Nifty was {typical}.", "TOO_FEW": "Fewer than {need} results days can be read, too few to describe.",
           "NEXT": "The next results date is {date}, as filed with NSE.", "NEXT_ESTIMATE": "The next results are estimated for {date}. The company has not confirmed that date."},
          "Past results days say nothing about the next one. The odds model on the page is left out for that reason.", ("3 and 4 days", "an estimated date")),
    _rule("COMPANY_KPI", "The company's own measures", "measure, period, value and unit from the company's filing", "the latest period against the same period a year before", "two periods of one kind", (Threshold("", "def", "same measure, unit and kind of period"),), "both values and the page they are on",
          "a definition the company changed", "a single value is left out", "B",
          {"CHANGED": "{measure}: {value} in {period}, against {earlier} a year earlier.", "SAME": "{measure}: {value} in {period}, the same as a year earlier.", "SINGLE": "The filing gives {count}, none of them with a value for the same period a year earlier.", "NOT_READ": "No filing of this company has been read for its own measures."},
          "Definitions are the company’s own, so they are not compared between companies.", ("a changed unit", "a half-year against a full year")),
    _rule("DEEP_VALUES", "Spread between valuation methods", "value per share by each method, base case", "highest ÷ lowest", "a built deep report", (_app("1.5 and 2 times (bie/editorial.py)"),), "each method and its weight", "a method that was left out", "says when no report is built; never builds one", "C",
          {"CLOSE": "The {count} methods give {low} to {high} a share, close to each other.", "WIDE": "The {count} methods give {low} to {high} a share, a spread of {spread} times.", "VERY_WIDE": "The {count} methods give {low} to {high} a share, a spread of {spread} times. The app calls that very wide.",
           "NEGATIVE": "One method gives a negative value, {low} a share, and the highest gives {high}. The methods do not agree.", "CHANGED_INPUTS": "{changed} of the report’s inputs were changed by you.", "ONE_METHOD": "Only one method could be used, so there is no spread.", "NOT_BUILT": "No deep report has been built for this company."},
          "These come from a model. They are not a fair value, and they are not compared with the price here.", ("a method left out", "a negative value", "no report: none is built")),
    _rule("NEWS_COUNT", "News in the period", "number of stored stories and their dates", "counts", "none", (Threshold("", "def", "a count"),), "dates", "none", "says when there are none", "A",
          {"COUNT": "{count} stories are stored, from {since} to {latest}. {recent} of them are from the last {days} days.", "NONE": "No stories are stored for this company."}, "Headlines are other people’s text. They are not summarised and never given as a reason for a move.", ("a headline that holds an instruction",)),
)

SECTIONS = {page: (*dict.fromkeys(PART[r] for r in rules.split()), ("conflicts", "Conflicting")) for page, rules in PAGES.items()}
PAIRS = (
    Pair("conflicts", "FA_MARGIN_DIRECTION_001", "FA_QUARTER_001", (("EXPANSION", "MARGIN_DOWN"), ("COMPRESSION", "MARGIN_UP"))),
    Pair("conflicts", "FA_LEVERAGE_001", "FA_INTEREST_COVER_001", (("ABOVE", "COVERED"), ("FAR_ABOVE", "COVERED"), ("WITHIN", "UNDER"), ("NO_DEBT", "UNDER"), ("NET_CASH", "UNDER"))),
    Pair("conflicts", "FA_PROFIT_VS_REVENUE_001", "FA_CASH_CONVERSION_001", (("FASTER", "WEAK"),)),
)
