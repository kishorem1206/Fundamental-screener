"""The rules of phase A6: the Portfolio pages. They read private data, so every one is `private`: fixed sentences only, and nothing is
ever put into a request to a model. They describe the person's own figures and never say what to do with a holding."""
from __future__ import annotations

from .rule import Pair, Rule, Threshold

_EXACT = (Threshold("", "def", "counts and plain arithmetic on the person's own figures"),)
_ENOUGH = Threshold("test_trades", "app", "20 closed trades, as the app's strategy tests ask")
_LIMIT = Threshold("", "app", "the limit in the Portfolio settings, or the app's own default (portfolio/analysis.py)")
_TRADES = "What is missing from the trade record is missing here."


def _rule(id: str, title: str, pages: tuple[str, ...], inputs: str, formula: str, needs: str, thresholds: tuple[Threshold, ...], evidence: str, against: str, missing: str, grade: str,
          say: dict[str, str], limit: str, tests: tuple[str, ...]) -> Rule:
    return Rule(id, 1, title, tuple(f"pf.{p}" for p in pages), inputs, formula, needs, thresholds, evidence, against, missing, grade, say, limit, tests, private=True)


RULES = (
    _rule("PF_DATA_GAPS_001", "Is the trade record complete", ("overview", "performance", "journal", "pnl", "intraday", "tradebook", "reconciliation", "stocks", "alpha", "benchmarks", "daily", "tax", "anomalies", "behaviour", "strategy"),
          "trading days never read, open items of the reconciliation, price jumps", "counts", "stored trades", _EXACT, "each kind of open item", "none", "not applicable", "A",
          {"COMPLETE": "No trading day and no item of the trade record is waiting for data.", "GAPS": "Still open: {names}. Figures worked out from trades may be off.",
           "JUMPS": "{count} between two trades have no split or bonus on record.", "NO_JUMPS": "No large price jump between two trades lacks a split or bonus on record."},
          "A day without data may simply be a day without trades. While something is open, findings from trades carry a lower grade.", ("no gaps", "one missing day", "a sale without a cost")),
    _rule("PF_CONCENTRATION_001", "Weight of the largest holdings", ("overview", "holdings", "holding-analytics", "heatmap"), "value of each stock, all accounts added together", "value ÷ value of all priced holdings", "a price for each holding",
          (_LIMIT,), "each weight and the limit", "none", "holdings without a price are counted and left out", "A",
          {"ABOVE_LIMIT": "{name} is the largest holding at {weight} of the shares held, above the limit of {limit} for one stock.", "WITHIN_LIMIT": "{name} is the largest holding at {weight} of the shares held, within the limit of {limit} for one stock.",
           "TOP": "The five largest holdings are {five} of the shares held and the ten largest {ten}.", "ONE": "{name} is {weight} of the shares held.", "NOT_HELD": "{name} is not among the shares held now."},
          "At today’s prices, for shares and ETFs held at brokers. Funds, cash and foreign shares are separate.", ("the same stock in two accounts", "a holding without a price")),
    _rule("PF_SECTOR_001", "Weight by sector", ("overview", "holding-analytics", "allocation"), "value of each sector", "value ÷ all equity", "a sector for each holding", (_LIMIT,), "each share and the limit", "none",
          "holdings without a sector are a line of their own", "A",
          {"ABOVE_LIMIT": "{sector} is {share} of {whole}, above the limit of {limit} for one sector.", "WITHIN_LIMIT": "{sector} is the largest sector at {share} of {whole}, within the limit of {limit} for one sector.",
           "UNCLASSIFIED_LARGE": "{share} of {whole} has no sector in the app, more than the limit for one sector."},
          "At today’s values. Funds and ETFs count in the whole but are not a sector.", ("no sector", "equity funds in the whole")),
    _rule("PF_CONTRIBUTION_001", "Which holdings make the result", ("overview", "holding-analytics", "stocks", "global"), "gain or loss of each holding", "the three largest ÷ all gains, and apart from that all losses", "seven or more on a side",
          (Threshold("", "def", "half is a majority. With six or fewer, three are half of them in any case"),), "the largest ones", "totals near zero", "silent", "A",
          {"GAINS_FEW": "Three of the {count} {what} in profit make {share} of all gains.", "GAINS_SPREAD": "Gains are spread: the three largest of {count} make {share} of them.",
           "LOSSES_FEW": "Three of the {count} {what} in loss make {share} of all losses.", "LOSSES_SPREAD": "Losses are spread: the three largest of {count} make {share} of them."},
          "Gains and losses are taken apart. A share of the net result would mislead.", ("a net result near zero", "gains and losses mixed", "six and seven on a side")),
    _rule("PF_TODAY_001", "The last day against the Nifty", ("overview", "daily"), "change of all holdings by value; the Nifty’s change", "difference in points", "both for the same session",
          (Threshold("pf_today_same", "choice", "closer than this the two are called about the same"),), "both changes", "holdings whose price has no date", "the two are not compared when their days differ", "B",
          {"AHEAD": "On {day} the holdings changed {mine} and the Nifty {nifty}, so they did better by {gap} points.", "BEHIND": "On {day} the holdings changed {mine} and the Nifty {nifty}, so they did worse by {gap} points.",
           "SAME": "On {day} the holdings changed {mine} and the Nifty {nifty}, about the same.", "DATES_DIFFER": "Most holdings by value have no dated price for {day}, so their change is not compared with the Nifty.",
           "PERIOD": "Holdings did better than the Nifty on {won} of {days} days."},
          "One day says little, and the reason is not known.", ("a holding without a day’s change", "prices of another day")),
    _rule("PF_REALISED_UNREALISED_001", "Booked and open results", ("overview", "holdings", "performance", "pnl", "stocks"), "profit booked by sales; gain or loss of what is still held", "portfolio/trade_reports.py", "stored trades and prices", _EXACT,
          "both figures with their dates", "none", "silent", "A",
          {"BOOKED": "Booked {range}: {way} {amount}.", "NO_SALES": "Nothing was sold {range}, so nothing is booked.", "OPEN": "Still open on {end}: {way} {amount}, {share} of its cost."},
          "The two are different things and are not added here. Before charges, and neither is a yearly return.", ("a period without sales", "a sale without a cost")),
    _rule("PF_BENCHMARK_001", "Return against the index", ("benchmarks",), "yearly return of the trades, and of the same cash in each index", "difference in points", "index prices from the first trade on",
          (Threshold("pf_index_same", "choice", "closer than this the two are called about the same"),), "each index with its rate and first day", "index prices that start after the first trade", "not compared", "B",
          {"AHEAD": "The trades returned {mine} a year. The same cash in the {index} would have returned {theirs}, {gap} points less.", "BEHIND": "The trades returned {mine} a year. The same cash in the {index} would have returned {theirs}, {gap} points more.",
           "SAME": "The trades returned {mine} a year, about the same as the same cash in the {index} at {theirs}.", "NOT_COMPARABLE": "The {index} is not compared: its stored prices start on {start}, after the first trade.",
           "COUNT": "The trades returned more than {beaten} of the {count} indices compared.", "MORE_THAN_ALL": "The trades returned more than each of the {count} indices compared.",
           "LESS_THAN_ALL": "The trades returned less than each of the {count} indices compared."},
          "Charges and dividends are left out on both sides. A higher return is not proof of skill.", ("index prices that start late", "no yearly return")),
    _rule("PF_PAYOFF_001", "Wins, losses and break-even", ("performance", "strategy", "journal", "intraday"), "win rate, average win, average loss, number of trades", "break-even rate = average loss ÷ (average win + average loss)", "20 closed trades",
          (_ENOUGH,), "both averages and both rates", "an incomplete trade record", "too few trades are said to be that", "B",
          {"ABOVE_BREAKEVEN": "{rate} of {count} {what} made money. With these average sizes {even} was enough to break even.", "BELOW_BREAKEVEN": "{rate} of {count} {what} made money. With these average sizes {even} was needed to break even.",
           "NO_LOSSES": "All {count} {what} made money, so there is no loss to compare with.", "NO_WINS": "None of the {count} {what} made money.", "TOO_FEW": "Only {count} {what} are closed, too few to read a win rate from."},
          "Before charges. A sale that was filled in parts can count as several trades.", ("no losing trades", "19 and 20 trades")),
    _rule("PF_DRAWDOWN_001", "Falls from a peak", ("performance", "allocation"), "largest fall with its days; volatility", "portfolio/trade_reports.py and portfolio/analysis.py", "for Allocation 120 days with prices for 70% of the value",
          (_LIMIT,), "the fall, its days, the limit", "none", "not given", "B",
          {"PLAIN": "The largest fall of the holding’s value was {fall}, from {peak} to {low}.",
           "ABOVE_TOLERANCE": "The largest fall of the holdings’ value was {fall}, from {peak} to {low}, more than the limit of {limit} for falls.", "WITHIN_TOLERANCE": "The largest fall of the holdings’ value was {fall}, from {peak} to {low}, within the limit of {limit} for falls.",
           "MIX_ABOVE": "Today’s mix of stocks would have fallen {fall} at most in the past year, from {peak} to {low}, more than the limit of {limit} for falls.", "MIX_WITHIN": "Today’s mix of stocks would have fallen {fall} at most in the past year, from {peak} to {low}, within the limit of {limit} for falls."},
          "The Performance page measures what was held on each day, without the effect of money put in or taken out. The Allocation page puts today’s weights on past prices, so its fall did not happen to you.", ("119 days", "the two falls named apart")),
    _rule("PF_CORRELATION_001", "Stocks that move together", ("review",), "daily changes of each pair of stocks held, past year", "correlation, portfolio/analysis.py", "60 common days",
          (Threshold("", "app", "0.8, max_correlation in portfolio/analysis.py"),), "each pair", "none", "pairs without 60 common days are counted", "B",
          {"PAIRS": "{pairs} of stocks moved closely together over the past year. The stocks in them are {weight} of equity.", "NONE": "No two of the stocks held moved closely together over the past year."},
          "Based on the past. Stocks often move more alike when the market falls.", ("59 and 60 common days", "one stock in two accounts")),
    _rule("PF_REVIEW_COUNTS_001", "What the review page lists", ("review",), "stocks over a limit, slow to exit, or without a score", "counts by reason", "the settings",
          (_LIMIT, Threshold("", "app", "a position above 10% of a typical day's traded value is slow to exit (portfolio/analysis.py)")), "the stocks for each reason", "none", "stocks without a score are named", "A",
          {"SOME": "Of the {all} stocks reviewed, {names}.", "NONE": "None of the {all} stocks reviewed is above a limit, slow to exit or without a score."},
          "The page’s action words are the app’s own labels and are not repeated here. They leave out tax and costs.", ("an action word in a reason", "one stock in two accounts")),
    _rule("PF_CHARGES_001", "Cost of trading", ("pnl",), "estimated charges, gross profit, value traded", "charges ÷ gross profit; charges ÷ value traded", "a gross profit for the first", _EXACT, "the parts of the charges", "none", "silent", "B",
          {"SHARE": "Estimated charges were {share} of gross profit and {turn} of the value traded.", "NOT_MEANINGFUL": "The trades made no gross profit {range}, so charges are only set against the value traded: {turn}."},
          "Worked out from published rates, not from contract notes. The daily figures on the page do not add up to its headline.", ("a gross loss",)),
    _rule("PF_TAX_001", "Use of the yearly exemption", ("tax",), "long- and short-term gains of the year", "long-term gain after losses set off ÷ the exemption", "the sales of the year",
          (Threshold("", "app", "₹1.25 lakh from FY 2024-25, ₹1 lakh before (portfolio/trade_engine.py)"),), "gains by kind", "intraday profit counted as a short-term gain", "sales waiting for a cost are counted", "C",
          {"SOME": "{share} of the long-term exemption for {year} is used.", "ALL": "The long-term exemption for {year} is fully used.", "UNUSED": "None of the long-term exemption for {year} is used, because no long-term gain is left after losses.",
           "PENDING": "{count} without a cost are left out of the gains."},
          "The app’s estimate, and it leaves out surcharge, cess and losses brought forward. Tax payable is not stated here.", ("a year without sales", "intraday lots")),
    _rule("PF_BUCKET_001", "Results by holding period and sector", ("behaviour", "alpha", "strategy"), "trades and profit of each group", "the group with the largest total profit", "20 trades in the group", (_ENOUGH,),
          "each group", "one trade that makes the group", "too few trades are said to be that", "C",
          {"PERIOD": "Trades held {name} made the most, {share} of what the holding periods in profit made, over {count} trades.", "SECTOR": "{name} made the most of all sectors, {share} of what the sectors in profit made, over {count} trades.",
           "TOO_FEW": "Among {groups}, {name} made the most, but on {count} only, too few to read into.", "NONE": "None of the {groups} made money in total."},
          "By total profit. The Strategy Lab picks its best style by average return, so it can name another. A weekday or month is never given as a reason.", ("19 and 20 trades", "one large trade")),
    _rule("PF_BREADTH_001", "How many holdings are in profit", ("holdings", "holding-analytics", "heatmap"), "holdings above and below cost", "counts", "a price", _EXACT, "each count", "none", "holdings without a price are counted apart", "A",
          {"SOME": "{up} of {priced} holdings with a price are above their cost."}, "The number of holdings, not their value.", ("a holding without a price", "a holding exactly at cost")),
    _rule("PF_GLOBAL_001", "Foreign shares and crypto", ("global",), "value of each line in rupees", "crypto ÷ all", "a value for each line", _EXACT, "both values", "none", "silent", "B",
          {"SPLIT": "{share} of this page’s value is crypto and the rest foreign shares.", "ONLY_CRYPTO": "Everything on this page is crypto.", "ONLY_SHARES": "Everything on this page is foreign shares.",
           "TYPED": "{typed} of {lines} lines hold a value that was typed in or imported and does not follow prices."},
          "A cost in dollars is converted at today’s rate, so gains in rupees leave out the change of the dollar.", ("a line without a cost", "typed values")),
    _rule("PF_PROJECTION_001", "What drives the projection", ("projections",), "the rate, years and amounts chosen on the page", "growth ÷ end figure", "money to start with or to add", _EXACT, "the choices", "none", "the assumed rate is named as assumed", "C",
          {"GROWTH": "At {rate} a year, {share} of the end figure is growth and the rest is money put in.", "LOSS": "At {rate} a year the end figure is less than the money put in.",
           "RATE_ASSUMED": "The rate is assumed, because the trades give no yearly return yet."}, "Arithmetic on a chosen rate, not a forecast.", ("no yearly return", "a rate below zero")),
    _rule("PF_POSITIONS_001", "Positions stored", ("positions",), "open and closed positions with their time", "counts", "an import from Kite", _EXACT, "the time of the import", "none", "said to be none", "A",
          {"NOW": "{open} open and {closed} closed positions are stored, from {time}.", "OLD_SNAPSHOT": "The stored positions are from an earlier day, {time}: {open} open and {closed} closed.", "NONE": "No positions are stored."},
          "Shares and derivatives stand in one table. Live prices on the page can be newer than what is stored.", ("positions of an earlier day",)),
)
FROM_TRADES = ("PF_REALISED_UNREALISED_001", "PF_BENCHMARK_001", "PF_PAYOFF_001", "PF_DRAWDOWN_001", "PF_CHARGES_001", "PF_TAX_001", "PF_BUCKET_001")  # a gap in the record lowers these

_RECORD, _WEIGHTS, _SECTORS, _RESULT, _MAKES = ("record", "Trade record"), ("weights", "Largest holdings"), ("sectors", "Sectors"), ("result", "Booked and open"), ("makes", "What makes the result")
_DAY, _TRADES_PART, _FALLS, _BREADTH = ("day", "Against the Nifty"), ("trades", "Closed trades"), ("falls", "Falls"), ("breadth", "In profit and in loss")
SECTIONS = {
    "pf.overview": (_RESULT, _DAY, _WEIGHTS, _SECTORS, _MAKES, _RECORD), "pf.holdings": (_RESULT, _BREADTH, _WEIGHTS), "pf.holding-analytics": (_WEIGHTS, _SECTORS, _BREADTH, _MAKES), "pf.heatmap": (_BREADTH, _WEIGHTS),
    "pf.review": (("review", "Stocks reviewed"), ("together", "Moving together")), "pf.allocation": (_SECTORS, _FALLS), "pf.global": (("split", "Shares and crypto"), _MAKES), "pf.positions": (("positions", "Positions"),),
    "pf.performance": (_RESULT, _TRADES_PART, _FALLS, _RECORD), "pf.journal": (_TRADES_PART, _RECORD), "pf.pnl": (_RESULT, ("charges", "Charges"), _RECORD), "pf.intraday": (_TRADES_PART, _RECORD),
    "pf.tradebook": (_RECORD,), "pf.reconciliation": (_RECORD,), "pf.stocks": (_RESULT, _MAKES, _RECORD), "pf.alpha": (("groups", "Which group made the most"), _RECORD),
    "pf.benchmarks": (("index", "Against the indices"), _RECORD), "pf.projections": (("growth", "What drives the figure"),), "pf.daily": (_DAY, _RECORD), "pf.tax": (("exemption", "Long-term exemption"), _RECORD),
    "pf.anomalies": (_RECORD,), "pf.behaviour": (("groups", "Which group made the most"), _RECORD), "pf.strategy": (_TRADES_PART, ("groups", "Which group made the most"), _RECORD),
}
PAIRS: tuple[Pair, ...] = ()
