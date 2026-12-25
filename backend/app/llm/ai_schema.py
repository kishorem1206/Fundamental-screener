"""Shape checks for the AI analyst's JSON (`fa_analyses.ai_analysis`).

Found 15 Nov 2026 (ADANIPORTS, FA-2026-000115): the model nested the other lists inside `bull_case` as
`["…", "bear_case", ":", ["…"], "key_risks", ":", ["…"], …]`, and the report printed the raw field names in
the Bull case box while the Bear case box said "Not disclosed". `normalise` puts each list back under its own
field when the shape is unambiguous; anything else that isn't plain text is dropped, never shown.
"""
from __future__ import annotations

import re

from app.fundamental.calculations.money import crore

LIST_FIELDS = ("investment_thesis", "bull_case", "bear_case", "key_risks", "key_catalysts", "monitoring_points")
TEXT_FIELDS = ("executive_summary", "business_quality_assessment", "financial_health_summary", "growth_outlook", "valuation_commentary")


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
    say = lambda s: _LABEL.sub(lambda m: m.group(0).replace("_", " ").lower(), s) if isinstance(s, str) else s
    return {k: say(v) if k in TEXT_FIELDS else [say(x) for x in v] if k in LIST_FIELDS and isinstance(v, list) else v for k, v in ai.items()}


def shape_problems(ai) -> list[str]:
    """What is wrong with the model's answer as it came back (before `normalise`)."""
    if not isinstance(ai, dict):
        return ["not a JSON object"]
    out = []
    for f in LIST_FIELDS:
        v = ai.get(f)
        if f not in ai:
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
            parts = re.split(r"(?<=[.!?])\s+", out[f].strip())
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
            kept = [p for p in re.split(r"(?<=[.!?])\s+", out[f].strip()) if not bad(p)]
            out[f] = " ".join(kept) or None
    for f in LIST_FIELDS:
        if isinstance(out.get(f), list):
            out[f] = [x for x in out[f] if not (isinstance(x, str) and bad(x))]
    if removed:
        out.setdefault("_checks", []).append({"check": check, "note": note, "removed": removed})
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
_ABOVE = r"(?:above|higher than|exceed(?:s|ing)?|over|more than|greater than|premium to|a premium over)"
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
