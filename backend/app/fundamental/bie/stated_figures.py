"""Figures a company prints about its own sales and its possible debts, which no data file carries: the share of sales made
abroad, how much its biggest customers buy, its spares and service sales, and the contingent liabilities in the notes to its
accounts. Read by wording and position in the text, with no language model, and stored word for word with the page
(`stated_figure` facts). Shown to the reader; no score uses them.

The rule is the same as in `kpis.py`: a figure is taken only where its own words say what it is. A chart whose legend cannot be
tied to its numbers, a target ("targeting 15% of revenue from exports") or a segment's share yields nothing.
"""
from __future__ import annotations

import re
from datetime import date

_PCT = r"(?P<v>\d{1,3}(?:\.\d{1,2})?)\s*%"
_ABOUT = r"(?:about|around|approximately|approx\.?|nearly|~|c\.)?\s*"       # "more than 10%" is a line in a rule, not a figure
_ABROAD = r"(?:exports?(?:\s+(?:sales|revenues?|business|contribution))?|(?:overseas|international)\s+(?:sales|revenues?|markets|operations|business)|revenues?\s+from\s+(?:exports|(?:international|overseas)\s+(?:operations|markets)))"
_MAKES = r"(?:contribut\w+|constitut\w+|account(?:s|ed|ing)?\s+for|form(?:s|ed)|represent(?:s|ed)|stood\s+at|was|were|is|are|’\s*contribution\s+was)"
_WHOLE = r"(?:the\s+|its\s+|our\s+|overall\s+|total\s+|consolidated\s+|standalone\s+|quarterly\s+|annual\s+|net\s+|entity[’']s\s+|company[’']s\s+)*"
_SALES = r"(?:revenues?(?:\s+from\s+operations)?|sales|turnover)"
_FORWARD = re.compile(r"\b(?:target\w*|aim\w*|expect\w*|will|would|guid\w+|aspir\w+|plan\w*|vision|next\s+(?:two|three|few|\d)|by\s+(?:FY|20)\s?\d\d|goal)\b", re.I)
_A_PART = re.compile(r"\bsegment|\bdivision|\bvertical|\bsubsidiar|customer\s+revenues", re.I)
_EARLIER = re.compile(r"(?:from|versus|vs\.?|against|compared\s+(?:to|with))\s*~?\s*$", re.I)
_YEAR = r"\(?\s*(?P<when>FY\s?'?\d{2,4}(?:-\d{2})?|(?:Q[1-4]|H[12]|9M)\s?(?:of\s+)?FY\s?'?\d{2,4})\s*\)?"

_EXPORT_SHARE = (
    re.compile(rf"\b{_ABROAD}(?:’|')?\s+(?:[^.\n%\d]{{0,25}}\s)?{_MAKES}\s+(?:to\s+|at\s+)?{_ABOUT}{_PCT}\s+(?:of|to)\s+{_WHOLE}{_SALES}", re.I),
    re.compile(rf"{_PCT}\s+of\s+{_WHOLE}{_SALES}\s+(?:is|was|came|comes|coming|derived)?\s*(?:from|by|through)\s+{_ABROAD}", re.I),
    re.compile(rf"\bdomestic\s+(?:markets?|sales|business)[^.%]{{0,40}}\d[\d.]*\s*%\s+of\s+{_WHOLE}{_SALES},?\s+(?:and|while)\s+{_ABROAD}\s+(?:[^.\n%\d]{{0,20}}\s)?{_MAKES}\s+{_ABOUT}{_PCT}", re.I),
    re.compile(rf"(?m)^[ \t]*{_ABOUT}{_PCT}[ \t]*\r?\n[ \t]*(?:exports?|overseas|international)\s+(?:revenues?|sales)(?:\s+(?:share|contribution))?[ \t]*(?:\r?\n?[ \t]*{_YEAR}|\r?\n|$)", re.I),
    re.compile(rf"(?m)^[ \t]*{_PCT}[ \t]*\r?\n[ \t]*exports?\s+contribution[ \t]*(?:\r?\n|$)", re.I),
)

_FEW = {"largest": "largest_customer", "biggest": "largest_customer", "top": "largest_customer", "top 1": "largest_customer", "top one": "largest_customer",
        "top 5": "top5_customers", "top five": "top5_customers", "five largest": "top5_customers",
        "top 10": "top10_customers", "top ten": "top10_customers", "ten largest": "top10_customers"}
_BUYER = r"(?:customers?|clients?)"
_WHO = r"(?P<who>top\s*(?:-\s*)?(?:5|five|10|ten)|(?:five|ten)\s+largest|largest)"
_CUSTOMER_SHARE = (
    re.compile(rf"\b{_WHO}\s+{_BUYER}\s+(?:together\s+|collectively\s+|individually\s+)?(?:contribut\w+|account(?:s|ed|ing)?\s+for|constitut\w+|represent(?:s|ed)|reduced\s+to|increased\s+to|stood\s+at)\s+(?:to\s+)?{_ABOUT}{_PCT}\s+(?:of|to)\s+(?P<of>[^.\n]{{0,25}}?{_SALES})", re.I),
    re.compile(rf"\brevenues?\s+contribution\s+from\s+(?:the\s+|our\s+)?{_WHO}\s+{_BUYER}\s+(?:reduced\s+to|increased\s+to|stood\s+at|was)\s+{_ABOUT}{_PCT}", re.I),
    re.compile(rf"\brevenues?\s+from\s+(?P<who>top(?:\s+(?:five|ten|5|10))?)\s+{_BUYER}\s+{_PCT}\s+(?P<before>\d[\d.]*)\s*%", re.I),
)
_NOBODY = re.compile(rf"(?:\bno\s+(?:single\s+|external\s+|individual\s+|other\s+)*{_BUYER}|\bthere\s+(?:is|are)\s+no\s+(?:single\s+|external\s+|individual\s+)*{_BUYER})\b[^.%]{{0,110}}?\b10\s*%[^.%]{{0,60}}?\b(?:revenues?|turnover|net\s+sales)\b[^.]{{0,90}}", re.I)
_LEGEND = re.compile(r"(?:Largest(?:\s+Customer)?\s+Top\s*5\s+Top\s*10|Top\s*10\s+Top\s*5\s+Largest(?:\s+Customer)?)", re.I)
_LABEL = r"(?:Q[1-4]|H[12]|9M)?\s?FY\s?'?\d{2,4}"

_AFTERMARKET = re.compile(rf"\b(?P<what>after[- ]?market|spares?\s+(?:and|&)\s+services?|services?\s+(?:and|&)\s+spares?|spares?)\s+(?:sales|revenues?|business)\b[^.\n₹%]{{0,30}}?(?:[^.\n₹]{{0,45}}?\b(?:to|at|was|of)\s+)(?:₹|Rs\.?|INR)\s*(?P<v>\d[\d,]*(?:\.\d+)?)\s*(?P<scale>crores?|cr\b|mn\b|million|billion|bn\b)", re.I)
_CRORE = {"crore": 1.0, "crores": 1.0, "cr": 1.0, "mn": 0.1, "million": 0.1, "billion": 100.0, "bn": 100.0, "lakh": 0.01, "lakhs": 0.01, "lacs": 0.01, "lac": 0.01, "millions": 0.1}

_SAME_QUARTERS = re.compile(r"\bQ(?P<q>[1-4])\s?[-']?\s?FY\s?'?(?:20)?(?P<y>\d{2})\s+(?:Q(?P=q)\s?[-']?\s?FY\s?'?(?:20)?(?P<z>\d{2}))", re.I)
_MARGIN_ROW = re.compile(r"\b(?:Operating\s+)?EBITDA\s+margins?\s*[*#^]*\s*(?:\(?\s*(?:in\s+)?%\s*\)?)?\s*(?P<v>-?\d{1,2}(?:\.\d{1,2})?)\s*%?\s+(?P<before>-?\d{1,2}(?:\.\d{1,2})?)\s*%?\s+(?P<bps>[+(-–]?\s*\d{1,4})\)?\s*(?:bps|bp\b|basis)", re.I)

LABELS = {"ebitda_margin_quarter": "Operating (EBITDA) margin in the quarter","export_share": "Sales made abroad, as a share of all sales", "largest_customer": "Largest customer, share of sales", "top5_customers": "Five largest customers, share of sales",
          "top10_customers": "Ten largest customers, share of sales", "aftermarket_sales": "Spares and service sales"}


def _sentence(text: str, start: int, end: int) -> str:
    left = max(text.rfind(". ", 0, start), text.rfind("•", 0, start), text.rfind("✓", 0, start), text.rfind("\n\n", 0, start), start - 200) + 1
    stop = [x for x in (text.find(". ", end), text.find(".\n", end), text.find("•", end), text.find("✓", end)) if x != -1]
    return " ".join(text[max(left, 0):min(stop + [end + 160, len(text)])].split()).strip(" .•✓-–▪")


def _period(text: str, m: re.Match, title: str, filed: date | None, fy_end: date | None) -> tuple[str, str]:
    from app.fundamental.bie.kpis import period_of
    named = m.groupdict().get("when")
    if named:
        return ("year" if re.match(r"FY", named, re.I) else "quarter" if named[0] in "Qq" else "half year"), " ".join(named.split())
    if fy_end is not None:                              # an annual report speaks of its own year
        return "year", f"FY{fy_end.year}"
    kind, words = period_of(text, m.start(), m.end(), "stated_share", title, filed)
    if kind == "quarter" and filed is not None and not re.search(r"FY\s?'?\d{2}", words):      # "Q2", "during the quarter": the quarter this filing reports
        return kind, quarter_reported(filed)
    return kind, words


def quarter_reported(filed: date) -> str:
    """The quarter a results filing made on this day is about: November 2026 speaks of Q2 FY27."""
    ends = {1: (3, 0), 2: (3, 0), 3: (3, 0), 4: (4, 0), 5: (4, 0), 6: (4, 0), 7: (1, 1), 8: (1, 1), 9: (1, 1), 10: (2, 1), 11: (2, 1), 12: (2, 1)}
    q, ahead = ends[filed.month]
    return f"Q{q} FY{(filed.year + ahead) % 100:02d}"


def _refused(text: str, m: re.Match) -> bool:
    return bool(_FORWARD.search(text[max(0, m.start() - 70):m.end() + 45]) or _A_PART.search(text[max(0, m.start() - 15):m.end() + 40])
                or _EARLIER.search(text[max(0, m.start("v") - 25):m.start("v")]))


def customer_grid(text: str) -> list[dict]:
    """A chart of customer concentration, read from its text: three runs of percentages (one per bar group), the periods under
    them and a legend naming all three. Taken only when the runs nest in every period (largest below top five below top ten),
    which no wrong pairing of a chart passes."""
    out: list[dict] = []
    for legend in _LEGEND.finditer(text):
        head = text[max(0, legend.start() - 420):legend.start()]
        labels = re.search(rf"((?:{_LABEL}\s+){{1,7}}{_LABEL})\s*$", head)
        if not labels:
            continue
        periods = re.findall(_LABEL, labels.group(1))
        run = re.search(r"((?:\d{1,2}(?:\.\d+)?\s*%\s+)+)$", head[:labels.start()])
        numbers = [float(x) for x in re.findall(r"(\d{1,2}(?:\.\d+)?)\s*%", run.group(1))] if run else []
        n = len(periods)
        numbers = numbers[-3 * n:]
        if len(numbers) != 3 * n:
            continue
        rows = sorted((numbers[k * n:(k + 1) * n] for k in range(3)), key=sum)
        if not all(rows[0][k] < rows[1][k] < rows[2][k] for k in range(n)):
            continue
        for key, row in zip(("largest_customer", "top5_customers", "top10_customers"), rows):
            out.append({"key": key, "series": dict(zip((" ".join(p.split()) for p in periods), row)), "start": legend.start() - len(head) + run.start(), "quote": head[run.start():] + legend.group(0)})
    return out


def read_shares(pages: list[str], title: str = "", filed: date | None = None, fy_end: date | None = None) -> list[dict]:
    """[{key, value, unit, page (0-based), quote, sentence, period_kind, period, series}] for one document, the first good
    statement of each measure for each kind of period."""
    found: dict[tuple, dict] = {}

    def keep(key, value, unit, page, m, text, **more):
        kind, words = more.pop("period", None) or _period(text, m, title, filed, fy_end)
        figure = m.start("v") - m.start() if "v" in m.re.groupindex else 0
        loose = bool(re.search(r"(?:\babout|\baround|approx\w*\.?|nearly|~|\bc\.)[^\d%]{0,14}$", m.group(0)[:figure], re.I))
        had = found.get((key, kind))
        if had is not None and not (had["about"] and not loose and abs(had["value"] - value) <= 1.5):
            return                                      # the first statement stands, unless it was "about 4%" and this one says 3.6%
        found[(key, kind)] = ({"key": key, "about": loose, "value": value, "unit": unit, "page": page, "quote": m.group(0).strip(), "sentence": _sentence(text, m.start(), m.end()),
                                       "period_kind": kind, "period": words, **more})

    for page, text in enumerate(pages):
        for pattern in _EXPORT_SHARE:
            for m in pattern.finditer(text):
                value = float(m.group("v"))
                if 0 < value <= 100 and not _refused(text, m):
                    keep("export_share", value, "%", page, m, text)
        for item in customer_grid(text):
            last = list(item["series"])[-1]
            m = re.compile(re.escape(item["quote"])).search(text)
            years = [p for p in item["series"] if re.match(r"FY", p, re.I)]
            for label in dict.fromkeys([*(years[-1:]), last]):
                kind = "year" if re.match(r"FY", label, re.I) else "quarter" if label[0] in "Qq" else "half year"
                keep(item["key"], item["series"][label], "%", page, m, text, period=(kind, label), series=item["series"])
        for pattern in _CUSTOMER_SHARE:
            for m in pattern.finditer(text):
                who = re.sub(r"[\s-]+", " ", m.group("who").lower())
                key, value = _FEW.get(who), float(m.group("v"))
                if key and 0 < value <= 100 and not _refused(text, m):
                    keep(key, value, "%", page, m, text)
        for m in _MARGIN_ROW.finditer(text):
            # the row "EBITDA margin 19.4% 20.7% -128 bps" under "Q2 FY27 Q2 FY26 YoY": its own change proves which two numbers were read
            heads = [h for h in _SAME_QUARTERS.finditer(text[max(0, m.start() - 900):m.start()]) if int(h.group("y")) == int(h.group("z")) + 1
                     and not re.search(r"(?<!Q\d)(?<!Q\d )(?<!Q\d-)FY\s?'?\d{2,4}\s", text[max(0, m.start() - 900 + h.start() - 50):m.start() - 900 + h.start()] if m.start() >= 900 else text[max(0, h.start() - 50):h.start()], re.I)]
            now, before, moved = float(m.group("v")), float(m.group("before")), float(re.sub(r"\D", "", m.group("bps")))
            if heads and abs(abs(now - before) * 100 - moved) <= 12:
                h = heads[-1]
                keep("ebitda_margin_quarter", now, "%", page, m, text, period=("quarter", f"Q{h.group('q')} FY{h.group('y')}"), year_before=before)
        for m in _AFTERMARKET.finditer(text):
            if _FORWARD.search(text[max(0, m.start() - 60):m.end() + 30]) or re.search(r"\bdown\s+by|increase\s+by|inventor|\bbetween\b", m.group(0), re.I):
                continue
            keep("aftermarket_sales", round(float(m.group("v").replace(",", "")) * _CRORE[m.group("scale").lower()], 1), "INR crore", page, m, text, what=" ".join(m.group("what").split()).lower())
    # one document's shares must nest: a top five above the top ten is a misreading, and none of them is kept
    for kind in {k for _, k in found}:
        chain = [found.get((k, kind)) for k in ("largest_customer", "top5_customers", "top10_customers")]
        values = [x["value"] for x in chain if x]
        if values != sorted(values):
            for k in ("largest_customer", "top5_customers", "top10_customers"):
                found.pop((k, kind), None)
    return list(found.values())


def no_large_customer(pages: list[str]) -> dict | None:
    """The accounts' own statement that no customer is 10% of sales. The consolidated notes come after the standalone ones, so the last is taken."""
    hit = None
    for page, text in enumerate(pages):
        flat = re.sub(r"[ \t]*\r?\n[ \t]*", " ", text)
        for m in _NOBODY.finditer(flat):
            if not re.search(r"receivable|\bother\s+customer", m.group(0), re.I):
                hit = {"page": page, "quote": " ".join(m.group(0).split())[:300]}
    return hit


# ── contingent liabilities, from the notes to the accounts ──────────────────────────────────────────────────────────────────
_HEAD = re.compile(r"(?im)^[ \t]*(?:note\s*)?(?:no\.?\s*)?(?:\d{1,2}(?:\.\d{1,2})?|[a-z]\)|\([a-z]\))?[ \t.:)]*(?:disclosure\s+of\s+)?contingent\s+liabilit(?:y|ies)\b[^\n.]{0,110}$")
_ROW = re.compile(r"^(?P<label>[(\[A-Za-z*“\"'][^\n]*?[A-Za-z)\]*^’\"”#@:.])\s+(?:₹|`|Rs\.?)?\s*(?P<now>\(?\d+(?:,\d{2,3})*(?:\.\d+)?\)?|-|–|—|Nil)\s+(?:₹|`|Rs\.?)?\s*(?P<then>\(?\d+(?:,\d{2,3})*(?:\.\d+)?\)?|-|–|—|Nil)\s*$", re.I)
_UNIT = re.compile(r"(?:₹|`|Rs\.?|INR|\bH\b|amounts?|figures?|rupees)[^\n]{0,40}?\bin?\s*(?:Indian\s+)?(?:rupees\s+)?(?:₹|`|Rs\.?|INR)?\s*(?P<u>crores?|millions?|lakhs?|lacs?|billions?|\bcr\b|\bmn\b)", re.I)
_END = re.compile(r"(?i)^\s*(?:(?:note\s*)?\d{1,2}(?:\.\d{1,2})?[ \t.:)]+(?!January|February|March|April|May|June|July|August|September|October|November|December)[A-Z][a-z]|segment\s+report|(?:capital\s+(?:and\s+other\s+)?)?commitments?\b|estimated\s+amounts?\s+of\s+contracts|related\s+party)")
_POSSIBLE = re.compile(r"not\s+acknowledged|\bgst\b|income[- ]tax|excise|service\s+tax|sales\s+tax|\bvat\b|customs?|guarantee|claims?|dispute|demand|litigation|letters?\s+of\s+credit|bills?\s+discount|bond|entry\s+tax|"
                       r"provident|cenvat|indirect\s+tax|direct\s+tax|stamp|royalt|electricity|labour|legal|tax\s+matters", re.I)
_NOT_A_ROW = re.compile(r"\b(?:as\s+at|year\s+ended|particulars|page|annual\s+report|march|expenses?|paid|payments?|fees|earlier\s+years|deduction|receivable|recovered|refund)\b|%", re.I)
_GUARANTEE = re.compile(r"(?i)corporate\s+guarantees?\s+(?:aggregating\s+(?:to|of)?|of|amounting\s+to|for)\s*(?:₹|`|Rs\.?|INR)\s*(?P<now>\d[\d,]*(?:\.\d+)?)\s*(?P<u>crores?|millions?|lakhs?|lacs?|mn\b|cr\b)?[^.]{0,30}?\(\s*(?:as\s+at\s+)?(?:31(?:st)?\s+March,?\s+\d{4}|previous\s+year)\s*[:–-]?\s*(?:₹|`|Rs\.?|INR)?\s*(?P<then>\d[\d,]*(?:\.\d+)?)")


def _amount(cell: str) -> float | None:
    cell = cell.strip()
    if cell in "-–—" or cell.lower() == "nil":
        return 0.0
    return float(cell.strip("()").replace(",", ""))


def contingent_liabilities(pages: list[str]) -> dict | None:
    """{page, unit, rows: [{label, now, before}] in ₹ crore, heading, consolidated} from the note on contingent liabilities, or None.
    The group's note is the one after the consolidated accounts begin; without one, the only note there is."""
    notes = []
    group_from = next((i for i, t in enumerate(pages) if i > len(pages) * 0.3 and re.search(r"consolidated\s+(?:balance\s+sheet|statement\s+of\s+(?:assets|profit))", t, re.I)
                       and re.search(r"\bas\s+at\b|for\s+the\s+year", t, re.I) and re.search(r"total\s+(?:equity|assets|income|expenses)", t, re.I)), None)
    for page, text in enumerate(pages):
        for head in _HEAD.finditer(text):
            body = text[head.end():] + ("\n" + pages[page + 1][:2500] if page + 1 < len(pages) else "")
            unit = _UNIT.search(text[:head.end() + 700]) or _UNIT.search(text) or next((u for q in (page - 1, page + 1, page - 2) if 0 <= q < len(pages) and (u := _UNIT.search(pages[q]))), None)
            if unit is None:
                continue
            factor, rows = _CRORE.get(unit.group("u").lower(), 100.0 if unit.group("u").lower().startswith("billion") else 1.0), []
            for n, line in enumerate(body.split("\n")[:75]):
                line = line.strip()
                if not rows and n > 30:
                    break
                if rows and _END.match(line):
                    break
                m = _ROW.match(line)
                if not m or _NOT_A_ROW.search(m.group("label")) or not _POSSIBLE.search(m.group("label")) or len(m.group("label")) > 170 or m.group("label").count(")") > m.group("label").count("("):
                    continue
                now, then = _amount(m.group("now")), _amount(m.group("then"))
                label = re.sub(r"^(?:\(?[a-z0-9]{1,3}[).]\s*)+|[\^*#@:]+$|\((?:refer|see)(?:[^()]|\([^()]*\))*\)", "", m.group("label"), flags=re.I).strip(" -–:^*")
                if now or then:
                    rows.append({"label": label[:120], "now": round(now * factor, 2), "before": round(then * factor, 2), "quote": line[:260], "page": page if line in text else page + 1})
            given = _GUARANTEE.search(re.sub(r"\s+", " ", body[:6000])) if rows else None
            if given:
                each = _CRORE.get((given.group("u") or unit.group("u")).lower(), factor)
                words = given.group(0)
                rows.append({"label": "Corporate guarantees given for group companies", "now": round(_amount(given.group("now")) * each, 2), "before": round(_amount(given.group("then")) * each, 2),
                             "quote": words[:260], "page": page if words in re.sub(r"\s+", " ", text) else page + 1})
            if rows:
                notes.append({"page": page, "unit": unit.group("u").lower(), "rows": rows[:8], "heading": " ".join(head.group(0).split())[:160],
                              "consolidated": group_from is not None and page >= group_from})
    if not notes:
        return None
    whole = [n for n in notes if n["consolidated"]] or notes
    return max(whole, key=lambda n: len(n["rows"]))


# ── companies in the group, from the auditor's list ─────────────────────────────────────────────────────────────────────────
_LIST = re.compile(r"(?i)\blist\s+of\s+(?:the\s+)?(?:companies|entities|subsidiaries)\s+(?:included|consolidated)?[^\n]{0,80}consolidated")
_MEMBER = re.compile(r"(?m)^\s*(?:\(?[ivxl\d]{1,4}[).]?\s+)(?P<name>[A-Z][^\n]{2,110}?)\s+(?P<rel>(?:Wholly[- ]owned\s+|Step[- ]down\s+|Direct\s+|Indirect\s+)*(?:Subsidiary|Associate|Joint\s+[Vv]enture)(?:\s+Company)?)\s*$", re.I)


def auditors_list(pages: list[str]) -> list[dict]:
    """[{name, relationship, page}] of the companies the auditor lists in its report on the consolidated accounts."""
    best: list[dict] = []
    for page, text in enumerate(pages):
        head = _LIST.search(text)
        if not head:
            continue
        rows = [{"name": " ".join(m.group("name").split()).strip(" *#^"), "relationship": re.sub(r"\s+Company$", "", " ".join(m.group("rel").split()), flags=re.I).title(), "page": page,
                 "quote": " ".join(m.group(0).split())} for m in _MEMBER.finditer(text, head.end())]
        rows = [r for r in rows if not re.fullmatch(r"(?:name|holding|the)\b.*", r["name"], re.I)]
        if len(rows) > len(best):
            best = rows
    return best


# ── storing and reading back ────────────────────────────────────────────────────────────────────────────────────────────────
def record_shares(db, *, company_id: str, document, pages: list[str], title: str, filed: date | None, filing_kind: str, fy_end: date | None = None) -> int:
    """Store what `read_shares` finds in one document, each with its page and the words it stands in."""
    from app.fundamental.bie.evidence import record_fact

    hits = read_shares(pages, title, filed, fy_end)
    for h in hits:
        alone = fy_end is not None and h["key"] == "export_share" and re.search(r"turnover\s+of\s+the\s+(?:entity|company)|total\s+standalone|entity[’']s\s+total\s+turnover", h["quote"] + " " + h["sentence"], re.I)
        record_fact(db, scope="COMPANY", company_id=company_id, fact_type="stated_figure", key=h["key"], dimension=f"{h['period_kind']} {h['period']}"[:300], period_type="INSTANT",
                    period_end=filed or fy_end, value_num=h["value"], unit=h["unit"],
                    attributes={"label": LABELS[h["key"]], "filing_kind": filing_kind, "filing_title": title, "period_kind": h["period_kind"], "period": h["period"], "about": h["about"],
                                "sentence": h["sentence"][:400], "series": h.get("series"), "year_before": h.get("year_before"), "company_alone": bool(alone), "read_by": "pattern"},
                    nature="COMPANY_CLAIM", document=document, locator_type="PAGE", page=h["page"] + 1, quote=h["quote"], extraction_method="PDF_TEXT", source_tier=1, confidence="MEDIUM", replace=False)
    return len(hits)


def record_notes(db, *, company_id: str, document, pages: list[str], fy_end: date | None) -> dict:
    """The annual report's contingent liabilities, its statement on large customers and the auditor's list of group companies."""
    from app.fundamental.bie.evidence import record_fact

    out = {"contingent_rows": 0, "auditors_list": 0}
    common = dict(scope="COMPANY", company_id=company_id, period_type="FY" if fy_end else "NA", period_end=fy_end, document=document, locator_type="PAGE",
                  extraction_method="PDF_TEXT", source_tier=1, confidence="MEDIUM", replace=False)
    note = contingent_liabilities(pages)
    for row in (note or {}).get("rows", []):
        record_fact(db, fact_type="stated_figure", key="contingent_liability", dimension=row["label"][:300], value_num=row["now"], unit="INR crore", nature="REPORTED", page=row["page"] + 1, quote=row["quote"],
                    attributes={"before": row["before"], "heading": note["heading"], "group_accounts": note["consolidated"], "printed_in": note["unit"]}, **common)
        out["contingent_rows"] += 1
    nobody = no_large_customer(pages)
    if nobody:
        record_fact(db, fact_type="stated_figure", key="no_large_customer", value_text=nobody["quote"], nature="REPORTED", page=nobody["page"] + 1, quote=nobody["quote"], **common)
    members = auditors_list(pages)
    if members:
        record_fact(db, fact_type="group_structure", key="auditors_list", value_text=f"{len(members)} companies in the auditor's list", nature="REPORTED", page=members[0]["page"] + 1, quote=members[0]["quote"],
                    attributes={"members": [{"name": m["name"], "relationship": m["relationship"], "quote": m["quote"], "page": m["page"] + 1} for m in members]}, **common)
        out["auditors_list"] = len(members)
    return out


def same_company(name: str) -> str:
    """A company's name without its legal ending and punctuation, so 'Leesona Corp.' and 'Leesona Corp' are one."""
    words = re.sub(r"\(.*?\)|,\s*(?:usa|u\.s\.a\.?|uk|uae|brazil|italy|singapore|india|germany|china|[a-z ]{3,20})\s*$", " ", name.lower())
    words = re.sub(r"\b(?:private|pvt|limited|ltd|ltda|llc|inc|incorporated|corp|corporation|company|co|plc|gmbh|fze|fzc|s\.?r\.?l|b\.?v|the)\b\.?", " ", words)
    return re.sub(r"[^a-z0-9]", "", words)


def _listed_already(name: str, have: set[str]) -> bool:
    """The same company under a slightly different spelling: one report prints 'LDB Importacao E Exportacao' and 'Exporatacao'."""
    from difflib import SequenceMatcher

    core = same_company(name)
    return core in have or any(SequenceMatcher(None, core, h).ratio() >= 0.93 for h in have if len(h) > 8 and len(core) > 8)


def complete_entities(db, company_id: str) -> dict:
    """Add the group companies the auditor lists that the subsidiary statement's reader missed. Their holdings stay blank."""
    from app.fundamental.bie.evidence import record_fact
    from app.infrastructure.database.models import BieFact, Document

    listing = db.query(BieFact).filter(BieFact.company_id == company_id, BieFact.key == "auditors_list").order_by(BieFact.period_end.desc()).first()
    if listing is None:
        return {"skipped": "no auditor's list read"}
    have = {same_company(f.dimension) for f in db.query(BieFact).filter(BieFact.company_id == company_id, BieFact.fact_type == "group_entity")}
    document, added = db.get(Document, listing.document_id), []
    for m in (listing.attributes or {}).get("members", []):
        if _listed_already(m["name"], have):
            continue
        record_fact(db, scope="COMPANY", company_id=company_id, fact_type="group_entity", key="relationship", dimension=m["name"][:300], value_text=m["relationship"], attributes={"shares_held_ratio": None},
                    period_type=listing.period_type, period_end=listing.period_end, nature="REPORTED", document=document, locator_type="PAGE", page=m["page"], quote=m["quote"], extraction_method="PDF_TEXT",
                    source_tier=1, confidence="MEDIUM", replace=False)
        have.add(same_company(m["name"]))
        added.append(m["name"])
    return {"added": added}


_RANK = {"press release": 0, "presentation": 0, "results filing": 1, "annual report": 1, "transcript": 2}      # a call rounds and misspeaks: it comes last


def for_company(db, company_id: str) -> list:
    """The stored facts, best first: written documents before calls, then the newest."""
    from app.infrastructure.database.models import BieFact

    facts = db.query(BieFact).filter(BieFact.company_id == company_id, BieFact.fact_type == "stated_figure").all()
    return sorted(facts, key=lambda f: (_RANK.get((f.attributes or {}).get("filing_kind"), 1), -(f.period_end.toordinal() if f.period_end else 0)))


def _place(fact) -> str:
    a = fact.attributes or {}
    kind = a.get("filing_kind")
    named = {"presentation": "investor presentation", "press release": "press release", "transcript": "earnings call", "annual report": "annual report", "results filing": "results filing"}.get(kind, "annual report")
    return f"{named}{f' of {fact.period_end:%-d %b %Y}' if kind and kind != 'annual report' and fact.period_end else ''}, page {fact.page}"


def _rank_of_period(words: str) -> tuple[int, int]:
    """(financial year, how far into it): H1FY27 comes after FY26."""
    m = re.search(r"(?:(Q[1-4]|H[12]|9M)\s*)?(?:FY|fiscal)\s?'?(\d{2,4})", words or "", re.I)
    if not m:
        return 0, 0
    return int(m.group(2)) % 100, {"Q1": 1, "H1": 2, "Q2": 2, "Q3": 3, "9M": 3, "Q4": 4, "H2": 4}.get((m.group(1) or "").upper(), 5)


def contingent_total(db, company_id: str) -> tuple[float, str | None] | None:
    """(₹ Cr of the newest annual report's contingent liabilities, its date), or None when the note has not been read."""
    note = ((summary(db, company_id) or {}).get("contingent")) or None
    return (round(sum(r["now"] for r in note["rows"]), 2), note["as_of"]) if note else None


def summary(db, company_id: str, computed_margin: float | None = None) -> dict | None:
    """What the report prints: {"rows": [{key, label, unit, year: {...}, latest: {...}}], "no_large_customer", "contingent"}. For each
    measure the last full year and, where a newer part-year figure exists, that one beside it. A quarter's margin is shown only when it
    agrees with the margin worked out from the company's own accounts, so a segment's margin is never taken for the company's."""
    facts = for_company(db, company_id)
    if not facts:
        return None
    rows = []
    for key in ("export_share", "largest_customer", "top5_customers", "top10_customers", "aftermarket_sales", "ebitda_margin_quarter"):
        mine = [f for f in facts if f.key == key]
        if key == "ebitda_margin_quarter":
            mine = [f for f in mine if computed_margin is None or abs(float(f.value_num) - computed_margin) <= 1.5]
        said: dict[str, dict] = {}
        for f in mine:
            a = f.attributes or {}
            kind = "year" if a.get("period_kind") == "year" else "latest"
            this = {"value": float(f.value_num), "period": a.get("period"), "about": bool(a.get("about")), "source": _place(f), "words": a.get("sentence"), "series": a.get("series"),
                    "year_before": a.get("year_before"), "company_alone": bool(a.get("company_alone")), "written": _RANK.get(a.get("filing_kind"), 1) < 2}
            had = said.get(kind)
            if had is None or _rank_of_period(this["period"]) > _rank_of_period(had["period"]) and (this["written"] or not had["written"] or _rank_of_period(this["period"])[0] >= _rank_of_period(had["period"])[0]):
                said[kind] = this
        if "year" in said and "latest" in said and _rank_of_period(said["latest"]["period"]) <= _rank_of_period(said["year"]["period"]):
            said.pop("latest")                      # a quarter inside the year already shown says nothing newer
        if said:
            rows.append({"key": key, "label": LABELS[key], "unit": mine[0].unit, "year": said.get("year"), "latest": said.get("latest")})
    nobody = next((f for f in facts if f.key == "no_large_customer"), None)
    note = [f for f in facts if f.key == "contingent_liability"]
    newest = max((f.period_end for f in note if f.period_end), default=None)
    note = [f for f in note if f.period_end == newest]
    note = list({f.dimension.lower(): f for f in note}.values())
    contingent = None if not note else {
        "as_of": newest.isoformat() if newest else None, "group_accounts": bool((note[0].attributes or {}).get("group_accounts")), "page": min(f.page for f in note),
        "rows": [{"label": f.dimension, "now": float(f.value_num), "before": (f.attributes or {}).get("before")} for f in sorted(note, key=lambda f: -float(f.value_num))]}
    return {"rows": rows, "no_large_customer": {"words": nobody.value_text, "source": _place(nobody)} if nobody else None, "contingent": contingent}
