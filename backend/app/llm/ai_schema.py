"""Shape checks for the AI analyst's JSON (`fa_analyses.ai_analysis`).

Found 15 Nov 2026 (ADANIPORTS, FA-2026-000115): the model nested the other lists inside `bull_case` as
`["…", "bear_case", ":", ["…"], "key_risks", ":", ["…"], …]`, and the report printed the raw field names in
the Bull case box while the Bear case box said "Not disclosed". `normalise` puts each list back under its own
field when the shape is unambiguous; anything else that isn't plain text is dropped, never shown.
"""
from __future__ import annotations

import re

from app.fundamental.calculations.money import crore

LIST_FIELDS = ("investment_thesis", "bull_case", "bear_case", "key_risks", "key_catalysts", "monitoring_points", "key_uncertainties", "thesis_breakers")
TEXT_FIELDS = ("executive_summary", "business_quality_assessment", "financial_health_summary", "cash_flow_assessment", "balance_sheet_assessment",
               "growth_outlook", "valuation_commentary", "management_execution")
_LATER = {"key_uncertainties", "thesis_breakers"}      # asked for since 26 Dec 2026: an answer or a stored report without them is not malformed


# not after "Ltd." or "Rs.": "Voltas Ltd. shows a 14% CAGR" lost its sentence and kept its first two words
_SENTENCE_END = re.compile(r"(?<=[.!?])(?<!\bLtd\.)(?<!\bPvt\.)(?<!\bInc\.)(?<!\bCo\.)(?<!\bRs\.)(?<!\bvs\.)(?<!\bNo\.)(?<!\bapprox\.)\s+", re.I)


def _texts(items) -> list[str]:
    out = []
    for x in items if isinstance(items, list) else [items]:
        if isinstance(x, str) and x.strip() and x.strip() not in (":", ",") and x.strip() not in LIST_FIELDS:
            out.append(x.strip())
    return out


def normalise(ai: dict | None) -> dict | None:
    """The same dict with every list field a flat list of sentences."""
    if not isinstance(ai, dict):
        return ai
    out = dict(ai)
    rescued: dict[str, list[str]] = {}
    for field in LIST_FIELDS:
        if field in _LATER and field not in out:
            continue
        items = out.get(field)
        if not isinstance(items, list):
            out[field] = _texts(items) if items else []
            continue
        kept, i = [], 0
        while i < len(items):
            x = items[i]
            name = x.strip() if isinstance(x, str) else None
            if name in LIST_FIELDS:
                # "bear_case", ":", [ … ]  — or "bear_case", [ … ]
                j = i + 1
                if j < len(items) and isinstance(items[j], str) and items[j].strip() == ":":
                    j += 1
                if j < len(items) and isinstance(items[j], list):
                    rescued.setdefault(name, []).extend(_texts(items[j]))
                    i = j + 1
                    continue
                i += 1
                continue
            if isinstance(x, list):
                kept.extend(_texts(x))
            elif isinstance(x, str) and x.strip() not in (":", ","):
                kept.append(x.strip())
            i += 1
        out[field] = kept
    for field, items in rescued.items():
        if not out.get(field):
            out[field] = items
    for field in TEXT_FIELDS:
        if out.get(field) is not None and not isinstance(out[field], str):
            out[field] = " ".join(_texts(out[field])) or None
    return out


# ── shape check (B1): repair when unambiguous, otherwise one retry, otherwise empty with a note ─────────────
ENUMS = {"rating": {"STRONG", "GOOD", "FAIR", "WEAK", "POOR"}, "conviction": {"HIGH", "MEDIUM", "LOW"},
         "valuation_view": {"CHEAP", "ATTRACTIVE", "FAIR", "EXPENSIVE", "VERY_EXPENSIVE"}}


_LABEL = re.compile(r"\b[A-Z]{2,}(?:_[A-Z]+)+\b")


def in_words(ai: dict) -> dict:
    """The app's own labels as words, once every check has run: "a debt trend of NET_CASH" reads "net cash"."""
    if not isinstance(ai, dict):
        return ai
    def say(s):
        if not isinstance(s, str):
            return s
        s = _LABEL.sub(lambda m: m.group(0).replace("_", " ").lower(), s)
        s = re.sub(r"\b(?:the |its )?debt trend is (?:a |one of )?net[- \u2010-\u2015]cash\b", "the company has net cash", s, flags=re.I)
        s = re.sub(r"^the company has", "The company has", s)
        s = re.sub(r"(\bnet[- \u2010-\u2015]cash position)\s+(?:implied|shown|indicated|suggested|reflected) by the net[- \u2010-\u2015]cash trend\b", r"\1", s, flags=re.I)
        return re.sub(r"\bnet([- \u2010-\u2015])cash trend\b", r"net\1cash position", s, flags=re.I)        # more cash than debt is where it stands, not a direction

    return {k: say(v) if k in TEXT_FIELDS else [say(x) for x in v] if k in LIST_FIELDS and isinstance(v, list) else v for k, v in ai.items()}


def shape_problems(ai) -> list[str]:
    """What is wrong with the model's answer as it came back (before `normalise`)."""
    if not isinstance(ai, dict):
        return ["not a JSON object"]
    out = []
    for f in LIST_FIELDS:
        v = ai.get(f)
        if f not in ai:
            if f not in _LATER:
                out.append(f"{f} missing")
        elif not isinstance(v, list) or any(not isinstance(x, str) or x.strip() in LIST_FIELDS or x.strip() == ":" for x in v):
            out.append(f"{f} is not a plain list of sentences")
    for f in TEXT_FIELDS:
        if ai.get(f) is not None and not isinstance(ai[f], str):
            out.append(f"{f} is not text")
    for f, allowed in ENUMS.items():
        if ai.get(f) is not None and str(ai[f]).upper() not in allowed:
            out.append(f"{f} has an unknown value")
    return out


def finalise(ai: dict, problems: list[str]) -> dict:
    """After the retry: fields still malformed are emptied, and the report says why."""
    out = normalise(ai) or {}
    for p in problems:
        field = p.split(" ")[0]
        if field in ENUMS:
            out[field] = None
    if problems:
        out.setdefault("_checks", []).append({"check": "shape", "note": "The model's answer was malformed twice; "
                                              "fields that could not be repaired are left empty.", "problems": problems})
    return out


# ── direction check (B7): no sentence may contradict a trend the report computed ─────────────────────────
_DOWN = ("declin", "compress", "contract", "falling", "fell", "shrink", "erod", "deteriorat", "narrow", "weaken", "squeez", "drop")
_UP = ("expan", "improv", "rising", "rose", "widen", "increas", "strengthen")
_CONTRADICTS = {"STABLE": {"up", "down"}, "EXPANSION": {"down"}, "COMPRESSION": {"up"}}


def _claim(sentence: str) -> str | None:
    """The direction said of the margin: only words within four of "margin" count, and "stable", "steady" or
    "flat" next to it means no direction ("stable margins despite rising costs" is not a claim of expansion)."""
    import re

    words = re.findall(r"[a-z%]+", sentence.lower())
    if any(w in words for w in ("could", "may", "might", "would", "if", "unless")):
        return None   # a hypothetical ("tightening could compress margins") says nothing about the trend so far
    near: list[str] = []
    close: list[str] = []   # "stable" only qualifies the margin when right next to it ("stable margins", "margins remain stable")
    for i, w in enumerate(words):
        if w.startswith("margin"):
            near += words[max(0, i - 4): i + 5]
            close += words[max(0, i - 2): i + 3]
    text = " ".join(near)
    if not text or any(w in close for w in ("stable", "steady", "flat", "consistent", "resilient")):
        return None
    down, up = any(w in text for w in _DOWN), any(w in text for w in _UP)
    return "down" if down and not up else "up" if up and not down else None


def _which_margin(sentence: str) -> str | None:
    s = sentence.lower()
    if "margin" not in s:
        return None
    if any(w in s for w in ("net margin", "pat margin", "net profit margin", "profit margin")):
        return "pat_margin"
    if any(w in s for w in ("ebitda", "operating margin", "operating profit margin", "opm")):
        return "ebitda_margin"
    return "any"   # unqualified "margin": could be either


def check_directions(ai: dict, directions: dict[str, str | None]) -> dict:
    """Removes any sentence about a margin whose direction contradicts the computed label
    (`directions`: {"ebitda_margin": "STABLE", "pat_margin": "EXPANSION"}); each removal is recorded."""
    import re

    if not isinstance(ai, dict) or not directions:
        return ai
    out, removed = dict(ai), []

    def bad(sentence: str) -> bool:
        which = _which_margin(sentence)
        if not which or (which == "any" and "ebitda_margin" not in directions):
            return False   # a lender's unqualified "margin" usually means net interest margin, which isn't checked here
        # an unqualified "margin" is wrong only if it contradicts every margin trend computed
        labels = {k: v for k, v in directions.items() if which in ("any", k)}
        claim = _claim(sentence) if labels else None
        if claim and all(claim in _CONTRADICTS.get(v, set()) for v in labels.values()):
            removed.append({"text": sentence, "computed": "; ".join(f"{k.replace('_', ' ')} {v.lower()}" for k, v in labels.items())})
            return True
        return False

    for f in TEXT_FIELDS:
        if isinstance(out.get(f), str):
            parts = _SENTENCE_END.split(out[f].strip())
            kept = [p for p in parts if not bad(p)]
            out[f] = " ".join(kept) or None
    for f in LIST_FIELDS:
        if isinstance(out.get(f), list):
            out[f] = [x for x in out[f] if not (isinstance(x, str) and bad(x))]
    if removed:
        out.setdefault("_checks", []).append({"check": "direction", "note": "Removed: contradicted the report's computed trend.",
                                              "removed": removed})
    return out


# ── conviction check: a hedged view is not "High conviction" ────────────────────────────────────────────────
_HEDGES = ("cautious", "cautiously", "guarded", "tentative", "wait-and-see", "wait and see", "mixed picture")
_SUMMARY_FIELDS = ("executive_summary", "valuation_commentary")


def check_conviction(ai: dict) -> dict:
    """GPT-OSS labelled TANLA "High conviction" while its own summary called it "a cautiously attractive
    investment" (FA-2026-000140). When the model's summary hedges, HIGH is lowered to MEDIUM and the change is
    recorded; the wording is left as written."""
    if not isinstance(ai, dict) or str(ai.get("conviction") or "").upper() != "HIGH":
        return ai
    text = " ".join(ai[f] for f in _SUMMARY_FIELDS if isinstance(ai.get(f), str)).lower()
    hedge = next((h for h in _HEDGES if h in text), None)
    if hedge is None:
        return ai
    out = dict(ai, conviction="MEDIUM")
    out.setdefault("_checks", []).append({"check": "conviction", "note": f"Conviction lowered from HIGH to MEDIUM: the summary "
                                          f"itself is hedged (\"{hedge}\")."})
    return out


# ── shared: drop whole sentences that fail a check, and record each one ────────────────────────────────────
def _drop_sentences(ai: dict, why, check: str, note: str) -> dict:
    """`why(sentence)` returns a reason string to drop it, or None to keep it. Same splitting as check_directions."""
    import re

    out, removed = dict(ai), []

    def bad(sentence: str) -> bool:
        reason = why(sentence)
        if reason:
            removed.append({"text": sentence, "computed": reason})
        return bool(reason)

    for f in TEXT_FIELDS:
        if isinstance(out.get(f), str):
            kept = [p for p in _SENTENCE_END.split(out[f].strip()) if not bad(p)]
            out[f] = " ".join(kept) or None
    for f in LIST_FIELDS:
        if isinstance(out.get(f), list):
            out[f] = [x for x in out[f] if not (isinstance(x, str) and bad(x))]
    if removed:
        checks = list(out.get("_checks") or [])
        same = next((i for i, c in enumerate(checks) if c.get("check") == check and c.get("note") == note), None)
        if same is None:
            checks.append({"check": check, "note": note, "removed": removed})
        else:       # a second pass of the same check on a saved commentary: one line to the reader, not two
            checks[same] = {**checks[same], "removed": [*(checks[same].get("removed") or []), *removed]}
        out["_checks"] = checks
    return out


# ── peer-claim check (remediation Phase 5): a relative word must agree with the computed peer percentile ─────
# Claude called TANLA's EBITDA margin "modest" at the 86th peer percentile (FA-2026-000141). Only metrics where a
# higher value is better are checked; valuation multiples are not (cheap vs peers is not "weak").
_PEER_METRICS = {
    "ebitda_margin": ("ebitda margin", "operating margin", "opm", "operating profit margin"),
    "pat_margin": ("pat margin", "net margin", "net profit margin", "profit margin"),
    "roce": ("roce", "return on capital"),
    "roe": ("roe", "return on equity"),
    "revenue_cagr_3y": ("revenue growth", "revenue cagr", "sales growth", "top-line growth", "topline growth"),
    "fcf_to_pat": ("fcf/pat", "fcf to pat", "fcf-to-pat", "free cash flow conversion"),
}
_WEAK = ("modest", "weak", "weaker", "lag", "lags", "lagging", "trails", "trailing", "subpar", "sub-par", "below-par",
         "below par", "below peers", "below average", "below-average", "below the peer", "below the sector", "below the industry",
         "below the median", "below median", "below its peers", "underperform", "underperforms", "inferior", "thin", "mediocre")
_STRONG = ("strong", "stronger", "robust", "superior", "peer-leading", "industry-leading", "best-in-class", "above peers",
           "above average", "above-average", "above the peer", "above the sector", "above the industry", "above the median",
           "above median", "above its peers", "excellent", "outperform", "outperforms", "leading")
# a sentence about the trend or a hypothetical is not a claim about the rank among peers (prefixes: "deteriorat" also
# matches "deteriorating"; ZYDUSLIFE's "weak cash generation and deteriorating ROCE" is about the trend)
_NOT_RANK = re.compile(r"(?<![a-z])(could|may|might|would|if|unless|trend\w*|trajector\w*|histor\w*|declin\w*|deteriorat\w*|"
                       r"compress\w*|erod\w*|erosion|fell|fall\w*|improv\w*|expan\w*|rose|ris\w*|from)(?![a-z])")
# a relative claim names what it compares against; "strong revenue growth" alone is an absolute statement (WABAG)
_COMPARED = re.compile(r"(?<![a-z])(peers?|sector|industry|for an?|compared|relative|than|among|average|median|"
                       r"percentile|rivals?|competitors?|benchmark)(?![a-z])")
_CLAUSE = r",|;|:|\bbut\b|\bwhile\b|\bwhereas\b|\balthough\b|\bthough\b|\bhowever\b|\byet\b"


def _has(text: str, phrases) -> str | None:
    import re
    return next((p for p in phrases if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", text)), None)


def _metric_in(clause: str) -> list[str]:
    found = [k for k, names in _PEER_METRICS.items() if _has(clause, names)]
    if "ebitda" in clause and "margin" in clause and "ebitda_margin" not in found:
        found.append("ebitda_margin")   # "EBITDA and PAT margins"
    if "pat" in clause.split() and "margin" in clause and "pat_margin" not in found:
        found.append("pat_margin")
    return found


def check_peer_claims(ai: dict, percentiles: dict[str, float | None]) -> dict:
    """Drops a sentence that calls a metric weak against a peer rank of 75 or more, or strong against 25 or less
    (`percentiles`: the analysis's own `peers.company_percentiles`). Each removal is recorded."""
    import re

    ranks = {k: v for k, v in (percentiles or {}).items() if k in _PEER_METRICS and isinstance(v, (int, float))}
    if not isinstance(ai, dict) or not ranks:
        return ai

    def why(sentence: str) -> str | None:
        s = sentence.lower()
        if _NOT_RANK.search(s):
            return None
        for clause in re.split(_CLAUSE, s):
            if not _COMPARED.search(clause):
                continue
            for key in _metric_in(clause):
                rank = ranks.get(key)
                if rank is None:
                    continue
                if rank >= 75 and (w := _has(clause, _WEAK)):
                    return f"{key.replace('_', ' ')} at the {rank:.0f}th peer percentile, called \"{w}\""
                if rank <= 25 and (w := _has(clause, _STRONG)):
                    return f"{key.replace('_', ' ')} at the {rank:.0f}th peer percentile, called \"{w}\""
        return None

    return _drop_sentences(ai, why, "peer_claim", "They contradicted the computed peer percentile.")


# ── valuation-claim check (remediation Phase 5): no margin-of-safety or upside claim without a valuation range ──
# Claude wrote "offers a margin of safety if margins stabilize" (FA-2026-000141) with no fair value in its inputs.
# Only claims that need a valuation the model was not given: a margin of safety that is said to exist ("little margin
# of safety" next to a very high multiple is a caution the valuation view supports), a price target or percentage
# upside, or a price compared against a fair or intrinsic value ("higher than the fair value suggested by the data",
# GPT-OSS on several stocks). "Undervalued relative to sector averages" and "suggesting fair value" (fairly valued)
# stay: the peer multiples and the valuation view support them.
_VALUATION_CLAIMS = re.compile(
    r"(?<!little )(?<!no )(?<!limited )(?<!thin )(?<!less )(?<!minimal )(?<!without a )(?<!without )(?<!almost no )"
    r"margin of safety|price target|target price|\d+(?:\.\d+)?\s*%\s*upside|upside of\s*\d|"
    r"(?:above|below|higher than|lower than|premium (?:over|to)|discount (?:to|from)|compared (?:to|with)|relative to)"
    r"\s+(?:the\s+|its\s+|their\s+|an?\s+)?(?:estimated\s+)?(?:fair|intrinsic) valu|"
    r"(?:fair|intrinsic) value (?:suggested|implied|estimate|based|of\s*(?:rs|₹|inr)?\s*\d)", re.I)


def check_unsupported_valuation(ai: dict, has_valuation_range: bool) -> dict:
    """Without a valuation range in the model's inputs, a sentence claiming a margin of safety, undervaluation, a
    fair or intrinsic value, a price target or a percentage upside is dropped and recorded."""
    if not isinstance(ai, dict) or has_valuation_range:
        return ai

    def why(sentence: str) -> str | None:
        m = _VALUATION_CLAIMS.search(sentence)
        return f"\"{m.group(0)}\" with no valuation range in the inputs" if m else None

    return _drop_sentences(ai, why, "valuation_claim", "They made a valuation claim the model's inputs do not support.")


# ── fact check (23 Dec 2026): a sentence must agree with the figures printed beside it ───────────────────────
# Reading 36 reports page by page found sentences the figures on the same page contradict: "holds more cash than borrowings"
# (TVS Motor, net debt ₹28,865 Cr), "P/E 14.9 is above the peer aggregate of 18.72" (Godrej Industries), "CFO has fallen
# slightly" (Airtel, up from ₹98,332 Cr to ₹1,22,230 Cr), "strong cash generation" (BEL, cash score 25), "debt-to-equity
# declining from 1.24 to 1.24" (L&T), "a fair value of around 70-80 P/E ratio" (PB Fintech, invented), and advice ("a cautious
# buy"). Each rule below reads the analysis's own figures; a sentence that fails one is removed and recorded.
_NUM = r"(\d[\d,]*(?:\.\d+)?)"
_ABOVE = r"(?:above|higher than|exceed(?:s|ing)?|over(?!\s+(?:the\s+|a\s+|an\s+)?(?:(?:last|past|next|same|full|previous|prior)\s+)?(?:\w+[\s-]+)?(?:years?|quarters?|months?|period|time)\b)|more than|greater than|premium to|a premium over)"
_BELOW = r"(?:below|lower than|under|less than|cheaper than|discount to|a discount to)"
_PAIR = re.compile(_NUM + r"\s*(?:x|×|%|times)?[^.;0-9]{0,45}?\b(?P<side>" + _ABOVE + "|" + _BELOW + r")\b[^.;0-9]{0,60}?" + _NUM, re.I)
_UNIT = re.compile(r"\s*(%|(?:x|×|times)(?![a-z]))", re.I)
# "FCF 152% of PAT, but its order book remains below 1.5x": the second figure is about something else
_NEW_SUBJECT = re.compile(r"\b(?:but|while|whereas|yet|although|though|and)\s+(?:its|the|their)\s+[a-z]", re.I)
_FROM_TO = re.compile(r"\bfrom\s+(?:₹|rs\.?|inr)?\s*" + _NUM + r"\s*(?:x|×|%|times|cr|crore)?\s+(?:[a-z0-9 ]{0,18}\s)?to\s+(?:₹|rs\.?|inr)?\s*" + _NUM, re.I)
_GOING_DOWN = re.compile(r"(?<![a-z])(declin\w*|fell|fall(?:s|ing|en)?|drop\w*|decreas\w*|reduc\w*|lower\w*|shr[iua]nk\w*|contract\w*|deteriorat\w*|weaken\w*)", re.I)
_GOING_UP = re.compile(r"(?<![a-z])(rose|ris(?:e|es|ing|en)|grew|grow(?:s|ing|n|th)?|increas\w*|improv\w*|expand\w*|climb\w*|jump\w*|surg\w*|strengthen\w*)", re.I)
_HYPOTHETICAL = re.compile(r"(?<![a-z])(could|may|might|would|if|unless|should|expected|potential(?:ly)?|risk(?:s)? of|any)(?![a-z])", re.I)
_CASH_SUBJECT = re.compile(r"\b(cfo|operating cash flows?|cash flows? from operations|cash flows? from operating activities)\b", re.I)
_GOOD_CASH = re.compile(r"\b(strong|robust|healthy|solid|excellent|high|superior|efficient|impressive|growing|improving)\b[^.;,]{0,25}\bcash[- ](?:generation|conversion|flows?)\b"
                        r"|\bcash[- ](?:generation|conversion|flows?)\b[^.;,]{0,20}\b(?:is|are|remains?|looks?)\s+(?:strong|robust|healthy|solid|excellent)\b", re.I)
_WEAK_CASH = re.compile(r"\b(weak|poor|low|limited|inadequate)\b[^.;,]{0,25}\bcash[- ](?:generation|conversion|flows?)\b", re.I)
_NET_CASH = re.compile(r"more cash than (?:its |total )?(?:borrowings|debt)|net[- ]cash (?:position|company|balance)|\bdebt[- ]free\b|\bno (?:net )?debt\b|zero debt", re.I)
_DEBT_FALLING = re.compile(r"deleverag\w*|debt reduction|(?:reduc|lower|cutt?|declin|fall)\w*\s+(?:its |total |net |overall )?(?:debt|borrowings|leverage)\b"
                           r"|\b(?:debt|borrowings)\b[^.;,]{0,20}\b(?:declin|fall|fell|reduc|decreas)\w*", re.I)
_GROWTH_STRONG = re.compile(r"\b(strong|robust|rapid|solid|impressive|high|healthy)\b[^.;,]{0,22}\b(?:growth|growing)\b", re.I)
_ADVICE = re.compile(r"\binvestment opportunity\b|\bopportunity (?:for|to) invest\w*|\b(?:cautious|strong|good|compelling|attractive|solid|worthwhile|sound) (?:buy|investment)\b"
                     r"|\b(?:should|could|can|may want to|recommend\w*|advis\w*)\b[^.;]{0,30}\b(?:buy|sell|invest|accumulate|hold|avoid)\b|\bworth (?:buying|investing)\b"
                     r"|\bbuy (?:rating|call|the stock|the shares)\b|\battractive (?:entry|long-term) (?:point|bet)\b|\bpromising investment\b", re.I)
_INVENTED_VALUE = re.compile(r"\bfair (?:value|price|multiple|p/?e)\b[^.;]{0,40}\d|\b(?:reasonable|justified|warranted) (?:p/?e|multiple|price)\b[^.;]{0,25}\d", re.I)
_MULTIPLES = {"pe": re.compile(r"\bp/?e\b|price[- ]to[- ]earnings", re.I), "ev_to_ebitda": re.compile(r"\bev\s*/\s*ebitda\b", re.I),
              "pb": re.compile(r"\bp/?b\b|price[- ]to[- ]book", re.I)}
_PEERISH = re.compile(r"\b(peers?|sector|industry|aggregate|median|average|benchmark)\b", re.I)
_HIGH_WORD = re.compile(r"\b(high(?:er)?|elevated|expensive|premium|above|rich(?:ly)?|stretched)\b", re.I)
_LOW_WORD = re.compile(r"\b(low(?:er)?|cheap(?:er)?|discount|below|modest|inexpensive)\b", re.I)
_CHEAP = re.compile(r"\b(cheap|undervalued|inexpensive|attractive(?:ly)? (?:valued|valuation|priced)|attractive at)\b", re.I)
_DEAR = re.compile(r"\b(expensive|overvalued|richly valued|stretched valuation|markedly high)\b", re.I)
_OTHER_MEASURE = re.compile(r"margin|growth|cagr|\bro(?:e|a|ce|ic)\b|return|leverage|debt|turnover|days|conversion|\bpeg\b", re.I)
_INDUSTRIAL = re.compile(r"\b(cfo|operating cash flows?|free cash flow|fcf|cash conversion|cash generation|cash[- ]flow (?:generation|scores?|strength|profile)|(?:generat\w+|solid|strong|healthy|robust) cash[- ]flows?|ebitda|operating margins?|inventory|receivable days|interest coverage|debt[- ]to[- ]equity|"
                         r"(?:high|heavy|excessive|elevated) (?:financial )?leverage|(?:high|heavy) debt)\b", re.I)


def _n(text: str) -> float:
    return float(text.replace(",", ""))


def _clash(claimed_up: bool | None, now, before, tolerance: float = 0.01) -> bool:
    """The claimed direction against the two figures. A move within the tolerance supports neither direction."""
    if claimed_up is None or now is None or before is None:
        return False
    change = (now - before) / abs(before) if before else 0.0
    return change < tolerance if claimed_up else change > -tolerance


def _direction_of(clause: str) -> bool | None:
    down, up = bool(_GOING_DOWN.search(clause)), bool(_GOING_UP.search(clause))
    return None if down == up else up


def check_facts(ai: dict, facts: dict) -> dict:
    """`facts`, all optional: pe, pe_peers, ev_to_ebitda, ev_to_ebitda_peers, pb, pb_peers; cfo, cfo_before, borrowings,
    borrowings_before, net_debt; fcf_to_pat, cash_score; revenue_cagr_3y, pat_cagr_3y; valuation_view; financial_company."""
    if not isinstance(ai, dict):
        return ai

    def numbers(s: str) -> str | None:
        for m in _PAIR.finditer(s):
            a, b, side = _n(m.group(1)), _n(m.group(3)), m.group("side")
            units = [u.group(1) == "%" for i in (1, 3) if (u := _UNIT.match(s, m.end(i)))]
            if len(set(units)) == 2 or _NEW_SUBJECT.search(s[m.end(1):m.start("side")]):
                continue
            above = re.fullmatch(_ABOVE, side, re.I) is not None
            if (above and a <= b) or (not above and a >= b):
                return f"{m.group(1)} is not {side} {m.group(3)}"
        for m in _FROM_TO.finditer(s):
            a, b, up = _n(m.group(1)), _n(m.group(2)), _direction_of(s[: m.end()])
            if a == b or (up is not None and up != (b > a)):
                return f"from {m.group(1)} to {m.group(2)}"
        return None

    def multiples(clause: str, about: list[str]) -> str | None:
        """`about`: the multiples the sentence named last, for a clause that leaves them out ("... but above the median")."""
        named = [k for k, name in _MULTIPLES.items() if name.search(clause)]
        if named:
            about[:] = named
        if not _PEERISH.search(clause) or _HYPOTHETICAL.search(clause):
            return None
        for key in named or (about if re.search(r"\bmedian|aggregate|average\b", clause, re.I) and not _OTHER_MEASURE.search(clause) else []):
            own, peers = facts.get(key), facts.get(f"{key}_peers")
            if key == "pe" and re.search(r"\bmedian\b", clause, re.I) and not re.search(r"\baggregate\b", clause, re.I):
                peers = facts.get("pe_median") or peers
            if not own or not peers:
                continue
            high, low = bool(_HIGH_WORD.search(clause)), bool(_LOW_WORD.search(clause))
            if high != low and ((high and own < peers) or (low and own > peers)):
                return f"{key.replace('_', ' ')} {own:.1f} against the peers' {peers:.1f}"
        return None

    def why(sentence: str) -> str | None:
        s = re.sub("[\u2010-\u2015]", "-", sentence).replace("\u202f", " ").replace("\u00a0", " ").strip()      # the model writes "debt\u2011to\u2011equity"
        if m := _ADVICE.search(s):
            return f"advice (\"{m.group(0)}\"): this app does not recommend stocks"
        if m := _INVENTED_VALUE.search(s):
            return f"\"{m.group(0)}\": no such value was given to the model"
        if reason := numbers(s):
            return reason
        if facts.get("financial_company") and (m := _INDUSTRIAL.search(s)):
            return f"\"{m.group(0)}\" is not a measure of a lender or an insurer"
        about: list[str] = []
        for clause in re.split(_CLAUSE, s):
            if reason := multiples(clause, about):
                return reason
            if _HYPOTHETICAL.search(clause):
                continue
            if _CASH_SUBJECT.search(clause) and _clash(_direction_of(clause), facts.get("cfo"), facts.get("cfo_before")):
                return f"operating cash flow went from {crore(facts['cfo_before'])} to {crore(facts['cfo'])}"
            if (m := _NET_CASH.search(clause)) and (facts.get("net_debt") or 0) > 0 and not re.search(r"\bnot\b|\bno longer\b", clause, re.I):
                return f"\"{m.group(0)}\" with net debt of {crore(facts['net_debt'])}"
            if (m := _DEBT_FALLING.search(clause)) and facts.get("borrowings") is not None and facts.get("borrowings_before"):
                if facts["borrowings"] >= facts["borrowings_before"] * 0.99:
                    return f"\"{m.group(0)}\" while borrowings went from {crore(facts['borrowings_before'])} to {crore(facts['borrowings'])}"
            conv, cash = facts.get("fcf_to_pat"), facts.get("cash_score")
            if (m := _GOOD_CASH.search(clause)) and ((conv is not None and conv < 40) or (cash is not None and cash < 45)):
                return f"\"{m.group(0)}\" with free cash flow at {conv:.0f}% of net profit" if conv is not None else f"\"{m.group(0)}\" with a cash-flow score of {cash:.0f}"
            if (m := _WEAK_CASH.search(clause)) and conv is not None and conv > 80 and (cash is None or cash >= 60):
                return f"\"{m.group(0)}\" with free cash flow at {conv:.0f}% of net profit"
            growth = [g for g in (facts.get("revenue_cagr_3y"), facts.get("pat_cagr_3y")) if g is not None]
            if (m := _GROWTH_STRONG.search(clause)) and growth and max(growth) < 8:
                return f"\"{m.group(0)}\" with three-year growth of {max(growth):.1f}% a year at best"
        view = facts.get("valuation_view")
        if view in ("EXPENSIVE", "VERY_EXPENSIVE") and (m := _CHEAP.search(s)) and not re.search(r"\bnot\b", s, re.I):
            return f"\"{m.group(0)}\" while the report's own valuation reading is {view.replace('_', ' ').lower()}"
        if view in ("CHEAP", "ATTRACTIVE") and (m := _DEAR.search(s)) and not re.search(r"\bnot\b", s, re.I):
            return f"\"{m.group(0)}\" while the report's own valuation reading is {view.lower()}"
        return None

    return _drop_sentences(ai, why, "facts", "They contradicted the report's own figures, invented a value, or gave advice.")


# ── claims nothing in the inputs can support (user, 26 Dec 2026) ────────────────────────────────────────────
# Read in 50 stored commentaries: 26 gave the company a moat (from its margins), 20 called growth "sustainable" (from a past rate), and
# Lohia Corp's praised "attractive multiples relative to peers" beside a FAIR reading and an "expanding order book" beside a HIGH flag
# for a low one, with HIGH conviction on two years of accounts. The model is given ratios, scores, peers and headlines: no market
# share, no contract terms, no fair value. Such a claim is taken out. When it only closes a sentence of facts ("..., indicating a robust
# business model and competitive moat") the facts stay and the claim goes.
_MOAT = re.compile(r"\bmoat\w*|\bcompetitive (?:advantage|edge|strength|position\w*)|\bdefensible\b|\b(?:leading|dominant) (?:market )?position|\bmarket (?:leader\w*|dominance)|\bstrong market presence|\blimited (?:direct )?competition"
                   r"|\bbrand (?:strength|equity|power|loyalty|recognition)\b|\b(?:strong|powerful|iconic|trusted) brands?\b|\bpricing power\b", re.I)
_LASTING = re.compile(r"\b(?:sustainable|durable|lasting|long[- ]term)\s+(?:\w+\s+){0,2}?(?:growth|demand|expansion|compounding|momentum|trajectory)"
                      r"|\bgrowth\s+(?:\w+\s+){0,3}?(?:is|are|appears?|seems?|looks?|remains?)\s+(?:\w+\s+)?(?:sustainable|durable)|\bsustainability of (?:the |its )?growth", re.I)
_DOUBTED = re.compile(r"\bnot\b|n[o']t\b|\bno\b|\black\w*|\bdoubt\w*|\bconcern\w*|\bquestion\w*|\bchalleng\w*|\blimited\b|\bunclear\b|\buncertain\w*|\bthreat\w*|\bwhether\b", re.I)
_VALUE_WORD = re.compile(r"\bmargin of safety\b|\bupside potential\b|\bpotential upside\b|\b(?:offers?|offering|provid\w+|leav\w+|significant|further|material|room for)\s+(?:\w+\s+)?upside\b|\bre-?rating\b|\b(?:under|over)[- ]?valu(?:ed|ation)\b|\b(?:under|over|mis)[- ]?pric(?:ed|ing)\b|\bvaluation\b[^.;,]{0,25}\b(?:un)?justified\b", re.I)
_APPEALING = re.compile(r"\battractive\w*\b[^.;,]{0,30}\b(?:valu\w+|multiples?|pric\w+|metrics?|levels?)\b|\b(?:valuations?|multiples?|priced?)\b[^.;,]{0,40}\b(?:attractive\w*|compelling)\b|\b(?:cheap|bargain)\b", re.I)
_BESIDE_PEERS = re.compile(r"\bpeers?\b|\brelative (?:basis|terms|to)\b|\bsector\b|\bindustry\b|\bcompetitors?\b", re.I)
_PITCH = re.compile(r"\b(?:compelling|strong|solid|attractive\w*|promising)\s+(?:\w+\s+){0,2}?(?:investment|play|case for invest\w*|buy|bet)\b", re.I)
_ORDERS_GOOD = re.compile(r"\b(?:expand|grow|ris|improv|increas|strengthen)\w*\s+order[- ]?book|\b(?:strong|robust|healthy|solid|large|record)\s+order[- ]?book|\border[- ]?book\s+(?:\w+\s+){0,2}?(?:expan|growth|strength|momentum|visibility)\w*", re.I)
_UNKNOWN = re.compile(r"\bunclear\b|\bunavailable\b|\bnot (?:given|available|measured|disclosed)\b|\bcannot be\b|\black of (?:an? )?clear\b", re.I)
_INFERENCE = re.compile(r",?\s*(?:thereby |thus |all )?(?:making it\b|(?:indicat|suggest|imply|support|evidenc|reflect|signal|underscor|underpin|reinforc|demonstrat|point)(?:ing|s to|ing to)\b)[^,;.]*(?:, (?:and|with) [^,;.]*)?", re.I)
_SHORT_YEARS = 3
_SCORE_PART = r"(?<!quarterly )(?<!annual )(?P<name>cash[- \u2010-\u2015]flow|balance[- \u2010-\u2015]sheet|profitability|growth|efficiency|valuation|overall)"
_SCORE_SAID = re.compile(r"(?P<n>\d+(?:\.\d+)?)(?P<pct>%?)\s+" + _SCORE_PART + r"\s+score\b", re.I)
_SCORE_SAID_AFTER = re.compile(_SCORE_PART + r"\s+score (?:of|is|at|\()\s*(?P<n>\d+(?:\.\d+)?)(?P<pct>%?)", re.I)


_WITH = re.compile(r"\s+with (?:an? )?(?:[\w-]+ ){0,3}?(?:moat|competitive (?:advantage|edge|position\w*))\b[^,;.]*", re.I)
_TAIL = re.compile(r"[,;]\s*(?:but|yet|though|although|while|whereas|and)\b[^;.]*$", re.I)


def _trimmed(sentence: str, claim: re.Pattern) -> str | None:
    """The sentence without the part that holds the claim (a closing inference, "with a solid moat", a last "but ..." clause, one side
    of a semicolon), or None when the claim is its main point."""
    whole = sentence.rstrip(" .")
    spans = [m.span() for p in (_INFERENCE, _WITH) for m in p.finditer(whole) if m.start()] + [m.span() for m in [_TAIL.search(whole)] if m]
    options = [whole[:a] + whole[b:] for a, b in spans if claim.search(whole[a:b])]
    options += [side.strip() for side in whole.split(";") if ";" in whole]
    for rest in options:
        rest = re.sub(r"\s+([,.;])", r"\1", rest).strip(" ,;")
        if len(rest.split()) >= 7 and not claim.search(rest) and not re.match(r"(?:but|yet|though|although|while|and|with)\b", rest, re.I):
            return rest[:1].upper() + rest[1:] + "."
    return None


def _claim_without_ground(sentence: str, facts: dict) -> tuple[re.Pattern, str] | None:
    s = re.sub("[\u2010-\u2015]", "-", sentence).replace("\u202f", " ").replace("\u00a0", " ")
    view = facts.get("valuation_view")
    if (m := _MOAT.search(s)) and not _UNKNOWN.search(s):
        return _MOAT, f"\"{m.group(0)}\": nothing given to the model measures the company's position against competitors"
    if (m := _LASTING.search(s)) and not _DOUBTED.search(s):
        return _LASTING, f"\"{m.group(0)}\": past growth does not show that it will last"
    if m := _VALUE_WORD.search(s):
        return _VALUE_WORD, f"\"{m.group(0)}\": the report works out no value for the shares to compare the price with"
    if m := _PITCH.search(s):
        return _PITCH, f"\"{m.group(0)}\": this app does not recommend stocks"
    if (m := _APPEALING.search(s)) and _BESIDE_PEERS.search(s) and not _DOUBTED.search(s):
        return _APPEALING, f"\"{m.group(0)}\": a multiple below the peers' does not show that the price is low for this company"
    if view not in ("CHEAP", "ATTRACTIVE") and (m := _APPEALING.search(s)) and not _DOUBTED.search(s):
        return _APPEALING, f"\"{m.group(0)}\" while the report's own valuation reading is {(view or 'not given').replace('_', ' ').lower()}"
    if facts.get("order_book_low") and (m := _ORDERS_GOOD.search(s)) and not _DOUBTED.search(s):
        return _ORDERS_GOOD, f"\"{m.group(0)}\" while the report flags the order book as low"
    return None


def check_claims(ai: dict, facts: dict) -> dict:
    """`facts`: valuation_view, order_book_low, years (of accounts). Safe to run again on a text it has already been through, so it is
    also used when a stored report is opened."""
    if not isinstance(ai, dict) or ai.get("unavailable"):
        return ai
    out, removed = dict(ai), []

    def kept(sentence: str) -> str | None:
        found = _claim_without_ground(sentence, facts)
        while found:
            shorter = _trimmed(sentence, found[0])
            removed.append({"text": sentence, "computed": found[1]})
            if not shorter:
                return None
            sentence, found = shorter, _claim_without_ground(shorter, facts)
        return sentence

    corrected: list[str] = []
    own = facts.get("scores") or {}

    def score(m: re.Match) -> str:
        """The commentary was written before the last step of the score: "a 100% cash-flow score" beside 92.4."""
        shown = own.get(re.sub(r"[^a-z]+", "_", re.sub("[\u2010-\u2015]", "-", m.group("name")).lower()))
        if not isinstance(shown, (int, float)) or abs(float(m.group("n")) - shown) < 0.6:
            return m.group(0)
        corrected.append(f"{m.group('name').lower()} score {m.group('n')} to {shown:g}")
        return m.group(0).replace(m.group("n") + (m.group("pct") or ""), f"{shown:g}")

    for f in (*TEXT_FIELDS, *LIST_FIELDS):
        v = out.get(f)
        fixed = lambda x: _SCORE_SAID_AFTER.sub(score, _SCORE_SAID.sub(score, x)) if isinstance(x, str) else x
        out[f] = fixed(v) if isinstance(v, str) else [fixed(x) for x in v] if isinstance(v, list) else v
        if f not in ai:
            del out[f]
    for f in TEXT_FIELDS:
        if isinstance(out.get(f), str):
            out[f] = " ".join(k for p in _SENTENCE_END.split(out[f].strip()) if (k := kept(p))) or None
    for f in LIST_FIELDS:
        if isinstance(out.get(f), list):
            out[f] = [k for x in out[f] if (k := kept(x) if isinstance(x, str) else x)]
    checks = list(out.get("_checks") or [])
    if corrected:
        checks.append({"check": "scores", "note": f"Quoted before the last step of the score, corrected to the figure shown: {'; '.join(dict.fromkeys(corrected))}."})
    if removed:
        checks.append({"check": "claims", "note": "They claimed something the figures cannot show.", "removed": removed})
    years = facts.get("years")
    if isinstance(years, (int, float)) and 0 < years < _SHORT_YEARS:
        if str(out.get("conviction") or "").upper() in ("HIGH", "MEDIUM") or (out.get("confidence") or 0) > 0.5:
            out["conviction"], out["confidence"] = "LOW", min(out.get("confidence") or 0.5, 0.5)
            checks.append({"check": "conviction", "note": f"Conviction set to low: only {years:g} year{'' if years == 1 else 's'} of accounts to judge by."})
    if checks:
        out["_checks"] = checks
    return out


def claim_facts(metrics: dict | None, scores: dict | None, risks: list | None) -> dict:
    """What check_claims needs, from an analysis's own figures."""
    low = any(re.search(r"\blow order book\b|\border inflow", str(r.get("title") or ""), re.I) for r in risks or [] if isinstance(r, dict))
    return {"valuation_view": (scores or {}).get("valuation_view"), "order_book_low": low, "years": (metrics or {}).get("data_years"),
            "scores": {k: (scores or {}).get(k) for k in ("growth", "profitability", "cash_flow", "balance_sheet", "efficiency", "valuation", "overall")}}
