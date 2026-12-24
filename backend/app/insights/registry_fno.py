"""The rules of phase A7b: the other F&O pages. They state what option prices, positions and past tests show. None says what to
trade, and none reads a side into figures where the page itself gives none. Pages under fno.my. and fno.strategy are the person's own."""
from __future__ import annotations

from .rule import Pair, Rule, Threshold

OVERVIEW, CHAIN, STOCK, VOLATILITY, IV, MARKET, SCREENER, TECHNICAL = "fno.overview", "fno.chain", "fno.stock", "fno.volatility", "fno.iv", "fno.market", "fno.screener", "fno.technical"
LIVE, STRADDLES, STUDY, BACKTEST, STRATEGY, WIZARD, EXPIRY = "fno.live", "fno.straddles", "fno.study", "fno.backtest", "fno.strategy", "fno.wizard", "fno.expirytrades"
FLOWS, CONTRACTS, CASH, FLOW_HISTORY = "fno.flows.summary", "fno.flows.contracts", "fno.flows.cash", "fno.flows.history"
ECONOMIC, RESULTS, HOLIDAYS = "fno.calendar.economic", "fno.calendar.results", "fno.calendar.holidays"
WATCH, POSITIONS, ORDERS, DRAFTS = "fno.my.watchlist", "fno.my.positions", "fno.my.orders", "fno.my.drafts"
CHAINS = (OVERVIEW, CHAIN, STOCK)

_COUNTS = (Threshold("", "def", "counts and plain arithmetic"),)
_NONE = (Threshold("", "def", "plain arithmetic, no limit is used"),)
_APP = lambda why: Threshold("", "app", why)  # noqa: E731


def _rule(id: str, title: str, pages: tuple[str, ...], inputs: str, formula: str, needs: str, thresholds: tuple[Threshold, ...], evidence: str, against: str, missing: str, grade: str, say: dict[str, str], limit: str,
          tests: tuple[str, ...], silent: tuple[str, ...] = (), private: bool = False) -> Rule:
    return Rule(id, 1, title, pages, inputs, formula, needs, thresholds, evidence, against, missing, grade, say, limit, tests, silent=silent, private=private)


_IV = "{span}-day implied volatility is {iv} a year, higher than on {percentile} of the last {days} closes"
_GAP = "Option prices allow for a move of {iv} a year. Over the last {n} days the price itself moved at a rate of {actual} a year"
_TERM = "Volatility is priced at {near_iv} for {near} and at {far_iv} for {far}"
_BACK = "Over {trades} trades the average was {average} a trade after charges, and the likely range is {low} to {high}"
_LOSS = "On {when} the most this can lose is {loss}"

RULES = (
    _rule("DV_EXPECTED_MOVE_001", "Range implied by option prices", (*CHAINS, VOLATILITY, WIZARD, EXPIRY), "forward price, at-the-money volatility, time to expiry", "forward × volatility × √years (fno/analysis/chain.py)", "a chain with a price at the money", _NONE,
          "forward, volatility, low and high", "an event before the expiry", "silent", "B",
          {"VALUE": "Option prices imply a move of about {move} by {expiry}, from {low} to {high}."},
          "A model would put the price inside this range about two times in three. It is centred on the forward price, while the Strategy page centres its own on the price now.", ("expiry day", "wide quotes")),
    _rule("DV_IV_STANDING_001", "Volatility against its own past", (*CHAINS, VOLATILITY, IV), "30-day implied volatility at each close", "share of the past closes with a lower one", "60 closes",
          (_APP("lowest and highest quarter, fno/analysis/verdicts.py"), _APP("60 closes, MIN_HISTORY in fno/analysis/history.py")), "percentile, rank, lowest and highest", "a rank stretched by one spike", "under 60 closes nothing is said", "B",
          {"LOW": _IV + ". That is in the lowest quarter.", "USUAL": _IV + ". That is in the middle half.", "HIGH": _IV + ". That is in the highest quarter.",
           "RANGE": "At-the-money volatility went from {first} to {last} over the days shown. Its lowest close was {low} and its highest {high}.", "RANGE_ONE": "At-the-money volatility was {last} on the day shown."},
          "Five figures in the app are called IV percentile. This one compares volatility over the same length of time, so it can differ from the Screener’s.", ("59 and 60 closes", "a span of 3 years")),
    _rule("DV_IV_GAP_001", "Implied against recent actual movement", (*CHAINS, VOLATILITY), "30-day implied volatility; 20-day actual volatility", "difference in points", "20 daily changes", (_APP("half a point, as in side.tsx"),), "both figures", "an event before the expiry",
          "silent", "B", {"IV_ABOVE": _GAP + ", {gap} points less.", "IV_BELOW": _GAP + ", {gap} points more.", "ABOUT_THE_SAME": _GAP + ", about the same."},
          "It does not say that volatility will fall or rise, nor that selling options is safe.", ("a difference of half a point", "results ahead")),
    _rule("DV_TERM_SKEW_001", "Near against far, PE against CE", (VOLATILITY,), "at-the-money volatility of each expiry; volatility of the CE and PE with a delta of 0.25", "near less far; PE less CE", "two expiries more than two days away; both options priced",
          (_APP("half a point, the band of DV_IV_GAP_001"), Threshold("", "choice", "far is the expiry closest to 30 days away, the app’s standard length"), Threshold("", "choice", "the last two days before an expiry are left out as too noisy")),
          "both volatilities and expiries", "an event inside the near expiry", "silent", "B",
          {"NEAR_HIGHER": _TERM + ". The near one is higher.", "FAR_HIGHER": _TERM + ". The far one is higher.", "FLAT": _TERM + ", about the same.",
           "PE_HIGHER": "At the same distance from the price, the PE at {pe} is priced {gap} points of volatility above the CE at {ce}.", "CE_HIGHER": "At the same distance from the price, the CE at {ce} is priced {gap} points of volatility above the PE at {pe}.",
           "EVEN": "At the same distance from the price, the PE at {pe} and the CE at {ce} have about the same volatility."},
          "No past is stored for these gaps, so nothing is called usual. On an index PEs commonly cost more than CEs.", ("an expiry two days away", "a side without a price")),
    _rule("DV_STRADDLE_RECORD_001", "Past expiries against the straddle’s cost", (VOLATILITY,), "cost of the at-the-money straddle at each expiry’s start; how far the price then ended from its strike", "expiries where the move was larger (fno/analysis/history.py)", "20 expiries",
          (_APP("20, as the page itself says"),), "count and average difference", "none", "under 20 the count is given with a warning", "C",
          {"COUNT": "The price moved more than the straddle cost in {wins} of {expiries} past expiries.", "TOO_FEW": "The price moved more than the straddle cost in {wins} of {expiries} past expiries, too few to read much into."},
          "Before charges. The past does not set the next one.", ("19 and 20 expiries",)),
    _rule("DV_STRADDLE_PRICE_001", "How each watched set moved", (STRADDLES, LIVE), "combined price of the set at each point; close before; average price; strike of a moving straddle", "price less the close before", "a price in the period", _NONE, "both prices, average, highest and lowest of the period",
          "a moving straddle that changed its strike", "sets without a price are named", "A",
          {"ROSE": "{name} is at {price}, up {change} from the close before.", "FELL": "{name} is at {price}, down {change} from the close before.", "SAME": "{name} is at {price}, unchanged from the close before.", "NO_CLOSE": "{name} is at {price}.",
           "MOVED_STRIKE": "The moving straddle went from strike {a} to {b} in this period, so its line is not the price of one straddle."},
          "Prices per share. They are not a profit or loss: no entry price and no charges are counted.", ("strike changed in the period", "daily points, which have no average")),
    _rule("DV_LIVE_CHARTS_001", "The charts shown", (LIVE,), "first and last value of each chart that is switched on", "both values", "list of charts in view", _NONE, "both values and their times", "none", "a chart without figures is named", "A",
          {"MOVED": "{name} went from {first} to {last}.", "SAME": "{name} stayed at {last}.", "LAST": "{name} was {last} at the last point."},
          "One line for each chart. They are never added up into one signal.", ("two charts switched on", "a hidden chart")),
    _rule("DV_CHAIN_QUALITY_001", "How good the prices are", CHAINS, "source and time of the chain; bid, ask and last trade of the options within 5 strikes of the price", "options with an old last trade or without a usable bid and ask ÷ all of them", "a chain",
          (_APP("a gap of 40% of the price between bid and ask (MAX_SPREAD) and an old trade (STALE_AFTER), fno/analysis/chain.py"), Threshold("dv_thin_pct", "choice", "from a quarter on, prices near the money are often not of this moment")),
          "counts, widest gap, source and time", "none", "closing prices have no bid and ask", "A",
          {"GOOD": "Prices are from {source}, up to {time}. Near the price nearly all options have a recent trade and a usable bid and ask.", "THIN": "Prices are from {source}, up to {time}. Near the price {poor} of {all} options have an old last trade or no usable bid and ask.",
           "CLOSING_PRICES": "These are closing prices of {day}, not live quotes."},
          "It says nothing about whether a price is fair.", ("market shut", "quotes on one side only")),
    _rule("DV_LIST_COUNTS_001", "What the list holds", (SCREENER, STOCK, TECHNICAL, WATCH), "rows that pass the filters", "counts", "one row", (_APP("volume from 1.5 times the usual; IV percentile up to 20 and from 80, the page’s own shortcuts"), _APP("1% in price and 3% in open interest, fno/analysis/screener.py")),
          "each count, and names without a value", "live prices beside open interest of the last close", "names without a value are counted apart", "A",
          {"MOVES": "{up} of {shown} names are up and {down} are down since the close before.", "NONE": "No name passes these filters.", "VOLUME": "{spikes} of {shown} shares traded at {times} times their usual volume or more.", "IVP": "The IV percentile is {low} or less for {low_n} names and {high} or more for {high_n}.",
           "PRICE_OI": "Futures price and open interest both moved clearly in {count} names. Both rose in {a}, the price rose while open interest fell in {b}, the price fell while open interest rose in {c}, and both fell in {d}.",
           "SIGNALS": "{count} signals are listed for {names} names: {averages} touches of a moving average, {up} candle patterns said to point up and {down} said to point down.", "NO_SIGNALS": "No signal passes these filters.",
           "ONE_VOLUME": "Shares traded {when} were {ratio} times the usual number.", "ONE_OI": "Open interest of the first three futures together changed {change} {when}, and the futures price {price}."},
          "A name high in a list is not a suggestion.", ("no rows", "a name without a value", "an unfinished week")),
    _rule("DV_SIGNAL_RECORD_001", "What followed earlier cases of one signal", (TECHNICAL,), "earlier cases of the same signal on the same name; whether the price was higher afterwards", "share of cases against the share after any candle (fno/analysis/signals.py)", "10 cases",
          (_APP("10 cases, as the page says"), Threshold("ew_errors", "choice", "two standard errors, as for the Elliott counts: a smaller gap is what chance gives")), "both shares and the number of cases", "cases that overlap", "under 10 cases only the count is given", "C",
          {"ABOVE_USUAL": "After “{signal}” on {symbol}, the price was higher {after} later in {rose} of {times} past cases, against {usual} after any candle.", "BELOW_USUAL": "After “{signal}” on {symbol}, the price was higher {after} later in only {rose} of {times} past cases, against {usual} after any candle.",
           "ABOUT_USUAL": "After “{signal}” on {symbol}, the price was higher {after} later in {rose} of {times} past cases. After any candle it was {usual}, so the difference can be chance.", "TOO_FEW": "“{signal}” has happened {times} times before on {symbol}, too few to say anything."},
          "Past cases of one name. A touch of an average is not a crossover.", ("9 and 10 cases", "a gap just under two standard errors")),
    _rule("DV_STRATEGY_001", "Payoff of a set of options", (STRATEGY, WIZARD, EXPIRY), "the legs and settings chosen; prices of the chain", "payoff at the first expiry (fno/analysis/payoff.py)", "a price for each leg", _NONE, "net premium, largest profit and loss, break-evens, chance by the model", "events before the expiry",
          "a leg without a price: no figures", "B",
          {"LIMITED": _LOSS + ", and the most it can make is {profit}.", "OPEN_PROFIT": _LOSS + ". What it can make has no limit.", "OPEN_LOSS": "On {when} the loss has no limit. The most this can make is {profit}.", "OPEN_BOTH": "On {when} neither the loss nor the profit has a limit.",
           "ONE_EVEN": "It breaks even at {even}, {away} from the price now.", "EVENS": "It breaks even at {evens}.", "NEVER_EVEN": "It does not break even at any price on {when}.", "CHANCE": "A model puts the chance of some profit on {when} at {chance}.",
           "FOUND": "Sets found: {all}. Within the limits on the page: {count}. Each gains by the model if the price ends where you said.", "FOUND_OPEN": "In {open} of these the loss has no limit.", "NONE_FOUND": "No set of options gains by the model if the price ends where you said."},
          "The chance is a model’s, for that one day. Whether a trade suits you is not said, and the sets are not ranked by how likely they are.", ("two expiries", "no limit on the loss", "wizard before Go")),
    _rule("DV_BIGMOVE_001", "The six checks for a big move", (STUDY,), "the six checks on the last closed 5-minute candle; the stored test of the same rules", "checks met; average result after costs in both periods of the test", "5-minute candles", (_APP("the rules of fno/analysis/bigmove.py"),),
          "each check, the test’s averages and likely ranges", "the test itself", "without a stored test the page says so", "C",
          {"CHECKS": "{up} of {all} checks are met for a rise and {down} for a fall, on the candle closed at {time}.", "SIGNAL_UP": "All {all} checks came together for a rise at {time}.", "SIGNAL_DOWN": "All {all} checks came together for a fall at {time}.",
           "BELOW": "In the app’s own test these signals lost on average after costs: {first} a signal in the first nine months and {held} in the held-back three.", "ABOVE": "In the app’s own test these signals gained on average after costs: {first} a signal in the first nine months and {held} in the held-back three.",
           "MIXED": "In the app’s own test the average after costs was {first} a signal in the first nine months and {held} in the held-back three."},
          "The checks describe the last candle. They are not a forecast.", ("no stored test", "a name that was not in the test")),
    _rule("DV_BACKTEST_001", "What a backtest showed", (BACKTEST,), "closed trades after charges; average, its 95% range, best and worst trade", "the range against zero (fno/analysis/verdicts.py)", "20 trades", (_APP("20 trades"), Threshold("", "def", "a 95% range above or below zero"),
          Threshold("bt_best_pct", "choice", "from half the total on, one trade made the result")), "average, range, share that made money, worst trade", "the best trade’s share of the total", "under 20 trades nothing is concluded", "C",
          {"MADE_MONEY": _BACK + ", all of it above zero.", "LOST_MONEY": _BACK + ", all of it below zero.", "COULD_BE_LUCK": _BACK + ". It includes zero, so the result could be luck.", "TOO_FEW": "The rules gave {trades} trades, {average} each on average after charges. With under {few}, luck decides most of it.",
           "NONE": "No stored day met these rules.", "ONE_TRADE": "The best single trade made {best}, {share} of the whole total of {total}.", "WINNERS": "{won} of the trades made money. The worst one lost {worst}."},
          "Stops are checked once a day and the gap between bid and ask is assumed. The best of many strategies looks better than it is.", ("19 and 20 trades", "a range touching zero")),
    _rule("FL_VIEW_001", "What each group holds", (FLOWS, CONTRACTS, FLOW_HISTORY, MARKET), "contracts held bought and sold at the close, today and the day before", "net = bought less sold; change = net less the net before (fno/analysis/flows.py)", "two days",
          (_APP("medium and strong from 20 and 50% of all contracts in index futures, 6 and 25% in stock futures, 5 and 20% in index options"),), "net, change and the page’s own view", "FL_OPPOSITE_001", "without the day before no change is given", "B",
          {"LISTED": "In {segment}, more bought than sold contracts are held by {longs}, and more sold than bought by {shorts}.", "ALL_ONE": "In {segment}, all of {who} hold more {side} than {other} contracts.",
           "GREW": "{who} hold {net} more {side} than {other} contracts in {segment}, and that gap grew by {change} on the day.", "SHRANK": "{who} hold {net} more {side} than {other} contracts in {segment}, and that gap shrank by {change} on the day.",
           "TURNED": "{who} changed sides in {segment}: they now hold {net} more {side} than {other} contracts.", "SAME": "{who} hold {net} more {side} than {other} contracts in {segment}, as on the day before.", "NO_EARLIER": "{who} hold {net} more {side} than {other} contracts in {segment}."},
          "Positions can be there to protect shares, so they are not a view on the market. The page’s own view reads what is held and what changed together, the same on every tab.", ("net and change with opposite signs", "a day after an expiry")),
    _rule("FL_OPPOSITE_001", "Groups on opposite sides", (FLOWS, CONTRACTS), "FL_VIEW_001 of each group", "pairs with opposite views, both medium or strong", "two groups", (_APP("the scale of FL_VIEW_001"),), "both views", "none", "silent", "B",
          {"OPPOSITE": "{a} on one side and {b} on the other hold sizeable positions in {segment}."}, "Every contract has a holder on each side, so this is normal.", ("a mild view on one side",)),
    _rule("FL_CASH_001", "Shares bought and sold by funds", (FLOWS, CASH, MARKET), "net amount of foreign and Indian funds on each day", "sum over the days shown; days in a row with the same sign", "one day; five for a run", (_APP("₹1,000 crore, from which a day’s amount is medium"), Threshold("", "choice", "three days in a row are named")),
          "bought, sold and net; days each way", "the two on opposite sides", "days without figures are left out and counted", "A",
          {"IN": "{who} put {amount} more into shares than they took out {window}.", "OUT": "{who} took {amount} more out of shares than they put in {window}.", "EVEN": "{who} put about as much into shares as they took out {window}.",
           "RUN_IN": "{who} put more in than they took out on each of the last {run} days.", "RUN_OUT": "{who} took more out than they put in on each of the last {run} days.", "OPPOSITE": "Foreign and Indian funds went opposite ways {window}: {a} against {b}."},
          "First figures of the evening, which NSE can still correct. Shares only, not futures or options.", ("a month still running", "a day without figures")),
    _rule("CA_EVENTS_001", "Events ahead", (*CHAINS, VOLATILITY, WIZARD, ECONOMIC, RESULTS, HOLIDAYS), "events of the calendar with their dates", "those that pass the filters; those before the chosen expiry; the next one", "the calendar file", _COUNTS, "each event with its date, and whether the date is an estimate", "none", "“none listed” is said", "A",
          {"BEFORE": "{count} high-impact releases are listed before the {expiry} expiry. The next is {event} on {date}.", "BEFORE_ONE": "One high-impact release is listed before the {expiry} expiry: {event} on {date}.", "NOT_BEFORE": "No high-impact release is listed before the {expiry} expiry.",
           "OWN": "{symbol} has {kind} on {date}, before the {expiry} expiry.", "SHUT": "The market is shut on {date} for {name}, before the {expiry} expiry.", "RELEASES": "{count} releases pass the filters, {high} of them high-impact.", "NEXT": "The next one is {event} on {date}.",
           "COMPANIES": "{count} events of {names} companies pass the filters, {results} of them results.", "BUSIEST": "The day with the most is {date}, with {count}.", "HOLIDAY": "The next holiday is {name} on {date}, {days} from now.", "HOLIDAYS": "{count} more holidays on weekdays are listed this year.", "EMPTY": "Nothing in the calendar passes these filters."},
          "What an event does to prices is not said.", ("an estimated date", "a holiday on an expiry")),
    _rule("MD_BRIEF_001", "The day in the page’s own sentences", (MARKET,), "lines of fno/analysis/daybrief.py", "as the page builds them", "a stored close", (_APP("those of the module"),), "each line", "sections that disagree", "a section without figures is named", "A",
          {"LINE": "{line}"}, "The page is headed with the next session but describes the last close. Your own notes on it are not read.", ("an expiry day", "a past day")),
    _rule("DK_POSITIONS_001", "Open option positions", (POSITIONS, DRAFTS), "the rows ticked; prices of the chain", "sums; payoff of each name at its first expiry", "a price for each contract", (Threshold("", "choice", "contracts of shares are named as settled in shares from a week before their expiry"),), "each figure", "none", "with a price missing the totals are left out", "A",
          {"BOOK": "{count} open contracts in {names} names. Unbooked: {unbooked}. Booked: {booked}.", "BOOK_NO_TOTAL": "{count} open contracts in {names} names.", "CLOSED": "No contract is open. Booked: {booked}.",
           "EVEN": "{symbol}: the nearest break-even is {even}, {away} from the price. The first expiry is {days}.", "NO_EVEN": "{symbol}: no price breaks even at the first expiry, {days}.", "OPEN_LOSS": "{symbol}: the loss has no limit.", "LOSS": "{symbol}: the most it can lose by the first expiry is {loss}.",
           "TIME": "If only a day passes, these contracts change by about {theta} together.", "DELIVERY": "{symbol} contracts that are in the money on {date} are settled in shares, not cash."},
          "What to do is not said. Nothing of this leaves the app.", ("a missing price", "two expiries"), private=True),
    _rule("DK_ORDERS_001", "Orders of the day", (ORDERS,), "orders, stop orders and alerts as Kite lists them", "counts by state", "a Kite login", _COUNTS, "the broker’s own message for each rejected order", "none", "without a login the panel says so", "A",
          {"COUNTS": "{all} orders today: {done} done, {open} open or waiting, {rejected} rejected and {cancelled} cancelled.", "NONE": "There are no orders today.", "PARTLY": "{count} of the open ones are partly filled.", "STOPS": "Kite holds {count} active stop orders.", "ALERTS": "{on} alerts are on and {off} are off."},
          "Kite forgets the day’s orders overnight. Nothing of this leaves the app.", ("not logged in", "a partly filled order"), private=True),
)

_CONFLICT = ("conflicts", "Conflicting")
_OPTIONS = (("price", "Price"), ("move", "What option prices allow for"), ("volatility", "Volatility"), ("interest", "Open interest"), ("events", "Events"), ("data", "The prices themselves"), _CONFLICT)
SECTIONS = {
    OVERVIEW: _OPTIONS, CHAIN: _OPTIONS, STOCK: _OPTIONS,
    VOLATILITY: (("volatility", "Volatility"), ("shape", "By expiry and strike"), ("move", "What option prices allow for"), ("record", "Past expiries"), ("events", "Events"), _CONFLICT),
    IV: (("volatility", "Volatility"), ("price", "Price"), _CONFLICT),
    MARKET: (("chart", "Price"), ("oi", "Open interest"), ("flows", "Funds"), _CONFLICT),
    SCREENER: (("list", "The list on screen"), ("volatility", "Volatility"), ("interest", "Price and open interest"), _CONFLICT),
    TECHNICAL: (("list", "The list on screen"), ("record", "The signal that is open"), _CONFLICT),
    LIVE: (("sets", "Straddles and strangles"), ("charts", "Charts shown"), ("price", "Price"), _CONFLICT),
    STRADDLES: (("sets", "Sets shown"), ("price", "Price"), _CONFLICT),
    STUDY: (("checks", "The checks now"), ("test", "How they did in testing"), _CONFLICT),
    BACKTEST: (("result", "Result"), ("trades", "Its trades"), _CONFLICT),
    STRATEGY: (("limits_of", "Most it can lose and make"), ("evens", "Break-even"), ("chance", "Chance by the model"), _CONFLICT),
    WIZARD: (("found", "What was found"), ("move", "What option prices allow for"), ("events", "Events"), _CONFLICT),
    EXPIRY: (("limits_of", "Most it can lose and make"), ("evens", "Break-even"), ("move", "What option prices allow for"), _CONFLICT),
    FLOWS: (("held", "Futures and options"), ("cash", "Shares"), ("sides", "Opposite sides"), _CONFLICT),
    CONTRACTS: (("held", "Futures and options"), ("sides", "Opposite sides"), _CONFLICT),
    CASH: (("cash", "Shares"), _CONFLICT),
    FLOW_HISTORY: (("held", "Futures and options"), ("cash", "Shares"), _CONFLICT),
    ECONOMIC: (("events", "Releases"), _CONFLICT), RESULTS: (("events", "Companies"), _CONFLICT), HOLIDAYS: (("events", "Holidays"), _CONFLICT),
    WATCH: (("list", "This list"), _CONFLICT),
    POSITIONS: (("book", "Together"), ("names", "By name"), ("delivery", "Settled in shares"), _CONFLICT),
    DRAFTS: (("book", "Together"), ("names", "By name"), ("delivery", "Settled in shares"), _CONFLICT),
    ORDERS: (("orders", "Orders"), ("waiting", "Waiting at Kite"), _CONFLICT),
}
PAIRS: tuple[Pair, ...] = ()
