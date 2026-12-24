"""Daily Market Intelligence (app/markets/daily/): a daily discovery layer. Reads stored prices and NSE's
bhavcopy; feeds no score."""
import gzip
import json
from datetime import date

from fastapi import APIRouter, Request, Response

from app.markets.daily import session
from app.infrastructure.database.client import get_db

router = APIRouter(prefix="/api/daily")


@router.get("/session")
def daily_session(request: Request, on: date | None = None):
    """Every NSE share's figures for one completed session (the latest, or the last one on or before `on`).
    About 2 MB of JSON, so it is sent gzipped when the browser accepts it (about a tenth of the size)."""
    db = get_db()
    try:
        body = json.dumps(session.get(db, on), separators=(",", ":"), default=str).encode()
    finally:
        db.close()
    if "gzip" in request.headers.get("accept-encoding", ""):
        return Response(gzip.compress(body, compresslevel=5), media_type="application/json", headers={"Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(body, media_type="application/json")


@router.get("/sessions")
def daily_sessions():
    """The sessions stored, newest first, for the date picker."""
    db = get_db()
    try:
        return {"sessions": [d.isoformat() for d in reversed(session.sessions(db))]}
    finally:
        db.close()


@router.get("/research")
def daily_research(on: date | None = None):
    """Each research engine's stored reading per stock (framework, convergence, Quick Screener, CANSLIM,
    stage, trendline, sector rotation), kept ten minutes, and the shortlist's seven checks of each share
    for the session `on` (the latest without it)."""
    from app.markets.daily import lists, research

    db = get_db()
    try:
        got = research.readings(db)
        return {**got, "checks": lists.checked(session.get(db, on)["rows"], got["stocks"])}
    finally:
        db.close()
