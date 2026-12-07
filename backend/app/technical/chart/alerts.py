"""Chart alerts (W7): conditions on price, an indicator line or a drawing, checked every minute while the live feed
runs (app/prices/live.py) and on demand.

condition = {
  "source": {"type": "price"} | {"type": "indicator", "id", "params", "line"},
  "op": crossing | crossing_up | crossing_down | greater | less | entering_channel | exiting_channel
        | moving_up_pct | moving_down_pct,
  "target": {"type": "value", "value"} | {"type": "indicator", ...} | {"type": "drawing", "drawing_id"},
  "pct": number, "bars": number          (for the moving_* operators)
}
frequency: once | once_per_bar | once_per_bar_close | every_time.
A crossing compares the previous candle with the current one: the forming candle for the first three frequencies,
the last closed candle for once_per_bar_close. Nothing about prices is stored; only the alert and when it fired.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.database.models import ChartAlert, ChartAlertEvent, ChartDrawing
from app.logger import logger

OPS = {"crossing", "crossing_up", "crossing_down", "greater", "less", "entering_channel", "exiting_channel", "moving_up_pct", "moving_down_pct"}
FREQUENCIES = {"once", "once_per_bar", "once_per_bar_close", "every_time"}
LINE_KINDS = {"trendline", "ray", "extended_line", "info_line", "trend_angle"}
CHANNEL_KINDS = {"channel", "flat_channel", "rect", "price_range", "disjoint_channel"}
OP_WORDS = {"crossing": "crossing", "crossing_up": "crossing up", "crossing_down": "crossing down", "greater": "greater than", "less": "less than",
            "entering_channel": "entering", "exiting_channel": "exiting", "moving_up_pct": "moving up", "moving_down_pct": "moving down"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── validation ──────────────────────────────────────────────────────────────────────────────────────────────────────
def check(body: dict) -> dict:
    """The stored shape, or ValueError with what is wrong."""
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import STUDIES
    c = body.get("condition") or {}
    src, op, tgt = c.get("source") or {"type": "price"}, c.get("op"), c.get("target") or {}
    if op not in OPS:
        raise ValueError(f"operator must be one of {sorted(OPS)}")
    if src.get("type") not in ("price", "indicator"):
        raise ValueError("the source is the price or an indicator line")
    if src.get("type") == "indicator" and src.get("id") not in STUDIES:
        raise ValueError("unknown indicator")
    if op.startswith("moving_"):
        if not (0 < float(c.get("pct") or 0) <= 100) or not (1 <= int(c.get("bars") or 0) <= 500):
            raise ValueError("moving up/down needs a % (0–100) and a number of candles (1–500)")
    elif op.endswith("_channel"):
        if tgt.get("type") != "drawing":
            raise ValueError("entering/exiting needs a channel or rectangle drawing")
    else:
        if tgt.get("type") == "value":
            float(tgt.get("value"))
        elif tgt.get("type") == "indicator":
            if tgt.get("id") not in STUDIES:
                raise ValueError("unknown indicator")
        elif tgt.get("type") != "drawing":
            raise ValueError("the target is a value, an indicator line or a drawing")
    tf = str(body.get("tf") or "1D")
    if not ch.valid_tf(tf):
        raise ValueError("unknown timeframe")
    freq = body.get("frequency") or "once"
    if freq not in FREQUENCIES:
        raise ValueError(f"frequency must be one of {sorted(FREQUENCIES)}")
    exp = body.get("expires_at")
    expires = datetime.fromisoformat(str(exp).replace("Z", "+00:00")) if exp else None
    notify = body.get("notify") or {}
    return {"tf": ch.canonical(tf) or tf, "condition": {"source": src, "op": op, "target": tgt, "pct": c.get("pct"), "bars": c.get("bars")},
            "frequency": freq, "expires_at": expires, "message": (str(body.get("message") or "")[:500] or None),
            "notify": {"popup": notify.get("popup", True) is not False, "sound": bool(notify.get("sound", True)), "email": bool(notify.get("email", False))}}


# ── the values a condition reads ────────────────────────────────────────────────────────────────────────────────────
def _bars(db: Session, stock_id: str, tf: str, now: datetime):
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import Bars
    full = ch.series(db, stock_id, tf, now)
    return Bars(np.array([ch.epoch(c.start) for c in full], float), np.array([c.open for c in full], float), np.array([c.high for c in full], float),
                np.array([c.low for c in full], float), np.array([c.close for c in full], float),
                np.array([math.nan if c.volume is None else c.volume for c in full], float), ch.is_intraday(tf), ctx={"db": db, "tf": tf})


def _indicator(b, spec: dict) -> np.ndarray:
    from app.technical.chart.studies import compute
    got = compute(spec["id"], b, spec.get("params") or {})
    lines = {**got.get("lines", {}), **got.get("histogram", {})}
    if not lines:
        raise ValueError("that indicator draws no line")
    return np.asarray(lines.get(spec.get("line")) if spec.get("line") in lines else next(iter(lines.values())), float)


def drawing_levels(d: ChartDrawing, t: np.ndarray) -> tuple[np.ndarray, np.ndarray | None]:
    """A drawing's price at each candle time: (line, None) for lines, (upper, lower) for channels and rectangles."""
    pts = d.points
    flat = lambda p: np.full(len(t), float(p))
    def through(a, b, off=0.0):
        if b["t"] == a["t"]:
            return flat(a["p"] + off)
        slope = (b["p"] - a["p"]) / (b["t"] - a["t"])
        return a["p"] + off + slope * (t - a["t"])
    k = d.kind
    if k in ("hline", "horizontal_ray", "price_label", "price_note"):
        return flat(pts[0]["p"]), None
    if k in LINE_KINDS:
        return through(pts[0], pts[1]), None
    if k in ("rect", "price_range"):
        hi, lo = max(pts[0]["p"], pts[1]["p"]), min(pts[0]["p"], pts[1]["p"])
        return flat(hi), flat(lo)
    if k in ("channel", "flat_channel", "disjoint_channel") and len(pts) >= 3:
        base = through(pts[0], pts[1])
        a, b, c = pts[0], pts[1], pts[2]
        at = a["p"] if b["t"] == a["t"] else a["p"] + (c["t"] - a["t"]) / (b["t"] - a["t"]) * (b["p"] - a["p"])
        other = through(pts[0], pts[1], c["p"] - at) if k != "flat_channel" else flat(c["p"])
        return np.maximum(base, other), np.minimum(base, other)
    raise ValueError(f"alerts work on lines, horizontal lines, channels and rectangles, not on {k}")


def evaluate(db: Session, a: ChartAlert, now: datetime | None = None, bars=None) -> dict | None:
    """Whether the alert's condition holds now: {"bar_t", "price", "text"} or None."""
    now = now or datetime.now(timezone.utc)
    b = bars if bars is not None else _bars(db, a.stock_id, a.tf, now)
    n = len(b.c)
    closed = a.frequency == "once_per_bar_close"
    i = n - 2 if closed else n - 1
    if i < 1:
        return None
    c = a.condition
    s = b.c if c["source"].get("type") == "price" else _indicator(b, c["source"])
    op = c["op"]
    if op.startswith("moving_"):
        k = int(c["bars"])
        if i - k < 0 or math.isnan(s[i - k]) or s[i - k] == 0:
            return None
        move = (s[i] / s[i - k] - 1) * 100
        hit = move >= float(c["pct"]) if op == "moving_up_pct" else move <= -float(c["pct"])
        what = f"moved {move:+.2f}% in {k} candles"
    else:
        tgt = c["target"]
        upper = lower = None
        if tgt.get("type") == "value":
            lvl = np.full(n, float(tgt["value"]))
        elif tgt.get("type") == "indicator":
            lvl = _indicator(b, tgt)
        else:
            d = db.get(ChartDrawing, str(tgt.get("drawing_id")))
            if d is None or d.user_id != a.user_id:
                raise ValueError("the drawing was deleted")
            upper, lower = drawing_levels(d, b.t)
            lvl = upper
        p0, p1 = s[i - 1], s[i]
        if any(math.isnan(x) for x in (p0, p1)):
            return None
        if op.endswith("_channel"):
            if lower is None:
                raise ValueError("entering/exiting needs a channel or rectangle")
            inside = lambda j: lower[j] <= s[j] <= upper[j]
            hit = (not inside(i - 1) and inside(i)) if op == "entering_channel" else (inside(i - 1) and not inside(i))
            what = f"{OP_WORDS[op]} the channel {lower[i]:,.2f}–{upper[i]:,.2f}"
        else:
            l0, l1 = lvl[i - 1], lvl[i]
            up = p0 < l0 and p1 >= l1
            dn = p0 > l0 and p1 <= l1
            hit = {"crossing": up or dn, "crossing_up": up, "crossing_down": dn, "greater": p1 > l1, "less": p1 < l1}[op]
            what = f"{OP_WORDS[op]} {l1:,.2f}"
    if not hit:
        return None
    name = "price" if c["source"].get("type") == "price" else c["source"]["id"].upper()
    return {"bar_t": int(b.t[i]), "price": float(b.c[i]), "text": f"{a.stock_id.removeprefix('NSE:').removeprefix('IDX:')} {a.tf}: {name} {what} (close {b.c[i]:,.2f})"}


# ── delivery ────────────────────────────────────────────────────────────────────────────────────────────────────────
def send_email(subject: str, body: str) -> str:
    """Gmail with an app password (user, 2026-12-07). Returns how it went; never raises."""
    import smtplib
    from email.message import EmailMessage

    from app.config import config
    if not config.smtp_user or not config.smtp_app_password:
        return "not set up (add SMTP_USER and SMTP_APP_PASSWORD to backend/.env)"
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, config.smtp_user, config.smtp_to or config.smtp_user
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
            s.login(config.smtp_user, config.smtp_app_password)
            s.send_message(msg)
        return "sent"
    except Exception as exc:  # noqa: BLE001
        return f"failed: {str(exc)[:160]}"


def fire(db: Session, a: ChartAlert, hit: dict, now: datetime) -> ChartAlertEvent:
    text_ = hit["text"] + (f" — {a.message}" if a.message else "")
    delivery = {"popup": a.notify.get("popup", True), "sound": a.notify.get("sound", True)}
    if a.notify.get("email"):
        delivery["email"] = send_email(f"Chart alert: {hit['text'][:80]}", text_ + "\n\nThis is an alert you set in the app. It is not advice.")
    ev = ChartAlertEvent(alert_id=a.id, user_id=a.user_id, fired_at=now, bar_t=hit["bar_t"], price=hit["price"], text=text_, delivery=delivery, seen=False)
    db.add(ev)
    a.last_fired_bar = hit["bar_t"]
    if a.frequency == "once":
        a.status = "triggered"
    return ev


def check_one(db: Session, a: ChartAlert, now: datetime | None = None, bars=None) -> ChartAlertEvent | None:
    now = now or _now()
    a.last_checked_at = now
    if a.expires_at and now > a.expires_at:
        a.status = "expired"
        return None
    try:
        hit = evaluate(db, a, now, bars)
    except ValueError as exc:
        a.status = "error"                     # shown in the alerts manager; editing the alert re-activates it
        if not (a.message or "").endswith("]"):
            a.message = f"{a.message or ''} [stopped: {str(exc)[:120]}]".strip()
        return None
    if hit is None:
        return None
    if a.frequency in ("once_per_bar", "once_per_bar_close") and a.last_fired_bar == hit["bar_t"]:
        return None
    return fire(db, a, hit, now)


def check_all(db: Session, now: datetime | None = None) -> int:
    """Every active alert, once. Returns how many fired."""
    fired = 0
    for a in db.execute(select(ChartAlert).where(ChartAlert.status == "active")).scalars().all():
        if check_one(db, a, now) is not None:
            fired += 1
    db.commit()
    return fired


def check_safely(db: Session) -> None:
    """For the live feed: an alert's failure never stops the price update."""
    try:
        n = check_all(db)
        if n:
            logger.info("chart alerts fired", count=n)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("chart alerts: check failed", error=str(exc)[:200])


# ── "Alert me when…" (free models only) ─────────────────────────────────────────────────────────────────────────────
PARSE_SYSTEM = """You turn a request for a stock-chart alert into JSON. Reply with JSON only:
{"source": {"type": "price"} or {"type": "indicator", "id": <one of IDS>, "params": {...}, "line": <name or null>},
 "op": one of crossing, crossing_up, crossing_down, greater, less, moving_up_pct, moving_down_pct,
 "target": {"type": "value", "value": <number>} or {"type": "indicator", "id": ..., "params": {...}},
 "pct": <number or null>, "bars": <number or null>, "frequency": one of once, once_per_bar, once_per_bar_close, every_time,
 "tf": <timeframe such as 5m, 15m, 1H, 1D, 1W, or null>, "explain": <one short sentence restating the alert>}
Use only numbers the user gave. If the request is unclear, set "explain" to a question and "op" to null.
IDS: sma, ema, rsi, macd, bollinger, vwap, supertrend, atr, adx, stoch, cci, mfi, obv."""


def parse_request(text_: str) -> dict:
    """Free models only (Groq/Gemini, user 2026-12-07): never Claude, whatever LLM_PRIMARY says."""
    import json
    import re

    from app.llm.client import ask_free
    r = ask_free(PARSE_SYSTEM, text_[:500], max_tokens=400, timeout_s=30)
    raw = (r.text or "").strip() if r.ok else ""
    if not raw:
        raise ValueError("the free model did not answer; set the alert by hand")
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        got = json.loads(m.group(0) if m else raw)
    except json.JSONDecodeError:
        raise ValueError("could not read the model's answer; set the alert by hand")
    if not got.get("op"):
        return {"question": got.get("explain") or "Please say what should trigger the alert."}
    tgt, src = got.get("target"), got.get("source")
    if isinstance(tgt, (int, float)) or (isinstance(tgt, str) and tgt.replace(".", "", 1).isdigit()):
        tgt = {"type": "value", "value": float(tgt)}           # small models often answer the bare number
    if not isinstance(src, dict):
        src = {"type": "price"}
    cond = {"source": src, "op": got["op"], "target": tgt if isinstance(tgt, dict) else {}, "pct": got.get("pct"), "bars": got.get("bars")}
    proposal = {"condition": cond, "frequency": got.get("frequency") or "once", "tf": got.get("tf") or None, "explain": got.get("explain") or "",
                "provider": r.provider}
    try:
        check({**proposal, "tf": proposal["tf"] or "1D"})      # the proposal must be valid before the user confirms it
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        raise ValueError(f"the model's alert is not valid ({exc}); set the alert by hand") from None
    return proposal
