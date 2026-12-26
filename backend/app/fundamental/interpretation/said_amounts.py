"""What a figure in a management statement is measured in, and whose it is, read from the words beside it (user, 26 Dec 2026).

The language model writes a unit next to each figure and only the figure was checked. "INR400 crores to INR450 crores" was kept with the unit
"INR" and printed as "400–450 INR" (Krishna Defence; the same loss at Suzlon and Nippon Life India AMC), "0.88 million tons" was kept as
"tons" (National Aluminium), and "'26, '27" as 26–27 percent. The unit is lost when the call is read: the stored row already has it wrong, and
the model's raw answer is not kept. So the words decide, for rows already stored and for new ones. Where they do not settle the unit
the figure is not printed on its own; the quotation stays as it was said.

Stored rows and quotations are never changed. `VERSION` names this reading in a corrected report."""
from __future__ import annotations

import re
from dataclasses import dataclass

VERSION = "2026-12-27.1"

# ₹ crore for one of each
CRORE = {"thousand": 1e-4, "lakh": 0.01, "million": 0.1, "crore": 1.0, "billion": 100.0, "thousand crore": 1e3, "lakh crore": 1e5, "trillion": 1e5}
_SCALE = {"thousand": r"thousand", "thousand crore": r"thousand crores?", "lakh crore": r"(?:lakh|lac) crores?", "crore": r"crores?\b|crs?\b\.?", "lakh": r"lakhs?\b|lacs?\b", "million": r"million\b|mn\b|mln\b|mio\b|MM\b",
          "billion": r"billion\b|bn\b|bln\b", "trillion": r"trillion\b|tn\b"}
_CURRENCY = {"INR": r"₹|\bINR|\bRs\b\.?|\brupees?\b|\bre\.", "USD": r"US\$|\bUSD|\$|\bdollars?\b", "EUR": r"€|\bEUR\b|\beuros?\b", "GBP": r"£|\bGBP\b"}
_SIGN = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}
_PERCENT = r"%|per ?cent\b|percentage\b"
_BPS = r"bps\b|basis points?\b"
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
_FILL = r"[\s\-–]*(?:(?:odd|plus|\+|or so)[\s\-–]*)?"
_AFTER = re.compile(rf"^{_FILL}(?:(?P<bps>{_BPS})|(?P<pct>{_PERCENT})|(?P<scale>{'|'.join(f'(?:{_SCALE[k]})' for k in ('lakh crore', 'thousand crore', 'thousand', 'crore', 'lakh', 'million', 'billion', 'trillion'))}))?", re.I)
_BEFORE = re.compile(rf"(?:{'|'.join(f'(?P<{k}>{v})' for k, v in _CURRENCY.items())})\s*(?:about |around )?$", re.I)
_RANGE = re.compile(r"^[\s\-–]*(?:odd|plus|\+)?[\s\-–,]*(?:to|and|or|or a|maybe|if not|by)?[\s\-–,]*(?:₹|INR|Rs\.?|US\$|USD|\$)?\s*$", re.I)      # what stands between the two ends of a range
_ABOUT = re.compile(r"\b(?:about|around|approximately|approx\.?|roughly|close to|nearly|almost|somewhere (?:in|between|around)\b.{0,20}|in the (?:range|region|tune) of|to the tune of(?: around)?|more or less|kind of|say)\s*,?\s*(?:₹|INR|Rs\.?|US\$|USD|\$)?\s*$", re.I)
_ABOUT_AFTER = re.compile(r"^[\s\-–]*(?:odd\b|or so\b|(?:%|per ?cent)?\s*(?:kind of|sort of|approximately|roughly|or so)\b)", re.I)
_MORE = re.compile(r"^\s*(?:(?:%|per ?cent|crores?|cr|million|billion)\s*)?(?:plus\b|\+)", re.I)
_NOUN = re.compile(r"^\s*(?:metric )?(?P<n>tons?|tonnes?|mtpa|tpa|square (?:met(?:er|re)s?|feet)|sq\.? ?(?:ft|m)|gigawatts?|megawatts?|gw|mw|gwh|mwh|units?|beds?|stores?|branches|customers?|days?|weeks?|months?|years?)\b", re.I)
# anything else that is counted, in the plural: "62 million new loans", "130,000 terminals"
_THINGS = re.compile(r"^\s*(?:(?:new|more|additional|other|odd|of|team)\s+)*(?P<n>[A-Za-z]{4,}s)\b")
_NO_THING = {"this", "thus", "times", "basis", "terms", "across", "plus", "always", "sales", "crores", "previous", "perhaps", "less", "various", "revenues", "margins", "towards", "versus", "besides", "points", "rupees", "dollars", "lakhs", "millions", "billions"}
_PER = re.compile(r"^\s*(?:per|a|/)\s*(?P<p>share|ton(?:ne)?|unit|watt(?: peak)?|kg|litre|month|bed|day|metro|station)\b", re.I)


@dataclass(frozen=True)
class Amount:
    low: float
    high: float
    kind: str                   # money | percent | bps | count
    currency: str | None = None
    scale: str | None = None
    unit: str | None = None     # one spelling: "INR crore", "percent", "bps", "million tons"
    per: str | None = None
    about: bool = False
    over: bool = False          # "20% plus"

    @property
    def crore(self) -> tuple[float, float] | None:
        """₹ crore, for a rupee amount whose scale was said."""
        if self.currency != "INR" or self.scale is None or self.per:
            return None
        k = CRORE[self.scale]
        return self.low * k, self.high * k


def to_crore(value: float, currency: str | None, scale: str | None) -> float | None:
    """₹ crore; None for another currency or when no scale was said (never guessed)."""
    return value * CRORE[scale] if currency == "INR" and scale in CRORE else None


def _which(text: str, table: dict[str, str]) -> str | None:
    return next((k for k in sorted(table, key=lambda k: -len(k)) if re.fullmatch(rf"(?:{table[k]})", text.strip(), re.I)), None)


def _spots(text: str, figures: list[float]) -> list[tuple[int, int, float]]:
    out = []
    for m in _NUMBER.finditer(text):
        try:
            v = float(m[0].replace(",", ""))
        except ValueError:
            continue
        if any(abs(v - abs(f)) < 0.005 for f in figures):
            out.append((m.start(), m.end(), v))
    return out


def _read(text: str, a: int, b: int) -> dict:
    """The words on both sides of one number."""
    before, after = text[max(0, a - 40):a], text[b:b + 48]
    cur = _BEFORE.search(before)
    m = _AFTER.match(after)
    got = {"currency": cur.lastgroup if cur else None, "kind": None, "scale": None, "noun": None, "per": None, "about": bool(_ABOUT.search(before) or _ABOUT_AFTER.match(after)), "over": bool(_MORE.match(after)),
           "year": bool(re.search(r"['‘’]\s*$|\bFY\s*'?$|\bQ$", before)) and not (m and (m["pct"] or m["bps"]))}
    rest = after
    if m:
        rest = after[m.end():]
        if m["bps"]:
            got["kind"] = "bps"
        elif m["pct"]:
            got["kind"] = "percent"
        elif m["scale"]:
            got["scale"] = _which(m["scale"], _SCALE)
    if got["kind"] is None:
        if (tail := re.match(rf"^\s*(?:(?P<INR>{_CURRENCY['INR']})|(?P<USD>{_CURRENCY['USD']}))", rest, re.I)) and got["currency"] is None:
            got["currency"], rest = tail.lastgroup, rest[tail.end():]
        noun = _NOUN.match(rest)
        thing = None if noun else _THINGS.match(rest)
        got["noun"] = noun["n"].lower() if noun else thing["n"].lower() if thing and thing["n"].lower() not in _NO_THING else None
        rest = rest[noun.end():] if noun else rest
        # a crore is money unless something is counted ("2 crore customers"); a million may be either, so it needs a currency
        got["kind"] = "money" if got["currency"] or got["scale"] in ("crore", "lakh crore", "thousand crore") and not got["noun"] else "count" if got["noun"] or got["scale"] else None
        if per := _PER.match(rest):
            got["per"] = per["p"].lower()
    return got


_FILLED = ("kind", "currency", "scale", "noun", "per")


def read_amount(statement: str, figures: list[float], unit: str | None = None) -> Amount | None:
    """The figure with the unit its own words give, or None when they give none (`unit`: what the model wrote, used only to choose between two readings
    the words support, and for a thing counted that has no name on the list above)."""
    text = re.sub(r"\s+", " ", statement or "")
    wanted = list(dict.fromkeys(abs(float(f)) for f in figures))
    if not wanted:
        return None
    spots = _spots(text, wanted)
    read = [(s, _read(text, s[0], s[1])) for s in spots]
    ranges = set()
    for i in range(len(read) - 1):      # "₹200 to 300 crore": each end takes from the other what it does not say itself
        (s1, r1), (s2, r2) = read[i], read[i + 1]
        between = text[s1[1]:s2[0]]
        for word in ("crores", "crore", "cr", "mm", "mn", "bn", "million", "billion", "lakh", "lakhs", "%", "percent", "per cent"):
            between = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", "", between, flags=re.I)
        if _RANGE.match(between) and s1[2] != s2[2]:
            ranges |= {i, i + 1}
            for k in _FILLED:
                r1[k], r2[k] = r1[k] or r2[k], r2[k] or r1[k]
            if r1["currency"] and r1["kind"] not in ("percent", "bps"):
                r1["kind"] = r2["kind"] = "money"
            r1["about"] = r2["about"] = r1["about"] or r2["about"]
    options = [(i, s, r) for i, (s, r) in enumerate(read) if r["kind"] and not r["year"]]
    if not options:
        # something counted under a name of its own ("32 platforms"), said by the model and standing in the words
        name = re.sub(r"^(?:number of|no\.? of)\s+", "", (unit or "").strip(), flags=re.I)
        plain = name.lower() not in ("", "count", "number", "nos", "units", "inr", "rs", "%", "percent", "per cent") and not re.search(r"inr|rs\b|₹|usd|crore|lakh", name, re.I)
        if plain and spots and any(re.match(rf"^{_FILL}(?:new |more )?{re.escape(name[:-1] if name.endswith('s') else name)}", text[s[1]:s[1] + 60], re.I) for s in spots):
            return Amount(min(wanted), max(wanted), "count", unit=name, about=any(r["about"] for _, r in read))
        return None
    if len(wanted) > 1 and any(i in ranges for i, _, _ in options):
        options = [x for x in options if x[0] in ranges]
    hint = _hint(unit)
    options.sort(key=lambda x: (x[2]["kind"] != hint, x[0]))
    first = options[0][2]
    if len({(r["kind"], r["currency"] or "", r["scale"] or "") for _, _, r in options if r["kind"] == first["kind"] and r["scale"]}) > 1 and first["scale"] is None:
        return None
    mine = [r for _, _, r in options if r["kind"] == first["kind"]]
    pick = lambda k: next((r[k] for r in mine if r[k]), None)
    kind, scale, noun, per = first["kind"], pick("scale"), pick("noun"), pick("per")
    currency = pick("currency") or ("INR" if kind == "money" else None)
    if kind == "money":
        name = f"{currency} {scale}" if scale else currency
        name += f" per {per}" if per else ""
    elif kind == "count":
        if noun is None:        # "3.1 million, 3.2 million next year": of what stands only in the model's unit, which must say the same scale
            said = re.match(rf"^\s*(?:{_SCALE[scale]})\s+(?P<n>[a-z][a-z ]{{2,}})$", unit or "", re.I)
            if not said:
                return None
            noun = said["n"].strip().lower()
        elif max(wanted) != 1 and noun in ("customer", "ton", "tonne", "unit", "bed", "day", "week", "month", "year", "gigawatt", "megawatt"):
            noun += "s"
        name = " ".join(x for x in (scale, noun) if x) + (f" per {per}" if per else "")
    else:
        name = kind
    return Amount(min(wanted), max(wanted), kind, currency if kind == "money" else None, scale, name, per, any(r["about"] for r in mine), any(r["over"] for r in mine) and len(wanted) == 1)


def _hint(unit: str | None) -> str | None:
    u = (unit or "").lower()
    return "bps" if re.search(_BPS, u) else "percent" if re.search(_PERCENT, u) else "money" if re.search(r"inr|rs\b|₹|usd|\$|crore|lakh|\bcr\b", u) else "count" if u else None


_IN_PERCENT = {"nim", "roe", "roa", "roce", "casa_ratio", "gnpa", "nnpa", "credit_cost", "provision_coverage", "cost_to_income", "capital_adequacy", "cost_of_funds", "utilization", "market_share", "attrition", "fcf_to_pat"}
_NEEDS_SCALE = {"revenue", "ebitda", "ebit", "pat", "fcf", "capex", "debt", "net_debt", "order_book", "order_intake", "pipeline", "buyback"}


def supported(metric: str, amount: Amount | None) -> bool:
    """May the figure stand on its own? Not without a unit, not a company's revenue "of INR 400" with no scale said, and not a growth or a ratio in rupees."""
    if amount is None or amount.kind == "money" and amount.scale is None and metric in _NEEDS_SCALE and not amount.per:
        return False
    return not (amount.kind == "money" and (metric in _IN_PERCENT or metric.endswith(("_growth", "_margin", "_mix"))))


def _n(v: float, paise: bool = False) -> str:
    text = f"{v:.4f}".rstrip("0").rstrip(".")
    whole, _, part = (f"{v:.2f}" if paise and "." in text and len(text.partition(".")[2]) < 3 else text).partition(".")
    head, last = whole[:-3], whole[-3:]
    grouped = (re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head) + "," + last) if head else last
    return grouped + (f".{part}" if part else "")


def shown(a: Amount) -> str:
    """"₹400–450 Cr", "about 30%", "₹2,700–2,850 million (₹270–285 Cr)", "about 4–5 million tons", "20%+"."""
    paise = a.kind == "money" and a.scale is None and any(v != int(v) for v in (a.low, a.high))
    span = _n(a.low, paise) if a.low == a.high else f"{_n(a.low, paise)}–{_n(a.high, paise)}"
    plus = "+" if a.over and not a.about else ""
    if a.kind == "percent":
        text = f"{span}%{plus}"
    elif a.kind == "bps":
        text = f"{span} bps{plus}"
    elif a.kind == "money":
        sign = _SIGN.get(a.currency or "", "")
        text = f"{sign}{span}{ {'crore': ' Cr', None: ''}.get(a.scale, f' {a.scale}')}{plus}{f' per {a.per}' if a.per else ''}"
        if (cr := a.crore) and a.scale != "crore":
            text += f" (₹{_n(cr[0])} Cr)" if a.low == a.high else f" (₹{_n(cr[0])}–{_n(cr[1])} Cr)"
    else:
        text = f"{span}{plus} {a.unit}"
    return ("about " if a.about else "") + text


# ── whose figure it is ───────────────────────────────────────────────────────
# "As a standalone for Waveoptix ... they should also grow at about 20-odd percent" stood in Krishna Defence's own list as its revenue growth.
_RELATION = {"associate company": r"associate(?: compan(?:y|ies))?s?", "joint venture": r"joint ventures?|JVs?", "subsidiary": r"(?:wholly[- ]owned )?(?:subsidiar(?:y|ies)|step-down subsidiar(?:y|ies))"}
_ANY_RELATION = re.compile("|".join(rf"\b(?:{v})\b" for v in _RELATION.values()) + r"|\bstand ?-?alone (?:basis )?(?:for|of)\b", re.I)
_NAMED = [re.compile(r"\b[Ss]tand ?-?alone(?: basis)?,? (?:for|of) (?P<n>[A-Z][\w&]+(?: [A-Z][\w&]+){0,2})"),
          re.compile(r"\b(?:subsidiary|associate(?: company)?|joint venture|JV)(?: company)?,? (?P<n>[A-Z][\w&]{3,}(?: [A-Z][\w&]+){0,2})"),
          re.compile(r"\b(?P<n>[A-Z][\w&]{3,}(?: [A-Z][\w&]+){0,2}),? (?:is|are|which is|being) (?:an?|our|the) (?:\w+ )?(?:subsidiary|associate|joint venture|JV)\b")]
_FORMS = {"private", "pvt", "limited", "ltd", "llp", "inc", "llc", "company", "corporation", "india", "services", "solutions", "solution", "international", "global", "the", "trust", "foundation"}
_NOT_NAMES = {"we", "they", "this", "that", "these", "our", "india", "indian", "government", "yes", "also", "with", "from", "and", "ministry", "navy"}
_THEIRS = re.compile(r"\b(?:they|their|them|it|its|that company)\b", re.I)
_OURS = re.compile(r"\b(?:we|our|us|consolidated|group|parent|on a (?:whole|company) level|overall|total)\b", re.I)


def _keys(name: str, own: set[str]) -> list[str]:
    """How people say a registered name: its first two words, or the first alone when it is a word of its own."""
    words = [w for w in re.findall(r"[A-Za-z&]+", re.sub(r"\(.*?\)", "", name)) if w]
    front = [w for w in words if w.lower() not in _FORMS]
    if not front:
        return []
    keys = [" ".join(words[:2])] if len(words) > 1 and words[1].lower() not in _FORMS and not {w.lower() for w in words[:2]} <= own else []
    if front[0].lower() not in own and len(front[0]) >= 5:
        keys.append(front[0])
    return keys


def whose(statement: str, figures: list[float], company: str = "", group: dict[str, str] | None = None) -> dict | None:
    """{"name", "relation", "basis"} when the figure is said of another company of the group, else None. `group`: {registered name: "Associate" |
    "Subsidiary" | "Joint Venture"} from its annual report. A name of one word counts only where the statement itself says what the company is."""
    from app.fundamental.interpretation.guidance_sense import _sentences, said_with

    text = re.sub(r"\s+", " ", statement or "").strip()
    if not figures or not text:
        return None
    own = {w.lower() for w in re.findall(r"[A-Za-z]+", company or "")}
    related = bool(_ANY_RELATION.search(text))
    names: dict[str, tuple[str, str | None]] = {}
    for full, kind in (group or {}).items():
        if own and {w.lower() for w in re.findall(r"[A-Za-z]+", full)} - _FORMS <= own:
            continue
        for key in _keys(full, own):
            if " " in key or related:
                names.setdefault(key, (key if " " in key else key, kind))
    for rx in _NAMED:
        for m in rx.finditer(text):
            words = m["n"].split()
            if words[0].lower() not in _NOT_NAMES and not {w.lower() for w in words} <= own | _FORMS:
                names.setdefault(m["n"], (m["n"], None))
    if not names:
        return None
    rows = _sentences(text)
    carried = said_with(text, figures)
    for i, row in enumerate(rows):
        if row not in carried:
            continue
        for key, (name, kind) in names.items():
            here = re.search(rf"\b{re.escape(key)}\b", row, re.I)
            back = not here and i > 0 and re.search(rf"\b{re.escape(key)}\b", rows[i - 1], re.I) and _THEIRS.search(row) and not _OURS.search(row)
            if not here and not back:
                continue
            if here and re.search(r"\b(?:including|along with|together with|excluding|without|with)\s+(?:the )?$", row[:here.start()], re.I):
                continue        # "including Exotech, we should grow at 25%" is the company's own figure
            if here and _OURS.search(row[here.end():]) and not re.search(r"\bstand ?-?alone\b", row, re.I):
                continue
            relation = next((k for k, v in _RELATION.items() if re.search(rf"\b(?:{v})\b", text, re.I)), None) or {"associate": "associate company", "joint venture": "joint venture", "subsidiary": "subsidiary"}.get((kind or "").lower())
            basis = "standalone" if re.search(r"\bstand ?-?alone\b", row, re.I) else None
            return {"name": name, "relation": relation, "basis": basis}
    return None


def whose_said(entity: dict | None) -> str | None:
    """"for Waveoptix, an associate company, on its own (standalone); not a figure of the company or the group"."""
    if not entity:
        return None
    kind = entity.get("relation")
    a = {"associate company": ", an associate company", "joint venture": ", a joint venture", "subsidiary": ", a subsidiary"}.get(kind or "", "")
    return f"for {entity['name']}{a}{', on its own (standalone)' if entity.get('basis') == 'standalone' else ''}; not a figure for the company or the group"
