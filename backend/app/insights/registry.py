"""Every rule built so far, each with all the fields of docs/ai-insights/DETERMINISTIC_RULE_CATALOGUE.md, the order of the sections
on each page, and the pairs of findings that may be joined. A summary may state only what a rule here states."""
from __future__ import annotations

from dataclasses import dataclass, fields

from .settings import DEFAULTS

ORIGINS = {"app": "used in the app today", "def": "a definition or plain arithmetic", "measured": "from our own stored history", "choice": "a judgement the owner agreed to"}
GRADES = ("A", "B", "C")


@dataclass(frozen=True)
class Threshold:
    """A limit and where it came from. `key` is a setting, or empty for a measured table or arithmetic described in `why`."""
    key: str
    origin: str
    why: str


@dataclass(frozen=True)
class Rule:
    id: str
    version: int
    title: str
    pages: tuple[str, ...]
    inputs: str
    formula: str
    needs: str
    thresholds: tuple[Threshold, ...]
    evidence: str
    against: str
    missing: str
    grade: str
    say: dict[str, str]  # class -> sentence; its keys are the classes
    limit: str
    tests: tuple[str, ...]
    means: str = ""  # what it means in plain words, the only source of "What this means"
    private: bool = False  # fixed text only: never in a wording request
    silent: tuple[str, ...] = ()  # classes that are recorded or left out, but have no sentence

    @property
    def classes(self) -> tuple[str, ...]:
        return (*self.say, *self.silent)


ALL = ("every page",)
LISTS = ("every list and screener",)
CHANGE = ("fno.oi.change",)
TOTAL = ("fno.oi.total",)
TIMES = ("fno.oi.strikes", "fno.oi.options", "fno.oi.futures")


def _sizes(rose: str, fell: str, plain: str) -> dict[str, str]:
    """One sentence for each direction and size. {0} is the size in words."""
    size = {"": "", "_USUAL": ", a usual size this close to expiry", "_LARGER_THAN_USUAL": ", more than usual this close to expiry", "_SMALLER_THAN_USUAL": ", less than usual this close to expiry"}
    return {f"{way}{k}": text + v + "." for way, text in (("ROSE", rose), ("FELL", fell)) for k, v in size.items()} | {"LITTLE_CHANGED": plain}


def _concentration(side: str) -> dict[str, str]:
    base = f"The three largest {side} additions are {{share}} of all {side} additions"
    return {"CONCENTRATED": base + ", more concentrated than usual this close to expiry.", "USUAL": base + ", a usual share this close to expiry.",
            "SPREAD_OUT": base + ", more spread out than usual this close to expiry.", "NO_HISTORY": base + "."}


_PLACE = {"_LOW": ", in the lowest quarter of its past year", "_USUAL": ", in the middle half of its past year", "_HIGH": ", in the highest quarter of its past year", "": ""}
_PAST = (Threshold("", "measured", "lower and upper quarter of the symbol's own history for the same days to expiry (OI_USUAL in rules/oi.py, 24 Dec 2026)"),
         Threshold("oi_past_days", "app", "the app's own minimum in fno/analysis/history.py"))


_LIKE = Threshold("oi_history_days", "measured", "quarters of the symbol's own past closes equally far from expiry, worked out on the day (fno/analysis/usual.py). Used only once the day is over")
_DAYS = Threshold("oi_past_days", "app", "the app's own minimum in fno/analysis/history.py")
_NEAR = "{near} of {side} additions are within two strikes of {atm}, the strike at the money"
_HOLD = "Three strikes hold {share} of all {side} open interest"
_PCR = "The put-call ratio {over} is {pcr}"


def _concentration_rule(side: str) -> Rule:
    return Rule(
        f"OI_{side}_CONCENTRATION_001", 1, f"How concentrated {side} additions are", CHANGE,
        inputs=f"{side} open interest change of each strike shown; days to expiry", formula="top-3 share = the three largest rises ÷ all rises",
        needs="at least 10 strikes and 4 rises; rises larger than falls", thresholds=(*_PAST, Threshold("oi_few_strikes", "choice", "with fewer strikes the share is high by itself")),
        evidence="the share, all additions, the usual range", against="falls on the same side; a narrow strike range",
        missing="too few strikes or rises: no share is given, and the page says why", grade="B", say=_concentration(side), silent=("MOSTLY_CLOSING",),
        limit="A share of additions says nothing about their size.", tests=("last 15 minutes of 24 Dec 2026 is MOSTLY_CLOSING", "9 and 10 strikes", "ties"))


_RULES = (
    # ── shared ──
    Rule("SH_FRESHNESS_001", 1, "How old the data is", ALL,
         inputs="date or time of each source; finished sessions since; whether the count is still running", formula="age = finished sessions after the data's day",
         needs="a date from each source", thresholds=(Threshold("stale_sessions", "app", "daily prices are read again after every session"),),
         evidence="date of every source", against="a newer date on one source than on another", missing="said in words; today's date is never put in its place", grade="A",
         say={"FINAL": "{source} are final figures of {as_of}.", "PROVISIONAL": "{source} are running figures up to {as_of}. The exchange's final figures can differ.",
              "MIXED_DATES": "Not all figures are from the same day: {dates}.", "STALE": "{source} are from {as_of}, and {behind} sessions have finished since.",
              "UNKNOWN": "No date is stored for {source}."},
         limit="Says when the data is from, not whether it is right.", tests=("weekend", "holiday", "open session", "two sources a week apart", "no date")),
    Rule("SH_COVERAGE_001", 1, "How much of the data is there", ALL,
         inputs="readings tried; readings that came back without data", formula="covered = made ÷ tried", needs="the list of readings tried",
         thresholds=(Threshold("coverage_thin_pct", "app", "the Combined Score's cut for low coverage, convergence/score.py"),),
         evidence="names of what is missing", against="none", missing="this rule reports what is missing", grade="A",
         say={"PARTIAL": "{missing} of {asked} readings could not be made: {names}.", "THIN": "Most of this page could not be read: {missing} of {asked} readings are missing ({names})."},
         silent=("FULL",), limit="Coverage is not reliability.", tests=("none missing", "one missing", "all missing", "a zero is not missing")),
    Rule("SH_PRICE_WINDOW_001", 1, "Price change over the chosen window", (*CHANGE, *TOTAL, *TIMES),
         inputs="price at both ends; yearly volatility at the start (India VIX for NIFTY, at-the-money IV for the others)",
         formula="end ÷ start − 1; usual move = volatility ÷ √252 × √(sessions, or minutes ÷ 375 within a day)", needs="both prices",
         thresholds=(Threshold("price_little", "def", "a quarter of normally distributed moves are smaller"), Threshold("price_large", "def", "about one normally distributed move in ten is larger")),
         evidence="both prices, the usual move", against="running prices", missing="without volatility the change is stated without a size word", grade="A",
         say={"LITTLE_CHANGED": "{ctx.instrument} changed little {ctx.window}: {start} to {end}, {pct_signed}.",
              "ROSE": "{ctx.instrument} rose {pct} {ctx.window}, from {start} to {end}.", "FELL": "{ctx.instrument} fell {pct} {ctx.window}, from {start} to {end}.",
              "ROSE_LARGE": "{ctx.instrument} rose {pct} {ctx.window}, from {start} to {end}, a large move for that time.",
              "FELL_LARGE": "{ctx.instrument} fell {pct} {ctx.window}, from {start} to {end}, a large move for that time."},
         limit="Says how far the price moved, never why.", tests=("15 minutes, one day and ten days", "no volatility", "zero change")),
    Rule("SH_LIST_MIX_001", 1, "What the filtered list is made of", LISTS,
         inputs="class of each row that passes the filters; rows before filtering", formula="count and share per class on the filtered rows", needs="the filters, applied again by the server",
         thresholds=(Threshold("list_few_rows", "app", "the count the app treats as too few for a straddle or backtest record"), Threshold("list_mostly_pct", "def", "a majority")),
         evidence="rows shown, rows before filtering, count per class", against="counts elsewhere on the page that ignore the filters", missing="rows without a class are counted as not rated", grade="A",
         say={"MOSTLY": "{shown} of {all} stocks pass the filters. Most are {group}: {count}.", "MIXED": "{shown} of {all} stocks pass the filters. The largest group is {group} with {count}.",
              "TOO_FEW": "{shown} of {all} stocks pass the filters, too few to describe as a group.", "EMPTY": "No stock passes the filters."},
         limit="Describes the list, not the merit of any stock in it.", tests=("no filter", "no rows", "19 and 20 rows", "rows with no class")),
    Rule("SH_LIST_SECTOR_001", 1, "Sectors that stand out in a list", LISTS,
         inputs="sector of each shown row and of the whole list", formula="share in the list ÷ share in the whole", needs="20 rows, and 5 in the sector",
         thresholds=(Threshold("sector_times", "choice", "twice the usual share"), Threshold("sector_rows", "choice", "one or two stocks do not make a sector stand out"), Threshold("list_few_rows", "app", "as SH_LIST_MIX_001")),
         evidence="both shares and both counts", against="a sector with few listed companies", missing="stocks without a sector are left out and counted", grade="B",
         say={"OVER_REPRESENTED": "{sector} makes up {share} of this list, against {usual} of all stocks."}, silent=("NONE", "TOO_FEW"),
         limit="A large share can come from the filter itself.", tests=("a sector filter keeps the rule silent", "4 and 5 rows", "no sector")),
    Rule("SH_CONFLICT_001", 1, "Findings that disagree", ALL,
         inputs="the findings made; the pairs in PAIRS", formula="a declared pair whose classes match becomes a link", needs="both findings, on the same side and window, of grade A or B before a running count lowers them",
         thresholds=(), evidence="ids of both findings", against="none", missing="one side missing makes no link", grade="B",
         say={"CONFLICTS": "{first} and {second} point in different directions."}, silent=("TOGETHER", "NO_LINK"),
         limit="Only pairs listed here are compared, so no link does not mean agreement.", tests=("opposite", "same direction", "other side", "one missing")),
    Rule("SH_REPORT_GATE_001", 1, "Figures that failed the report check", ("every tab of a full analysis",),
         inputs="stored result of reporting/report_check.py", formula="a figure marked MISMATCH is taken out before any rule reads it", needs="the stored check", thresholds=(),
         evidence="the figure and the values that differ", against="none", missing="no stored check: a limit says the figures are not yet checked", grade="A",
         say={"HELD_BACK": "{figures} left out, because two sources give different values."}, silent=("OK",),
         limit="Covers only the figures the report check compares.", tests=("one mismatch", "none", "no check stored")),
    # ── open interest change ──
    Rule("OI_SCOPE_001", 2, "What the figures cover", (*CHANGE, *TOTAL),
         inputs="expiries, strike range, start and end", formula="read back from the choices", needs="the page's choices", thresholds=(), evidence="number of strikes, both ends, expiries", against="none",
         missing="a choice that cannot be applied stops the summary with a reason", grade="A",
         say={"SHOWN_STRIKES": "Totals cover the {count} strikes shown, {low} to {high}, in shares. The put-call ratio on the page covers all strikes.",
              "ALL_STRIKES": "Totals cover all {count} strikes, in shares.",
              "HELD": "The figures cover all {count} strikes of the expiries chosen, in shares.",
              "HELD_AND_CHANGE": "The figures cover all {count} strikes of the expiries chosen, in shares. Only the net changes are of the {shown} strikes shown, {low} to {high}."},
         limit="With no start chosen, the page compares with the previous close, although its slider reads 9:15 AM.", tests=("no start", "chosen start", "two expiries", "a new expiry", "expiry day")),
    Rule("OI_NET_CHANGE_001", 1, "Net open interest change on each side", (*CHANGE, *TOTAL),
         inputs="open interest per shown strike at start and end", formula="net = Σ(end − start); net % = net ÷ Σ start", needs="both ends for the same contracts",
         thresholds=(Threshold("oi_little_pct", "choice", "9 in 10 daily changes of NIFTY and SENSEX in our history are larger"), *_PAST, Threshold("oi_day_done", "choice", "before this the day is not over, so a day's usual size does not apply")),
         evidence="start, additions, closings, net, usual range", against="a running count, which can be far above the final one", missing="no open interest at the start: said as new, without a percentage", grade="A",
         say={**_sizes("{side} open interest rose by {net} shares ({pct}) across the strikes shown", "{side} open interest fell by {net} shares ({pct}) across the strikes shown",
                       "{side} open interest changed little across the strikes shown: {net_signed} shares, {pct_signed}."),
              "NEW": "{side} open interest is {net} shares across the strikes shown, and none was open at the start."},
         means="A rise means more positions are open. It does not show who bought and who sold, because every position has both.",
         limit="More open positions does not mean more buyers or more sellers.", tests=("0.99% and 1.00%", "zero at the start", "NIFTY 5 days and 1 day before expiry", "no history")),
    Rule("OI_SIDE_BALANCE_001", 1, "Which side changed more", CHANGE,
         inputs="net change of CE and PE", formula="(PE − CE) ÷ (|PE| + |CE|), read only after the signs", needs="OI_NET_CHANGE_001 on both sides, both past its dead band",
         thresholds=(Threshold("oi_far", "def", "with equal signs one side moved at least three times the other"), Threshold("oi_even", "choice", "within 1.2 times of each other")),
         evidence="both net changes", against="opposite signs, where a ratio has no meaning", missing="one side missing or little changed: no finding", grade="B",
         say={**{f"BOTH_{way}_{side}_{far}MORE": f"Open interest, the count of positions still open, {word} on both sides, {'far ' if far else ''}more in {side}: {{larger}} shares against {{smaller}}."
                 for way, word in (("ROSE", "rose"), ("FELL", "fell")) for side in ("CE", "PE") for far in ("", "FAR_")},
              "BOTH_ROSE_EVENLY": "Open interest, the count of positions still open, rose about equally on both sides.", "BOTH_FELL_EVENLY": "Open interest, the count of positions still open, fell about equally on both sides.",
              "OPPOSITE_CE_ROSE": "The two sides moved apart: CE open interest rose and PE open interest fell.", "OPPOSITE_PE_ROSE": "The two sides moved apart: PE open interest rose and CE open interest fell.",
              "LITTLE_CHANGED": "Open interest, the count of positions still open, changed little on both sides."},
         limit="The balance alone misleads: it reads the same when one side adds and when the other closes.", tests=("both up", "both down", "opposite", "exactly 3 to 1", "one side zero")),
    _concentration_rule("CE"), _concentration_rule("PE"),
    Rule("OI_TOP_ADDITIONS_001", 1, "Strikes that added most", CHANGE,
         inputs="change per shown strike and side; the price", formula="largest rises; share = rise ÷ all rises on that side", needs="one rise",
         thresholds=(Threshold("oi_named_pct", "choice", "smaller additions are not worth a name, except the largest"),),
         evidence="strike, change, share, distance from the price", against="falls larger than rises on that side", missing="no rise: silent, and OI_UNWINDING_001 speaks", grade="A",
         say={"NAMED_1": "The largest {side} addition is at {k1} ({v1} shares).", "NAMED_2": "The largest {side} additions are at {k1} ({v1} shares) and {k2} ({v2}).",
              "NAMED_3": "The largest {side} additions are at {k1} ({v1} shares), {k2} ({v2}) and {k3} ({v3})."}, silent=("NONE",),
         limit="The largest addition is not the largest total.", tests=("ties", "one strike", "a strike at the price")),
    Rule("OI_UNWINDING_001", 1, "Positions closed", CHANGE,
         inputs="falls per shown strike and side", formula="closed = Σ falls; closed % = closed ÷ open interest at the start", needs="start and end",
         thresholds=(Threshold("oi_closed_pct", "choice", "smaller amounts are in the evidence of the net change"), Threshold("", "def", "or when more was closed than added")),
         evidence="closed, share of the start, strikes", against="additions on the same side", missing="nothing open at the start: silent. Silent on expiry day, when every position ends", grade="A",
         say={"NOTABLE_1": "{side} positions of {closed} shares were closed ({pct} of the starting count), most at {k1}{where}.",
              "NOTABLE_2": "{side} positions of {closed} shares were closed ({pct} of the starting count), most at {k1} and {k2}{where}."}, silent=("MINOR", "NONE"),
         means="Closed positions had a buyer and a seller. The figures do not show which of them wanted to leave.",
         limit="Strikes can lose positions while the side as a whole gains.", tests=("4.9% and 5%", "falls equal to rises", "expiry day")),
    Rule("OI_WINDOW_COMPARE_001", 1, "Short window against long window", CHANGE,
         inputs="net change in the short window and since the previous close, to the same end", formula="compare the signs", needs="figures within the day",
         thresholds=(Threshold("oi_little_pct", "choice", "as OI_NET_CHANGE_001, on both windows"), Threshold("oi_short_minutes", "choice", "the last part of the day, when no start is chosen")),
         evidence="both changes and both windows", against="positions closed near the end of a day", missing="daily figures only: silent", grade="B",
         say={"REVERSED_FELL": "{side} open interest rose {day_pct} since the previous close, but fell {pct} {short}.", "REVERSED_ROSE": "{side} open interest fell {day_pct} since the previous close, but rose {pct} {short}.",
              "SAME_ROSE": "{side} open interest also rose since the previous close, by {day_pct}.", "SAME_FELL": "{side} open interest also fell since the previous close, by {day_pct}.",
              "QUIET_ROSE": "{side} open interest changed little {short}, after it rose {day_pct} since the previous close.",
              "QUIET_FELL": "{side} open interest changed little {short}, after it fell {day_pct} since the previous close."}, silent=("NOT_AVAILABLE",),
         limit="Many positions are closed near the end of a day, so a late fall is common.", tests=("24 Dec 2026", "minutes stored from 12:54", "window equal to the day")),
    Rule("OI_VIX_CONTEXT_001", 1, "India VIX beside the window", (*CHANGE, *TOTAL),
         inputs="India VIX at both ends; its past year of closes", formula="change in points; place = share of past closes that were lower", needs="both readings; 60 closes for the place",
         thresholds=(Threshold("vix_little", "choice", "smaller changes happen most days"), Threshold("vix_past_days", "app", "the app's own minimum in fno/analysis/history.py"),
                     Threshold("", "measured", "quarters of its own past year, worked out on the day")),
         evidence="both readings, its place in the year", against="none", missing="silent", grade="A",
         say={f"{way}{k}": text + v + "." for way, text in (("ROSE", "India VIX rose from {start} to {end}"), ("FELL", "India VIX fell from {start} to {end}"), ("LITTLE_CHANGED", "India VIX changed little, {start} to {end}"))
              for k, v in _PLACE.items()},
         limit="India VIX is worked out from NIFTY options, so it is shown only for NIFTY.", tests=("BANKNIFTY is silent", "missing minutes")),
    Rule("OI_ATM_PROXIMITY_001", 1, "How close to the price the additions are", CHANGE,
         inputs="rises per shown strike; the strike at the money", formula="near share = rises within two strikes of the strike at the money ÷ all rises", needs="rises larger than falls; at least 10 strikes and 4 rises",
         thresholds=(Threshold("", "choice", "two strikes each side"), _LIKE, _DAYS),
         evidence="near share, the strikes counted, the usual range", against="a price that moved in the window, since near is measured at its end", missing="silent", grade="B",
         say={"NEAR_THE_PRICE": _NEAR + ", more than usual this close to expiry.", "USUAL": _NEAR + ", a usual share this close to expiry.",
              "AWAY_FROM_THE_PRICE": _NEAR + ", less than usual this close to expiry.", "NO_HISTORY": _NEAR + "."},
         limit="The distance between strikes differs between symbols, so this share cannot be compared across them.", tests=("price between two strikes", "strike at the money outside the range")),
    Rule("OI_STRIKE_POSITION_001", 1, "Additions above and below the price", CHANGE,
         inputs="rises per shown strike and side; the price at the end", formula="share of CE rises above the price; share of PE rises below it", needs="rises on both sides; strikes shown on both sides of the price",
         thresholds=(Threshold("oi_mostly_pct", "choice", "three quarters is mostly"),), evidence="both shares", against="none", missing="silent", grade="A",
         say={"USUAL_SHAPE": "{share_above} of CE additions are above the price and {share_below} of PE additions are below it, where most trading usually is.",
              "BOTH_SIDES": "{share_above} of CE additions are above the price and {share_below} of PE additions are below it."},
         limit="Options away from the price trade most, so this shape is common. It is context, not a sign of direction.", tests=("a strike equal to the price counts in neither share", "74.9% and 75%")),
    Rule("OI_PRICE_CONTEXT_001", 1, "Open interest change beside the price move", CHANGE,
         inputs="SH_PRICE_WINDOW_001 and OI_SIDE_BALANCE_001 of the same window", formula="the two classes looked up in a fixed table", needs="both findings", thresholds=(Threshold("", "app", "those of the two rules"),),
         evidence="price change and both net changes", against="option prices and volatility, which this does not look at", missing="silent when the price changed little, or the sides moved apart or evenly", grade="C",
         say={f"PRICE_{way}_{key}": f"While {{ctx.instrument}} {word} {{price_pct}}, {rest}." for way, word in (("ROSE", "rose"), ("FELL", "fell"))
              for key, rest in (("CE_ADDED", "open interest rose mainly on the CE side"), ("PE_ADDED", "open interest rose mainly on the PE side"), ("OI_FELL", "open interest fell on both sides"))},
         silent=("INCONCLUSIVE",), limit="Two things that happened together. It does not show who bought or who sold, or what comes next.", tests=("every pair in the table", "price little changed", "sides moved apart")),
    # ── open interest held ──
    Rule("OI_LARGEST_TOTAL_001", 1, "Strikes with the most open interest", (*TOTAL, *CHANGE),
         inputs="open interest of every strike of the chosen expiries", formula="largest per side; distance from the price", needs="open interest on both sides", thresholds=(),
         evidence="both strikes, both counts, their lead over the next strike", against="a small lead over the next strike", missing="silent", grade="A",
         say={"BELOW_AND_ABOVE": "The most CE open interest is at {ce_strike} and the most PE open interest at {pe_strike}. Traders often watch these strikes.",
              "SAME_STRIKE": "The most open interest of both CE and PE is at {strike}. Traders often watch this strike.",
              "INVERTED": "The most CE open interest is at {ce_strike} and the most PE open interest is above it, at {pe_strike}."},
         limit="Often watched does not mean they hold. In our stored closes, expiry fell between these two strikes no more often than between equal distances the other way round.",
         tests=("same strike on both sides", "PE strike above the CE one", "tie")),
    Rule("OI_TOTAL_CONCENTRATION_001", 1, "How concentrated all open interest is", TOTAL,
         inputs="open interest of every strike of one expiry", formula="share of the three largest strikes in the side's total", needs="one expiry; 15 strikes with open interest",
         thresholds=(_LIKE, _DAYS, Threshold("oi_total_strikes", "choice", "with fewer strikes the share is high by itself")),
         evidence="the three strikes, their shares, the usual range", against="round strikes, which always hold more", missing="more than one expiry or too few strikes: not given, and the page says why", grade="B",
         say={"CONCENTRATED": _HOLD + ", more than usual this close to expiry.", "USUAL": _HOLD + ", a usual share this close to expiry.", "SPREAD_OUT": _HOLD + ", less than usual this close to expiry.", "NO_HISTORY": _HOLD + "."},
         limit="Says how open interest is spread, not how much there is.", tests=("one expiry and two", "14 and 15 strikes")),
    Rule("OI_DOMINANT_STRIKE_SHIFT_001", 1, "Has the largest strike moved", (*TOTAL, *CHANGE),
         inputs="the strike with most open interest on each side at both ends", formula="compare the two strikes; lead = first less second ÷ first", needs="all strikes at both ends",
         thresholds=(Threshold("oi_lead_pct", "choice", "stops flicker between strikes that are nearly equal"),), evidence="both strikes at both ends", against="the price moving the same way", missing="silent", grade="B",
         say={f"MOVED_{w}": f"The strike with the most {{side}} open interest moved {w.lower()}, from {{old_strike}} to {{new_strike}}." for w in ("UP", "DOWN")},
         silent=("SAME", "TOO_CLOSE"), limit="A move often only follows the price.", tests=("lead of 4.9% and 5%", "tie", "a strike first listed in the window")),
    Rule("OI_PCR_LEVEL_001", 1, "Put-call ratio against its own past", (*TOTAL, *CHANGE, "fno.oi.options"),
         inputs="PE and CE open interest over the page's own strikes and expiries", formula="PE ÷ CE; place among past closes equally far from expiry", needs="CE open interest; 60 past closes for the place",
         thresholds=(_LIKE, _DAYS), evidence="ratio, both sides, middle half of past closes", against="the ratio of only the strikes shown can be quite different", missing="no CE open interest: silent. No past: the ratio without a place", grade="B",
         say={"LOW": _PCR + ", in the lowest quarter of past closes this close to expiry.", "USUAL": _PCR + ", in the middle half of past closes this close to expiry.",
              "HIGH": _PCR + ", in the highest quarter of past closes this close to expiry.", "NO_HISTORY": _PCR + "."},
         limit="Traders read a high ratio both ways, so no direction is given.", tests=("no CE open interest", "59 and 60 closes", "two expiries")),
    Rule("OI_PCR_CHANGE_001", 1, "Change in the put-call ratio", (*TOTAL, *CHANGE, "fno.oi.options"),
         inputs="PE and CE open interest of the same contracts at both ends", formula="end − start; the side whose own change moved it more", needs="both sides at both ends",
         thresholds=(Threshold("pcr_little", "choice", "about the smallest change its two decimals show clearly"),), evidence="both ratios, both sides' changes", against="an expiry that ended inside the window", missing="silent", grade="A",
         say={"ROSE_PE_ROSE": "The put-call ratio rose from {pcr_start} to {pcr_end}, mainly because PE open interest rose.", "ROSE_CE_FELL": "The put-call ratio rose from {pcr_start} to {pcr_end}, mainly because CE open interest fell.",
              "FELL_CE_ROSE": "The put-call ratio fell from {pcr_start} to {pcr_end}, mainly because CE open interest rose.", "FELL_PE_FELL": "The put-call ratio fell from {pcr_start} to {pcr_end}, mainly because PE open interest fell.",
              "LITTLE_CHANGED": "The put-call ratio changed little, {pcr_start} to {pcr_end}."},
         limit="The ratio can fall while PE positions are being added.", tests=("both sides up", "each side as the cause", "0.019 and 0.02")),
    Rule("OI_STRIKE_PATTERN_001", 1, "One option's price and open interest together", TOTAL,
         inputs="price and open interest of the option with the largest change on each side, since the previous close", formula="history.buildup (fno/analysis/history.py), with the size limits it lacks", needs="previous close and open interest of the same option; a recent trade",
         thresholds=(Threshold("pattern_price_pct", "app", "the screener's limit for futures, extended to options by choice"), Threshold("pattern_oi_pct", "app", "the screener's limit for futures, extended to options by choice")),
         evidence="both prices and both counts", against="time and falling volatility, which lower an option's price without any selling", missing="too small or an old last trade: silent", grade="C",
         say={f"OI_{o}_PRICE_{p}": f"In the {{strike}} {{side}}, open interest {ow} {{oi_change}} while its price {pw} {{price_change}}. The app calls this {{label}} in this option."
              for o, ow in (("UP", "rose"), ("DOWN", "fell")) for p, pw in (("UP", "rose"), ("DOWN", "fell"))},
         silent=("TOO_SMALL",), limit="The name is the usual reading, for this option only. In a PE, a long build-up leans against the index.", tests=("under each limit", "old last trade", "no previous count")),
    # ── open interest over time ──
    Rule("OI_STRIKE_LINES_001", 1, "Chosen strikes over time", ("fno.oi.strikes",),
         inputs="open interest of each ticked line at its first and last point of the period", formula="last − first in shares; the largest rise and the largest fall", needs="something open at the first point",
         thresholds=(Threshold("oi_line_pct", "choice", "smaller changes are in the evidence"), Threshold("", "choice", "from ten times its start no percentage is given, because the line began almost empty")), evidence="every line with its change, counts and first time", against="a strike first listed inside the period", missing="a line with nothing open at its start is left out and named", grade="A",
         say={"BOTH_WAYS": "Of the lines ticked, {grew} grew most, by {up} shares ({up_by}), and {shrank} shrank most, by {down} ({down_by}).",
              "GREW_MOST": "Of the lines ticked, {grew} grew most, by {up} shares ({up_by}). None shrank much.", "SHRANK_MOST": "Of the lines ticked, {shrank} shrank most, by {down} shares ({down_by}). None grew much.",
              "LITTLE_CHANGED": "Open interest of the lines ticked changed little.", "ONE_ROSE": "Open interest of {name} rose by {net} shares ({by}).", "ONE_FELL": "Open interest of {name} fell by {net} shares ({by}).",
              "ONE_LITTLE": "Open interest of {name} changed little, {pct_signed}."},
         limit="Most active on this page means most traded, not most open.", tests=("one line", "4.9% and 5%", "a strike first listed in the period")),
    Rule("OI_OVER_TIME_001", 1, "Option open interest over days", ("fno.oi.options",),
         inputs="daily CE and PE totals of the chosen expiries", formula="last total; place among past closes equally far from expiry", needs="60 past closes for the place",
         thresholds=(_LIKE, _DAYS), evidence="last total, middle half of past closes", against="totals drop after every expiry", missing="no past: the total without a place", grade="B",
         say={"HIGHER_THAN_USUAL": "{side} open interest is {total} shares, higher than usual {when}.", "USUAL": "{side} open interest is {total} shares, usual {when}.",
              "LOWER_THAN_USUAL": "{side} open interest is {total} shares, lower than usual {when}.", "NO_HISTORY": "{side} open interest is {total} shares at the end of the period."},
         limit="Totals drop after every expiry, so they are never compared with the day before.", tests=("expiry day", "59 and 60 closes", "expiries chosen by date")),
    Rule("OI_FUTURES_ACTION_001", 1, "Futures open interest beside the price", ("fno.oi.futures",),
         inputs="the symbol's price change and the open interest change of the ticked months, against the day before", formula="screener.action (fno/analysis/screener.py), on the page's own price and months", needs="the same contracts on both days",
         thresholds=(Threshold("pattern_price_pct", "app", "MIN_MOVE in fno/analysis/screener.py"), Threshold("pattern_oi_pct", "app", "MIN_OI_MOVE in fno/analysis/screener.py"),
                     Threshold("", "measured", "positions move to the next month from five sessions before a monthly expiry (ROLLOVER in fno/web/explain.py)")),
         evidence="both changes and the months used", against="the days before a monthly expiry, when positions move to the next month; the grade is then lower", missing="expiry days, and those days when one month alone is ticked: not read, and the page says why", grade="B",
         say={"LONG_BUILD_UP": "On {day}, {ctx.instrument} rose {price} and futures open interest rose {oi}. The usual name for this is {label}.",
              "SHORT_COVERING": "On {day}, {ctx.instrument} rose {price} and futures open interest fell {oi}. The usual name for this is {label}.",
              "SHORT_BUILD_UP": "On {day}, {ctx.instrument} fell {price} and futures open interest rose {oi}. The usual name for this is {label}.",
              "LONG_UNWINDING": "On {day}, {ctx.instrument} fell {price} and futures open interest fell {oi}. The usual name for this is {label}.",
              "TOO_SMALL": "On {day} there is no clear reading: {ctx.instrument} moved {price_signed} and futures open interest {oi_signed}."},
         limit="A name for a pattern, not proof of who traded.", tests=("0.99% and 1%", "monthly expiry day", "week before a monthly expiry")),
    Rule("OI_FUTURES_OVER_TIME_001", 1, "Futures readings over days", ("fno.oi.futures",),
         inputs="price and futures open interest change of each day in the period, same contracts", formula="OI_FUTURES_ACTION_001 on each day; count per class", needs="20 days with open interest by month",
         thresholds=(Threshold("pattern_price_pct", "app", "as OI_FUTURES_ACTION_001. The page's own colours have no minimum size"), Threshold("pattern_oi_pct", "app", "as OI_FUTURES_ACTION_001"),
                     Threshold("oi_span_days", "choice", "about a month of sessions"), Threshold("oi_span_read", "choice", "one or two days are not a pattern"), Threshold("", "def", "half or more of the readable days is mostly")),
         evidence="count per class, days too small to read", against="days near a monthly expiry", missing="days without open interest by month are left out and named", grade="B",
         say={**{f"MOSTLY_{k}": "On {readable} of {days} days both changes were large enough to read. The most common was {label}, {count} times." for k in ("LONG_BUILD_UP", "SHORT_COVERING", "SHORT_BUILD_UP", "LONG_UNWINDING")},
              "MIXED": "On {readable} of {days} days both changes were large enough to read. No pattern made up half of them.", "FEW_READABLE": "Only {readable} of {days} days had both changes large enough to read.",
              "NONE_READABLE": "On none of the {days} days were both changes large enough to read."},
         limit="Past days only. It does not carry forward.", tests=("all days too small", "a monthly expiry inside the period", "19 and 20 days")),
)
RULES: dict[str, Rule] = {r.id: r for r in _RULES}

# page -> its sections in order. A finding names one of them as its part.
SECTIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "fno.oi.change": (("overview", "Overview"), ("strikes", "Strikes"), ("totals", "Totals by side"), ("largest", "Largest strikes"), ("pcr", "Put-call ratio"),
                      ("vix", "India VIX"), ("compare", "Short against long window"), ("conflicts", "Conflicting")),
    "fno.oi.total": (("largest", "Largest strikes"), ("share", "How concentrated"), ("pcr", "Put-call ratio"), ("totals", "Net change on the strikes shown"),
                     ("pattern", "Price and open interest of one option"), ("overview", "Price"), ("vix", "India VIX"), ("conflicts", "Conflicting")),
    "fno.oi.strikes": (("lines", "Chosen strikes"), ("overview", "Price"), ("conflicts", "Conflicting")),
    "fno.oi.options": (("totals", "Open interest"), ("pcr", "Put-call ratio"), ("overview", "Price"), ("conflicts", "Conflicting")),
    "fno.oi.futures": (("last", "Last day shown"), ("days", "Over the period"), ("overview", "Price"), ("conflicts", "Conflicting")),
}


@dataclass(frozen=True)
class Pair:
    """Two rules that may be joined when their classes start as given. `kind` is conflicts or together."""
    kind: str
    first: str
    second: str
    when: tuple[tuple[str, str], ...]
    same_side: bool = True
    told_by: str = ""  # the rule whose own sentence already states both sides


PAIRS = (
    Pair("conflicts", "OI_NET_CHANGE_001", "OI_WINDOW_COMPARE_001", (("ROSE", "REVERSED"), ("FELL", "REVERSED")), told_by="OI_WINDOW_COMPARE_001"),
    Pair("together", "SH_PRICE_WINDOW_001", "OI_SIDE_BALANCE_001", (("", ""),), same_side=False),
)


def problems(r: Rule) -> list[str]:
    """What a rule lacks. Every field must be filled, and every limit must say where it came from."""
    empty = [f.name for f in fields(r) if f.name not in ("thresholds", "means", "private", "silent") and not getattr(r, f.name)]
    out = [f"{r.id}: {name} is empty" for name in empty]
    out += [f"{r.id}: a threshold has no known origin ({t.key or t.why})" for t in r.thresholds if t.origin not in ORIGINS]
    out += [f"{r.id}: a threshold does not say why ({t.key})" for t in r.thresholds if not t.why]
    out += [f"{r.id}: {t.key} is not a setting" for t in r.thresholds if t.key and t.key not in DEFAULTS]
    return out + ([f"{r.id}: grade {r.grade}"] if r.grade not in GRADES else [])
