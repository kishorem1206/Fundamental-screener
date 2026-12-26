"""The report's commentary, put together from approved sentences (user, 26 Dec 2026).

The model is given the facts as numbered sentences and answers with their ids: which to show in each part, and at most one short reading of
its own per part, without a figure. Every sentence with a figure, a direction, a unit or a date is therefore the app's own, and the reading
is held to the facts it stands beside (llm/claims.py). Where the model does not answer, or its choice does not hold, the rules below choose:
a report is never without the statements its figures support.

`origin` says of each part who wrote it: RULE (the facts' sentences, chosen by rule), CHOSEN (the facts' sentences, chosen by the model) or MODEL
(the model's own sentence, let through). `readings` holds the model's own sentences beside the first two.

A commentary written before this, or by a model that answers in free text, goes through `hold`: each sentence is checked the same way, what
fails is taken out and a sentence from the facts stands in its place. Reasons and fact ids go to `_audit`, which is stored and never shown."""
from __future__ import annotations

import re

from app.llm import claims
from app.llm.ai_schema import _SENTENCE_END, LIST_FIELDS, TEXT_FIELDS, normalise
from app.reporting import facts as F
from app.reporting.facts import MEASURES, Fact

PROMPT_VERSION = "v3-facts"
VERSION = f"{claims.VERSION}/{F.VERSION}"

# part of the commentary -> the facts it may show, in the order the rules choose them
_PARTS: dict[str, tuple[str, ...]] = {
    "executive_summary": ("sales_growth.level", "sales.year", "roce.year", "roce.peers", "roe.peers", "multiples.peers", "pe_ratio.peers", "profit_growth.level", "net_profit.year"),
    "business_quality_assessment": ("ebitda_margin.year", "ebitda_margin.peers", "roce.year", "roce.peers", "pat_margin.year", "pat_margin.peers", "roe.peers", "roe.year", "roa.year"),
    "financial_health_summary": ("net_position.level", "interest_coverage.peers", "debt_to_equity.peers", "interest_coverage.level", "debt_to_equity.level", "roa.year", "roe.peers"),
    "cash_flow_assessment": ("cfo.year", "fcf.year", "fcf_to_pat.level", "cfo_conversion.level", "fcf_to_pat.peers"),
    "balance_sheet_assessment": ("borrowings.year", "current_ratio.year", "receivable_days.year", "inventory_days.year", "cash_cycle.year"),
    "growth_outlook": ("sales.year", "net_profit.year", "sales.quarter", "net_profit.quarter", "operating_profit.year", "sales_growth.level", "profit_growth.level"),
    "valuation_commentary": ("pe_ratio.peers", "ev_to_ebitda.peers", "pb_ratio.peers", "multiples.peers", "valuation.score"),
    "management_execution": (),     # the call's statements, in their own order
}
_SHOWN = {"executive_summary": 3, "business_quality_assessment": 4, "financial_health_summary": 3, "cash_flow_assessment": 3, "balance_sheet_assessment": 3, "growth_outlook": 4, "valuation_commentary": 5, "management_execution": 3}
_ALWAYS = {"valuation_commentary": ("pe_ratio.peers", "ev_to_ebitda.peers", "pb_ratio.peers", "multiples.peers", "valuation.score")}       # one picture: told whole or not at all
_ASK = {"executive_summary": "the most telling facts", "business_quality_assessment": "margins and returns", "financial_health_summary": "cash, debt and interest", "cash_flow_assessment": "cash", "balance_sheet_assessment": "borrowings and working capital",
        "growth_outlook": "sales and profit", "management_execution": "what management said"}
_LISTS = {"investment_thesis": 3, "bull_case": 3, "bear_case": 3, "key_risks": 3, "key_catalysts": 2, "monitoring_points": 4, "key_uncertainties": 3, "thesis_breakers": 3}
_WATCHED = ("ebitda_margin", "roce", "sales", "net_profit", "cfo", "borrowings", "receivable_days", "roa", "roe")


def _by_id(facts: list[Fact]) -> dict[str, Fact]:
    return {f.id: f for f in facts}


def allowed(part: str, facts: list[Fact]) -> list[str]:
    """The ids a part may show, those there are."""
    have = _by_id(facts)
    if part == "management_execution":
        return [f.id for f in facts if f.kind == "CALL"]
    if part in _PARTS:
        return [i for i in _PARTS[part] if i in have]
    good, bad = [f.id for f in facts if f.tone > 0 and f.kind != "RISK"], [f.id for f in facts if f.tone < 0]
    if part in ("bull_case", "key_catalysts"):
        return good
    if part == "bear_case":
        return [i for i in bad if have[i].kind != "RISK"] + [i for i in bad if have[i].kind == "RISK"]
    if part == "key_risks":
        return [i for i in bad if have[i].kind == "RISK"] + [i for i in bad if have[i].kind != "RISK"]
    if part == "investment_thesis":
        return [i for i in good + bad if have[i].kind != "RISK"]
    if part == "monitoring_points":
        return [f"{k}.year" for k in _WATCHED if f"{k}.year" in have]
    if part == "thesis_breakers":
        return [f"{k}.year" for k in _WATCHED if f"{k}.year" in have and have[f"{k}.year"].tone > 0]
    if part == "key_uncertainties":
        return [f.id for f in facts if f.kind == "CALL" and f.basis in F.AHEAD] + [i for i in ("sales.quarter", "net_profit.quarter") if i in have]
    return []


def line(part: str, f: Fact, weak: bool = False) -> str:
    """One fact as the part's list tells it."""
    m = MEASURES.get(f.measure)
    name = m.name if m else f.measure
    if part == "monitoring_points":
        return f"{F._plain(name)}: {f.shown} {'at the end of' if f.measure in F._BALANCE else 'in'} {f.period}"
    if part == "thesis_breakers":
        up = (m.good > 0) == weak       # what breaks a good reading is the measure getting worse; of a weak company, its getting better
        return f"{'A rise' if up else 'A fall'} in {name} from the {f.shown} of {f.period}"
    if part == "key_uncertainties":
        return f"Whether the {'rise' if f.state == F.HIGHER else 'fall'} in {name} in {f.period} lasts: it is one quarter" if f.kind == "QUARTER" else f.brief
    return f.brief


def catalogue(facts: list[Fact]) -> str:
    """The approved sentences as the model reads them."""
    return "\n".join(f"{f.id} [{'+' if f.tone > 0 else '-' if f.tone < 0 else '0'}] {f.said}" for f in facts)


def prompt(company: dict, facts: list[Fact], scores: dict | None) -> tuple[str, str]:
    have = [(p, allowed(p, facts)) for p in (*_ASK, *_LISTS)]
    parts = "\n".join(f"- {p}{f' ({_ASK[p]})' if p in _ASK else ''}, at most {_SHOWN.get(p) or _LISTS[p]}: {', '.join(ids)}" for p, ids in have if ids)
    system = ("You choose which approved statements a company report shows. The statements were worked out and written by the app from audited figures; you never change them, "
              "add a figure, or draw a cause, a forecast or advice from them. Answer only with JSON.")
    judged = ", ".join(f"{k.replace('_', ' ')} {scores[k]:.0f}" for k in F.SCORES if isinstance((scores or {}).get(k), (int, float)))
    user = f"""Company: {company.get('name')} ({company.get('basic_industry') or company.get('industry') or company.get('sector')})
Parts of the score, 0 to 100: {judged}

Approved statements, as "id [+ favourable, - unfavourable, 0 neither] text":
{catalogue(facts)}

For each part choose ids from its own list only, the most telling first:
{parts}

"reading": for each of {', '.join(_ASK)}, one short sentence of at most 16 words that ties the ids you chose together, or null. It must be true of
those ids alone. Name the measures ("sales", "net profit", "the EBITDA margin", "ROCE", "borrowings"); use plain words such as rose, fell, above the peers' median, below
the peers' median. No digits. No cause ("because", "driven by", "supports"), no forecast ("will", "should", "continue"), no advice, no view of the price
("cheap", "expensive", "attractive"), nothing about the company that is not in the statements. When measures point different ways, say so for each by name.

Answer in this shape:
{{"choose": {{{', '.join(f'"{p}": ["id"]' for p, ids in have if ids)}}}, "reading": {{{', '.join(f'"{p}": "one sentence or null"' for p in _ASK)}}}}}"""
    return system, user


def shape_problems(answer) -> list[str]:
    """What is wrong with the form of the answer; what it says is checked in `assemble`."""
    if not isinstance(answer, dict) or not isinstance(answer.get("choose"), dict):
        return ["no choice of statements"]
    out = [f"{p} is not a list of ids" for p, v in answer["choose"].items() if v is not None and (not isinstance(v, list) or any(not isinstance(x, str) for x in v))]
    return out + ([] if answer.get("reading") is None or isinstance(answer["reading"], dict) else ["the readings are not given by part"])


def company_of(info: dict | None) -> dict:
    """The company's own names from its stored profile, which a sentence may use."""
    info = info or {}
    return {"name": info.get("company_name") or info.get("name"), **{k: info.get(k) for k in ("basic_industry", "industry", "sector")}}


def _names(company: dict | None) -> list[str]:
    return [str(company[k]) for k in ("name", "basic_industry", "industry", "sector") if (company or {}).get(k)]


def _spread(ids: list[str], have: dict[str, Fact], n: int, taken: set[str]) -> list[str]:
    """The first n, one per measure, without what another list already tells."""
    out: list[str] = []
    seen: set[str] = set()
    for i in ids:
        kin = claims._KIN.get(have[i].measure, have[i].measure) if have[i].kind not in ("RISK", "CALL") else i
        if i not in taken and kin not in seen:
            out.append(i)
            seen.add(kin)
        if len(out) == n:
            break
    return out


def assemble(answer: dict | None, facts: list[Fact], scores: dict | None = None, company: dict | None = None) -> dict:
    """The commentary's fields from the model's choice, or from the rules where there is none. Each sentence is its fact's own text."""
    have, scores = _by_id(facts), scores or {}
    choice, readings = (answer or {}).get("choose") or {}, (answer or {}).get("reading") or {}
    out: dict = {}
    origin: dict = {}
    audit: list[dict] = []
    told: set[str] = set()
    told_as: dict[str, str] = {}        # the model's own sentences, apart from the facts' so that a page can mark them

    def chosen(part: str, n: int) -> tuple[list[str], str]:
        may, asked = allowed(part, facts), choice.get(part)
        if not isinstance(asked, list):
            return [], "RULE"
        ok = [i for i in dict.fromkeys(x for x in asked if isinstance(x, str)) if i in may]
        for x in asked:
            if x not in ok:
                audit.append({"field": part, "text": str(x)[:120], "result": "REJECTED", "reason": "this id is not one of the part's statements" if x in have else "no such statement", "facts": []})
        return ok[:n], "CHOSEN" if ok else "RULE"

    for part, n in _SHOWN.items():
        ids, by = chosen(part, n)
        if part in _ALWAYS:
            ids, by = [i for i in _ALWAYS[part] if i in have], "RULE"
        elif not ids:
            fresh = [i for i in allowed(part, facts) if i not in told and not (i.endswith(".level") and f"{have[i].measure}.peers" in have and have[i].measure in ("interest_coverage", "debt_to_equity"))]
            ids, by = _spread(fresh, have, n, set()) if part == "executive_summary" else fresh[:n], "RULE"
        if part != "executive_summary":
            told |= set(ids)        # a statement stands in one part; the summary may repeat it
        said = [have[i].said for i in ids]
        if part == "management_execution":
            said = [t.replace("On the earnings call management ", "It also ") if j else t for j, t in enumerate(said)]
        audit += [{"field": part, "text": t, "result": "ACCEPTED", "by": by, "facts": [i], "form": "FACT"} for t, i in zip(said, ids)]
        reading = readings.get(part)
        if isinstance(reading, str) and reading.strip() and ids:
            reading = reading.strip()
            reading = reading[:1].upper() + (reading[1:] if reading.endswith((".", "!", "?")) else reading[1:] + ".")
            beside = [have[i] for i in dict.fromkeys([*ids, *(i for i in allowed(part, facts))])]
            why = "it holds a figure" if re.search(r"\d", re.sub(r"\bFY\d{2}\b|\bQ[1-4]\b", "", reading)) else claims.check(reading, beside, scores, names=_names(company))[0]
            if not why and (twice := claims.says_twice(reading)):
                why = f"it says the same of \"{twice}\" twice"
            audit.append({"field": part, "text": reading, "result": "REJECTED" if why else "ACCEPTED", "by": "MODEL", "reason": why, "facts": ids, "form": "READING"})
            if not why:
                told_as[part] = reading
        out[part], origin[part] = " ".join(said) or None, by
    # what the model chose comes first, in every list; the rules then fill the lists left empty with what no other list tells
    lists = ("bull_case", "key_risks", "bear_case", "key_catalysts", "investment_thesis", "monitoring_points", "key_uncertainties", "thesis_breakers")
    apart = set(lists[:5])
    taken: set[str] = set()
    picked: dict[str, tuple[list[str], str]] = {}
    for part in lists:
        ids, by = chosen(part, _LISTS[part])
        picked[part] = (_spread(ids, have, _LISTS[part], taken if part in apart else set()), by)
        taken |= set(picked[part][0]) if part in apart else set()
    weak = (scores.get("overall") or 100) < 50
    for part in lists:
        ids, by = picked[part]
        if not ids:
            ids, by = _spread(allowed(part, facts), have, _LISTS[part], taken if part in apart else set()), "RULE"
            taken |= set(ids) if part in apart else set()
        out[part] = [line(part, have[i], weak) for i in ids]
        origin[part] = by
        audit += [{"field": part, "text": t, "result": "ACCEPTED", "by": by, "facts": [i], "form": "FACT"} for t, i in zip(out[part], ids)]
    out["kinds"] = _kinds(out)
    return {**out, "readings": told_as, "origin": origin, "_audit": audit, "evidence": {"facts": F.digest(facts), "rules": VERSION, "count": len(facts)}}


def ask(client, company: dict, facts: list[Fact], scores: dict | None) -> dict:
    """The free models' choice as they gave it, unchecked, with every try. `told` checks it, as often as the rules change, without asking again."""
    from app.llm import commentary

    system, user = prompt(company, facts, scores)
    answer, problems, served, tries, tokens = commentary.ask(client, system, user, shape_problems)
    return {"answer": None if problems else answer, "model": served, "tries": tries, "tokens": tokens}


def told(asked: dict, company: dict, facts: list[Fact], scores: dict | None) -> dict:
    """The commentary from an answer of `ask`; from the rules where there was none, and `note` says so."""
    from app.llm import commentary

    tries = asked["tries"]
    if asked["answer"] is None:
        code = tries[-1]["code"]
        return {**assemble(None, facts, scores, company), "note": commentary.unavailable(code, tries)["unavailable"], "model": None, "status": {"code": code, "reason": commentary.REASONS[code], "tries": tries}}
    out = assemble(asked["answer"], facts, scores, company)
    out["status"] = {"code": "OK", "reason": None, "tries": tries, "sentences_removed": sum(1 for a in out["_audit"] if a["result"] == "REJECTED")}
    return {**out, "prompt_version": PROMPT_VERSION, "_token_count": asked["tokens"], "_model": asked["model"]}


def _kinds(ai: dict) -> dict[str, list[str]]:
    unsure = {"key_uncertainties", "thesis_breakers"}
    return {f: ["UNCERTAINTY" if f in unsure else "FACT"] * len(ai[f]) for f in LIST_FIELDS if isinstance(ai.get(f), list) and ai[f]}


_WATCH = {"key_uncertainties", "thesis_breakers", "monitoring_points"}


def hold(ai: dict | None, facts: list[Fact], scores: dict | None = None, company: dict | None = None) -> dict | None:
    """A commentary in free text held to the facts: what fails is taken out, and the rules' own sentences stand where nothing is left."""
    if not isinstance(ai, dict) or not facts:
        return ai
    if ai.get("origin"):        # put together by `assemble`: its sentences are the facts' own, and are held to those of today
        return _again(ai, facts, scores, company)
    base = assemble(None, facts, scores, company)
    if ai.get("unavailable"):       # no model answered: the statements are still there, chosen by rule, and the page says so
        return {**{k: v for k, v in ai.items() if k != "unavailable"}, **base, "note": ai["unavailable"], "model": None}
    ai = normalise(ai) or {}
    out, origin, audit = dict(ai), {}, []
    for part in (*TEXT_FIELDS, *LIST_FIELDS):
        value, kept = ai.get(part), []
        lines = [x for x in _SENTENCE_END.split(value.strip()) if x] if isinstance(value, str) else [x for x in value or [] if isinstance(x, str)] if isinstance(value, list) else []
        for text in lines:
            why, ids = claims.check(text, facts, scores, watch=part in _WATCH, names=_names(company))
            audit.append({"field": part, "text": text, "result": "REJECTED" if why else "ACCEPTED", "by": "MODEL", "reason": why, "facts": ids})
            if not why:
                kept.append(text)
        if part == "valuation_commentary":      # the comparison is told whole, by the rules
            kept = []
        if kept:
            out[part], origin[part] = " ".join(kept) if part in TEXT_FIELDS else kept, "MODEL"
        else:
            out[part], origin[part] = base[part], "RULE"
            audit += [a for a in base["_audit"] if a["field"] == part]
    for part in ("competitive_position", "industry_attractiveness", "catalysts"):       # nothing in the facts speaks of these
        if out.pop(part, None):
            audit.append({"field": part, "text": str(ai[part])[:300], "result": "REJECTED", "by": "MODEL", "reason": "no fact speaks of it", "facts": []})
    out["kinds"] = {f: ["UNCERTAINTY" if f in ("key_uncertainties", "thesis_breakers") else "FACT" if origin[f] == "RULE" else "INFERENCE"] * len(out[f]) for f in LIST_FIELDS if out.get(f)}
    return {**out, "origin": origin, "_audit": audit, "evidence": base["evidence"]}


def _again(ai: dict, facts: list[Fact], scores: dict | None, company: dict | None) -> dict:
    """A stored commentary with its fact ids. The same evidence and rules: nothing to do. Otherwise only the sentences whose fact now reads
    differently, or is gone, are taken from today's facts; the others stay."""
    now = {"facts": F.digest(facts), "rules": VERSION, "count": len(facts)}
    if ai.get("evidence") == now or not ai.get("_audit"):
        return ai
    have = _by_id(facts)
    choose: dict[str, list[str]] = {}
    readings: dict[str, str] = {}
    for a in ai["_audit"]:
        if a["result"] != "ACCEPTED":
            continue
        if a.get("form") == "READING":
            readings[a["field"]] = a["text"]
        else:
            choose.setdefault(a["field"], []).extend(i for i in a["facts"] if i in have)
    new = assemble({"choose": choose, "reading": readings}, facts, scores, company)
    return {**ai, **new, "origin": {k: "RULE" if ai["origin"].get(k) == "RULE" else v for k, v in new["origin"].items()}}


def for_reader(ai: dict | None) -> dict | None:
    """What leaves the app: the commentary without the rejected sentences and their reasons, which stay in the stored audit."""
    if not isinstance(ai, dict):
        return ai
    gone = sum(1 for a in ai.get("_audit") or [] if a["result"] == "REJECTED") + sum(len(c.get("removed") or []) for c in ai.get("_checks") or [])
    out = {k: v for k, v in ai.items() if k not in ("_audit", "_checks")}
    status = ai.get("status")
    if isinstance(status, dict) and status.get("tries"):
        out["status"] = {**status, "tries": [{"model": t.get("model"), "code": t.get("code"), "seconds": t.get("seconds")} for t in status["tries"]]}
    return {**out, "left_out": gone}
