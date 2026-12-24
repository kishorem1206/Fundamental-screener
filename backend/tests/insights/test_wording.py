"""What a model would be sent, and the 13 checks its wording must pass. No model is called: phase A0a cannot call one."""
import copy
import re
from pathlib import Path

import pytest

import app.insights as package
from app.insights import registry, store, wording
from app.insights.check import failed
from tests.insights.test_rules import change, record


@pytest.fixture
def summary():
    return record(change({3: 5_000_000, 4: 2_000_000}, {8: -2_000_000}, other=("in the last 15 minutes", {s: [1_400_000.0] * 21 for s in ("CE", "PE")})))


@pytest.fixture
def request_(summary):
    return wording.request(summary)


def answer(request):
    """The app's own sentences handed back: the plainest wording there is."""
    out = {name: [] for name in wording.SECTIONS}
    out["observations"] = [{"text": f["say"], "cites": [f["id"]]} for f in request["findings"]]
    return out


def test_a_request_holds_no_figure_and_no_more_than_eight_findings(request_):
    text = re.sub(r"\{[^{}]*\}", "", " ".join(f["say"] + f.get("means", "") for f in request_["findings"]))
    assert not re.search(r"\d", text) and len(request_["findings"]) <= wording.MOST
    assert set(request_) == {"page", "blanks", "findings", "links", "sections"} and "NIFTY" not in str(request_)


def test_a_private_rule_or_page_never_enters_a_request(summary, monkeypatch):
    with pytest.raises(wording.Private):
        wording.request(summary | {"scope": "private"})
    rule = registry.RULES[summary["findings"][0]["rule"]]
    monkeypatch.setitem(registry.RULES, rule.id, __import__("dataclasses").replace(rule, private=True))
    with pytest.raises(wording.Private):
        wording.request(summary)


def test_nothing_in_the_package_can_reach_a_model():
    for path in Path(package.__file__).parent.rglob("*.py"):
        assert not re.search(r"^\s*(from|import) .*\b(groq|anthropic|openai|httpx|requests|llm|agents)\b", path.read_text(), re.M | re.I), path


def test_plain_wording_passes(request_):
    assert failed(answer(request_), request_) is None


def edit(request, find, text, cites=None):
    """The plain answer with one sentence replaced: that of the first finding whose class starts with `find`."""
    a, f = answer(request), next(f for f in request["findings"] if f["class"].startswith(find))
    line = next(x for x in a["observations"] if x["cites"] == [f["id"]])
    line["text"] = text.replace("ID", f["id"])
    if cites is not None:
        line["cites"] = cites
    return a


@pytest.mark.parametrize("number,find,text,cites", [
    (2, "ROSE", "CE open interest rose by {ID.nothing}.", None),
    (3, "ROSE", "CE open interest rose by {ID.net}.", ["F1"]),
    (4, "ROSE", "CE open interest rose by 5 lakh shares.", None),
    (5, "ROSE", "CE open interest rose.", []),
    (5, "ROSE", "CE open interest rose.", ["F99"]),
    (6, "ROSE", "CE open interest fell by {ID.net} shares.", None),
    (8, "ROSE", "CE open interest rose, a bullish sign.", None),
    (9, "ROSE", "CE open interest rose while other things stood still.", None),
    (10, "ROSE", "CE open interest rose because the market moved.", None),
    (13, "ROSE", "CE open interest rose " + "and so on " * 12, None),
])
def test_each_check_stops_its_fault(request_, number, find, text, cites):
    assert failed(edit(request_, find, text, cites), request_)[0] == number


def test_the_checks_that_need_a_case_of_their_own(request_):
    a = answer(request_)
    assert failed([], request_)[0] == 1 and failed(a | {"extra": []}, request_)[0] == 1 and failed(a | {"watch": ["text"]}, request_)[0] == 1
    high = next(f["id"] for f in request_["findings"] if f["weight"] == "high")
    left = copy.deepcopy(a)
    left["observations"] = [x for x in a["observations"] if x["cites"] != [high]]
    assert failed(left, request_)[0] == 12
    made = {"page": "p", "blanks": [], "links": [], "findings": [{"id": "F1", "class": "FELL", "weight": "low", "say": "It fell, {F1.x_signed}."}, {"id": "F2", "class": "TOO_FEW", "weight": "low", "say": "There are too few rows."}]}
    one = lambda text, cite: {**{n: [] for n in wording.SECTIONS}, "overview": [{"text": text, "cites": [cite]}]}  # noqa: E731
    assert failed(one("It fell by {F1.x_signed}.", "F1"), made)[0] == 7 and failed(one("It fell, {F1.x_signed}.", "F1"), made) is None
    assert failed(one("There are some rows.", "F2"), made)[0] == 11 and failed(one("There are too few rows.", "F2"), made) is None


def test_joined_findings_need_a_link(request_):
    link = next(x for x in request_["links"] if x["kind"] == "conflicts")
    a = answer(request_)
    closed = next(f["id"] for f in request_["findings"] if "were closed" in f["say"])
    a["watch"] = [{"text": "CE open interest fell in the short window, but PE positions were closed.", "cites": [link["of"][1], closed]}]
    assert failed(a, request_)[0] == 9  # the cited sentence has a "but" of its own, which does not cover another finding
    a["watch"] = []
    a["conflicts"] = [{"text": "One count rose over the day, but fell in the short window.", "cites": link["of"]}]
    assert failed(a, request_) is None


def test_saved_wording_follows_the_findings(summary, monkeypatch):
    held = {}
    monkeypatch.setattr(store, "cache_set_json", lambda k, v, ttl: held.__setitem__(k, v))
    monkeypatch.setattr(store, "cache_get_json", held.get)
    key = lambda s, prompt="p1": store.key(wording.request(s), s, prompt, "m")  # noqa: E731
    other = copy.deepcopy(summary)
    other["findings"][0]["values"] = {k: "1" for k in other["findings"][0]["values"]}
    assert key(summary) == key(other) and key(summary) != key(summary, "p2") and store.load(key(summary)) is None
    store.save(key(summary), {"overview": []})
    assert store.load(key(summary)) == {"overview": []}
