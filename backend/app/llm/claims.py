"""One sentence of commentary against the report's facts: it stands only when a fact says the same (user, 26 Dec 2026).

The earlier checks (ai_schema.py, ai_evidence.py) list what might go wrong, so a new wording passes: "indicating higher valuation than peers"
was not in the word list, and "Borrowings fell to a current ratio of 2.0 from 10.0" had no rupee sign to look at. Here it is the other way
round. Every figure, direction, comparison and judgement has to be bound to the measure it is said of, and that measure's own fact
(app/reporting/facts.py) has to hold the same figure, unit, period, company and direction. What cannot be bound is not let through:

  figure       the measure named with it holds that value, in that unit, for that period; two figures in one step are the fact's own two,
               the right way round
  direction    rose, higher, below, unchanged … equals the state worked out in facts.compare; "not" turns it; a word for several measures
               ("margins", "multiples") holds only when each of them agrees, so a mixed picture is never told as one
  judgement    strong, weak … agrees with the part of the score that judges the measure
  whose        a figure of another company names that company; what management said is told as said
  never        causes, forecasts, advice, a view of the price, and words that no fact covers

A rejected sentence is lost even where a person would let it pass: a sentence written from the facts takes its place (llm/narrative.py)."""
from __future__ import annotations

import re
from collections.abc import Iterable

from app.fundamental.calculations.display import half_up
from app.llm.ai_evidence import _figures, _plain, _unit_said
from app.reporting.facts import EQUAL, HIGHER, LOWER, MEASURES, SAME_AS_PRINTED, Fact

VERSION = "2026-12-27.1"

GOOD_FROM, BAD_BELOW = 65.0, 50.0       # the bands of the report's own rating: "Good" from 65, "Weak" under 50

# ── the measures, longest name first: a span once taken is not read again ("EV/EBITDA" is not EBITDA) ──
_NAMES: list[tuple[str | tuple, str]] = [
    ("fcf_to_pat", r"(?:fcf|free cash flows?)(?:\s*/\s*|[- ]to[- ]|\s+as a share of\s+)(?:pat|net profit|profit)|fcf conversion"),
    ("cash_cycle", r"(?:the )?(?:cash conversion|working[- ]capital) cycle"),
    ("cfo_conversion", r"(?:cfo|cash from operations|operating cash flows?)[- ]to[- ](?:operating[- ])?profit(?: conversion)?|cash conversion|profit before working[- ]capital changes"),
    ("ev_to_ebitda", r"ev\s*/\s*ebitda|ev[- ]to[- ]ebitda"), ("pe_ratio", r"p/?e\b(?: (?:ratio|multiple))?|price[- ]to[- ]earnings(?: ratio)?"),
    ("pb_ratio", r"p/?b\b(?: (?:ratio|multiple))?|price[- ]to[- ]book(?: ratio)?"),
    ("debt_to_equity", r"(?:net )?debt[- /]to[- /]equity(?: ratio| level)?|d/e\b(?: ratio)?|debt/equity|leverage"), ("interest_coverage", r"interest[- ]cover(?:age)?(?: ratio)?"),
    ("current_ratio", r"current ratio"), ("receivable_days", r"receivables?(?: days)?"), ("inventory_days", r"inventor(?:y|ies)(?: days)?"),
    ("ebitda_margin", r"(?:ebitda|operating)(?: profit)? margins?|ebitda(?= and (?:pat|net) margins?)"), ("pat_margin", r"(?:pat|net(?: profit)?|profit) margins?"),
    ("sales_growth", r"(?:sales|revenue|top[- ]line)(?: (?:growth|cagr))+(?: rate)?"), ("profit_growth", r"(?:net profit|profit|pat|earnings)(?: (?:growth|cagr))+(?: rate)?"),
    (("sales_growth", "profit_growth"), r"growth(?: rate)?|\bcagr\b"),
    ("net_cash", r"net[- ]cash(?: position)?"), ("net_debt", r"net[- ]debt"), ("borrowings", r"borrowings?|(?:total |gross )?debt|loans"),
    ("fcf", r"free[- ]cash[- ]flows?|fcf"), ("cfo", r"cfo|(?:operating )?cash[- ]flows? from operations|cash from operations|operating cash(?:[- ]flows?)?"),
    (("cfo", "fcf"), r"cash[- ](?:generation|flows?)(?! from)"),
    ("operating_profit", r"operating (?:profit|earnings)|ebitda"), ("net_profit", r"net (?:profit|income)|pat\b|profits? after tax|earnings|bottom[- ]line|profits?"),
    ("sales", r"sales|revenues?|turnover|top[- ]line"), ("roce", r"roce|return on capital(?: employed)?"), ("roe", r"roe\b|return on equity"), ("roa", r"roa\b|return on assets"),
    ("order_book", r"order[- ]?(?:book|backlog)s?|orders?(?: inflows?| intake)?"), ("promoter_holding", r"promoters?['’]?s?(?: holding| stake)?"),
    (("ebitda_margin", "pat_margin"), r"margins?"), (("roce", "roe"), r"returns?(?: metrics?)?"), (("ebitda_margin", "pat_margin", "roce", "roe"), r"profitability"),
    (("pe_ratio", "ev_to_ebitda", "pb_ratio"), r"(?:valuation )?multiples?|valuations?"), ("balance_sheet", r"balance[- ]sheet(?: strength)?"), ("overall_score", r"(?:overall )?score"),
]
_NAMES_RX = [(k, re.compile(rf"(?<![\w/])(?:{rx})(?![\w])", re.I)) for k, rx in _NAMES]
_KIN = {"sales": "sales", "sales_growth": "sales", "net_profit": "profit", "profit_growth": "profit", "fcf": "fcf", "fcf_to_pat": "fcf", "cfo": "cfo", "cfo_conversion": "cfo", "net_cash": "debt", "net_debt": "debt", "borrowings": "debt"}

_UP = r"rose|ris(?:e|es|en|ing)|grew|grow(?:s|n|ing)?|increas\w*|climb\w*|expand\w*|expansion|widen\w*|accelerat\w*|gain(?:s|ed|ing)?|higher|above|exceed\w*|ahead of|more than|greater|up|larger"
_DOWN = r"fell|fall(?:s|en|ing)?|declin\w*|drop\w*|decreas\w*|reduc\w*|lower\w*|below|under|less than|down|shr[iua]nk\w*|contract(?:ed|s|ing|ion)|compress\w*|narrow\w*|slow\w*|smaller|behind|deleverag\w*"
_SAME = r"stable|steady|flat|unchanged|the same|in line|level with|similar"
_BETTER, _WORSE = r"improv\w*|better|strengthen\w*", r"deteriorat\w*|worse\w*|weaken\w*"
_WAY = re.compile(rf"(?<![\w-])(?:(?P<up>{_UP})|(?P<down>{_DOWN})|(?P<same>{_SAME})|(?P<better>{_BETTER})|(?P<worse>{_WORSE})|(?P<dear>(?:a |at a )?premium)|(?P<cheap>(?:a |at a )?discount))(?![\w-])", re.I)
_GOOD = r"strong(?:ly|er|est)?|robust|solid|healthy|excellent|superior|comfortabl[ey]|impressive|good|high(?:ly)?|efficient|ample"
_BAD = r"weak|poor|thin|low|soft|fragile|stretched|modest|limited|elevated|heavy"
# "ROCE rose above the peers' median" says it stood below them before; the facts give the rise and today's place, never the crossing
_CROSSED = re.compile(r"\b(?:rose|risen|rising|rises|fell|fallen|falling|falls|grew|grown|climbed|dropped|declined|improved|moved|came|went|expanded|increased|decreased)\s+(?:to\s+)?(?:well\s+|far\s+|just\s+)?(?:above|below|over|under|past|beyond)\b", re.I)
_JUDGED = re.compile(rf"(?<![\w-])(?:(?P<good>{_GOOD})|(?P<bad>{_BAD}))(?![\w-])", re.I)
_NOT = re.compile(r"\b(?:not|no|never|neither|nor|without|hardly|cannot)\b|n['’]t\b", re.I)
_PEERS = re.compile(r"\b(?:peers?['’]?|peer group|medians?|aggregate|benchmarks?|sector(?:['’]s)?|industry(?:['’]s)?|rivals?|competitors?)\b", re.I)
_CLAUSE = re.compile(r"(?<!\d),(?!\d)|,(?=\s)|[;:]|\s-\s|\b(?:while|whereas|but|although|though|however|yet)\b", re.I)
_AND = re.compile(r"\band\b|&", re.I)

_NEVER = [
    ("a cause", re.compile(r"\b(?:because|due to|owing to|thanks to|driven by|led by|caus\w+|result(?:s|ed|ing)? (?:in|from)|as a result|on the back of|attribut\w+|stem\w* from|therefore|thus|hence|so that|thereby|enabl\w+|allow(?:s|ed|ing)|support(?:s|ed|ing|ive)?|"
                           r"underpin\w*|drives?|driving|fuel\w*|boost\w*|help(?:s|ed|ing)|translat\w+|giving it|making it|reduces?|limits?|limiting)\b", re.I)),
    ("a forecast", re.compile(r"\b(?:will|shall|going to|likely|expected to|expects?|should|set to|poised|continu\w*|remain on track|outlook is|sustain\w*|upcoming|potential(?:ly)?|future|forecasts?|visibility)\b", re.I)),
    ("advice", re.compile(r"\b(?:buy|sell|hold|accumulate|avoid|invest(?:ment|ing|or|ors)?|opportunit\w+|recommend\w*|upside|downside|target price|entry point|compelling|promising|attractive\w*|appeal\w*)\b", re.I)),
    ("a view of the price", re.compile(r"\b(?:cheap\w*|expensive\w*|under-?valu\w+|over-?valu\w+|mispric\w+|fair(?:ly)? valu\w*|rich(?:ly)?|stretched|demanding|justif\w+|margin of safety|re-?rat\w+|bargain)\b", re.I)),
]
_HEDGED = {"a forecast"}      # a line of what to watch may speak of what is not known yet

_SAID_BY = re.compile(r"\bmanagement\b|\bearnings call\b|\bon the call\b", re.I)
_PERIOD = re.compile(r"\b(?:(?P<q>Q[1-4])\s*)?FY\s?['’]?(?:20)?(?P<y>\d{2})\b", re.I)
_SEQUENTIAL = re.compile(r"\bq-?o-?q\b|\bquarter[- ](?:on|over)[- ]quarter\b|\bsequential\w*|\b(?:prior|previous|preceding|last) quarter\b", re.I)
_LONG_RUN = re.compile(r"\bcagr\b|\b(?:three|3)[- ]?years?\b|\ba year over\b|\bannual(?:ly|ised)?\b|\bper year\b", re.I)
_OF_PROFIT = re.compile(r"^\s*(?:%|per ?cent)\s*(?:of|to)\s+(?:its |the )?(?:net )?(?:profit|pat|earnings)\b", re.I)

_PLAIN_WORDS = frozenset("""a an the its it this that these those of in on at to from by with for and or nor than then both each all three two one several other others own is are was were be been being has have had do does did not no
never neither without against versus vs beside between among over across per about around nearly almost while whereas but although though however yet also still only just well more less most least very much
company group business year years yearly annual annually quarter quarters quarterly half month months fy q1 q2 q3 q4 yoy earlier ago latest last same prior previous period periods time today end since three-year 3-year year-on-year year-over-year
cr crore crores rs inr ₹ percent point points pp x times ratio ratios level levels rate rates trend trends figure figures measure measures metric metrics value values amount share
peers peer peer's peers' median medians aggregate benchmark benchmarks sector industry their respective respectively displayed relative compared comparison
stand stands stood standing remain remains remained show shows showed shown showing indicate indicates indicating reflect reflects reflecting suggest suggests suggesting point mark marks alongside together moved move moves way direction side
part parts position positions strength weakness highest lowest mixed picture overall combined during came come comes
management said say says spoke call""".split())
_WATCH_WORDS = frozenset("""whether if may might could would can again further any change changes rise fall whatever unknown unclear uncertain uncertainty known cannot settle watch monitor monitoring next new expectations expectation expected materialise materialize
reached achieved depth lasts last lasting sustaining sustained sustainability continue continued continues continuing future potential execution pace progress size reversal return persistent sharp significant material sustain prolonged slowdown decline
target targets guidance statement statements result results record short execution""".split())
_WORD = re.compile(r"[A-Za-z][A-Za-z'’\-]*")


class _Said:
    """A sentence read once: its clauses, the measures in it and where they stand."""

    def __init__(self, sentence: str):
        self.text = _plain(sentence).replace("−", "-").strip()
        self.spans: list[tuple[int, int, tuple[str, ...]]] = []
        masked = self.text
        for key, rx in _NAMES_RX:
            for m in rx.finditer(masked):
                self.spans.append((m.start(), m.end(), key if isinstance(key, tuple) else (key,)))
            masked = rx.sub(lambda m: "\x00" * len(m.group(0)), masked)
        self.spans.sort()
        self.masked = masked
        cuts = [0, *(p for c in _CLAUSE.finditer(self.text) for p in (c.start(), c.end())), len(self.text)]
        self.clauses = [(a, b) for a, b in zip(cuts[::2], cuts[1::2]) if self.text[a:b].strip()]

    def clause(self, at: int) -> tuple[int, int]:
        return next(((a, b) for a, b in self.clauses if a <= at < b), (0, len(self.text)))

    def measure_before(self, at: int, inherit: bool = True) -> tuple[int, int, tuple[str, ...]] | None:
        a, _ = self.clause(at)
        near = [s for s in self.spans if a <= s[0] and s[1] <= at]
        if near:
            return near[-1]
        return next((s for s in reversed(self.spans) if s[1] <= at), None) if inherit else None

    def measure_after(self, at: int, words: int) -> tuple[int, int, tuple[str, ...]] | None:
        _, b = self.clause(at)
        s = next((s for s in self.spans if s[0] >= at and s[1] <= b), None)
        return s if s and len(self.text[at:s[0]].split()) <= words else None

    def named_with(self, at: int, end: int) -> tuple[int, int, tuple[str, ...]] | None:
        """The measure a figure or a word is said of: one that follows at once ("30% revenue growth", "rising debt"), else the last one before."""
        after = self.measure_after(end, 3)
        if after and re.fullmatch(r"\s*(?:(?:in|of|the|its|their|net|overall)\s+)*", self.text[end:after[0]], re.I):
            return after
        return self.measure_before(at) or self.measure_after(end, 6)

    def joined(self, span: tuple[int, int, tuple[str, ...]]) -> tuple[str, ...]:
        """The measures one word is said of: "improving EBITDA and PAT margins" and "ROCE and margins rose" hold for both or not at all."""
        i, keys = self.spans.index(span), list(span[2])
        for step in (1, -1):
            j = i
            while 0 <= j + step < len(self.spans):
                a, b = sorted((self.spans[j], self.spans[j + step]))
                if not re.fullmatch(r"\s*(?:,|/|&|and|,\s*and|and the|and its)\s*", self.text[a[1]:b[0]], re.I):
                    break
                j += step
                keys += self.spans[j][2]
        return tuple(dict.fromkeys(keys))


def _holds(f: Fact) -> list[tuple[str, float, str, str | None, str]]:
    """(measure, value, unit, period, role) of the figures a fact states. Role: "now", "then" (the other side of it) or "by" (the move)."""
    out = []
    if f.value is not None and f.shown:
        out.append((f.measure, f.value, f.unit, f.period, "now"))
    if f.other is not None and f.other_shown:
        out.append((f.measure, f.other, f.unit, f.other_period, "then"))
    return out + [(m, v, u or f.unit, f.period, "by" if f.kind in ("YEAR", "QUARTER") else "now") for m, v, u in f.also]


def _same_unit(said: str | None, unit: str) -> bool:
    return {"%": unit == "%", "cr": unit == "cr", "x": unit == "x", None: unit in ("x", "days", "score", "")}[said]


def _periods(text: str) -> set[str]:
    return {f"{m.group('q').upper() + ' ' if m.group('q') else ''}FY{m.group('y')}" for m in _PERIOD.finditer(text)}


def _keys_of(name: str) -> tuple[str, ...]:
    """The measures a name stands for: management's "revenue growth" is the report's sales growth."""
    return next((key if isinstance(key, tuple) else (key,) for key, rx in _NAMES_RX if rx.fullmatch(name)), (name.replace(" ", "_"),))


def _name(key: str) -> str:
    return MEASURES[key].name.removeprefix("the ") if key in MEASURES else key.replace("_", " ").replace("call:", "")


def _reach(key: str) -> tuple[str, ...]:
    """The measures a figure said of `key` may belong to: "sales rose 28.9%" states the growth of sales."""
    return {"sales": ("sales", "sales_growth"), "net_profit": ("net_profit", "profit_growth"), "sales_growth": ("sales_growth",), "fcf": ("fcf", "fcf_to_pat"), "cfo": ("cfo", "cfo_conversion")}.get(key, (key,))


def _figure_faults(s: _Said, facts: list[Fact], used: set[str], watch: bool = False) -> str | None:
    bound: list[tuple[int, int, float, int, str | None, set[tuple[str, str]], tuple[str, ...]]] = []
    figures = _figures(s.text)
    for i, (value, digits, start, end, after) in enumerate(figures):
        unit = _unit_said(after, s.text[:start])
        span = s.named_with(start, end)
        if span is None:
            return f"{value:g} is said of no measure"
        keys = span[2]
        if unit == "%" and set(keys) & {"fcf", "cfo"} and _OF_PROFIT.match(s.text[end:]):
            keys = ("fcf_to_pat",) if "fcf" in keys else ("cfo_to_pat",)
        a, b = s.clause(start)
        clause = s.text[a:b]
        periods = _periods(clause) or _periods(s.text)
        own_label = _periods(s.text[end:min(b, figures[i + 1][2] if i + 1 < len(figures) else b)])      # "₹2 Cr from ₹10 Cr in FY25": the label is the second's
        found: set[tuple[str, str]] = set()
        why = None
        for f in facts:
            for measure, held, held_unit, period, role in _holds(f):
                own = measure.split(":")[-1]
                if f.kind == "CALL":
                    if not set(_keys_of(own)) & {k for key in keys for k in _reach(key)}:
                        continue
                elif not any(measure in _reach(k) for k in keys):
                    continue
                if watch and role != "now":
                    why = f"{value:g} is not where the measure stands today, and a level to watch is not made up"
                    continue
                if not _same_unit(unit, held_unit) or half_up(abs(held), digits) != value:
                    continue
                if f.kind == "CALL" and not _SAID_BY.search(s.text):
                    why = f"{value:g} is what management spoke of, not a result"
                    continue
                if f.entity and f.entity.lower() not in s.text.lower():
                    why = f"{value:g} is a figure for {f.entity}, which the sentence does not name"
                    continue
                if f.kind == "LEVEL" and f.period == "three years" and not _LONG_RUN.search(s.text):
                    why = f"{value:g}% is a yearly rate over three years, and the sentence does not say so"
                    continue
                if own_label and period and period not in own_label and period != "three years" and f.kind in ("YEAR", "QUARTER", "LEVEL"):
                    why = f"{value:g} is the figure for {period}"
                    continue
                if periods and period and not {period, f.period, f.other_period} & periods and f.kind in ("YEAR", "QUARTER", "LEVEL") and period != "three years":
                    why = f"{value:g} is the figure for {period}"
                    continue
                if periods and period == "three years" and not _LONG_RUN.search(clause):
                    why = f"{value:g}% is a yearly rate over three years, not the growth of {', '.join(sorted(periods))}"
                    continue
                found.add((f.id, role))
        if not found:
            other = sorted({_name(m) for f in facts for m, v, u, _, _ in _holds(f) if _same_unit(unit, u) and half_up(abs(v), digits) == value})
            return why or f"{value:g} is not a figure of {' or '.join(_name(k) for k in keys)}" + (f"; it is one of {', '.join(other)}" if other else "")
        if value and re.search(r"-\s*(?:₹|rs\.?)?\s*$", s.text[:start]) and not any(v < 0 for f in facts for m, v, *_ in _holds(f) if f.id in {i for i, _ in found} and half_up(abs(v), digits) == value):
            return f"{value:g} is not below zero"
        if f_neg := [f for f in facts if f.id in {i for i, _ in found} and any(v < 0 and half_up(abs(v), digits) == value and (f.id, r) in found for _, v, _, _, r in _holds(f))]:
            if not re.search(r"-\s*(?:₹|rs\.?)?\s*$|\b(?:negative|minus|fell|down|declin\w*|loss)\b", s.text[:start], re.I):
                return f"{f_neg[0].measure.replace('_', ' ')} is below zero, and the sentence does not say so"
        bound.append((start, end, value, digits, unit, found, keys))
    # two figures in one step: the fact's own two, the right way round
    for one, two in zip(bound, bound[1:]):
        between = s.text[one[1]:two[0]]
        if _CLAUSE.search(between) and not re.search(r"\b(?:against|versus|vs|from|compared)\b", between, re.I):
            continue
        if not (m := re.search(r"\b(from|to|against|versus|vs|compared (?:to|with)|than|below|above|median|aggregate)\b", between, re.I)):
            continue
        first = "then" if m.group(1).lower() == "to" and re.search(r"\bfrom\b[^\d]*$", s.text[:one[0]], re.I) else "now"
        second = "now" if first == "then" else "then"
        pairs = {i for i, r in one[5] if r in (first, "by") } & {i for i, r in two[5] if r in (second, "now" if any(r1 == "by" for _, r1 in one[5]) else second)}
        if not pairs:
            return f"{one[2]:g} and {two[2]:g} are not the two sides of one comparison, or stand the wrong way round"
    for *_, found, _ in bound:
        used |= {i for i, _ in found}
    return None


def _wanted(m: re.Match, keys: Iterable[str]) -> dict[str, str]:
    """{measure: the state the word claims of it}; better and worse turn with the measure."""
    out = {}
    for k in keys:
        good = MEASURES[k].good if k in MEASURES else 0
        if m.group("up") or m.group("dear"):
            out[k] = HIGHER
        elif m.group("down") or m.group("cheap"):
            out[k] = LOWER
        elif m.group("same"):
            out[k] = EQUAL
        else:
            out[k] = "" if not good else HIGHER if (good > 0) == bool(m.group("better")) else LOWER
    return out


def _direction_faults(s: _Said, facts: list[Fact], used: set[str], figures: list) -> str | None:
    by_id = {f.id: f for f in facts}
    for m in _WAY.finditer(s.masked):
        span = s.named_with(m.start(), m.end())
        word = m.group(0).strip()
        if span is None:
            return f"\"{word}\" is said of no measure"
        a, b = s.clause(m.start())
        clause, before = s.text[a:b], s.text[max(a, m.start() - 24):m.start()]
        negated = bool(_NOT.search(before))
        beside = bool(_PEERS.search(s.text[m.start():b])) or bool(_PEERS.search(clause)) or bool(m.group("dear") or m.group("cheap")) or (bool(_PEERS.search(s.text)) and word.lower() in ("above", "below", "higher", "lower"))
        if (m.group("dear") or m.group("cheap")) and not _PEERS.search(s.text):
            return f"\"{word}\" without saying to what"
        # two measures in one step: "Borrowings fell to a current ratio of 3.99x"
        subject = s.measure_before(m.start(), inherit=False)
        if subject and span == subject and not beside:
            for value, _, start, _, _ in figures:
                if not (m.end() <= start < b):
                    continue
                other = s.named_with(start, start + 1)
                nearest = [x for x in s.spans if m.end() <= x[0] and x[1] <= start]
                if nearest and not _AND.search(s.text[m.end():nearest[-1][0]]) and _kin(nearest[-1][2]) != _kin(subject[2]):
                    return f"the change is of {_name(subject[2][0])}, and the figure {value:g} of {_name((other or nearest[-1])[2][0])}"
        quarters = _SEQUENTIAL.search(s.text)
        if quarters:
            return f"\"{quarters.group(0)}\": no fact compares with the quarter before"
        periods = _periods(clause) or _periods(s.text)
        for key, want in _wanted(m, s.joined(span)).items():
            if not want:
                return f"\"{word}\" of {_name(key)}, which is neither better nor worse for being more"
            if beside:
                mine = [by_id[f"{key}.peers"]] if f"{key}.peers" in by_id else []
            else:
                mine = [f for f in facts if f.kind in ("YEAR", "QUARTER") and f.measure == key or f.id == f"{key}_growth.level" or key == "net_profit" and f.id == "profit_growth.level"]
                if key in ("sales_growth", "profit_growth"):        # "growth slowed": no fact compares one growth rate with another
                    mine = []
                then = re.search(r"\b(?:from|against|versus|vs|than|compared)\b(.*)$", clause, re.I)
                before_only = _periods(then.group(1)) if then else set()        # "fell to ₹2 Cr from ₹10 Cr in FY25" names the year before
                named = [f for f in mine if f.period in periods or periods <= before_only and f.other_period in periods] if periods else mine
                mine = named or ([] if periods else mine)
            if not mine:
                return f"\"{word}\" of {_name(key)}: no fact compares it{' with the peers' if beside else ' over time'}"
            for f in mine:
                state = EQUAL if f.state == SAME_AS_PRINTED else f.state
                if (state == want) == negated:
                    return f"\"{word}\"{' after a not' if negated else ''} of {_name(key)}, which is {f.state.lower().replace('_', ' ')}: {f.brief}"
            used |= {f.id for f in mine}
    return None


def _kin(keys: tuple[str, ...]) -> str:
    return _KIN.get(keys[0], keys[0])


def _judgement_faults(s: _Said, facts: list[Fact], scores: dict, used: set[str]) -> str | None:
    risks = [f for f in facts if f.kind == "RISK"]
    for m in _JUDGED.finditer(s.masked):
        span = s.named_with(m.start(), m.end())
        word = m.group(0)
        if span is None:
            return f"\"{word}\" is said of no measure"
        negated = bool(_NOT.search(s.text[max(0, m.start() - 16):m.start()]))
        for key in s.joined(span):
            measure = MEASURES.get(key)
            part = "balance_sheet" if key == "balance_sheet" else measure.part if measure else None
            if part == "valuation":
                return f"\"{word}\" of a price multiple is a view of the price"
            good = bool(m.group("good")) != negated
            if word.lower() in ("high", "highly", "low", "elevated", "heavy", "limited", "modest") and measure and measure.good < 0:
                good = not good if word.lower() in ("high", "highly", "low", "limited", "modest") else good
            score = scores.get(part) if part else None
            if score is None:
                flagged = [f for f in risks if any(rx.search(f.said) or rx.search(f.brief) for k, rx in _NAMES_RX if k == key)]
                if good or not flagged:
                    return f"\"{word}\" of {_name(key)}: no part of the score judges it"
                used |= {f.id for f in flagged}
            elif good and score < GOOD_FROM or not good and score >= BAD_BELOW:
                return f"\"{word}\" of {_name(key)}, whose part of the score is {score:.1f}"
            else:
                used.add(f"score.{part}")
    return None


def says_twice(sentence: str) -> str | None:
    """The measure a short reading names twice, or a doubled verb: "free cash flow rose, and free cash flow was high", "sales rose and grew"."""
    s = _Said(sentence)
    if m := re.search(rf"\b(?:{_UP})\s+and\s+(?:{_UP})\b|\b(?:{_DOWN})\s+and\s+(?:{_DOWN})\b", s.masked, re.I):
        return m.group(0)
    seen: set[str] = set()
    for a, b, keys in s.spans:
        near = s.text[slice(*s.clause(a))].lower()
        key = f"{_KIN.get(keys[0], keys[0])}{'/quarter' if 'quarter' in near else ''}"
        if key in seen:
            return s.text[a:b]
        seen.add(key)
    return None


def check(sentence: str, facts: list[Fact], scores: dict | None = None, *, watch: bool = False, names: Iterable[str] = ()) -> tuple[str | None, list[str]]:
    """(why the sentence is not let through, or None; the ids of the facts it rests on). `watch`: a line of what to watch, which may speak of
    what is not known yet but states no figure or level that is not a fact. `names`: the company's own name and line of business."""
    s, used = _Said(sentence), set()
    for what, rx in _NEVER:
        if (m := rx.search(s.masked)) and not (watch and what in _HEDGED):
            return f"\"{m.group(0)}\" is {what}, which no fact shows", []
    if re.search(r"\brespectively\b", s.text, re.I) and _figures(s.text):
        return "\"respectively\": which figure belongs to which measure is left to the reader", []
    if not s.spans:
        return "it names no measure of the report", []
    if m := _CROSSED.search(s.masked):
        return f"\"{m.group(0)}\": no fact shows it on the other side before", []
    if reason := _figure_faults(s, facts, used, watch):
        return reason, []
    if watch:
        there = {f.measure for f in facts} | {k for f in facts for k, *_ in f.also} | {k for f in facts if f.kind == "RISK" for key, rx in _NAMES_RX if rx.search(f.brief) for k in (key if isinstance(key, tuple) else (key,))}
        if gone := next((k for _, _, keys in s.spans for k in [keys[0]] if not set(keys) & there), None):
            return f"the report has no {_name(gone)} to watch", []
    if not watch:
        if reason := _direction_faults(s, facts, used, _figures(s.text)) or _judgement_faults(s, facts, scores or {}, used):
            return reason, []
    known = {w.lower() for text in names for w in _WORD.findall(text or "")} | (_WATCH_WORDS if watch else frozenset())
    rest = _WAY.sub(lambda m: " " * len(m.group(0)), s.masked)
    rest = _JUDGED.sub(lambda m: " " * len(m.group(0)), rest)
    rest = _PERIOD.sub(" ", _SAID_BY.sub(" ", rest))
    said_words = {w for f in facts if f.id in used and f.kind in ("CALL", "RISK") for w in map(str.lower, _WORD.findall(f.said))} | {w.lower() for f in facts if f.entity and f.id in used for w in _WORD.findall(f.entity)}
    for w in _WORD.findall(rest):
        low = w.lower().strip("'’-")
        if low and low not in _PLAIN_WORDS and low not in known and low not in said_words:
            return f"\"{w}\": no fact speaks of it", []
    if not watch and not used:
        return "it states nothing that a fact holds", []
    return None, sorted(used)
