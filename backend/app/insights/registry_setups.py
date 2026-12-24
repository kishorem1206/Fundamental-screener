"""The rules of the Setups tab: one stock against a named setup, and the list of them. The rules and limits are the app's own
(technical/setups); the past results are those of technical/setups/history.py."""
from __future__ import annotations

from .rule import Rule, Threshold

ONE, LIST = ("su.stock",), ("su.list",)
_READS = "The app reads this as "
_LIMITS = Threshold("", "app", "the limits on the page, or the standard ones (technical/setups/settings.py)")
_BROKE = "price closed above the level of {level} on {day} and is "

RULES = (
    Rule("SU_STATUS_001", 1, "Where a stock stands against the setup", ONE,
         inputs="the reading of the last completed close", formula="technical/setups/qullamaggie.py, read", needs="81 sessions of prices", thresholds=(_LIMITS,), evidence="close, level, distance, volume of the breakout day",
         against="the checks that do not pass", missing="the page says why the stock is not read", grade="B",
         say={"READY": _READS + "ready: the rest is long and tight enough, and the close of {close} is {distance} below the level of {level}.", "READY_AT": _READS + "ready: the rest is long and tight enough, and the close of {close} is at the level of {level}.",
              "BREAKOUT": _READS + "breaking out: " + _BROKE + "still {distance} above it.", "EXTENDED": _READS + "well past the level: " + _BROKE + "now {distance} above it. More than {limit} counts as well past.",
              "FAILED": _READS + "a failed breakout: " + _BROKE + "no longer above it.", "BUILDING": _READS + "building: a rest is under way after a strong rise. Not met for the next step: {missing}.",
              "RISING": _READS + "rising: there is a strong rise, but no rest to read yet.", "NO_RISE": "There is no setup now. Price rose {move} before its last high, and the method asks for {limit}.",
              "NO_TREND": "There is no setup now, although price rose strongly before. Not met: {missing}.", "GAVE_BACK": "There is no setup now. The rest kept {held} of the rise, and the method asks for {limit}."},
         limit="A status says which rules are met. It does not say what price will do next.", tests=("each status", "a close exactly at the level", "a changed limit", "a stock without a 200-day average")),
    Rule("SU_REST_001", 1, "The rise and the rest after it", ONE,
         inputs="low before the rise, high, sessions of the rest and its low", formula="technical/setups/common.py, base_at", needs="a rest of five sessions, or the shorter one set on the page", thresholds=(_LIMITS,), evidence="dates of the low and of the rest; its depth",
         against="none", missing="silent", grade="A",
         say={"NOW": "Price rose {move}, and has since rested for {sessions}. At its low the rest kept {held} of the rise.", "BEFORE": "Price rose {move}, then rested for {sessions} before the breakout. At its low the rest kept {held} of the rise."},
         limit="The rest begins when price first comes within one average daily range of its top, so its length can change by a day or two when a new high is made.", tests=("a rest of one window or more", "a low under the start of the rise")),
    Rule("SU_TIGHT_001", 1, "Whether the rest is getting tighter", ONE,
         inputs="lows, daily ranges and volume of the later part of the rest against the earlier part", formula="technical/setups/qullamaggie.py, signs", needs="as SU_REST_001", thresholds=(_LIMITS,), evidence="each sign with its figure", against="the signs not met", missing="silent", grade="B",
         say={"ALL": "All {all} signs that the rest is getting tighter are there: {names}.", "SOME": "Of the {all} signs that the rest is getting tighter, {met} can be seen: {names}.", "NONE": "None of the {all} signs that the rest is getting tighter can be seen."},
         limit="In the app’s own test, breakouts with more of these signs did not clearly do better.", tests=("none, one and three signs",)),
    Rule("SU_CHECKS_001", 1, "Checks passed and not passed", ONE,
         inputs="every check of the setup", formula="counts", needs="a reading", thresholds=(_LIMITS,), evidence="each check", against="the ones not passed", missing="a check that cannot be made is not counted", grade="A",
         say={"ALL": "All {of} checks pass.", "SOME": "{passed} of {of} checks pass. Not passed: {names}.", "MANY": "Only {passed} of {of} checks pass."}, limit="The checks are of unequal weight to a reader, and the app counts them all the same.", tests=("all passed", "one not counted")),
    Rule("SU_SCORE_001", 1, "What the score is made of", ONE,
         inputs="share of checks passed; sessions of the rest", formula="technical/setups/qullamaggie.py, score", needs="a reading", thresholds=(Threshold("", "choice", "70 points for the checks and 30 for a longer rest; the owner asked for a longer wait to score more"),), evidence="both parts", against="none", missing="silent", grade="B",
         say={"PARTS": "The score is {score} of {most}: {checks} for the checks passed and {length} for the length of the rest."}, limit="The score puts the list in order. It is not the chance of a breakout that works.", tests=("the shortest and the longest rest",)),
    Rule("SU_STOP_001", 1, "How far the reference stop is", ONE,
         inputs="reference stop, average daily range over 20 sessions", formula="distance ÷ average daily range", needs="both", thresholds=(_LIMITS,), evidence="the range; where the stop comes from", against="none", missing="silent", grade="B",
         say={"WITHIN": "The reference stop of the method is at {stop}, {risk} away. That is {times} average daily ranges.", "WIDE": "The reference stop of the method is at {stop}, {risk} away. That is {times} average daily ranges, more than the {limit} it allows."},
         limit="It is a point on the chart that the method uses, not a suggestion. A price can open below it.", tests=("just inside and just past the limit",)),
    Rule("SU_PAST_001", 1, "How past breakouts went", (*ONE, *LIST),
         inputs="every past breakout of the method with the standard limits", formula="technical/setups/history.py, after costs", needs="the weekly test", thresholds=(Threshold("", "app", "0.5% for costs; sold at the stop or at the first close under the average"),),
         evidence="average win and loss; the average without the best results; past breakouts like this one", against="most of the profit came from a few of them", missing="silent", grade="C",
         say={"RESULT": "In the app’s own test since {since}, {won} of {count} such breakouts made money. The average result was {average} and the middle one {middle}."},
         limit="Companies that left the exchange are missing, so the test flatters the method. The past does not say how the next one goes.", means="A setup of this kind loses a little most of the time and gains a lot now and then, so one result says little.", tests=("no test stored", "a group with no breakouts")),
    Rule("SU_LIST_001", 1, "How many are at their level", LIST,
         inputs="status of each stock that passes the page’s filters", formula="counts", needs="one stock", thresholds=(_LIMITS,), evidence="count of each status", against="none", missing="an empty list is told by SH_LIST_MIX_001", grade="A",
         say={"SOME": "Of these, {told}.", "NONE": "None of them is ready or breaking out."}, limit="Few are at their level on most days. A short list is normal.", tests=("one status chosen", "none at the level")),
    Rule("SU_MARKET_001", 1, "The market these setups are in", LIST,
         inputs="close and 200-day average of every stock read; past breakouts by the same share", formula="share above; average result of the group", needs="the scan", thresholds=(Threshold("", "choice", "40% and 60% split the test into three groups"),), evidence="each group of the test", against="none", missing="without the test only the share is given", grade="A",
         say={"SHARE": "{share} of all stocks the app reads are above their {average} average.", "WITH_PAST": "{share} of all stocks the app reads are above their {average} average. In the app’s own test, breakouts at a share of {group} averaged {like}, against {all} for all of them."},
         limit="The groups cover few separate periods, so the difference between them is uncertain.", tests=("39%, 40%, 59% and 60%", "no test stored")),
)
SECTIONS = {
    "su.stock": (("state", "Where it stands"), ("rest", "The rise and the rest"), ("checks", "Checks and score"), ("stop", "The reference stop"), ("past", "How past breakouts went"), ("conflicts", "Conflicting")),
    "su.list": (("list", "The list"), ("market", "The market"), ("past", "How past breakouts went"), ("conflicts", "Conflicting")),
}
