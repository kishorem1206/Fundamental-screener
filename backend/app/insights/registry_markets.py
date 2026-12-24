"""The rules of phase A7a: the Markets pages (Daily, Structure, Macro with the results calendar). They describe the market as a whole
and count shares; none of them names a share, and none says why something moved."""
from __future__ import annotations

from .rule import Pair, Rule, Threshold

DAILY, ROTATION, BREADTH, HISTORY, INDEX, MACRO = "mk.daily", "ms.structure", "ms.breadth", "ms.history", "ms.index", "mc.macro"
_COUNTS = (Threshold("", "def", "counts and plain arithmetic"),)
_ENOUGH = Threshold("mk_past_days", "choice", "about three months of sessions")
_APP = lambda why: Threshold("", "app", why)  # noqa: E731
_QUARTER = lambda why: Threshold("", "measured", f"{why}, worked out again from the stored sessions before the day")  # noqa: E731


def _rule(id: str, title: str, pages: tuple[str, ...], inputs: str, formula: str, needs: str, thresholds: tuple[Threshold, ...], evidence: str, against: str, missing: str, grade: str, say: dict[str, str], limit: str,
          tests: tuple[str, ...], silent: tuple[str, ...] = ()) -> Rule:
    return Rule(id, 1, title, pages, inputs, formula, needs, thresholds, evidence, against, missing, grade, say, limit, tests, silent=silent)


RULES = (
    _rule("MK_BREADTH_001", "Rising and falling shares", (DAILY, BREADTH), "shares that rose and fell in the chosen list", "share rising = rose ÷ (rose + fell)", "a session",
          (_QUARTER("lowest and highest quarter of the same list’s past days; on 23 Dec 2026 34% and 60% for all shares, 35% and 64% for the Nifty 500"), _ENOUGH), "both counts and the share", "an index that went the other way", "silent", "A",
          {"FEW_ROSE": "{advances} shares rose and {declines} fell, fewer rising than on a usual day.", "USUAL": "{advances} shares rose and {declines} fell, a usual day for this list.",
           "MANY_ROSE": "{advances} shares rose and {declines} fell, more rising than on a usual day.", "NO_HISTORY": "{advances} shares rose and {declines} fell.",
           "INDEX_UP": "The {index} rose {move} although more shares fell than rose.", "INDEX_DOWN": "The {index} fell {move} although more shares rose than fell."},
          "Every share counts the same, whatever its size. Daily counts NSE’s own file, Structure the shares this app follows, so the two differ a little.", ("session still open", "watchlist, which has no past")),
    _rule("MK_SIZE_GAP_001", "Large companies against the rest", (DAILY, ROTATION), "change of the Nifty 50 and of the Nifty 500", "difference in points", "both indices on the session",
          (_QUARTER("lowest and highest quarter of the past daily differences; on 23 Dec 2026 −0.17 and +0.13 points"), _ENOUGH), "both changes and the difference", "MK_BREADTH_001", "silent", "A",
          {"LARGE_AHEAD": "The {large} changed {n50} and the {broad} {n500}. The largest companies did better than the rest by more than usual.",
           "REST_AHEAD": "The {large} changed {n50} and the {broad} {n500}. The largest companies did worse than the rest by more than usual.",
           "TOGETHER": "The {large} changed {n50} and the {broad} {n500}, a usual difference.", "NO_HISTORY": "The {large} changed {n50} and the {broad} {n500}."},
          "The Nifty 50 is itself most of the Nifty 500 by value, so the gap understates the difference.", ("opposite signs", "no past")),
    _rule("MK_AVERAGES_001", "Shares above their averages", (DAILY, ROTATION, BREADTH), "share above the 20-, 50- and 200-day averages, now and five sessions before", "change in points of the 200-day one", "market_breadth_daily",
          (_QUARTER("highest quarter of the past five-session changes of the same list, by size; on 23 Dec 2026 6 points for all shares"), _ENOUGH), "all three shares, both days", "the Nifty 500 over the same days", "days that cover only part of the shares are not read", "A",
          {"BROADENING": "{above} of shares are above their {slow}-day average, up {move} points in five sessions, more than usual.", "NARROWING": "{above} of shares are above their {slow}-day average, down {move} points in five sessions, more than usual.",
           "LITTLE_CHANGED": "{above} of shares are above their {slow}-day average, {signed} points in five sessions, a usual change.", "NO_HISTORY": "{above} of shares are above their {slow}-day average.",
           "LISTS": "Of the {count} lists, “{high_name}” has the largest share above their {slow}-day average, {high}, and “{low_name}” the smallest, {low}."},
          "Today’s list of shares is applied to past days, which flatters the past.", ("a change at the edge of the quarter", "a day that covers half the shares")),
    _rule("MK_HIGHS_LOWS_001", "New highs and lows", (DAILY, ROTATION, BREADTH), "shares that made a 52-week high or low on the day", "difference", "200 traded sessions of a share", _COUNTS, "both counts", "none", "silent", "A",
          {"MORE_HIGHS": "More shares made a {weeks}-week high ({highs}) than a {weeks}-week low ({lows}).", "MORE_LOWS": "More shares made a {weeks}-week low ({lows}) than a {weeks}-week high ({highs}).",
           "EVEN": "As many shares made a {weeks}-week high as a {weeks}-week low, {highs} each.", "NONE": "No share made a {weeks}-week high or low."},
          "Highs and lows are of the past year only. Stored prices start in September 2023, so nothing is said about older ones.", ("equal counts", "none at all")),
    _rule("MK_SECTORS_001", "Sectors that did best and worst", (DAILY,), "change of each sector’s NSE index", "largest and smallest; how many rose", "two sectors with an index", _COUNTS, "every sector", "a sector measured by its closest index", "sectors without an index that day are counted", "A",
          {"RANKED": "{best} did best at {best_move} and {worst} worst at {worst_move}. {rising} of {sectors} sectors rose.", "NONE_ROSE": "{best} did best at {best_move} and {worst} worst at {worst_move}. None of the {sectors} sectors rose."},
          "By NSE’s sector indices, not by an average of the shares. A few sectors have only a closest index.", ("two sectors that share an index", "a sector without an index"), silent=("ONE",)),
    _rule("MK_PARTICIPATION_001", "Shares that pass the list’s limits", (DAILY,), "rows that pass the limits of the list on screen", "count, and how many of them rose", "a finished session for delivery", (_APP("each list’s own limits, as printed on the page"),), "the limits in words, how many rose and fell",
          "falling prices among them", "while the session runs delivery is not there and volume is part of a day", "B",
          {"SOME": "{count} of the {all} shares after filters pass “{list}”. Of these, {up} rose on the day.", "ALL_ROSE": "{count} of the {all} shares after filters pass “{list}”. All of these rose on the day.",
           "ALL_FELL": "{count} of the {all} shares after filters pass “{list}”. All of these fell on the day.", "NONE": "None of the {all} shares after filters passes “{list}”."},
          "Volume and delivery do not show who traded. The accumulation score has not been tested against later returns.", ("open session", "limits changed by the person")),
    _rule("MK_SHORTLIST_001", "What the research shortlist asks for", (DAILY,), "seven checks for each share (markets/daily/lists.py)", "shares by number of checks met; the check met least often", "one share with a reading", (_APP("the number of checks chosen on the page; it starts at 4 of 7"),),
          "shares by number of checks, and each check", "checks of different dates", "a check without a reading counts as not met", "B",
          {"SOME": "{count} of the {all} shares after filters meet at least {met} of the seven checks. The one met least often is “{check}”.", "NONE": "None of the {all} shares after filters meets {met} of the seven checks. The one met least often is “{check}”."},
          "A filter, not a view on any share. Several checks rest on the same prices, so they are not separate votes.", ("a check without a reading", "a check that must be met")),
    _rule("MS_CONDITION_001", "Condition of the market", (ROTATION, HISTORY), "the stored condition, its first day, the rule that gave it", "markets/structure/structure.py condition()", "Nifty 500 and all-share breadth", (_APP("40, 50 and 60% of shares, or as set under Method on the page"),),
          "the three stored facts", "MK_AVERAGES_001 going the other way", "silent", "B",
          {"NAMED": "The app calls the market “{name}”{since}, because {rule}.", "NAMED_ONLY": "The app calls the market “{name}”{since}.", "MOST_DAYS": "Of the {days} days read, the most common condition was “{name}”, on {count}."},
          "A label from four fixed rules. It always reads the Nifty 500, whatever benchmark is chosen, and it says nothing about the days ahead.", ("each condition", "benchmark changed on the page")),
    _rule("MS_ROTATION_001", "Where the indices stand", (ROTATION, INDEX), "quadrant, rank and price state of each index", "counts, highest ranks, newly weakening", "a reading for the chosen benchmark and timeframe", (_APP("100 on both axes; newly weakening within the number of readings set under Method"),),
          "ranks and quadrants", "an index ahead of the benchmark whose own price is falling", "silent", "B",
          {"COUNTS": "Against the {benchmark}, {leading} of {all} {group} are leading, {improving} improving, {weakening} weakening and {lagging} lagging.", "TOP": "The highest ranks are {names}.", "NEW_WEAKENING": "Newly weakening, within the last {bars}: {names}.",
           "AHEAD_FALLING": "Ahead of the {benchmark} while their own price is falling: {names}.", "ONE": "Against the {benchmark}, {name} is “{quadrant}”{since}, rank {rank} of {all}.", "ONE_FALLING": "It is ahead of the {benchmark}, but its own price is in “{state}”."},
          "Ahead or behind is measured against the benchmark, not in price. Daily readings turn often; History shows how often.", ("an index ahead that falls", "a week that is not over")),
    _rule("MS_BREADTH_INDEX_001", "How many members go with the index", (INDEX,), "members’ one-month return less the index’s", "members ahead ÷ members with both", "10 members", (_APP("60% and 40%, the page’s own breadth levels"),), "members ahead of all", "rank of the index", "under 10 members only the count is given", "B",
          {"BROAD": "{ahead} of {members} members did better than the {name} over one month, a widely shared result.", "NARROW": "{ahead} of {members} members did better than the {name} over one month. Most of them did worse than the index itself.",
           "MIXED": "{ahead} of {members} members did better than the {name} over one month.", "FEW_MEMBERS": "{ahead} of {members} members did better than the {name} over one month, too few members to read more into."},
          "Today’s members are used for the past month.", ("9 and 10 members", "a new member without a month of prices")),
    _rule("MS_SPELLS_001", "How long a quadrant lasts", (HISTORY,), "every unbroken run of days of a sector in one quadrant", "median days; share over within five days", "one run", _COUNTS, "runs, median and share for each quadrant", "none", "silent", "B",
          {"SHORT": "In every quadrant, half of the runs were over within {longest}.", "VARIED": "Half of the runs in “{short_name}” were over within {short} and in “{long_name}” within {long}."},
          "One market period of about three years. Sectors move together, so the runs are not separate cases.", ("equal medians", "one quadrant only")),
    _rule("MC_RATES_001", "Rates and inflation", (MACRO,), "repo rate, consumer inflation, ten-year yields of India and the US", "repo less inflation; India’s yield less repo; India’s yield less the US one", "both series, neither of them old", _COUNTS, "both values with their dates", "dates more than a month apart",
          "an old series removes its line", "B",
          {"REPO_ABOVE": "The repo rate of {a} is {gap} points above consumer inflation of {b} ({b_date}).", "REPO_BELOW": "The repo rate of {a} is {gap} points below consumer inflation of {b} ({b_date}).", "REPO_SAME": "The repo rate and consumer inflation are both {a} ({b_date}).",
           "BOND_ABOVE": "India’s ten-year yield of {a} is {gap} points above the repo rate.", "BOND_BELOW": "India’s ten-year yield of {a} is {gap} points below the repo rate.", "BOND_SAME": "India’s ten-year yield and the repo rate are both {a}.",
           "US_ABOVE": "India’s ten-year yield is {gap} points above the US one of {b}.", "US_BELOW": "India’s ten-year yield is {gap} points below the US one of {b}.", "US_SAME": "India’s ten-year yield and the US one are both {a}."},
          "Differences only. What they mean for shares and what the RBI will do is not said.", ("an old series", "both the same")),
    _rule("MC_FLOWS_001", "Foreign money and the rupee", (MACRO,), "daily net investment by foreign investors; rupees per dollar", "sum over the last stored days; days in a row with the same sign", "5 days",
          (Threshold("mc_flow_days", "choice", "about a month of sessions"),), "each sum, days in and out, the sectors with the largest flows", "shares and bonds going opposite ways", "silent under 5 days or when old", "A",
          {"NET_IN": "Foreign investors put {amount} more into {what} than they took out over {days} trading days to {end}.", "NET_OUT": "Foreign investors took {amount} more out of {what} than they put in over {days} trading days to {end}.",
           "RUN_IN": "More came into {what} than left on each of the last {run} days.", "RUN_OUT": "More left {what} than came in on each of the last {run} days.",
           "RUPEE_WEAKER": "A dollar cost {now} on {end}, against {before} on {start}: the rupee became weaker.", "RUPEE_STRONGER": "A dollar cost {now} on {end}, against {before} on {start}: the rupee became stronger."},
          "Shown side by side only. Nothing here says that one moved the other.", ("a missing day", "in and out by turns"), silent=("RUPEE_SAME",)),
    _rule("MC_FRESHNESS_001", "Readings that are old", (MACRO,), "date of each reading on the page", "days since then against the usual time for its kind", "one reading", (_APP("10 days for daily, 100 monthly, 200 quarterly and 800 yearly readings (macro/overview.py)"),), "each old reading and its date", "none", "not applicable", "A",
          {"SOME": "Past their usual update: {names}.", "NONE": "Every reading on the page is within its usual time."}, "The page reads these once a day in the nightly run, so while that is paused more of them grow old.", ("none old",)),
    _rule("RC_RESULTS_001", "Results on the chosen day", (MACRO,), "companies with results that day, their results and the analysts’ estimates", "how many were ahead of the estimate, among those that can be compared", "a day with results",
          (_APP("an estimate is not used when its range is 10 times wide or the two sources differ by more than 10%"),), "reported, comparable, ahead, behind", "none", "those without a comparable estimate are counted", "B",
          {"DUE": "{count} to report on {day}.", "REPORTED": "Results of {day}: {reported} of {count} are in. Of {comparable} with a comparable estimate, {ahead} had earnings a share above it.",
           "REPORTED_ONLY": "Results of {day}: {reported} of {count} are in. None can be compared with an estimate.", "WAITING": "Results of {day}: none of the {count} are in yet."},
          "Estimates are the analysts’ average from Yahoo, and not every company has one. The page alone shows which of them you hold.", ("a doubtful estimate", "a day in the future", "a held company")),
)

SECTIONS = {
    DAILY: (("market", "The day"), ("sectors", "Sectors"), ("list", "The list on screen"), ("conflicts", "Conflicting")),
    ROTATION: (("condition", "Market condition"), ("breadth", "Taking part"), ("rotation", "Sector rotation"), ("conflicts", "Conflicting")),
    BREADTH: (("breadth", "Taking part"), ("lists", "Across the lists"), ("conflicts", "Conflicting")),
    HISTORY: (("runs", "Sector leadership"), ("condition", "Market condition"), ("conflicts", "Conflicting")),
    INDEX: (("rotation", "Against the benchmark"), ("breadth", "Its members"), ("conflicts", "Conflicting")),
    MACRO: (("rates", "Rates and inflation"), ("flows", "Foreign money"), ("results", "Results"), ("old", "Old readings"), ("conflicts", "Conflicting")),
}
PAIRS: tuple[Pair, ...] = ()
