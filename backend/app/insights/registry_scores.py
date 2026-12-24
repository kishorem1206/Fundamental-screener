"""The rules of phase A5: Combined Score, Quick Screener, CANSLIM, the stock drawer, the landing page and Assumptions. The app's class
names ("High Priority", "Avoid") are its labels: they stand in quotation marks and are never advice."""
from __future__ import annotations

from . import registry_fa
from .rule import Pair, Rule, Threshold


def _app(why: str) -> Threshold:
    return Threshold("", "app", why)


QUALITY = ("cs.stock", "fa.quality", "chart.quality")
STOCK = ("cs.stock",)
_PLAIN = "The class sorts stocks for research. The one test on record covers four weeks, and its own document calls it “not evidence”."

RULES = (
    Rule("CS_CLASS_001", 1, "Research class and why", STOCK, "classification, its reason and the warnings", "convergence/score.py", "a stored reading", (_app("the gates and floors on the Method panel, as they stand now"),),
         "the stored warnings", "confidence", "Not Rated with its reason", "B",
         {"RATED": "The app’s research class is “{name}”. {why}.", "NOT_RATED": "The app gives no research class. {why}."}, _PLAIN, ("each class", "changed settings")),
    Rule("CS_WARNINGS_001", 1, "Warnings beside the class", STOCK, "the stored warnings", "convergence/score.py", "a stored reading", (_app("as in the class"),), "each warning", "none", "no warning is stored", "B",
         {"SOME": "The app notes: {names}."}, "A warning does not change the class by itself.", ("one", "several"), silent=("NONE",)),
    Rule("CS_GATES_001", 1, "Gates passed and failed", STOCK, "the ten gates of the highest class", "passed and failed, counted", "a stored reading", (_app("the live limits of the Method panel"),),
         "each gate", "none", "a gate without data counts as failed in the app and is named here", "A",
         {"SOME": "{passed} of the {all} gates for the highest class pass. Not passed: {failed}.", "ALL": "All {all} gates for the highest class pass.", "NO_FIGURES": "Of these, there is no figure for {names}."},
         "A stock early in its advance can never pass all of them, by design.", ("ten of ten", "missing reward-to-risk")),
    Rule("CS_DRIVERS_001", 1, "What the combined number is made of", STOCK, "five scores and their weights", "score × weight ÷ weight with data", "the least share of weight on the Method panel", (_app("the live weights"),),
         "each score and weight", "none", "dimensions without a score are named", "A",
         {"MADE": "The combined number is {total}. {best} adds the most points to it. The lowest score is {weak}, at {weak_score}.", "MADE_ONE": "The combined number is {total}. {best} adds the most points to it, and is its lowest score too, at {weak_score}.", "MISSING": "It is worked out without {names}, for want of a score."},
         "Closeness to the 52-week high counts in three of the five parts, so they are not separate opinions.", ("one dimension missing", "weights changed")),
    Rule("CS_CONFIDENCE_001", 1, "Data behind the class", STOCK, "confidence and its notes", "convergence/score.py", "a stored reading", (_app("the live limits for High and Low"),), "the notes", "none", "not applicable", "A",
         {"FULL": "All the data behind the class is there.", "LESS": "The app rates the data behind the class “{label}”. It notes: {notes}."}, "It measures how complete the data is. It is not a chance of being right.", ("each deduction",)),
    Rule("CS_REWARD_RISK_001", 1, "Distance to the levels above and below", STOCK, "both levels and what they are", "convergence/risk_reward.py", "both levels", (_app("least distance to the lower level"),), "both levels", "Stage 4, where a far average makes the ratio look large", "silent", "C",
         {"LEVELS": "The chart level above is {up} away ({above}) and the one below {down} ({below})."}, "The app’s code calls this “a rule of thumb from chart levels, not a forecast”.", ("Stage 4", "a level nearer than the least distance"), silent=("NOT_COMPUTED",)),
    Rule("CS_QUALITY_PARTS_001", 1, "What Quality is made of", QUALITY, "Fundamental and Business Quality with their parts", "the two scores by the page's formula; highest and lowest part", "a stored reading", (_app("the weights in fundamental/framework/quality.py"),),
         "each part with its weight", "a cap on the score", "a part without a score is named", "A",
         {"MADE": "Quality is {total} of {most}, from Fundamental at {fundamental} and Business Quality at {business}.", "ONE_HALF": "Quality is {total} of {most}, from Fundamental alone. Business Quality could not be measured.", "PARTS": "Its strongest part is {best}, at {best_score}, and its weakest {weak}, at {weak_score}.", "CAPPED": "Quality is held down by a limit: {why}.",
          "MISSING": "There is no score for {names}."}, "A score sorts companies by the app’s own measures. It is not a fact about the company.", ("a capped score", "a part missing")),
    Rule("CS_QUALITY_CHANGE_001", 1, "Quality over the past year", QUALITY, "quality now, 6 and 12 months ago", "fundamental/framework/momentum.py", "an earlier reading", (_app("5 points over 12 months, 3 over 6"),), "the change over both spans", "an earlier value rebuilt afterwards", "silent", "B",
         {"IMPROVING": "The app calls Quality improving: {moves}.", "DECLINING": "The app calls Quality declining: {moves}.", "STABLE": "The app calls Quality steady: {moves}."},
         "Earlier values can be rebuilt from old statements, which leaves out what has no history.", ("exactly five", "rebuilt"), silent=("NOT_ENOUGH",)),
    Rule("CS_CHANGE_001", 1, "Change of class", STOCK, "stored readings by day", "the last two classes that differ", "two readings with one method", (), "both dates and classes", "settings changed between the two", "rows begin on 30 October 2026", "A",
         {"CHANGED": "The class changed from “{old}” to “{new}” on {date}.", "CHANGED_STAGE": "The class changed from “{old}” to “{new}” on {date}. That day the stage went from {was} to {now}.",
          "CHANGED_SCORE": "The class changed from “{old}” to “{new}” on {date}. Of the scores, {dimension} moved most that day, from {was} to {now}.", "SAME": "The class has been the same since {date}, when the app began to keep it.", "METHOD": "The app’s method changed on {date}, so earlier classes are not compared."},
         "On an ordinary day, 90 to 260 of about 2,600 stocks change class.", ("method changed", "one row"), silent=("NO_HISTORY",)),
    Rule("QS_RED_FLAGS_001", 1, "Warnings on quick scores", ("qs.list",), "red flags of each stock in the list", "fundamental/calculations/scoring.py", "scored stocks", (_app("the limits in the module, with its lender versions"),), "count of each kind", "none", "not applicable", "B",
         {"SOME": "{count} of the {all} stocks have at least one warning. The most common is “{name}”, on {most}.", "NONE": "None of the {all} stocks has a warning."},
         "Quick scores are approximate, and a full analysis replaces them where one exists.", ("none", "a bank")),
    Rule("QS_NEUTRAL_FILL_001", 1, "Neutral scores that can mean no data", ("qs.list",), "component scores", "a score of exactly 50", "scored stocks", (_app("50 is what the app puts in when a part has no figures"),), "count by part", "a real score can be 50 as well", "not applicable", "B",
         {"SOME": "{count} of the {all} stocks have a part scored exactly {neutral}, which is what the app puts in when it has no figures. Most often it is {name}."},
         "The stored score does not say which of the two it is.", ("a real 50", "a filled 50"), silent=("NONE",)),
    Rule("CN_LETTERS_001", 1, "CANSLIM letters", ("cn.stock",), "letter scores and their sentences", "canslim/score.py", "four letters", (_app("70 for a pass"),), "each letter’s own sentence", "none", "missing letters are named; a missing side of the holdings counts as 0", "B",
         {"SOME": "{passed} pass, with {limit} points or more. {failed} do not.", "ALL": "All {count} letters with a score pass, with {limit} points or more.", "NONE": "None of the {count} letters with a score reaches {limit} points.", "MISSING": "There is no score for {names}.",
          "TOO_FEW": "Only {count} letters have a score, too few for a CANSLIM score."}, "The letter I is a level of holding, not buying. The letter S is volume, whichever way the price went.", ("four letters", "a missing holding")),
    Rule("CN_LIST_001", 1, "Letters across the list", ("cn.list",), "letter scores of the stocks that pass the filters", "count at 70 points or more", "20 stocks", (_app("70 for a pass"), Threshold("list_few_rows", "app", "as SH_LIST_MIX_001")), "count for each letter", "none", "letters without a score are left out", "A",
         {"SPREAD": "{shown} of {all} stocks pass the filters. With {limit} points or more, the most common letter is {best}, on {best_count} stocks, and the rarest {weak}, on {weak_count}.", "PASS": "{shown} of {all} stocks pass the filters.", "TOO_FEW": "{shown} of {all} stocks pass the filters, too few to describe as a group.", "EMPTY": "No stock passes the filters."},
         "The market letter is the same for every stock, so it is left out here.", ("no filter", "19 and 20 rows")),
    Rule("CN_MARKET_001", 1, "The market letter", ("cn.list", "cn.stock"), "Nifty 50 close, 50-day and 200-day averages", "canslim/score.py", "200 closes", (_app("the two averages"),), "close and both averages", "the Market Structure page, which uses the Nifty 500", "silent", "A",
         {"ABOVE_BOTH": "{index} is above both averages, of {both}.", "ABOVE_LONG": "{index} is above its {long} average, but it or that average is below the {short} one.", "BELOW_LONG": "{index} is above its {short} average and below its {long} one.", "BELOW_BOTH": "{index} is below both averages, of {both}."},
         "It is a fact about the index, not about any one stock.", ("each view",), silent=("NO_DATA",)),
    Rule("GL_SECTIONS_001", 1, "One stock across the app", ("gl.stock",), "each page’s stored reading", "glance.py", "two readings", (), "each reading with its date", "pairs that disagree", "missing readings are named", "B",
         {"SCORE": "Combined Score: {total}, class “{name}”.", "SCORE_ONLY": "Combined Score: the class is “{name}”.", "QUICK": "Quick Screener: {total} of {most}, rated “{name}”.", "CANSLIM": "CANSLIM: {total} of {most}.", "STAGE": "Stage Screener: {stage}.",
          "LINE": "Trendline Pressure, {frame}: “{name}”, {distance} {side} the line.", "SETUP": "Setups, {setup}: “{status}”.", "RSI": "RSI on daily candles is {value}.", "MACD_OVER": "MACD on daily candles is above its signal line.", "MACD_UNDER": "MACD on daily candles is below its signal line.",
          "SECTOR": "Its sector index, {index}, is “{name}” in the sector rotation.", "ANALYSIS": "Full analysis: {total} of {most}.", "MISSING": "There is no reading from {names}."},
         "Stage and quality feed several of these scores, so they are not separate votes.", ("a failed section", "dates a month apart")),
    Rule("GL_DATES_001", 1, "Readings of different dates", ("gl.stock",), "the date of each reading", "newest − oldest", "two dates", (Threshold("gl_days", "choice", "daily readings are a few days apart at most"),), "each date", "none", "undated readings are left out", "A",
         {"APART": "These readings are of different dates: {old_name} of {old}, {new_name} of {new}."}, "The older one does not know what happened since.", ("a week apart",), silent=("CLOSE",)),
    Rule("EX_UNIVERSE_001", 1, "What the industry table holds", ("ex.universe",), "companies that pass the filters, market value, industry", "counts and shares", "one company", (), "largest industries", "none", "companies without a market value are counted apart", "A",
         {"SUMMARY": "{count} in {industries}. The largest by market value, {top}, is {share} of the total.", "ONE": "Only one company passes: {top}.", "NO_VALUE": "{count} no market value, so the page’s average is lower than it should be.", "EMPTY": "No company passes these filters."},
         "Nothing here measures performance or value.", ("missing values", "one company")),
    Rule("EX_LARGEST_001", 1, "Industries by market value", ("ex.universe",), "market value by basic industry", "share of the total", "two industries", (), "the five largest", "none", "companies without a market value are left out", "A",
         {"LARGEST": "By market value, the largest industries are {names}. Together they hold {share}."}, "Size says nothing about how a business is doing.", ("two industries",), silent=("ONE",)),
    Rule("AS_OVERRIDES_001", 1, "Assumptions you changed", ("as.estimates",), "active overrides; value a share before and after", "count and difference", "a built deep report", (), "the app’s and your value", "none", "NOT_BUILT", "A",
         {"CHANGED": "You changed {count} of the app’s {all}. The average value a share goes from {before} to {after}, {move}.", "CHANGED_ONLY": "You changed {count} of the app’s {all}.", "NONE": "All {all} are the app’s own. You have changed none.", "NOT_BUILT": "The deep report of this company is not built, so there are no estimates."},
         "The value rests on estimates for years that have not happened.", ("none changed", "no average value"), private=True),
    Rule("AS_VALUES_001", 1, "The three methods of the estimates", ("as.estimates",), "value a share by method, for the chosen case", "highest ÷ lowest", "two methods", (_app("1.5 and 2 times, as in the deep report"),), "each method", "none", "a method without a value is left out", "B",
         {"CLOSE": "In the {case} case the {count} methods give {low} to {high} a share.", "WIDE": "In the {case} case the {count} methods give {low} to {high} a share, {spread} times apart. That is wide, so the answer depends on the method.", "NEGATIVE": "In the {case} case the methods run from {low} to {high} a share. A value below zero means the inputs do not fit this company."},
         "The range shows how much rests on the method. It is not a range of likely prices.", ("one method", "a value below zero"), silent=("ONE",), private=True),
)

SECTIONS = {
    "cs.list": (("list", "The list"), ("conflicts", "Conflicting")),
    "cs.stock": (("class", "The research class"), ("number", "The combined number"), ("quality", "Quality"), ("levels", "Levels on the chart"), ("change", "What changed"), ("conflicts", "Conflicting")),
    "fa.quality": (("quality", "Quality"), ("conflicts", "Conflicting")),
    "chart.quality": (("quality", "Quality"), *(x for x in registry_fa.SECTIONS["chart.quality"])),
    "qs.list": (("list", "The list"), ("warnings", "Warnings and gaps"), ("conflicts", "Conflicting")),
    "cn.list": (("list", "The list"), ("market", "The market letter"), ("conflicts", "Conflicting")),
    "cn.stock": (("letters", "The letters"), ("market", "The market letter"), ("conflicts", "Conflicting")),
    "gl.stock": (("scores", "Scores"), ("chart", "The chart"), ("sector", "Its sector"), ("missing", "Gaps and dates"), ("conflicts", "Conflicting")),
    "ex.universe": (("list", "The companies"), ("conflicts", "Conflicting")),
    "as.estimates": (("changes", "What you changed"), ("values", "Value a share"), ("conflicts", "Conflicting")),
}
PAIRS: tuple[Pair, ...] = ()
