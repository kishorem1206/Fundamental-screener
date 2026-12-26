"""Evidence checks on the AI commentary: every figure it writes must be one it was given, under its own name and period
(user, 26 Dec 2026).

The checks of ai_schema.py compare the words with the report's own readings. These compare them with the packet itself, the JSON the
model was sent, so they need no list of what might go wrong:

  numbers     a figure that is not in the packet (rounded as written) was invented or worked out by the model
  names       a rupee figure called by another measure's name: sales of ₹1,717 Cr are not an operating profit
  basis       growth on the year before told as growth on the quarter before (GPT-OSS on Lohia Corp, 26 Dec: "rose 42.1% and 50%
              respectively over the prior quarter")
  short       "consistent", "stable" or "sustained" of a company with fewer than three years of accounts
  statements  what management said, told as something firmer: inquiries as orders, what plants could make as a forecast, an own
              target as guidance, one product line as the company
  debt, cash  "deleveraging" of a company with more cash than debt, "net debt" of the same, better cash conversion with no year before

A sentence that fails is taken out whole and recorded; nothing is rewritten. `kinds` then says of each line that is left whether it is a
fact, an inference or an uncertainty, by rule."""
from __future__ import annotations

import re

from app.llm.ai_schema import LIST_FIELDS, TEXT_FIELDS, _drop_sentences

# headlines are unverified: a figure found only in one is not a figure the model may state
_NOT_EVIDENCE = {"recent_news", "sector_framework", "framework_class", "percentile_meaning"}
_NUMBER = re.compile(r"(?<![\w.])(?P<n>\d[\d,]*(?:\.\d+)?)(?P<after>\s*(?:%|x\b|×|times\b|per ?cent|cr\b|crores?\b|lakh|bps|(?:st|nd|rd|th)\b|years?\b|quarters?\b|months?\b|-year|-quarter|-month)?)", re.I)
_LABELS = re.compile(r"\b(?:q[1-4]|h[12]|\d+m|9m)\s*(?:of\s+)?(?:fy|f\.y\.)?\s*['’]?\d{0,4}\b|\bf\.?y\.?\s*['’]?\d{2,4}(?:\s*[-–/]\s*\d{2,4})?|\b(?:19|20)\d{2}(?:-\d{2}(?:-\d{2})?)?\b"
                     r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}\b", re.I)
_SPAN_WORD = re.compile(r"\s*-?\s*(?:years?|quarters?|months?)\b", re.I)


def _plain(text: str) -> str:
    return re.sub("[\u2010-\u2015]", "-", text).replace("\u202f", " ").replace("\u00a0", " ")


def known_numbers(context: dict) -> list[tuple[float, str]]:
    """Every figure of the packet with the path it stands at, those inside its sentences included."""
    out: list[tuple[float, str]] = []

    def walk(value, path: str) -> None:
        if isinstance(value, dict):
            said_of = f"[{str(value['about']).replace(' ', '_')}]" if path.endswith("management_statements") and value.get("about") else ""
            for k, v in value.items():
                if k not in _NOT_EVIDENCE:
                    walk(v, f"{path}{said_of}.{k}")
        elif isinstance(value, (list, tuple)):
            for v in value:
                walk(v, path)
        elif isinstance(value, bool) or value is None:
            return
        elif isinstance(value, (int, float)):
            out.append((float(value), path))
        else:
            for m in _NUMBER.finditer(_LABELS.sub(" ", _plain(str(value)))):
                out.append((float(m.group("n").replace(",", "")), path))
    walk(context, "")
    return out


def _paths_for(n: float, decimals: int, known: list[tuple[float, str]]) -> list[str]:
    """Where the packet holds this figure, rounded or cut to as many decimals as it was written with. Signs are left to the words."""
    half = 0.5 * 10 ** -decimals + 1e-9
    return [p for v, p in known if abs(abs(v) - n) <= half or int(abs(v) * 10 ** decimals) / 10 ** decimals == n]


# a percentage cannot rest on a multiple or a rupee amount that happens to have the same digits (93% on a P/E of 93.4)
_NOT_PERCENT = re.compile(r"(?:pe_ratio|ev_to_ebitda|pb_ratio|debt_to_equity|interest_coverage)(?:\.(?:value|peer_\w+))?$|_cr$|\.(?:sales|net_profit|cfo|operating_profit|borrowings)(?:_\w*(?:ago|year))?$", re.I)


def _supported(value: float, decimals: int, after: str, known) -> bool:
    paths = _paths_for(value, decimals, known)
    return bool(paths) and not (after.startswith(("%", "per")) and all(_NOT_PERCENT.search(p) for p in paths))


def _figures(sentence: str) -> list[tuple[float, int, int, int, str]]:
    """(value, decimals, start, end, what follows) of the figures in a sentence, without years, quarters and dates."""
    s = _plain(sentence)
    blank = _LABELS.sub(lambda m: " " * len(m.group(0)), s)
    out = []
    for m in _NUMBER.finditer(blank):
        text = m.group("n").replace(",", "")
        value, decimals = float(text), len(text.split(".")[1]) if "." in text else 0
        if decimals == 0 and value <= 12 and (_SPAN_WORD.match(blank[m.end("n"):]) or not m.group("after").strip()):
            continue        # "3-year", "2 of 6"
        out.append((value, decimals, m.start("n"), m.end("n"), m.group("after").strip().lower()))
    # the first figure of a range has the unit of the second: "30-35%", "₹1,200 to 1,300 crore"
    for i in range(len(out) - 2, -1, -1):
        v, d, a, b, after = out[i]
        if not after and out[i + 1][4] and re.fullmatch(r"\s*(?:-|to|and)\s*(?:₹|rs\.?|inr)?\s*", blank[b:out[i + 1][2]], re.I):
            out[i] = (v, d, a, b, out[i + 1][4])
    return out


_MONEY_BEFORE = re.compile(r"(?:₹|\brs\.?|\binr)\s*$", re.I)
_FAMILIES = {
    "sales": (r"\b(?:sales|revenues?|turnover|top ?line)\b", r"sales|revenue"),
    "operating profit": (r"\b(?:operating (?:profit|earnings)|ebitda)\b(?! margin)", r"operating_profit|ebitda"),
    "net profit": (r"\b(?:net profit|pat|profit after tax|net income)\b(?! margin)", r"net_profit|\bpat\b"),
    "cash from operations": (r"\b(?:cfo|operating cash flows?|cash flows? from operations|cash from operations|operating cash)\b", r"\.cfo"),
    "free cash flow": (r"\b(?:fcf|free cash flows?)\b", r"free_cash|fcf"),
    "borrowings": (r"\b(?:borrowings?|debt|loans?)\b(?![- ]to[- ])", r"borrowings|debt"),
}
_NAMED = {k: re.compile(said, re.I) for k, (said, _) in _FAMILIES.items()}
_HELD = {k: re.compile(path, re.I) for k, (_, path) in _FAMILIES.items()}


# ratios: a figure right after the name must be held under that name somewhere, the peers' and management's own included
_RATIOS = {
    "EBITDA margin": (r"\b(?:ebitda|operating)(?: profit)? margins?\b", r"ebitda_margin"), "net margin": (r"\b(?:pat|net(?: profit)?) margins?\b", r"pat_margin"),
    "ROCE": (r"\broce\b|\breturn on capital(?: employed)?\b", r"roce"), "ROE": (r"\broe\b|\breturn on equity\b", r"roe"),
    "P/E": (r"\bp/?e\b(?: ratio)?", r"\.pe_ratio"), "P/B": (r"\bp/?b\b(?: ratio)?|\bprice[- ]to[- ]book\b", r"pb_ratio"), "EV/EBITDA": (r"\bev\s*/\s*ebitda\b", r"ev_to_ebitda"),
    "debt to equity": (r"\bdebt[- ]to[- ]equity\b|\bd/e\b", r"debt_to_equity"), "interest cover": (r"\binterest cover(?:age)?\b", r"interest_coverage"),
}
_RATIO_SAID = {k: re.compile(said, re.I) for k, (said, _) in _RATIOS.items()}
_RATIO_HELD = {k: re.compile(path, re.I) for k, (_, path) in _RATIOS.items()}
_RATIO_NEAR = 30


def _wrong_ratio(s: str, known) -> str | None:
    for value, decimals, start, _, after in _figures(s):
        if _MONEY_BEFORE.search(s[:start]) or after.startswith("cr"):
            continue
        named = [(start - m.end(), k) for k, rx in _RATIO_SAID.items() for m in rx.finditer(s[:start]) if start - m.end() <= _RATIO_NEAR]
        # "FCF is 152% of net profit; ROCE ..." has the name after the figure, and "EV/EBITDA" holds the word EBITDA
        if named and not re.search(r"[;,]|\b(?:and|while|but|with)\b", s[start - min(named)[0]:start]):
            name = min(named)[1]
            if not any(_RATIO_HELD[name].search(p) for p in _paths_for(value, decimals, known)):
                return f"{value:g} is not a figure given for {name}"
    return None


def _wrong_name(sentence: str, known) -> str | None:
    s = _plain(sentence)
    if re.search(r"\brespectively\b", s, re.I):
        return None
    if reason := _wrong_ratio(s, known):
        return reason
    for value, decimals, start, end, after in _figures(s):
        if not (_MONEY_BEFORE.search(s[:start]) or after.startswith("cr")):
            continue
        held = {k for p in _paths_for(value, decimals, known) for k, rx in _HELD.items() if rx.search(p)}
        named = [(start - m.end(), k) for k, rx in _NAMED.items() for m in rx.finditer(s[:start]) if start - m.end() <= 45]
        if held and named and min(named)[1] not in held:
            return f"₹{value:,.0f} Cr is {' or '.join(sorted(held))}, not {min(named)[1]}"
    return None


_ON_QUARTER = re.compile(r"\b(?:prior|previous|preceding|last|immediately preceding) quarter\b|\bsequential\w*|\bquarter[- ](?:on|over)[- ]quarter\b|\bq-?o-?q\b", re.I)
_ON_YEAR = re.compile(r"\byear[- ](?:on|over)[- ]year\b|\by-?o-?y\b|\ba year (?:ago|earlier)\b|\b(?:same|corresponding) (?:quarter|period)\b|\bprior[- ]year\b|\byear before\b", re.I)


def _wrong_basis(sentence: str, known) -> str | None:
    s = _plain(sentence)
    on_quarter, on_year = bool(_ON_QUARTER.search(s)), bool(_ON_YEAR.search(s))
    if on_quarter == on_year:
        return None
    for value, decimals, _, _, after in _figures(s):
        if not after.startswith(("%", "per")):
            continue
        paths = [p for p in _paths_for(value, decimals, known) if re.search(r"yoy|qoq", p)]
        if paths and on_quarter and all("yoy" in p for p in paths):
            return f"{value:g}% is growth on the same quarter a year earlier, not on the quarter before"
        if paths and on_year and all("qoq" in p for p in paths):
            return f"{value:g}% is growth on the quarter before, not on the year before"
    return None


_STEADY = re.compile(r"\b(?:consisten\w+|stead(?:y|ily|iness)|stable|stability|sustain(?:ed|s|able)|track record|resilien\w+|persisten\w+|year after year)\b", re.I)
_OF_RESULTS = re.compile(r"\b(?:margins?|profit\w*|returns?|cash|growth|earnings|metrics?|performance|conversion|roce|roe)\b", re.I)
_OPEN = re.compile(r"\b(?:not|no|cannot|can't|limited|too few|whether|if|unless|unclear|uncertain\w*|only|insufficient|without|remains? to be|may|might|could|would|to watch|monitor)\b|\?", re.I)
_DELEVERAGE = re.compile(r"\bde-?leverag\w*", re.I)
_NET_DEBT = re.compile(r"\bnet[- ]debt\b", re.I)
_NEGATED = re.compile(r"\b(?:no|negative|nil|zero|without|not)\b[^.;,]{0,12}\bnet[- ]debt\b|\bnet[- ]debt[- ]free\b", re.I)
_CASH_BETTER = re.compile(r"\b(?:improv\w*|better|strengthen\w*|ris(?:en|ing)|higher)\b[^.;,]{0,30}\bcash (?:conversion|quality|generation)\b|\bcash (?:conversion|quality|generation)\b[^.;,]{0,25}\b(?:improv\w*|strengthen\w*|rose|better)\b", re.I)

_ORDERS = re.compile(r"\border ?book\b|\border backlog\b|\borders? (?:worth|of|in hand|received|won)\b|\bconfirmed orders?\b", re.I)
_NOT_ORDERS = re.compile(r"\bnot\b[^.;]{0,20}\border", re.I)
_INQUIRED = re.compile(r"\b(?:in|en)quir\w+|\bpipeline\b|\bbids?\b|\btenders?\b", re.I)
_PROMISED = re.compile(r"\bguidance\b|\bguid(?:es|ed|ing)\b|\bforecasts?\b|\bexpects?\b|\bexpected to\b|\bwill (?:reach|achieve|deliver)\b|\btargets?\b|\bprojects?\b", re.I)
_GUIDED = re.compile(r"\bguidance\b|\bguid(?:es|ed|ing)\b", re.I)
_COULD = re.compile(r"\bcapacit\w+|\bplants?\b|\bcould\b|\bcan (?:make|support|serve)\b|\bmaximum\b", re.I)


def _firmer_than_said(sentence: str, statements: list[dict]) -> str | None:
    """`statements`: the packet's management_statements, each with `figures`, `type` (guidance_sense.KINDS key), `scope`, `words`."""
    s = _plain(sentence)
    said = [(v, a) for v, _, _, _, a in _figures(s)]
    for row in statements:
        mine = [abs(float(f)) for f in row.get("figures") or []]
        percent = "%" in str(row.get("unit") or "") or "per" in str(row.get("unit") or "").lower()
        if not mine or not any(any(abs(v - f) < 0.05 for f in mine) and percent == a.startswith(("%", "per")) for v, a in said):
            continue
        kind = row.get("type")
        if kind == "INQUIRY_PIPELINE" and (_ORDERS.search(s) and not _NOT_ORDERS.search(s) or not _INQUIRED.search(s)):
            return "management spoke of inquiries, which are not orders"
        if kind == "CAPACITY_POTENTIAL" and (_PROMISED.search(s) or not _COULD.search(s)):
            return "management said what present plants could make, which is not a forecast"
        if kind != "FORMAL_GUIDANCE" and _GUIDED.search(s) and not re.search(r"\bnot\b[^.;]{0,20}\bguid", s, re.I):
            return "management did not call this figure guidance"
        if "part" in str(row.get("scope") or ""):
            from app.fundamental.interpretation.guidance_sense import same_part
            if not same_part(s, str(row.get("words") or "")):
                return "the figure is for one part of the business, not the company"
    return None


_DEAR = re.compile(r"\b(?:high|elevated|rich|stretched|premium|expensive|demanding)\b[^.;,]{0,20}\b(?:valuations?|multiples?)\b|\b(?:valuations?|multiples?)\b[^.;,]{0,20}\b(?:high|elevated|rich|stretched|demanding|expensive)\b", re.I)
_LOW = re.compile(r"\b(?:low|cheap|modest|undemanding|discounted)\b[^.;,]{0,20}\b(?:valuations?|multiples?)\b|\b(?:valuations?|multiples?)\b[^.;,]{0,20}\b(?:low|cheap|modest|undemanding)\b", re.I)


_BY_PERCENT = re.compile(r"\b(?:by|over by|more by)\s+$", re.I)
_SHARE_OF = re.compile(r"_to_\w+(?:_pct)?(?:\.(?:value|peer_\w+))?$|percentile$", re.I)


def _share_as_change(s: str, known) -> str | None:
    """"Free cash flow exceeds net profit by 152%", when it is 152% of net profit."""
    for value, decimals, start, _, after in _figures(s):
        if after.startswith(("%", "per")) and _BY_PERCENT.search(s[:start]):
            paths = [p for p in _paths_for(value, decimals, known) if not _NOT_PERCENT.search(p)]
            if paths and all(_SHARE_OF.search(p) for p in paths):
                return f"{value:g}% is a share of the other figure, not the amount it is ahead by"
    return None


def _against_multiples(s: str, facts: dict) -> str | None:
    """"High valuation multiples relative to peers" with every multiple under the peers' (Lohia Corp, 26 Dec 2026)."""
    pairs = [(facts.get(k), facts.get(f"{k}_peers")) for k in ("pe", "ev_to_ebitda", "pb")]
    pairs = [(a, b) for a, b in pairs if a and b]
    if len(pairs) < 2 or _UNSURE.search(s):
        return None
    if (m := _DEAR.search(s)) and all(a < b for a, b in pairs):
        return f"\"{m.group(0)}\" with every multiple below the peers'"
    if (m := _LOW.search(s)) and all(a > b for a, b in pairs):
        return f"\"{m.group(0)}\" with every multiple above the peers'"
    return None


def check(ai: dict, context: dict, facts: dict) -> dict:
    """`context`: the packet as sent. `facts`: ai_schema.check_facts's (net_debt, borrowings_before, cfo_before)."""
    if not isinstance(ai, dict) or ai.get("unavailable"):
        return ai
    known = known_numbers(context)
    years = context.get("years_of_data") or 0
    statements = context.get("management_statements") or []
    net_cash = (facts.get("net_debt") or 0) < 0

    def why(sentence: str) -> str | None:
        for value, decimals, _, _, after in _figures(sentence):
            if not _supported(value, decimals, after, known):
                return f"{value:g}{after if after in ('%', 'x') else ''} is not among the figures given to the model"
        if reason := _wrong_name(sentence, known) or _wrong_basis(sentence, known) or _firmer_than_said(sentence, statements):
            return reason
        s = _plain(sentence)
        if reason := _share_as_change(s, known) or _against_multiples(s, facts):
            return reason
        if 0 < years < 3 and (m := _STEADY.search(s)) and _OF_RESULTS.search(s) and not _OPEN.search(s):
            return f"\"{m.group(0)}\" from {years:g} year{'' if years == 1 else 's'} of accounts"
        if (m := _DELEVERAGE.search(s)) and (net_cash or facts.get("borrowings_before") is None):
            return f"\"{m.group(0)}\"" + (" of a company with more cash than borrowings" if net_cash else " with no earlier borrowings to compare")
        if net_cash and _NET_DEBT.search(s) and not _NEGATED.search(s):
            return "the company has net cash, not net debt"
        if facts.get("cfo") is not None and facts.get("cfo_before") is None and (m := _CASH_BETTER.search(s)):
            return f"\"{m.group(0)}\" with no earlier year to compare"
        return None

    ai = _drop_sentences(ai, why, "evidence", "They did not rest on the figures the model was given.")
    return _breakers_that_break(ai, facts)


_IMPROVES = re.compile(r"^(?:an? |the )?(?:(?:further|continued|sustained|significant|sharp|steady|strong|robust|higher|better) )*(?:improv\w*|sustained|continued|strong|robust|expansion|recovery|acceleration|increase in (?:the )?(?:margin|profit|revenue|sales|cash|roce|roe|return)\w*"
                       r"|higher (?:margin|profit|revenue|sales|cash|roce|roe|return)\w*)\b", re.I)
_WORSENS = re.compile(r"\b(?:fall\w*|fell|drop\w*|declin\w*|deteriorat\w*|weak\w*|below|under|slow\w*|loss\w*|lose|shrink\w*|contract\w*|compress\w*|reduc\w*|lower|negative|not|no|fail\w*|debt|borrowings|receivables?|inventor\w+|working capital|costs?|expenses?|days|competition|pressure|volatil\w*)\b", re.I)


def _breakers_that_break(ai: dict, facts: dict) -> dict:
    """What would prove a good reading wrong is something getting worse: "Improvement in EBITDA and PAT margins" (GPT-OSS on Tanla, 26 Dec
    2026) says the opposite. Only for a company the report scores 50 or more; for a weak one an improvement does break the reading."""
    lines, score = ai.get("thesis_breakers"), facts.get("overall_score")
    if not isinstance(lines, list) or score is None or score < 50:
        return ai
    bad = [x for x in lines if isinstance(x, str) and _IMPROVES.search(x.strip()) and not _WORSENS.search(x)]
    if not bad:
        return ai
    out = {**ai, "thesis_breakers": [x for x in lines if x not in bad]}
    out["_checks"] = [*(ai.get("_checks") or []), {"check": "breakers", "note": "They would support the reading, not prove it wrong.",
                                                  "removed": [{"text": x, "computed": "an improvement does not break a good reading"} for x in bad]}]
    return out


_INFERS = re.compile(r"\b(?:indicat\w+|suggest\w*|imply|implies|reflect\w*|signal\w*|point(?:s|ing)? to|support\w*|likely|appears?|seems?|strong|robust|solid|healthy|weak|high[- ]quality|superior|exceptional|efficient)\b", re.I)
_UNSURE = re.compile(r"\b(?:may|might|could|would|if|unless|whether|unclear|uncertain\w*|unknown|not (?:known|measured|given|available)|too few|limited (?:data|history|record)|potential(?:ly)?|risk)\b", re.I)


def kinds(ai: dict) -> dict[str, list[str]]:
    """{list field: ["FACT" | "INFERENCE" | "UNCERTAINTY", ...]} beside each line that is left. A fact states a figure and draws nothing from
    it; a line that hedges is an uncertainty; the rest is the model's own reading."""
    def one(field: str, line: str) -> str:
        if field in ("key_uncertainties", "thesis_breakers", "key_risks") or _UNSURE.search(line):
            return "UNCERTAINTY"
        return "FACT" if _figures(line) and not _INFERS.search(line) else "INFERENCE"
    return {f: [one(f, x) for x in ai[f]] for f in LIST_FIELDS if isinstance(ai.get(f), list) and ai[f]}


def written(ai: dict) -> int:
    """How many sentences of commentary are left."""
    return sum(1 for f in TEXT_FIELDS if ai.get(f)) + sum(len(ai.get(f) or []) for f in LIST_FIELDS)


def removed(ai: dict) -> int:
    return sum(len(c.get("removed") or []) for c in ai.get("_checks") or [])
