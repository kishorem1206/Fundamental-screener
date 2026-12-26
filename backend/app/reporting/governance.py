"""Management and governance from NSE's own filings (Mindful gap E, 15 Nov 2026).

  board     the latest quarterly corporate-governance report (`corporate-governance-master` → its XBRL): every
            director with their positions on the board, appointment date and tenure, and the company secretary.
  changes   director and key-managerial changes from NSE's announcements feed (appointments, resignations,
            cessations, CFO/CEO/company-secretary changes), last three years.
  events    governance flags already stored: promoter-holding declines and pledges (`governance_events`) and
            regulatory orders and litigation disclosed to NSE (deep report's corporate events).

NSE responses are cached in Redis (board 7 days, changes 1 day). Nothing here feeds a score.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.calculations import promoter_holding
from app.logger import logger

_BOARD_TTL = 7 * 24 * 3600
_CHANGES_TTL = 24 * 3600
_CHANGE_DESC = re.compile(r"change in director|resignation|appointment|cessation|key managerial|re-?appointment", re.I)
_KMP_TEXT = re.compile(r"chief (?:financial|executive|operating) officer|\bCFO\b|\bCEO\b|company secretary|key managerial|managing director|"
                       r"whole[- ]time director|director", re.I)
_NOT_MANAGEMENT = re.compile(r"auditor|registrar|share transfer|scrutini|dividend|trading window|credit rating", re.I)


def _cached(key: str, ttl: int, fetch):
    try:
        from app.infrastructure.redis.client import cache_get_json, cache_set_json
        hit = cache_get_json(key)
        if hit is not None:
            return hit
    except Exception:  # noqa: BLE001 — no cache is not a failure
        cache_set_json = None
    value = fetch()
    if value is not None and cache_set_json:
        try:
            cache_set_json(key, value, ttl_seconds=ttl)
        except Exception:  # noqa: BLE001
            pass
    return value


def _day(v: str | None) -> date | None:
    for fmt in ("%d-%b-%Y", "%d-%b-%Y %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime((v or "").strip().title() if "%b" in fmt else (v or "").strip(), fmt).date()
        except ValueError:
            continue
    return None


def parse_board(xml: str) -> dict:
    """Directors (name, positions, appointment date, tenure, status) and the company secretary from a
    corporate-governance XBRL file."""
    by_ctx: dict[str, dict] = defaultdict(dict)
    for tag, ctx, value in re.findall(r"<in-(?:bse-cg|capmkt):(\w+)[^>]*contextRef=\"([^\"]+)\"[^>]*>([^<]*)<", xml):
        by_ctx[ctx][tag] = value.strip()
    directors, seen = [], set()
    for ctx, f in by_ctx.items():
        name = f.get("NameOftheDirector")
        if not name or "PositionOfDirectorInBoardOne" not in f:
            continue
        title = f.get("Title", "")
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        positions = [f[k] for k in ("PositionOfDirectorInBoardOne", "PositionOfDirectorInBoardTwo", "PositionOfDirectorInBoardThree")
                     if f.get(k) and f[k].strip().upper() not in ("", "NA", "NOT APPLICABLE")]
        directors.append({"name": f"{title} {name}".strip(), "positions": positions,
                          "appointed": f.get("DateOfAppointmentOfDirector") or None, "tenure_months": f.get("TenureOfDirector") or None,
                          "status": f.get("CurrentStatusDirector") or None})
    def order(d: dict) -> tuple:
        roles = " ".join(d["positions"]).lower()
        rank = 0 if "chair" in roles else 1 if re.search(r"\bceo\b|\bmd\b|managing|^executive director|, executive director", roles) \
            or any(p.lower() == "executive director" for p in d["positions"]) else 2
        return rank, d["name"]

    directors.sort(key=order)
    secretary = next((f for f in by_ctx.values() if "Designation" in f and "secretary" in f["Designation"].lower()), None)
    head = {k: v for f in by_ctx.values() for k, v in f.items() if k in ("ReportingQuarter", "DateOfReport", "NameOfTheCompany")}
    return {"directors": directors, "secretary": ({"name": secretary.get("NameOfTheCompanySecretary") or secretary.get("Name"),
                                                   "designation": secretary.get("Designation")} if secretary else None),
            "quarter": head.get("ReportingQuarter"), "report_date": head.get("DateOfReport")}


def board(symbol: str) -> dict | None:
    def fetch():
        from app.ingestion.nse_filings import NseFilings

        n = NseFilings(pace=0.4)
        # the integrated governance filing (SEBI, from 2025) first, the older quarterly governance report otherwise
        rows = [{"date": r.get("qe_Date"), "xbrl": r.get("xbrl"), "stamp": r.get("broadcast_Date") or "", "feed": "Integrated filing (governance)"}
                for r in n._json(f"integrated-filing-results?index=equities&symbol={symbol}&type=Integrated%20Filing-%20Governance").get("data") or []]
        rows = [r for r in rows if r["xbrl"] and _day(r["date"])]
        if not rows:
            rows = [{"date": r.get("date"), "xbrl": r.get("xbrl"), "stamp": r.get("submissionDate") or "", "feed": "Corporate governance report"}
                    for r in n._json(f"corporate-governance-master?index=equities&symbol={symbol}").get("data") or []]
            rows = [r for r in rows if r["xbrl"] and _day(r["date"])]
        if not rows:
            return None
        latest = max(rows, key=lambda r: (_day(r["date"]), r["stamp"]))
        raw = n.fetch(latest["xbrl"], timeout=60)
        out = parse_board(raw if isinstance(raw, str) else raw.decode("utf-8", "ignore"))
        out.update({"period": _day(latest["date"]).isoformat(), "source_url": latest["xbrl"], "feed": latest["feed"]})
        return out

    try:
        return _cached(f"governance:board:v2:{symbol}", _BOARD_TTL, fetch)
    except Exception as exc:  # noqa: BLE001
        logger.warning("governance: board read failed", symbol=symbol, error=str(exc))
        return None


def management_changes(symbol: str, years: int = 3) -> list[dict] | None:
    def fetch():
        from app.ingestion.nse_filings import NseFilings

        rows = NseFilings(pace=0.4)._json(f"corporate-announcements?index=equities&symbol={symbol}")
        rows = rows if isinstance(rows, list) else rows.get("data") or []
        since = date.today() - timedelta(days=365 * years)
        out = []
        for r in rows:
            desc, body = r.get("desc") or "", r.get("attchmntText") or ""
            when = _day((r.get("an_dt") or "")[:11])
            if not when or when < since or _NOT_MANAGEMENT.search(desc + " " + body[:160]):
                continue
            if _CHANGE_DESC.search(desc) or (_KMP_TEXT.search(body) and re.search(r"appoint|resign|cessation|change", body, re.I)):
                text_ = re.sub(r"^.*?has informed the Exchange (?:regarding|about|that)\s*", "", body, flags=re.I).strip()
                out.append({"date": when.isoformat(), "kind": desc, "text": text_[:260], "url": r.get("attchmntFile")})
        return out

    try:
        return _cached(f"governance:changes:v1:{symbol}", _CHANGES_TTL, fetch)
    except Exception as exc:  # noqa: BLE001
        logger.warning("governance: announcements read failed", symbol=symbol, error=str(exc))
        return None


def events(db: Session, stock_id: str, years: int = 3) -> list[dict]:
    since = date.today() - timedelta(days=365 * years)
    out = [{"date": str(d), "kind": k.replace("_", " ").title(), "severity": s, "text": t, "source": "Exchange shareholding filings"}
           for d, k, s, t in db.execute(text("select event_date, event_type, severity, description from governance_events "
                                             "where company_id = :c and event_type <> :fall order by event_date desc limit 12"), {"c": stock_id, "fall": promoter_holding.DECLINE_EVENT}).all()]
    # falls are worked out from Screener's quarters: the stored ones called a fall over a year "in one quarter" (Tanla, HDFC Bank)
    out += [{"date": e["event_date"], "kind": e["event_type"].replace("_", " ").title(), "severity": e["severity"], "text": e["description"], "source": promoter_holding.SOURCE_LABEL}
            for e in promoter_holding.declines(promoter_holding.quarters(db, stock_id))[-6:]]
    for end, key, txt in db.execute(text(
            "select period_end, key, value_text from bie_facts where company_id = :c and fact_type = 'corporate_event' "
            "and key in ('REGULATORY_ORDER', 'LITIGATION') and period_end >= :s order by period_end desc limit 12"),
            {"c": stock_id, "s": since}).all():
        out.append({"date": end.isoformat(), "kind": key.replace("_", " ").title(), "severity": None,
                    "text": re.sub(r"^.*?has informed the Exchange (?:regarding|about|that)\s*", "", txt or "", flags=re.I)[:240],
                    "source": "NSE announcements"})
    out.sort(key=lambda e: e["date"], reverse=True)
    return out[:16]


_LEFT = re.compile(r"resign|cessation|ceas|retire|demise|removal|vacat", re.I)


def _with_departures(board_: dict | None, changes: list[dict] | None) -> dict | None:
    """The filed board, with the date beside a director whose leaving was announced after the quarter it was filed for. Lohia Corp's
    list for September named an executive director who left on 4 November. An announcement that names nobody is counted, not guessed."""
    if not board_:
        return board_
    later = [c for c in changes or [] if c["date"] > (board_.get("period") or "9999") and _LEFT.search(f"{c['kind']} {c['text']}")]
    named: set[str] = set()
    directors = []
    for d in board_["directors"]:
        words = re.sub(r"^(?:mr|mrs|ms|dr|shri|smt)\.? ", "", d["name"].lower()).split()
        left = next((c["date"] for c in later if len(words) > 1 and all(re.search(rf"\b{re.escape(w)}\b", c["text"].lower()) for w in (words[0], words[-1]))), None)
        named |= {left} if left else set()
        directors.append({**d, "left": left})
    return {**board_, "directors": directors, "unnamed_departures": sorted({c["date"] for c in later} - named)}


def build(db: Session, stock) -> dict:
    sym = stock.symbol
    changes = management_changes(sym)
    return {"board": _with_departures(board(sym), changes), "changes": changes, "events": events(db, stock.id)}
