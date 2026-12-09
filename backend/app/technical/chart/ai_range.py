"""W10: AI range. For a date range on a chart the app works out the facts itself: the move, the largest candles,
volume against its average, the indicators' state at both ends, and the filings, news, results and corporate actions
dated inside the range. A free model (Groq/Gemini or the local model, never Claude: user, 2026-12-07) only puts those
facts into words, citing each by its number. It may not add numbers, and it never recommends anything."""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

MODES = {
    "explain": "Explain this price move: what the price did and which of the listed events and readings line up with it in time.",
    "events": "List the events behind this move: the filings, news, results and corporate actions in the range, in date order, and how the price moved around them.",
    "technicals": "Analyse the technicals in this area: trend, momentum and volume readings at the start and end of the range, and the largest candles.",
    "ask": "Answer the user's question about this range.",
}
SYSTEM = """You describe one stock's price action over a date range, for the person who chose the range.
Rules:
- Use only the numbered FACTS. Every sentence that states something must end with the fact numbers it uses, like [F3] or [F2, F7].
- Do not add any number, date or event that is not in the facts. If the facts do not answer something, say so.
- Timing is not cause: say an event came before or during a move, never that it caused it, unless a fact says so.
- Never recommend buying, selling or holding, never give a target or forecast, never say what to do.
- Plain English, short paragraphs or bullets, at most 220 words."""


def _d(t: float) -> str:
    return datetime.fromtimestamp(float(t), tz=timezone.utc).strftime("%Y-%m-%d %H:%M").replace(" 00:00", "")


def _day(t: float) -> date:
    return datetime.fromtimestamp(float(t), tz=timezone.utc).date()


def facts(db: Session, stock, tf: str, t0: int, t1: int) -> list[dict]:
    """Numbered facts, each with its source. Times are the chart's epoch (IST wall clock as UTC seconds)."""
    from app.technical.bollinger.sessions import IST
    from app.technical.chart import candles as ch
    from app.technical.chart.studies import Bars, compute
    lo_t, hi_t = min(t0, t1), max(t0, t1)
    full = ch.series(db, stock.id, tf, datetime.now(IST))
    full = [c for c in full if ch.epoch(c.start) <= hi_t]           # nothing after the range is read
    ts = np.array([ch.epoch(c.start) for c in full], float)
    idx = [i for i, t in enumerate(ts) if lo_t <= t <= hi_t]
    if len(idx) < 2:
        raise ValueError("pick a range of at least two candles")
    a, z = idx[0], idx[-1]
    o = np.array([c.open for c in full]); h = np.array([c.high for c in full]); l = np.array([c.low for c in full])
    c = np.array([c.close for c in full]); v = np.array([math.nan if x.volume is None else x.volume for x in full], float)
    src_px = "NSE candles stored by the app" + (" (5-minute from NSE and Yahoo)" if ch.is_intraday(tf) else " (NSE daily file)")
    out: list[dict] = []

    def add(textv: str, source: str, kind: str):
        out.append({"id": f"F{len(out) + 1}", "text": textv, "source": source, "kind": kind})

    seg = slice(a, z + 1)
    ih, il = a + int(np.argmax(h[seg])), a + int(np.argmin(l[seg]))
    move = (c[z] / o[a] - 1) * 100
    add(f"{stock.id.removeprefix('NSE:').removeprefix('IDX:')} on {tf} from {_d(ts[a])} to {_d(ts[z])}: {z - a + 1} candles; opened {o[a]:,.2f}, closed {c[z]:,.2f} ({move:+.2f}%).", src_px, "move")
    add(f"Highest {h[ih]:,.2f} on {_d(ts[ih])}; lowest {l[il]:,.2f} on {_d(ts[il])}; range {(h[ih] / l[il] - 1) * 100:.2f}% of the low.", src_px, "move")
    chg = np.full(len(c), np.nan)
    chg[1:] = (c[1:] / c[:-1] - 1) * 100
    inside = [i for i in idx if i > 0 and not math.isnan(chg[i])]
    for label, pick in (("largest rises", sorted(inside, key=lambda i: -chg[i])[:3]), ("largest falls", sorted(inside, key=lambda i: chg[i])[:3])):
        pick = [i for i in pick if (chg[i] > 0) == (label == "largest rises")]
        if pick:
            add(f"The {label} in the range: " + "; ".join(f"{_d(ts[i])} {chg[i]:+.2f}% (close {c[i]:,.2f})" for i in pick) + ".", src_px, "candles")
    vr = v[seg]
    before = v[max(0, a - 50):a]
    if np.isfinite(vr).any() and np.isfinite(before).sum() >= 10:
        ratio = np.nanmean(vr) / np.nanmean(before)
        iv = a + int(np.nanargmax(vr))
        add(f"Average volume in the range was {ratio:.2f}× the 50 candles before it; the heaviest candle was {_d(ts[iv])} ({v[iv]:,.0f}, {v[iv] / np.nanmean(before):.1f}× that average).", src_px, "volume")
    b = Bars(ts, o, h, l, c, v, ch.is_intraday(tf))
    rsi = compute("rsi", b, {"length": 14})["lines"]["rsi"]
    macd = compute("macd", b, {"fast": 12, "slow": 26, "signal": 9})["histogram"]["hist"]
    s50, s200 = compute("sma", b, {"length": 50})["lines"]["sma"], compute("sma", b, {"length": 200})["lines"]["sma"]
    atr = compute("atr", b, {"length": 14})["lines"]["atr"]
    for name, i in (("start", a), ("end", z)):
        bits = []
        if not math.isnan(rsi[i]):
            bits.append(f"RSI(14) {rsi[i]:.1f}")
        if not math.isnan(macd[i]):
            bits.append(f"MACD histogram {macd[i]:+.2f}")
        for n, s in (("50", s50), ("200", s200)):
            if not math.isnan(s[i]):
                bits.append(f"close {'above' if c[i] > s[i] else 'below'} its {n}-candle average ({s[i]:,.2f})")
        if not math.isnan(atr[i]):
            bits.append(f"ATR(14) {atr[i] / c[i] * 100:.2f}% of price")
        if bits:
            add(f"At the {name} ({_d(ts[i])}): " + ", ".join(bits) + ".", "Computed by the app from the same candles (the screeners' RSI and MACD)", "technicals")
    d0, d1 = _day(ts[a]), _day(ts[z])
    sid = stock.id
    if sid.startswith("NSE:"):
        for e, p, f, dps in db.execute(text("select ex_date, purpose, adjustment_factor, dividend_per_share from nse_corporate_actions "
                                            "where stock_id = :s and ex_date between :a and :b order by ex_date"), {"s": sid, "a": d0, "b": d1}):
            add(f"Corporate action, ex-date {e}: {p}" + (f" (dividend ₹{float(dps):g} a share)" if dps else ""), "NSE corporate actions", "event")
        for bd, p in db.execute(text("select board_date, purpose from results_calendar where stock_id = :s and board_date between :a and :b order by board_date"),
                                {"s": sid, "a": d0, "b": d1}):
            add(f"Board meeting on {bd}: {p or 'results'}.", "NSE results calendar", "event")
        # filings with their own publication date (the app's NSE metadata snapshots are not filings)
        from app.ingestion.nse_filings import IST, ist_date
        for t, dt, pub in db.execute(text("select title, document_type, published_at from documents where company_id = :s and published_at between :a and :b "
                                          "and document_type not in ('NSE_SYMBOL_META', 'NSE_SYMBOL_DATA', 'NSE_SCHEMES', 'NSE_ANNOUNCEMENTS') order by 3 limit 12"),
                                     {"s": sid, "a": datetime.combine(d0, datetime.min.time(), tzinfo=IST), "b": datetime.combine(d1 + timedelta(days=1), datetime.min.time(), tzinfo=IST)}):
            add(f"Filing on {ist_date(pub) if pub else '?'}: {dt}{' — ' + t if t else ''}.", "Company filings stored by the app (NSE)", "event")
        for hl, pub, prov in db.execute(text("select headline, published_at, provider from company_news where company_id = :s and published_at between :a and :b "
                                             "order by published_at limit 12"),
                                        {"s": sid, "a": datetime.combine(d0, datetime.min.time(), tzinfo=timezone.utc), "b": datetime.combine(d1 + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)}):
            add(f"News on {pub.date()}: “{hl}”.", f"Company news ({prov})", "event")
    if not any(f["kind"] == "event" for f in out):
        add("No filings, news, results or corporate actions stored by the app fall inside this range.", "The app's stored filings, news, results calendar and NSE corporate actions", "event")
    return out


def explain(db: Session, stock, tf: str, t0: int, t1: int, mode: str, question: str = "") -> dict:
    from app.llm.client import ask_free
    if mode not in MODES:
        raise ValueError(f"mode must be one of {sorted(MODES)}")
    fs = facts(db, stock, tf, t0, t1)
    task = MODES[mode] + (f"\nQuestion: {question.strip()[:400]}" if mode == "ask" else "")
    user = "FACTS\n" + "\n".join(f"[{f['id']}] {f['text']} (source: {f['source']})" for f in fs) + f"\n\nTASK\n{task}"
    r = ask_free(SYSTEM, user, max_tokens=700, timeout_s=45)
    answer = (r.text or "").strip() if r.ok else ""
    answer = re.sub(r"\((F\d+(?:,\s*F\d+)*)\)", r"[\1]", answer)          # small models write (F3); show [F3] like the rest
    problems = check_answer(answer, fs) if answer else ["the free model did not answer"]
    return {"facts": fs, "answer": answer, "provider": r.provider or None, "problems": problems,
            "note": "Written by a free model from the facts listed, which the app computed; check the facts, not the prose. Not advice."}


_NUM = re.compile(r"(?<![A-Za-z\[])[-+]?\d[\d,]*\.?\d*")


def check_answer(answer: str, fs: list[dict]) -> list[str]:
    """Numbers in the answer that appear in no fact, and fact ids it cites that do not exist."""
    allowed = set()
    for f in fs:
        for m in _NUM.findall(f["text"]):
            allowed.add(m.replace(",", "").lstrip("+-").rstrip("."))
    problems = []
    for m in _NUM.findall(re.sub(r"\[F\d+(?:,\s*F\d+)*\]", "", answer)):
        n = m.replace(",", "").lstrip("+-").rstrip(".")
        if n and n not in allowed and not (n.isdigit() and int(n) <= 14):     # small counts (3 candles, 14-period) pass
            problems.append(f"number not in the facts: {m}")
    ids = {f["id"] for f in fs}
    for cited in re.findall(r"F\d+", answer):
        if cited not in ids:
            problems.append(f"cites a fact that does not exist: {cited}")
    return sorted(set(problems))[:10]
