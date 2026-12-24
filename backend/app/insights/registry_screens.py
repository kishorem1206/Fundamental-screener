"""The rules of phase A3: Trendline Pressure, the Stage Screener, the Opportunities lists, TradingView's screener and the list views of the
technical screens. The classes and limits are the app's own (technical/trendlines, technical/stages, technical/opportunities)."""
from __future__ import annotations

from .rule import Pair, Rule, Threshold

LINE, LINES, STAGE, STAGES = ("tl.stock",), ("tl.list",), ("st.stock",), ("st.list",)
OPP, OPP_STOCK, TV = ("opp.lists",), ("opp.stock",), ("tv.rows",)
SCANS = ("list.rsi", "list.macd", "list.bollinger", "list.elliott")

_READS = "The app reads this as {status}: "
_AT = "The line is at {line}, {distance} above the close of {close}"
_DROPPED = "An earlier line, from {start}, was dropped on {end}: "
_STAGES = {"ONE": "a base after a decline", "TWO": "an advance", "THREE": "a top after an advance", "FOUR": "a decline"}
_SAVED = Threshold("", "app", "the live value from the page's Method panel (trendline_settings)")
_WEAK_TEST = "In the app’s own test, stocks with these setups did not clearly do better than an ordinary stock."

RULES = (
    Rule("TL_STATUS_001", 1, "Trendline status and why", LINE,
         inputs="status, distance, quality, break date and the setup checks, as stored", formula="technical/trendlines/engine.py, _status", needs="a falling line",
         thresholds=(_SAVED,), evidence="the checks behind the status, met and not met", against="the other timeframe's line; Stage 3 or 4", missing="no line: the page says that no falling line fits", grade="B",
         say={"EARLY_FAR": _READS + "the line is {distance} above the close, and the app starts watching within {limit}.", "EARLY_CANDIDATE": _READS + "price has not yet fallen far enough from the last high to confirm the line.",
              "EARLY_WEAK": _READS + "the line’s quality is {quality}, under the {need} the app asks for.", "DEVELOPING": _READS + "price is within {limit} of the line. Not met for the next step: {missing}.",
              "PRE_BREAKOUT": _READS + "price is within {limit} of the line, and all the other checks are met.", "BREAKING_OUT": _READS + "price closed above the line on {day}, without all the signs of strength the app asks for.",
              "ABOVE_UNCONFIRMED": _READS + "price is above the line, but no finished candle counts as a break yet.", "CONFIRMED": _READS + "price closed above the line on {day}, on high volume and in the upper half of the candle.",
              "EXTENDED_OLD": _READS + "price closed above the line {ago}, on {day}, so the break is no longer new.", "EXTENDED_FAR": _READS + "price is already {distance} above the line.",
              "FAILED": _READS + "price closed above the line on {day} and is back under it.", "INVALIDATED_ENDED": _READS + "the line itself no longer holds.",
              "INVALIDATED_BACK": _READS + "price closed above the line on {day}, and has long been back under it.", "INVALIDATED_FLOOR": _READS + "price fell below its lows since the line began."},
         limit=_WEAK_TEST, tests=("each status", "a changed setting", "a candidate line that reads early")),
    Rule("TL_DISTANCE_001", 1, "Distance from the line", LINE,
         inputs="the line's value and the close on the same date", formula="(line − close) ÷ close", needs="both", thresholds=(_SAVED,), evidence="close, line value, date", against="none", missing="silent", grade="A",
         say={"ABOVE": "The close of {close} is {distance} above the line at {line}.", "ON_LINE": "The close of {close} is on the line.", "VERY_CLOSE": _AT + ", very close by the app’s measure.", "NEAR": _AT + ", near by the app’s measure.",
              "DEVELOPING": _AT + ", inside the {limit} the app watches.", "FAR": _AT + "."},
         limit="The line falls a little with every candle, so the distance changes even when price does not.", tests=("a distance of 0", "2%, 5% and 8%", "above the line")),
    Rule("TL_TOUCH_QUALITY_001", 1, "Touches and fit", LINE,
         inputs="touches, highs above the line without a close, quality", formula="technical/trendlines/engine.py, _score", needs="two highs", thresholds=(_SAVED,), evidence="date of each touch; the parts of the quality score",
         against="highs above the line", missing="silent", grade="A",
         say={k + tail: "The line starts at the high of {price} on {start} and touches {touches}. Its quality is {quality} of {most}, " + how + ("" if not tail else " {pokes} went above it later without a close above.")
              for k, how in (("GOOD", "over the {need} the app asks for."), ("LOW", "under the {need} the app asks for.")) for tail in ("", "_POKED")},
         limit="A high above the line without a close there is counted as a poke, never as a touch.", tests=("quality at the limit", "two touches only", "no poke")),
    Rule("TL_SLOPE_001", 1, "How fast the line falls", LINE,
         inputs="slope of the line per candle; the close", formula="slope ÷ close, for a week", needs="the stored line", evidence="the line's value at both ends", against="none", missing="silent", grade="A", thresholds=(),
         say={"VALUE": "The line falls by about {slope} of the price a week."}, limit="A steep line is not better or worse by itself.", tests=("weekly and daily lines on one scale",)),
    Rule("TL_VOLUME_001", 1, "Volume near the line", LINE,
         inputs="recent volume beside its 50-candle average; volume of falling candles", formula="technical/trendlines/engine.py, _volume", needs="50 candles", thresholds=(Threshold("", "app", "under 0.9 of the average, with quieter falling candles"),),
         evidence="the ratio, the accumulation score, the last candle", against="accumulation the other way", missing="silent", grade="B",
         say={"DRIED_UP": "Recent volume is {share} times its {count}-candle average, and falling candles have got quieter. The app counts that as volume drying up.",
              "NOT_DRIED": "Recent volume is {share} times its {count}-candle average. The app does not count that as dried up."},
         limit="“Accumulation” in the figures is worked out from price and volume. It does not show who is buying.", tests=("both flags", "neither")),
    Rule("TL_TIME_NEAR_001", 1, "Time spent near the line", LINE,
         inputs="closes and the line's value at each candle", formula="last candles in a row under the line and within the near distance", needs="the line's slope and start", thresholds=(_SAVED,), evidence="first candle of the run", against="none", missing="silent", grade="A",
         say={"STAYED": "Price has stayed under the line and within {near} of it for {run}."}, limit="The line is drawn again as highs change, so this counts against today’s line.", tests=("one candle", "a run broken by one candle")),
    Rule("TL_BREAK_001", 1, "An earlier line that broke", LINE,
         inputs="the last line that ended before this one", formula="technical/trendlines/engine.py, stateline_value", needs="line history", thresholds=(_SAVED,), evidence="start, end and kind", against="a later close back under it", missing="silent", grade="B",
         say={"VOLUME": "Price closed above an earlier line, from {start}, on {end}, on high volume.", "CLOSE": "Price closed above an earlier line, from {start}, on {end}, without high volume.",
              "FAILED": "Price closed above an earlier line, from {start}, on {end}, and soon closed back under it."},
         limit="Lines break often. The app’s test did not find better returns after a break.", tests=("each kind", "no earlier line")),
    Rule("TL_INVALIDATED_001", 1, "An earlier line that was dropped", LINE,
         inputs="the last line that ended before this one", formula="as stored", needs="line history", thresholds=(_SAVED,), evidence="reason and date", against="none", missing="silent", grade="A",
         say={"FAR": _DROPPED + "price had fallen too far below it.", "STALE": _DROPPED + "price had not touched it for too long.", "SUPERSEDED": _DROPPED + "a newer or stronger line took over."},
         limit="Line history is worked out again on every run, so it shows today’s view of the past.", tests=("each reason",)),
    Rule("TL_NEXT_LINE_001", 1, "The next line above", LINE,
         inputs="other falling lines above the close", formula="the nearest of them", needs="more than one line", thresholds=(Threshold("", "def", "nearest means the smallest distance"),), evidence="its touches and start", against="none", missing="silent", grade="B",
         say={"CONFIRMED": "The next falling line above is at {line}, {distance} away.", "CANDIDATE": "The next falling line above is at {line}, {distance} away. It is not confirmed yet."},
         limit="It becomes the line the app reads only if the present one ends.", tests=("only one line", "next line below the price")),
    Rule("TL_MTF_001", 1, "Weekly against daily", LINE,
         inputs="status on weekly and daily candles", formula="both statuses side by side", needs="both scans", thresholds=(), evidence="both distances", against="this is the other reading for the status", missing="says when there is no line on the other chart", grade="B",
         say={"SAME": "The weekly and the daily line both read {weekly}.", "DIFFERENT": "The weekly line reads {weekly} and the daily line {daily}.", "ONE_ONLY": "No falling line fits the {other} chart now, so there is nothing to compare with."},
         limit="They are different lines, so a difference is not an error.", tests=("same", "different", "one scan missing")),
    Rule("TL_PRESSURE_PARTS_001", 1, "What the pressure score is made of", LINE,
         inputs="six parts and their weights", formula="part × weight (technical/trendlines/settings.py)", needs="the parts", thresholds=(_SAVED,), evidence="each part and its weight", against="a missing part, which is left out of the weights", missing="silent", grade="B",
         say={"PARTS": "The pressure score is {score} of {most}. {best} adds most to it, {weak} least."},
         limit="The app says the score is not the chance of a breakout, and higher scores have not meant better returns in its test.", tests=("part missing", "equal parts")),

    Rule("ST_STAGE_001", 1, "Stage and how long", STAGE,
         inputs="stage, sub-stage, weeks and start, as stored", formula="technical/stages/classify.py", needs="60 of 100 points of the conditions readable", thresholds=(Threshold("", "app", "live values from the page's Thresholds panel (stage_thresholds)"),),
         evidence="distance from the 30-week average and its slope; the price since the stage began", against="conditions not met; a change that waits", missing="the stored reason", grade="B",
         say={**{f"STAGE_{k}": "The app reads this as {stage}, " + v + ", for {weeks} since {since}." for k, v in _STAGES.items()}, "NOT_CLASSED": "The app gives this no stage. {reason}."},
         limit="The app’s own test calls the stage a weak predictor. The history of stages is worked out again on every run.", tests=("each stage", "no stage", "a week still open")),
    Rule("ST_CONDITIONS_001", 1, "Conditions met and not met", STAGE,
         inputs="the conditions of the stage: met, not met, not read", formula="counts", needs="as ST_STAGE_001", thresholds=(), evidence="every condition with its weight", against="the ones not met", missing="conditions that could not be read are named", grade="A",
         say={"ALL_MET": "All {read} conditions that could be read for this stage are met.", "SOME": "The app counts {met} of {read} conditions for this stage as met. Not met: {unmet}.", "MANY_UNMET": "The app counts {met} of {read} conditions for this stage as met. The two that count most of those not met: {unmet}."},
         limit="The app’s “confidence” is the share of these conditions that is met, by weight. It is not a chance.", tests=("all met", "two not read", "two and three not met")),
    Rule("ST_NEXT_001", 1, "Signs of the next stage", STAGE,
         inputs="five checks for the stage that usually follows; a change that waits", formula="technical/stages/classify.py, next_signal", needs="a stage", thresholds=(Threshold("", "app", "four of five checks (signal_min_checks); two weeks in a row (confirm_weeks)"),),
         evidence="each check", against="checks not met", missing="silent", grade="C",
         say={"SHOWING": "The app counts {met} of {checks} checks for {next} as met, enough for it to watch for that stage.", "NOT_SHOWING": "The app counts {met} of {checks} checks for {next} as met. It starts watching at {need}.",
              "PENDING": "The latest week fits {next} better. The app waits for {confirm} weeks in a row before it changes the stage."},
         limit="A possible change, not an expected one.", tests=("3 and 4 checks", "a change waiting for one week")),
    Rule("ST_RS_001", 1, "Relative strength, level and direction", STAGE,
         inputs="Mansfield relative strength against the Nifty 500 and its change over four weeks", formula="technical/stages/indicators.py", needs="30 weeks", thresholds=(Threshold("", "app", "zero: the average of the ratio over the past year"),),
         evidence="value and change", against="the Combined Score's own strength figure, which uses the Nifty 50", missing="named", grade="A",
         say={f"{a}_{b}": f"Measured against the {{index}}, strength is {at} its average of the past year and {way}." for a, at in (("ABOVE", "above"), ("BELOW", "below")) for b, way in (("RISING", "rising"), ("FALLING", "falling"), ("FLAT", "unchanged"))},
         limit="Level and direction are two facts. A stock can be stronger than the index and losing ground.", tests=("four quadrants", "no reading")),

    Rule("OPP_LISTS_001", 1, "Which technical lists are fullest", OPP,
         inputs="stocks that qualify for each list; kinds of list each stock is on", formula="lists by count; stocks on three or more kinds of list", needs="the stored build", thresholds=(Threshold("", "app", "three kinds of list (top_families); a place below about the 47th in a list does not count (top.py)"),),
         evidence="counts of the largest lists; the market's condition", against="a weakening market", missing="says when the prices are late", grade="A",
         say={"RANKED": "The fullest lists are {first} with {first_count} stocks and {second} with {second_count}.", "GROUP": "In this group, {first} is the fullest list, with {first_count} stocks.", "MANY_KINDS": "The app finds {count} high up on {kinds} or more different kinds of list.",
              "NO_MANY": "No stock is high up on {kinds} or more different kinds of list.", "EMPTY": "No stock is on any list."},
         limit="No list here has a measured success rate, and a score on one list cannot be compared with a score on another.", tests=("changed settings", "stocks listed but not ranked")),
    Rule("OPP_STOCK_001", 1, "Why one stock is on a list", OPP_STOCK,
         inputs="lists, places, reasons, open items and failure points, as stored", formula="technical/opportunities", needs="the stock on at least one list", thresholds=(), evidence="the stored reasons", against="what is still open", missing="silent", grade="B",
         say={"ON_ONE": "{ctx.instrument} is ranked on one list: {first}, in place {place} of {listed}.", "ON_SOME": "{ctx.instrument} is ranked on {count} lists. It stands highest on {first}, in place {place} of {listed}.", "NOT_RANKED": "{ctx.instrument} is shown under {first}, but the app does not rank it there.",
              "WAITING": "Still open: {open}.", "FAILS": "By the list’s own rule, this would end the reading: {fails}."},
         limit="A list is a filter, not a view on the stock.", tests=("a stock on two lists", "nothing open")),
    Rule("TA_RANGE_BREAK_001", 1, "Breaks of a level", OPP_STOCK,
         inputs="the level's state, distance, break date and closes above it, as stored", formula="technical/opportunities/structure.py", needs="two past highs close together",
         thresholds=(Threshold("", "app", "a break is a close 0.5% above the level; confirmed at two closes above it or 1.5 times the usual volume; failed under 0.99 of it"),), evidence="past highs at the level, volume of the break", against="a break on low volume", missing="silent", grade="B",
         say={"BELOW": "The nearest level made of past highs is {level}. The close is {distance} below it.", "APPROACHING": "The close is {distance} below {level}, a level made of past highs.",
              "DEVELOPING": "Price closed above {level}, a level made of past highs, on {day}. The app does not count the break as confirmed yet.", "CONFIRMED": "Price closed above {level}, a level made of past highs, on {day}, and the app counts the break as confirmed.",
              "RETEST": "Price closed above {level}, a level made of past highs, on {day}, and has since come back close to it.", "FAILED": "Price closed above {level}, a level made of past highs, on {day}, and is back under it."},
         limit="The level comes from past highs. It is not a promise that price will stop there.", tests=("a break on the last day", "each state", "no level")),
    Rule("TV_ROWS_001", 1, "Rows from TradingView's screener", TV,
         inputs="rows and filters on the screen", formula="counts", needs="a finished scan", thresholds=(Threshold("list_few_rows", "app", "as other lists"),), evidence="market, filters", against="none", missing="silent", grade="C",
         say={"ALL_SHOWN": "{rows} rows match {filters}.", "PART_SHOWN": "{rows} rows match {filters}. The page shows the first {shown}.", "NONE": "No row matches {filters}."},
         limit="These figures come from outside the app. They are never checked against its own data.", tests=("no rows", "no filters", "more rows than shown")),
)

_LIST = (("list", "The list"), ("conflicts", "Conflicting"))
SECTIONS = {
    "tl.stock": (("state", "Where it stands"), ("line", "The line"), ("volume", "Volume"), ("frames", "Weekly and daily"), ("other", "Other lines"), ("score", "The app’s score"), ("conflicts", "Conflicting")),
    "tl.list": _LIST, "st.list": _LIST, **{k: _LIST for k in SCANS}, "tv.rows": (("list", "The scan"), ("conflicts", "Conflicting")),
    "st.stock": (("state", "The stage"), ("conditions", "Conditions"), ("strength", "Against the market"), ("next", "What may come next"), ("conflicts", "Conflicting")),
    "opp.lists": (("list", "The lists"), ("chosen", "The open list"), ("kinds", "On several kinds of list"), ("conflicts", "Conflicting")),
    "opp.stock": (("list", "Where it is listed"), ("open", "What is still open"), ("level", "Past highs"), ("conflicts", "Conflicting")),
}
PAIRS = (
    Pair("conflicts", "ST_STAGE_001", "ST_RS_001", (("STAGE_TWO", "BELOW"), ("STAGE_FOUR", "ABOVE"))),
)
