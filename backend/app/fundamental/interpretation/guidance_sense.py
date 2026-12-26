"""Does a row of management guidance say what its label says? (23 Dec 2026)

The language model chooses a label from a fixed list, and the number was only checked for being somewhere in the statement. So
CreditAccess's "for the full year, we should be within 4%", said of credit cost, was printed as "Cost to income FY27: 4 percent"
(it guides to 29-30%), and "let's wait for the quarter to close because things are so volatile" as positive demand guidance.

Here the words around the figure decide. The label stays when its own name stands near the figure; otherwise the nearest named
measure takes its place; a figure with no name near it is "other". A row without a figure must look ahead and must name its subject.
Read-side, so rows already stored are corrected too."""
from __future__ import annotations

import re

# the words that must stand near the figure for the label to hold
_NAMES: dict[str, str] = {
    "credit_cost": r"credit costs?", "cost_to_income": r"cost[- ]to[- ]income|cost[ /-]+income|\bc ?/ ?i\b", "cost_of_funds": r"cost of (?:funds|borrowings?)|borrowing (?:cost|rate)s?",
    "nim": r"\bnims?\b|interest margins?", "casa_ratio": r"\bcasa\b", "gnpa": r"\bgnpas?\b|gross npas?|gross stage", "nnpa": r"\bnnpas?\b|net npas?|net stage",
    "provision_coverage": r"\bpcr\b|provision coverage|coverage ratio", "capital_adequacy": r"\bcrar\b|\bcar\b|capital adequacy", "asset_quality": r"asset quality|\bpar\b|stage (?:2|3)|npas?|slippages?|collection",
    "credit_growth": r"(?:credit|loan|advance|aum|glp|book|disbursement)\w* (?:book )?(?:growth|grow)|grow\w* (?:in |of )?(?:the |our )?(?:aum|loan|advance|book)|\baum\b",
    "deposit_growth": r"deposits?", "roe": r"\broe\b|return on equity", "roa": r"\broa\b|return on assets", "roce": r"\broce\b|return on capital",
    "ebitda_margin": r"ebitda|margins?", "ebit_margin": r"\bebit\b|margins?", "pat_margin": r"\bpat\b|net (?:profit )?margin|margins?", "ebitda": r"ebitda", "ebit": r"\bebit\b",
    "pat": r"\bpat\b|net profit|profit after tax|profits?", "eps": r"\beps\b|earnings per share", "fcf": r"free cash|\bfcf\b", "fcf_to_pat": r"free cash|\bfcf\b",
    "revenue": r"revenues?|sales|top ?line|turnover|income", "revenue_growth": r"revenues?|sales|top ?line|turnover|growth|grow", "capex": r"cap ?ex|capital (?:expenditure|infusion)|invest\w*",
    "debt": r"debt|borrowings?|leverage", "net_debt": r"net debt|debt|cash", "dividend": r"dividend|pay ?out", "buyback": r"buy ?back", "attrition": r"attrition", "headcount": r"headcount|people|employees|hir(?:e|ing)|team",
    "order_book": r"order ?book|backlog|orders", "order_intake": r"orders?|inflows?|intake|wins?|\btcv\b", "pipeline": r"pipeline|bids?|tenders?", "utilization": r"utili[sz]ation|occupancy",
    "capacity": r"capacit|plants?|tpa\b|mwh?\b|gwh?\b|(?:mega|giga) ?watt", "new_capacity": r"capacit|plants?|tpa\b|mwh?\b|gwh?\b|(?:mega|giga) ?watt|expansion|commission", "production": r"production|produce|output|tonnes?|tons?",
    "store_count": r"stores?|outlets?|restaurants?|branches|showrooms?", "customers": r"customers?|clients?|subscribers?|users?|borrowers?|merchants?", "market_share": r"market share|share",
    "product_launch": r"launch\w*|new (?:product|variant|model|brand)s?|introduc\w*", "expansion": r"expan\w*|new (?:market|geograph|region|state|cit)\w*|enter(?:ing)?\b|roll(?:ing)? ?out|foray",
    "retail_mix": r"retail", "borrowing_mix": r"borrowings?|bank (?:loan|line)s?|bonds?|ncds?", "segments": r"segments?|business(?:es)?|division",
    "volume": r"volumes?|units?|tonnes?|tons?|vehicles?", "demand": r"demand|volumes?|consumption", "pricing": r"pric(?:e|es|ing)|hikes?|tariffs?|yields?|rates?",
}
_NAME = {k: re.compile(rf"(?<![a-z])(?:{v})", re.I) for k, v in _NAMES.items()}      # "unit" stands inside "opportunities"
_EXACT = {k: _NAME[k] for k in ("credit_cost", "cost_to_income", "cost_of_funds", "nim", "gnpa", "nnpa", "roe", "roa", "roce", "attrition")} | {
    "ebitda_margin": re.compile(r"(?:ebitda|operating) margins?", re.I)}
_NEAR, _BESIDE = 160, 70
_AHEAD = re.compile(r"\b(?:will|would|expect\w*|should|going forward|outlook|target\w*|plan\w*|aim\w*|confident|guid\w+|next (?:year|quarter|few|two|three|\d)|by (?:fy|20|the end)|anticipat\w*|"
                    r"likely|intend\w*|hope\w*|coming (?:year|quarter)s?|over the (?:next|medium)|forward|visibility|on track|continue to|remain\w*)\b", re.I)
_NOTHING_SAID = re.compile(r"let'?s wait|wait (?:it )?out|wait and (?:see|watch)|difficult (?:one )?to (?:say|comment|predict)|too early to|can(?:'?t|not) (?:comment|say|share|give)|"
                           r"not (?:in a position|able) to|(?:do(?:n'?t| not)) (?:give|provide|share) (?:any )?(?:specific |such )?guidance|we will (?:come|get) back", re.I)
_HOUSEKEEPING = re.compile(r"\b(?:go through the|the deck|presentation|q&a|question|hand(?:ing)? (?:it )?over|next speaker|moderator|as you (?:would|may) know|call it a day)\b", re.I)
_OPENING = re.compile(r"^\W*(?:thank(?:s| you)|good (?:morning|afternoon|evening)|hi\b|hello|welcome)", re.I)


_ASKED = re.compile(r"\b(?:i have|i had|my|one more|couple of|another|first|second|last|follow[- ]?up) question|\bquestion (?:is|was|which|on|for)\b|\bcould you\b|\bcan you\b|\?\s*$|\bsir\b|\bthanks for (?:the|taking)\b", re.I)


def asked(text: str) -> bool:
    """An analyst's question, not something the company said (IndiGo's outlook opened with "Sir, I have a question")."""
    return bool(_ASKED.search(text or ""))


_OPENS_ASKING = re.compile(r"\bsir\b|\b(?:one|last|next|second) (?:last |more )?question\b", re.I)


def _is_question(text: str) -> bool:
    """The whole utterance is an analyst's: it opens with "Understood, sir. One last question …" and asks something."""
    return bool(_OPENS_ASKING.search(text[:120]) and "?" in text)


_BPS = re.compile(r"^\s*(?:to|-|–)?\s*(?:\d[\d.]*)?\s*(?:bps|basis points?)\b", re.I)
_LEVELS = {"roa", "roe", "roce", "nim"}


def unit_for(statement: str, figures: list[float], unit: str | None) -> str | None:
    """Basis points when the words say so: "increase by only around 15 to 20 basis points" was printed as a cost of funds of 15–20%."""
    text = statement or ""
    after = [text[s:s + 40] for s in _figures_at(text, figures)]
    if any(_BPS.search(re.sub(r"^\d[\d,.]*", "", x)) for x in after):
        return "bps"
    return unit


def _figures_at(statement: str, figures: list[float]) -> list[int]:
    spots = []
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", statement):
        try:
            if any(abs(float(m.group(0).replace(",", "")) - abs(f)) < 0.05 for f in figures):
                spots.append(m.start())
        except ValueError:
            continue
    return spots


def _ahead_on(metric: str, sentence: str) -> bool:
    """One sentence that looks ahead and names the subject. Ahead in one sentence and the subject in another gave Britannia "Yes, I will finish
    one year next month" as revenue growth, and "I will go through the deck" as revenue."""
    name = _NAME.get(metric)
    return bool(len(sentence) > 30 and _AHEAD.search(sentence) and not _HOUSEKEEPING.search(sentence) and (name is None or name.search(sentence)))


def spoken_of(metric: str, words: str) -> bool:
    """Is the measure named at all in what management said?"""
    name = _NAME.get(metric)
    return name is None or bool(name.search(words))


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.?!])\s+(?=[A-Z“\"'])", re.sub(r"\s+", " ", text or "").strip())


_PAGE_FOOTER = re.compile(r"External Document © \d{4} .{3,60}? Limited \d{0,3}\s*")


def said_ahead(key: str, text: str) -> str | None:
    """A stored "guidance" line of the deep report as it may be quoted, or None: a question, a refusal and a remark about nothing to
    come were quoted under "What management has said" (Wabag: "I'll take the easier question first")."""
    text = _PAGE_FOOTER.sub("", text or "").strip()
    if not text or asked(text):
        return None
    if key == "outlook":
        return text
    if key in _NAME:
        return excerpt(text, [], metric=key) if label_for(key, text, []) else None       # the sentence that says it, not how the reply began
    return next((x for x in _sentences(text) if re.search(r"\d", x) and _AHEAD.search(x) and not _HOUSEKEEPING.search(x)), None)


def label_for(metric: str, statement: str, figures: list[float], unit: str | None = None) -> str | None:
    """The label this statement supports, or None when the row should not be shown at all."""
    text = statement or ""
    if _is_question(text):
        return None
    if not figures:
        if metric not in _NAME:
            return None  # neither a figure nor a subject: "Another six, seven would be 18-, 20-year plus"
        if _NOTHING_SAID.search(text) or _OPENING.search(text) and len(text) > 400:
            return None
        return metric if any(_ahead_on(metric, x) for x in _sentences(text)) else None
    spots = _figures_at(text, figures)
    if not spots or metric in _LEVELS and unit_for(text, figures, unit) == "bps":
        return None  # "the impact is around 25 to 30 bps on our ROA" is a change, not the return guided to

    if all(_SPREAD.search(text[max(0, s - 45):s]) for s in spots):
        return None  # "give or take a variance of about 3% to 5%" is how far off it may be, not the bad-loan ratio (HDFC Bank, Q1 FY27)

    def distance(name: re.Pattern) -> int | None:
        return min((abs(m.start() - s) for m in name.finditer(text) for s in spots if abs(m.start() - s) <= _NEAR), default=None)

    # the measures whose names can be mistaken for nothing else, when one stands right beside the figure
    beside = {k: d for k in _EXACT if (d := distance(_EXACT[k])) is not None and d <= _BESIDE}
    nearest = min(beside, key=beside.get) if beside and re.search(r"%|per ?cent|bps|basis", unit or "%", re.I) else None
    own = distance(_NAME[metric]) if metric in _NAME else None
    if own is not None:
        # "a 5% run rate" twelve words after "cost of borrowings" but right after "credit cost"
        return nearest if nearest and nearest != metric and metric in _EXACT and beside[nearest] + 40 < own else metric
    return nearest or ("other" if metric in _NAME else metric)


_SPREAD = re.compile(r"\bvarianc\w*|\bgive or take\b|\bplus or minus\b", re.I)
_LEFT_OUT = re.compile(r"\bnot (?:in|part of|includ\w+)\b|\bdoes not have\b|\bexclud\w+", re.I)


def said_with(statement: str, figures: list[float]) -> list[str]:
    """The sentences that carry the figures: those with all of them where there is one (a range), those with any otherwise."""
    sentences = _sentences(statement)
    held = [(sum(1 for f in set(figures) if _figures_at(x, [f])), x) for x in sentences]
    most = max((n for n, _ in held), default=0)
    return [x for n, x in held if n == most and n > 0]


# ── the year a figure is for ──────────────────────────────────────────────────
_YEAR = re.compile(r"(?:\bf\.?y\.?|\bfiscal(?: year)?|\bfinancial year|\byear)\s*['‘’]?\s*(?:20\d{2}\s*[-–/]\s*)?(?:20)?(\d{2})(?![\d,.%]*\d|\s*(?:%|per ?cent))|(?<!\w)['‘’](\d{2})\b", re.I)
_THIS = re.compile(r"\b(?:this|current) (?:financial |fiscal )?year\b|\bthis fiscal\b", re.I)
_NEXT = re.compile(r"\bnext (?:financial |fiscal )?year\b|\bnext fiscal\b", re.I)
_STARTING_FROM = re.compile(r"\b(?:from|over|versus|vs\.?|than|against|compared (?:to|with)|on top of|base of)\s+(?:the |a )?$", re.I)
_BEGINS = re.compile(r"\b(?:start\w*|begin\w*|commenc\w*|effective|onwards?)\s+from\s+(?:the |a )?$", re.I)      # "will start from financial year '27"
_CALL = re.compile(r"Q([1-4])\s*FY\s*'?(?:20)?(\d{2})", re.I)
_HALF = re.compile(r"^H[12]$", re.I)


def _years_named(sentence: str, this_year: int | None) -> set[int]:
    """The fiscal years a sentence speaks of, less the one it only measures from: in "a 10% to 15% growth from this year's growth, '27,
    because '27 the base would already be very high" the year guided to is next year."""
    spots = [(int(m.group(1) or m.group(2)), m.start()) for m in _YEAR.finditer(sentence)]
    if this_year is not None:
        spots += [(this_year % 100, m.start()) for m in _THIS.finditer(sentence)] + [((this_year + 1) % 100, m.start()) for m in _NEXT.finditer(sentence)]
    base = {year for year, at in spots if _STARTING_FROM.search(before := sentence[max(0, at - 30):at]) and not _BEGINS.search(before)}
    return {year for year, _ in spots} - base


def period_for(statement: str, figures: list[float], period: str | None, call_quarter: str | None, metric: str = "other") -> str | None:
    """The year the words around the figure name, for the year the model wrote. Lohia Corp said "for financial year '28 ... around 10% to
    15%" and 30-35% for "this year"; the report printed 10-15% as FY27 (Dec 2026). A year the words do not contradict stays. "This year" is
    read from the call's own quarter, except on a fourth-quarter call, held in the next year, where it can mean either. Every sentence that gives
    the figure for this measure must name a year: Max Healthcare's "50%" of a new tower took FY27 from a sentence on another hospital."""
    call = _CALL.search(call_quarter or "")
    this_year = int(call.group(2)) if call and call.group(1) != "4" else None
    if period and _HALF.match(period.strip()):
        return f"{period.strip().upper()} FY{this_year}" if this_year is not None else period
    stored = re.fullmatch(r"FY\s*(?:20)?(\d{2})", period.strip(), re.I) if period else None
    if not figures and not period and _MULTIPLIES.search(statement or ""):
        years = _years_named(statement, this_year)       # "doubling that revenue next year"
        return f"FY{years.pop():02d}" if len(years) == 1 else None
    if not figures or (period and stored is None):
        return period
    sentences = said_with(statement, figures)
    about = [x for x in sentences if metric in _NAME and _NAME[metric].search(x)] or sentences
    named = [_years_named(x, this_year) for x in about]
    years = set().union(*named)
    if not named or not all(named) or stored and int(stored.group(1)) in years:
        return period
    return f"FY{years.pop():02d}" if len(years) == 1 else None


# ── what part of the business a figure is for ─────────────────────────────────
_CEILING = re.compile(r"\b(?:with|from|of|on|at) (?:the |our |these )*(?:current|existing|present) (?:\w+ )?capacit|\bcurrent capacities are\b|\bpeak (?:revenue|sales)|\b(?:revenue|sales) potential|\bmaximum (?:revenue|sales)", re.I)
_OF_COMPANY = {"revenue", "order_book"}
_SMALL = 0.25


def scope_for(metric: str, statement: str, figures: list[float], unit: str | None, company_figure: float | None) -> str | None:
    """What a rupee figure is for, when it is not the whole company: "30 to 35 crores" of order book was said of one machine line by a
    company whose book is ₹1,994 crore, and printed as its order book. Known by its size against the company's own figure (₹ Cr), or by
    words that make it a ceiling and not a target."""
    if metric not in _OF_COMPANY or not figures:
        return None
    if metric == "revenue" and any(_CEILING.search(x) for x in said_with(statement, figures)):
        return "what present capacity can support, not a target"
    if company_figure and re.search(r"cr", unit or "", re.I) and max(abs(f) for f in figures) < _SMALL * company_figure:
        return "one part of the business, not the company"
    return None


# ── a statement that leans on one before it ───────────────────────────────────
# "We are very confident of doubling that revenue next year" was printed as the company's revenue; the answer before it was about a
# line of machines worth 30 to 35 crores.
_POINTS_BACK = re.compile(r"\b(?:that|this|those|these|the same)\s+(?:\w+\s+)?(?:revenues?|sales|turnover|numbers?|figures?|margins?|capacit\w+|order ?book|business|segment)\b", re.I)


def points_back(statement: str, figures: list[float]) -> bool:
    """A short remark whose subject was named by someone earlier in the call."""
    text = (statement or "").strip()
    return not figures and len(_sentences(text)) == 1 and bool(_POINTS_BACK.search(text))


def refers_to(metric: str, before: list[str], company_figure: float | None = None) -> str | None:
    """The nearest earlier sentence that names the measure with a figure, for a remark that points back (`before`: newest first)."""
    name = _NAME.get(metric)
    for text in before:
        for x in reversed(_sentences(text)):
            if name is not None and name.search(x) and re.search(r"\d", x) and "?" not in x:
                return x if len(x) <= 220 else x[:220].rsplit(" ", 1)[0] + " …"
    return None


_PART_WORDS = re.compile(r"[a-z]{6,}", re.I)
_COMMON = {"revenue", "crores", "around", "expect", "expected", "looking", "believe", "business", "machine", "machines", "machinery", "should", "growth", "margin",
           "margins", "ebitda", "target", "internal", "generally", "current", "similar", "company", "really", "itself", "having", "because", "period", "quarter", "through"}


def same_part(a: str, b: str) -> bool:
    """Two sentences about one part of a business: they share a word that is not said of everything."""
    words = lambda x: {w.lower() for w in _PART_WORDS.findall(x)} - _COMMON
    return bool(words(a) & words(b))


_HALF_DONE = re.compile(r"\b(?:execut\w+|dispatch\w*|revenues?|sales|top ?line|turnover)\b", re.I)


def half_year_sales(statement: str, figures: list[float], unit: str | None, period: str | None, year_sales: float | None) -> bool:
    """A rupee figure for one half-year with no name beside it is the half's sales when the answer is about what gets executed or sold and
    the size fits (Lohia Corp: "INR1,200 crores to INR1,300 crores would be the fair estimate for the second half", filed under "other")."""
    return bool(figures and year_sales and period and re.match(r"H[12]\b", period) and re.search(r"cr", unit or "", re.I)
                and all(0.25 * year_sales <= abs(f) <= 1.5 * year_sales for f in figures) and _HALF_DONE.search(statement or ""))


def excerpt(statement: str, figures: list[float], limit: int = 260, metric: str = "other") -> str:
    """The sentence that carries the figure (an utterance can run to a page), or the first one that looks ahead on the subject."""
    text = re.sub(r"\s+", " ", statement or "").strip()
    fits = (lambda x: _figures_at(x, figures)) if figures else (lambda x: _ahead_on(metric, x))
    options = [x for x in (said_with(text, figures) if figures else _sentences(text)) if fits(x)]
    if figures and metric in _NAME:     # the sentence that names the measure, before one that says what is left out of it
        options.sort(key=lambda x: (not _NAME[metric].search(x), bool(_LEFT_OUT.search(x))))
    chosen = options[0] if options else text
    return chosen if len(chosen) <= limit else chosen[:limit].rsplit(" ", 1)[0] + " …"


# ── what kind of statement it is (user, 26 Dec 2026) ──────────────────────────
# Every row stood under "Management guidance". Lohia Corp's list held a ₹13,000 crore pipeline of inquiries (not orders), ₹2,500 crore
# that its present plants could make (not a forecast), an internal target of 20% and an estimate for one half-year. Only words that call
# a figure guidance make it guidance; the type is read from the sentence that carries the figure, never from the model's own label.
KINDS = {
    "FORMAL_GUIDANCE": "Guidance", "MANAGEMENT_EXPECTATION": "Expectation", "INTERNAL_TARGET": "Own target, not guidance", "CONDITIONAL_OUTLOOK": "Outlook with a condition",
    "CAPACITY_POTENTIAL": "What the plants could make, not a forecast", "INQUIRY_PIPELINE": "Inquiries, not orders", "ORDER_BOOK": "Orders in hand", "HISTORICAL_FACT": "Already happened",
    "GENERAL_COMMENTARY": "Remark without a figure", "NOT_CLASSIFIABLE": "Not clear from the words"}
_INQUIRY = re.compile(r"\b(?:in|en)quir(?:y|ies)\b|\bpipeline\b|\bbid(?:s|ding|ded)?\b|\btenders?\b|\bquotations?\b|\bunder (?:discussion|negotiation)\b", re.I)
_GUIDES = re.compile(r"\bguidance\b|\bguid(?:e|ed|ing)\b", re.I)
_NO_GUIDANCE = re.compile(r"\b(?:not|n't|never|no)\b[^.;]{0,25}\bguid\w+", re.I)
_TARGET = re.compile(r"\binternal(?:ly)?\b|\baspir\w*|\bambition\w*|\bgoals?\b|\btarget\w*|\baim(?:s|ing|ed)?\b", re.I)
_CONDITION = re.compile(r"\b(?:if|unless|provided|assuming|subject to|depend(?:s|ing|ent)? (?:up)?on|contingent|as long as|barring)\b", re.I)
_PAST = re.compile(r"\b(?:was|were|stood at|grew|rose|fell|declined|increased|decreased|improved|reported|achieved|delivered|recorded|did|had|has been|have been|we have (?:already )?\w+ed|clocked|ended|closed|completed|commissioned|last (?:year|quarter))\b", re.I)
_EXPECTS = re.compile(r"\b(?:expect\w*|believe\w*|estimate\w*|confident|looking at|should be|would be|will be|likely|anticipat\w*|plan\w*|intend\w*|hope\w*|project\w*|on track|we think|going to|decided to)\b|'ll\b|’ll\b", re.I)
_MULTIPLIES = re.compile(r"\b(?:doubl|tripl)(?:e|ing)\b", re.I)


def kind_for(metric: str, statement: str, figures: list[float], conditional: bool | None = None) -> str:
    """One of KINDS."""
    said = " ".join(said_with(statement, figures)) if figures else excerpt(statement, [], 10_000, metric)
    if not said:
        return "NOT_CLASSIFIABLE"
    ahead = bool(_AHEAD.search(said) or _EXPECTS.search(said))
    if not figures and not _MULTIPLIES.search(said):
        return "GENERAL_COMMENTARY"
    if any(_CEILING.search(x) for x in (said_with(statement, figures) or [said])):
        return "CAPACITY_POTENTIAL"
    if metric == "pipeline":
        return "INQUIRY_PIPELINE"
    if _GUIDES.search(said) and not _NO_GUIDANCE.search(said):
        return "FORMAL_GUIDANCE"
    if metric in ("order_intake", "order_book", "other") and _INQUIRY.search(said):
        return "INQUIRY_PIPELINE"
    if _TARGET.search(said):
        return "INTERNAL_TARGET"
    if ahead and (_CONDITION.search(said) or conditional):
        return "CONDITIONAL_OUTLOOK"
    if ahead and not (_PAST.search(said) and not _EXPECTS.search(said)):
        return "MANAGEMENT_EXPECTATION"
    if metric == "order_book":
        return "ORDER_BOOK"
    return "HISTORICAL_FACT" if _PAST.search(said) else "MANAGEMENT_EXPECTATION" if ahead else "NOT_CLASSIFIABLE"
