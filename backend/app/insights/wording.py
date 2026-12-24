"""What a model would be sent to reword a record: classes and sentences with blanks, never a figure (docs/ai-insights/
LLM_INPUT_OUTPUT_CONTRACT.md, section 3). Only the request is built here. Sending it is phase A0b, so no call is possible."""
from __future__ import annotations

import re

from . import render as say
from .contract import Finding
from .registry import RULES

MOST = 8  # findings in one request
SECTIONS = ("overview", "observations", "meaning", "conflicts", "watch")


class Private(ValueError):
    """The page or one of its rules is fixed text only, so nothing about it may be sent."""


def _chosen(findings: list[dict]) -> list[dict]:
    """The heaviest findings, then one from each part of the page in turn."""
    high = [f for f in findings if f["weight"] == "high"]
    parts: dict[str, list[dict]] = {}
    for f in findings:
        if f["weight"] == "medium":
            parts.setdefault(f["part"], []).append(f)
    turns = [f for i in range(max(map(len, parts.values()), default=0)) for p in parts.values() for f in p[i:i + 1]]
    kept = {f["id"] for f in (high + turns)[:MOST]}
    return [f for f in findings if f["id"] in kept]


def request(record: dict) -> dict:
    if record["scope"] != "public" or any(RULES[f["rule"]].private for f in record["findings"]):
        raise Private(record["page"])
    sent = []
    for f in _chosen(record["findings"]):
        rule = RULES[f["rule"]]
        made = Finding(f["rule"], f["class"], f["part"], f["weight"], f["grade"], f["values"], f["words"], id=f["id"])
        sent.append({"id": f["id"], "kind": "observation", "weight": f["weight"], "class": f["class"], "say": say.blanked(rule.say[f["class"]], made, record["ctx"])} | ({"means": rule.means} if rule.means else {}))
    ids = {f["id"] for f in sent}
    typed = [f["id"] for f in sent if re.search(r"\d", re.sub(r"\{[^{}]*\}", "", f["say"] + f.get("means", "")))]
    if typed:
        raise ValueError(f"a figure stands outside its blank in {typed}")
    return {"page": record["page"], "blanks": [f"ctx.{k}" for k in record["ctx"]], "findings": sent,
            "links": [link for link in record["links"] if set(link["of"]) <= ids], "sections": list(SECTIONS)}
