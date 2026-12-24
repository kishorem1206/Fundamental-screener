"""The 13 checks a model's wording must pass before it is shown (docs/ai-insights/LLM_INPUT_OUTPUT_CONTRACT.md, section 6).
One failure rejects the whole answer. Pure: it reads the request and the answer and calls nothing."""
from __future__ import annotations

import re

from .wording import SECTIONS

BLANK = re.compile(r"\{([^{}]+)\}")
UP = frozenset("rose rise rises risen rising increased grew gained higher climbed".split())
DOWN = frozenset("fell fall falls fallen falling decreased dropped lost lower declined shrank".split())
BANNED = frozenset("buy sell target targets support supports resistance bullish bearish will should expect expected expects likely signal signals guaranteed".split())
JOINS = ("while", "but", "at the same time", "whereas", "although", "however")
CAUSES = ("because", "due to", "led to", "caused", "as a result", "driven by", "thanks to", "owing to")
UNSURE = {"INCONCLUSIVE": "no clear reading", "TOO_FEW": "too few"}
MOST_WORDS, MOST_SENTENCES = 25, 12


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", BLANK.sub(" ", text).lower())


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"\b{phrase}\b", BLANK.sub(" ", text).lower()) is not None


def _after(text: str, phrase: str) -> set[str]:
    """The words that follow a phrase: what is given as the cause."""
    return set(_words(re.split(rf"\b{phrase}\b", text.lower(), maxsplit=1)[1])) if _has(text, phrase) else set()


def _ways(text: str) -> dict[str, int]:
    """blank -> the direction word that stands before it in the same clause: 1 up, -1 down."""
    out = {}
    for clause in re.split(r",|;|\bwhile\b|\bbut\b|\band\b", text.lower()):
        way = 0
        for token in re.findall(r"\{[^{}]+\}|[a-z]+", clause):
            if token.startswith("{"):
                if way:
                    out[token] = way
            else:
                way = 1 if token in UP else -1 if token in DOWN else way
    return out


def failed(answer: object, request: dict) -> tuple[int, str] | None:
    """The first check that fails, as its number and a reason, or None when the wording may be shown."""
    # 1 the shape
    if not isinstance(answer, dict) or set(answer) != set(SECTIONS) or not all(isinstance(v, list) for v in answer.values()):
        return 1, "a section is missing or added"
    lines = [line for name in SECTIONS for line in answer[name]]
    if not all(isinstance(x, dict) and set(x) == {"text", "cites"} and isinstance(x["text"], str) and isinstance(x["cites"], list) and all(isinstance(c, str) for c in x["cites"]) for x in lines):
        return 1, "a sentence is not a text with its cites"
    by_id = {f["id"]: f for f in request["findings"]}
    source = {i: f["say"] + " " + f.get("means", "") for i, f in by_id.items()}
    known = {b for text in source.values() for b in BLANK.findall(text)} | set(request["blanks"])
    linked = [set(link["of"]) for link in request["links"]]
    for x in lines:
        text, cites, blanks = x["text"], x["cites"], BLANK.findall(x["text"])
        if odd := [b for b in blanks if b not in known]:
            return 2, f"unknown blank {odd[0]}"
        if odd := [b for b in blanks if not b.startswith("ctx.") and b.split(".")[0] not in cites]:
            return 3, f"{odd[0]} belongs to a finding that is not cited"
        if re.search(r"\d", BLANK.sub("", text)) or "{" in BLANK.sub("", text):
            return 4, "a digit is typed outside a blank"
        if not cites or any(c not in by_id for c in cites):
            return 5, "a sentence cites nothing, or an unknown finding"
        cited = " ".join(source[c] for c in cites)
        said, meant = set(_words(text)), set(_words(cited))
        for way in (UP, DOWN):
            if said & way and not meant & way:
                return 6, f"“{sorted(said & way)[0]}” does not match the class"
        ways = _ways(cited.lower())
        if any(ways.get(b, way) != way for b, way in _ways(text).items()):
            return 6, "a figure is given the opposite direction"
        if re.search(rf"\b({'|'.join(sorted(UP | DOWN))})\b(\s+by)?\s+\{{[^{{}}]+_signed\}}", text.lower()):
            return 7, "a signed figure follows a direction word"
        if odd := sorted((said & BANNED) - meant):
            return 8, f"“{odd[0]}” is not allowed"
        if any(_has(text, j) and (len(set(cites)) > 1 or not _has(cited, j)) for j in JOINS) and not any(link <= set(cites) for link in linked):
            return 9, "two findings are joined without a link"
        if odd := [c for c in CAUSES if _has(text, c) and not _after(text, c) <= _after(cited, c)]:
            return 10, f"a cause is given: “{odd[0]}”"
        for c in cites:
            if (words := next((w for k, w in UNSURE.items() if k in by_id[c]["class"]), None)) and not _has(text, words):
                return 11, f"{c} must keep “{words}”"
    cited_all = {c for x in lines for c in x["cites"]}
    if left := [i for i, f in by_id.items() if f["weight"] == "high" and i not in cited_all]:
        return 12, f"{left[0]} is left out"
    if len(lines) > MOST_SENTENCES or any(len(x["text"].split()) > MOST_WORDS for x in lines):
        return 13, "too long"
    return None
