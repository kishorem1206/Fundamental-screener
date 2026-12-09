"""W6: volume and TPO profiles, patterns as indicators, strategies with a backtest, and the user's own formulas.

New outputs on top of studies.py's:
  profiles: [{t0, t1, rows: [[p0, p1, value, letters?]], poc, vah, val, kind}]   drawn as horizontal histograms
  strategy: {summary: [[label, value]], trades: [...], equity: [{t, v}], note}   for the strategy tester panel
Profiles spread each candle's volume evenly over its high–low range, so they are approximate (labelled). Strategies
decide on a candle's close and fill at the next candle's open, one unit, always in the market unless `direction`
limits them; results are history on this chart's candles, never a forecast.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

import numpy as np

from app.technical.chart.studies import NaN, Bars, Study, _bollinger, _macd, _psar, _rsi, _stoch, _supertrend, atr_series, ema, rolling, sma
from app.technical.chart.studies_more import _change, _cross, _groups, _hh, _ll, _pivots_hl, _ratings, _shift, _stdev, _sum

APPROX = "Approximate: each candle's volume is spread evenly over its high–low range."


# ── profiles ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _rows(h: np.ndarray, l: np.ndarray, w: np.ndarray, n_rows: int, letters: list[str] | None = None) -> dict | None:
    """Histogram of weights `w` (volume, or 1 per period for TPO) by price over `n_rows` rows, with POC and the 70%
    value area. `letters[k]` (TPO) is the period letter of candle k."""
    ok = ~np.isnan(h) & ~np.isnan(l)
    if not ok.any():
        return None
    lo, hi = float(l[ok].min()), float(h[ok].max())
    step = (hi - lo) / n_rows if hi > lo else 1.0
    vol = np.zeros(n_rows)
    let = [""] * n_rows if letters is not None else None
    for k in np.where(ok)[0]:
        a = min(n_rows - 1, int((l[k] - lo) / step)); b = min(n_rows - 1, int((h[k] - lo) / step))
        wk = 0.0 if math.isnan(w[k]) else float(w[k])
        for r in range(a, b + 1):
            vol[r] += wk / (b - a + 1) if letters is None else wk
            if let is not None and letters[k] not in let[r]:
                let[r] += letters[k]
    if vol.sum() <= 0:
        return None
    poc = int(vol.argmax())
    total, inside, up, dn = vol.sum(), vol[poc], poc, poc
    while inside < 0.7 * total and (up < n_rows - 1 or dn > 0):
        nu = vol[up + 1] if up < n_rows - 1 else -1
        nd = vol[dn - 1] if dn > 0 else -1
        if nu >= nd:
            up += 1; inside += nu
        else:
            dn -= 1; inside += nd
    rows = [[round(lo + step * r, 4), round(lo + step * (r + 1), 4), round(float(vol[r]), 2)] + ([let[r]] if let is not None else []) for r in range(n_rows)]
    return {"rows": rows, "poc": round(lo + step * (poc + 0.5), 4), "vah": round(lo + step * (up + 1), 4), "val": round(lo + step * dn, 4)}


def _vp(b: Bars, idx: list[int], n_rows: int, kind: str = "volume") -> dict | None:
    if len(idx) < 1:
        return None
    got = _rows(b.h[idx], b.l[idx], b.v[idx], n_rows)
    return None if got is None else {"t0": int(b.t[idx[0]]), "t1": int(b.t[idx[-1]]), "kind": kind, **got}


def _session_vp(b, p):
    if not b.intraday:
        raise ValueError("session profiles need an intraday timeframe")
    return {"profiles": [x for g in _groups(b, "D")[-int(p["sessions"]):] if (x := _vp(b, g, int(p["rows"]))) is not None], "note": APPROX}


def _periodic_vp(b, p):
    per = p["period"]
    if per == "auto":
        step = float(np.median(np.diff(b.t[-30:]))) if len(b.t) > 2 else 86400
        per = "D" if b.intraday else "W" if step < 3 * 86400 else "M" if step < 20 * 86400 else "Y"
    return {"profiles": [x for g in _groups(b, per)[-int(p["periods"]):] if (x := _vp(b, g, int(p["rows"]))) is not None], "note": APPROX}


def _visible_vp(b, p):
    idx = list(range(max(0, int(b.first_shown)), len(b.c)))
    x = _vp(b, idx, int(p["rows"]))
    return {"profiles": [x] if x else [], "note": APPROX}


def _fixed_vp(b, p):
    t0, t1 = float(p["start"]), float(p["end"])
    if not t0 or not t1:                                   # default: the last 50 candles
        idx = list(range(max(0, len(b.c) - 50), len(b.c)))
    else:
        idx = [i for i in range(len(b.c)) if min(t0, t1) <= b.t[i] <= max(t0, t1)]
    x = _vp(b, idx, int(p["rows"]))
    return {"profiles": [x] if x else [], "note": APPROX}


def _auto_anchored_vp(b, p):
    """Anchored at the highest high (or lowest low, whichever is more recent) of the lookback, to the last candle."""
    n, lb = len(b.c), int(p["lookback"])
    s = max(0, n - lb)
    ih, il = s + int(np.argmax(b.h[s:])), s + int(np.argmin(b.l[s:]))
    a = max(ih, il)
    x = _vp(b, list(range(a, n)), int(p["rows"]))
    return {"profiles": [x] if x else [], "note": APPROX}


_LET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def _tpo_profiles(b: Bars, p: dict, with_letters: bool) -> list[dict]:
    if not b.intraday:
        raise ValueError("TPO needs an intraday timeframe")
    period = int(p["period_minutes"]) * 60
    out = []
    for g in _groups(b, "D")[-int(p["sessions"]):]:
        start = b.t[g[0]]
        letters = [_LET[min(len(_LET) - 1, int((b.t[i] - start) // period))] for i in g]
        got = _rows(b.h[g], b.l[g], np.ones(len(g)), int(p["rows"]), letters)
        if got:
            if not with_letters:
                got["rows"] = [r[:3] for r in got["rows"]]
            out.append({"t0": int(b.t[g[0]]), "t1": int(b.t[g[-1]]), "kind": "tpo", **got})
    return out


def _tpo(b, p):
    return {"profiles": _tpo_profiles(b, p, False), "note": "TPO counts per price from the chart's own candles (each candle's range)."}


def _session_tpo(b, p):
    return {"profiles": _tpo_profiles(b, p, True), "note": "Letters A, B, C… are the 30-minute periods that traded at each price."}


# ── patterns as indicators ──────────────────────────────────────────────────────────────────────────────────────────
def _candles_found(b: Bars, only: str | None):
    from app.technical.chart.patterns.candles import RULES, detect
    found = detect(b.o, b.h, b.l, b.c, b.v)
    if only:
        found = [x for x in found if x["id"] == only]
    marks = []
    for x in found[-400:]:
        up = x["direction"] == "bullish"
        short = "".join(w[0] for w in RULES[x["id"]].name.replace("(", "").split()[:3]).upper()
        marks.append({"t": int(b.t[x["last"]]), "p": float(b.l[x["last"]] if up else b.h[x["last"]]), "text": short if not only else RULES[x["id"]].name,
                      "pos": "below" if up else "above", "dir": "up" if up else "down" if x["direction"] == "bearish" else ""})
    return {"markers": marks}


def _chart_found(b: Bars, only: str | None):
    from app.technical.chart.patterns.charts import detect
    step = float(np.median(np.diff(b.t[-30:]))) if len(b.t) > 2 else 86400
    tf = "1W" if step > 3 * 86400 else "1D"
    dates = [datetime.fromtimestamp(float(t), tz=timezone.utc).strftime("%Y-%m-%d") for t in b.t]
    found = [x for x in detect(dates, b.o, b.h, b.l, b.c, np.nan_to_num(b.v), tf) if x.get("id") != "error"]
    if only:
        found = [x for x in found if x["id"] == only]
    segs, marks = [], []
    n = len(b.c)
    for x in found:
        for k, line in enumerate(x.get("lines") or []):
            for (i0, p0), (i1, p1) in zip(line, line[1:]):
                i0, i1 = min(int(i0), n - 1), min(int(i1), n - 1)
                segs.append({"t0": int(b.t[i0]), "p0": float(p0), "t1": int(b.t[i1]), "p1": float(p1),
                             **({"text": f"{x['name']} · {x['status']}"} if k == 0 and (i0, p0) == tuple(line[0]) else {})})
        for lv in x.get("levels") or []:
            f = min(int(lv.get("from", 0)), n - 1)
            segs.append({"t0": int(b.t[f]), "p0": float(lv["price"]), "t1": int(b.t[-1]), "p1": float(lv["price"]), "text": lv.get("label", ""), "dash": True})
        if x.get("points"):
            i, pr = x["points"][-1]
            marks.append({"t": int(b.t[min(int(i), n - 1)]), "p": float(pr), "text": x["name"], "pos": "above" if x["direction"] == "bearish" else "below",
                          "dir": "up" if x["direction"] == "bullish" else "down" if x["direction"] == "bearish" else ""})
    return {"segments": segs, "markers": marks}


# ── strategies ──────────────────────────────────────────────────────────────────────────────────────────────────────
def backtest(b: Bars, sig: np.ndarray, direction: str = "both", note: str = "") -> dict:
    """sig[i] = +1 (go long), −1 (go short), 0 (hold), decided on candle i's close and filled at candle i+1's open.
    One unit; a signal against the position closes it and, if allowed, opens the other side. An open position is
    valued at the last close."""
    n = len(b.c)
    pos, entry_i, entry_p = 0, -1, NaN
    trades, marks = [], []
    equity = np.zeros(n)
    realised = 0.0
    for i in range(n):
        if i > 0:
            s = sig[i - 1]
            want = 0 if s == 0 else int(s)
            if direction == "long" and want < 0:
                want = 0 if pos > 0 else pos
                if pos > 0 and s < 0:
                    want = 0
            if direction == "short" and want > 0:
                want = 0 if pos < 0 else pos
                if pos < 0 and s > 0:
                    want = 0
            if s != 0 and want != pos and not (want == 0 and pos == 0):
                px = float(b.o[i])
                if pos != 0:
                    pnl = (px - entry_p) * pos
                    realised += pnl
                    trades.append({"side": "long" if pos > 0 else "short", "entry_t": int(b.t[entry_i]), "entry": round(entry_p, 2), "exit_t": int(b.t[i]), "exit": round(px, 2),
                                   "pnl": round(pnl, 2), "pnl_pct": round(pnl / entry_p * 100, 2), "bars": i - entry_i})
                    marks.append({"t": int(b.t[i]), "p": float(b.h[i] if pos > 0 else b.l[i]), "text": "Exit", "pos": "above" if pos > 0 else "below", "dir": ""})
                    pos = 0
                if want != 0:
                    pos, entry_i, entry_p = want, i, px
                    marks.append({"t": int(b.t[i]), "p": float(b.l[i] if want > 0 else b.h[i]), "text": "Long" if want > 0 else "Short",
                                  "pos": "below" if want > 0 else "above", "dir": "up" if want > 0 else "down"})
        equity[i] = realised + ((b.c[i] - entry_p) * pos if pos != 0 else 0.0)
    if pos != 0:
        pnl = (float(b.c[-1]) - entry_p) * pos
        trades.append({"side": "long" if pos > 0 else "short", "entry_t": int(b.t[entry_i]), "entry": round(entry_p, 2), "exit_t": None, "exit": round(float(b.c[-1]), 2),
                       "pnl": round(pnl, 2), "pnl_pct": round(pnl / entry_p * 100, 2), "bars": n - 1 - entry_i, "open": True})
    closed = [t for t in trades if not t.get("open")]
    wins = [t for t in closed if t["pnl"] > 0]
    gross_w, gross_l = sum(t["pnl"] for t in wins), -sum(t["pnl"] for t in closed if t["pnl"] < 0)
    peak, dd = -1e18, 0.0
    for v in equity:
        peak = max(peak, v); dd = max(dd, peak - v)
    first = float(b.c[0]) if n else NaN
    hold = (float(b.c[-1]) - first) if n else NaN
    summary = [["Net profit (1 share)", f"₹{equity[-1]:,.2f}" if n else "—"], ["Net profit vs first close", f"{equity[-1] / first * 100:+.2f}%" if n and first else "—"],
               ["Closed trades", str(len(closed))], ["Profitable", f"{len(wins) / len(closed) * 100:.1f}%" if closed else "—"],
               ["Profit factor", f"{gross_w / gross_l:.2f}" if gross_l > 0 else ("∞" if gross_w > 0 else "—")], ["Max drawdown (1 share)", f"₹{dd:,.2f}"],
               ["Average trade", f"{np.mean([t['pnl_pct'] for t in closed]):+.2f}%" if closed else "—"],
               ["Largest win", f"{max(t['pnl_pct'] for t in closed):+.2f}%" if closed else "—"], ["Largest loss", f"{min(t['pnl_pct'] for t in closed):+.2f}%" if closed else "—"],
               ["Buy and hold (1 share)", f"₹{hold:,.2f} ({hold / first * 100:+.2f}%)" if n and first else "—"]]
    return {"markers": marks, "strategy": {"summary": summary, "trades": trades[-500:], "equity": [{"t": int(t), "v": round(float(v), 2)} for t, v in zip(b.t, equity)],
                                           "note": ("Past results on this chart's candles: fills at the next candle's open, one share, no costs. Not a forecast. " + note).strip()}}


def _sig(up: np.ndarray, dn: np.ndarray) -> np.ndarray:
    return np.where(np.nan_to_num(up).astype(bool), 1, np.where(np.nan_to_num(dn).astype(bool), -1, 0))


def _strat(fn):
    def run(b, p):
        sig, note = fn(b, p)
        return backtest(b, sig, p.get("direction", "both"), note)
    return run


@_strat
def _s_bar_updown(b, p):
    return _sig((b.c > b.o) & (b.o > _shift(b.c, 1)), (b.c < b.o) & (b.o < _shift(b.c, 1))), ""


@_strat
def _s_bb(b, p):
    bb = _bollinger(b, {"length": int(p["length"]), "mult": float(p["mult"])})["lines"]
    up, _ = _cross(b.c, bb["lower"]); _, dn = _cross(b.c, bb["upper"])
    return _sig(up, dn), "Long when the close crosses back above the lower band; short when it crosses back below the upper band."


@_strat
def _s_bb_directed(b, p):
    bb = _bollinger(b, {"length": int(p["length"]), "mult": float(p["mult"])})["lines"]
    up, _ = _cross(b.c, bb["lower"]); _, dn = _cross(b.c, bb["upper"])
    return _sig(up, dn), "As the Bollinger strategy, in one direction (set by direction)."


@_strat
def _s_channel(b, p):
    n = int(p["length"])
    return _sig(b.h > _shift(_hh(b.h, n), 1), b.l < _shift(_ll(b.l, n), 1)), ""


@_strat
def _s_consecutive(b, p):
    k = int(p["bars"])
    up = rolling((_change(b.c) > 0).astype(float), k, np.sum) >= k
    dn = rolling((_change(b.c) < 0).astype(float), k, np.sum) >= k
    return _sig(up, dn), ""


@_strat
def _s_greedy(b, p):
    """A gap beyond the previous candle's range, in the gap's direction (TradingView's Greedy strategy without its
    pyramiding)."""
    return _sig(b.o > _shift(b.h, 1), b.o < _shift(b.l, 1)), "Simplified: no pyramiding."


@_strat
def _s_inside(b, p):
    inside = (b.h < _shift(b.h, 1)) & (b.l > _shift(b.l, 1))
    return _sig(inside & (b.c > b.o), inside & (b.c < b.o)), ""


@_strat
def _s_keltner(b, p):
    mid = ema(b.c, int(p["length"]))
    a = atr_series(b, int(p["length"]), "rma") * float(p["mult"])
    up, _ = _cross(b.c, mid + a); _, dn = _cross(b.c, mid - a)
    return _sig(up, dn), ""


@_strat
def _s_macd(b, p):
    h = _macd(b, {"fast": int(p["fast"]), "slow": int(p["slow"]), "signal": int(p["signal"])})["histogram"]["hist"]
    up, dn = _cross(h, np.zeros(len(h)))
    return _sig(up, dn), "Same MACD as the MACD screener."


@_strat
def _s_momentum(b, p):
    m = _change(b.c, int(p["length"]))
    m1 = _change(m, 1)
    return _sig((m > 0) & (m1 > 0), (m < 0) & (m1 < 0)), ""


@_strat
def _s_ma_cross(b, p):
    up, dn = _cross(b.c, sma(b.c, int(p["length"])))
    return _sig(up, dn), "The close crossing its moving average."


@_strat
def _s_ma2(b, p):
    up, dn = _cross(sma(b.c, int(p["fast"])), sma(b.c, int(p["slow"])))
    return _sig(up, dn), ""


@_strat
def _s_outside(b, p):
    out = (b.h > _shift(b.h, 1)) & (b.l < _shift(b.l, 1))
    return _sig(out & (b.c > b.o), out & (b.c < b.o)), ""


@_strat
def _s_psar(b, p):
    sar = _psar(b, {"step": float(p["step"]), "max": float(p["max"])})["lines"]["psar"]
    below = (b.c > sar) & ~np.isnan(sar)
    return _sig(below & ~_shift(below.astype(float), 1).astype(bool), ~below & _shift(below.astype(float), 1).astype(bool)), ""


@_strat
def _s_pivot_ext(b, p):
    """Long at a confirmed swing low, short at a confirmed swing high (known `right` candles later)."""
    L, R = int(p["left"]), int(p["right"])
    hi, lo = _pivots_hl(b, L, R)
    up, dn = np.zeros(len(b.c)), np.zeros(len(b.c))
    for i, _ in lo:
        if i + R < len(b.c):
            up[i + R] = 1
    for i, _ in hi:
        if i + R < len(b.c):
            dn[i + R] = 1
    return _sig(up, dn), "Signals come when the swing is confirmed, not at the swing itself."


@_strat
def _s_pivot_rev(b, p):
    """Long when the close crosses above the last confirmed swing high, short below the last swing low."""
    L, R = int(p["left"]), int(p["right"])
    hi, lo = _pivots_hl(b, L, R)
    lh, ll_ = np.full(len(b.c), NaN), np.full(len(b.c), NaN)
    for i, v in hi:
        if i + R < len(b.c):
            lh[i + R:] = v
    for i, v in lo:
        if i + R < len(b.c):
            ll_[i + R:] = v
    up, _ = _cross(b.c, lh); _, dn = _cross(b.c, ll_)
    return _sig(up, dn), ""


@_strat
def _s_price_channel(b, p):
    n = int(p["length"])
    return _sig(b.c > _shift(_hh(b.h, n), 1), b.c < _shift(_ll(b.l, n), 1)), "On the close beyond the previous N candles' high or low."


@_strat
def _s_rsi(b, p):
    r = _rsi(b, {"length": int(p["length"])})["lines"]["rsi"]
    up, _ = _cross(r, np.full(len(r), float(p["oversold"]))); _, dn = _cross(r, np.full(len(r), float(p["overbought"])))
    return _sig(up, dn), "Same RSI as the RSI screener."


@_strat
def _s_stoch(b, p):
    s = _stoch(b, {"k_length": int(p["length"]), "k_smooth": 3, "d_length": 3})["lines"]
    up, dn = _cross(s["k"], s["d"])
    return _sig(up & (s["k"] < float(p["oversold"])), dn & (s["k"] > float(p["overbought"]))), ""


@_strat
def _s_supertrend(b, p):
    st = _supertrend(b, {"atr_length": int(p["atr_length"]), "multiplier": float(p["multiplier"])})["lines"]
    upl = st.get("up", np.full(len(b.c), NaN))
    bull = ~np.isnan(upl)
    prev = _shift(bull.astype(float), 1)
    return _sig(bull & (prev == 0), ~bull & (prev == 1)), ""


@_strat
def _s_ratings(b, p):
    r = _ratings(b, {})["histogram"]
    score = (r["ma_net"] + r["osc_net"]) / 26
    th = float(p["threshold"])
    up, _ = _cross(score, np.full(len(score), th)); _, dn = _cross(score, np.full(len(score), -th))
    return _sig(up, dn), "From the technical ratings counts: (MA net + oscillator net) ÷ 26 crossing the threshold."


@_strat
def _s_volty(b, p):
    a = atr_series(b, int(p["length"]), "sma") * float(p["mult"])
    return _sig(b.h > _shift(b.c + a, 1), b.l < _shift(b.c - a, 1)), "On a candle whose high (low) passes the previous close ± ATR × mult."


# ── my scripts: a small formula language ────────────────────────────────────────────────────────────────────────────
class ScriptError(ValueError):
    pass


_TOK = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z_][A-Za-z_0-9]*)|(<=|>=|==|!=|&&|\|\||[-+*/^(),<>?:!]))")
SERIES = {"open", "high", "low", "close", "volume", "hl2", "hlc3", "ohlc4"}
FUNCS = {"sma": 2, "ema": 2, "rma": 2, "wma": 2, "rsi": 2, "atr": 1, "highest": 2, "lowest": 2, "stdev": 2, "change": (1, 2), "roc": 2, "sum": 2,
         "prev": 2, "abs": 1, "min": 2, "max": 2, "log": 1, "sqrt": 1, "cross_up": 2, "cross_down": 2, "nz": (1, 2)}
MAX_CODE, MAX_LINES, MAX_LEN = 2000, 40, 1000


def _tokens(src: str) -> list[str]:
    out, pos = [], 0
    while pos < len(src):
        m = _TOK.match(src, pos)
        if not m or m.end() == pos:
            if src[pos:].strip() == "":
                break
            raise ScriptError(f"unexpected '{src[pos:pos + 10].strip()}'")
        out.append(m.group(1) or m.group(2) or m.group(3)); pos = m.end()
    return out


class _Parser:
    """expr := ternary; ternary := or ('?' ternary ':' ternary)?; or := and ('||' and)*; and := cmp ('&&' cmp)*;
    cmp := add (op add)?; add := mul (('+'|'-') mul)*; mul := unary (('*'|'/') unary)*; unary := ('-'|'!') unary | pow;
    pow := atom ('^' unary)?; atom := number | name | name '(' args ')' | '(' expr ')'"""

    def __init__(self, toks: list[str], env: dict, b: Bars, series_ok: bool = True):
        self.t, self.i, self.env, self.b, self.depth, self.series_ok = toks, 0, env, b, 0, series_ok

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.peek()
        if tok is None or (want is not None and tok != want):
            raise ScriptError(f"expected '{want}'" if want else "unexpected end")
        self.i += 1
        return tok

    def expr(self):
        self.depth += 1
        if self.depth > 60:
            raise ScriptError("expression nested too deeply")
        c = self.orx()
        if self.peek() == "?":
            self.take("?"); a = self.expr(); self.take(":"); z = self.expr()
            c = np.where(np.nan_to_num(c) != 0, a, z)
        self.depth -= 1
        return c

    def orx(self):
        v = self.andx()
        while self.peek() == "||":
            self.take(); v = ((np.nan_to_num(v) != 0) | (np.nan_to_num(self.andx()) != 0)).astype(float)
        return v

    def andx(self):
        v = self.cmp()
        while self.peek() == "&&":
            self.take(); v = ((np.nan_to_num(v) != 0) & (np.nan_to_num(self.cmp()) != 0)).astype(float)
        return v

    def cmp(self):
        v = self.add()
        op = self.peek()
        if op in ("<", ">", "<=", ">=", "==", "!="):
            self.take(); w = self.add()
            with np.errstate(invalid="ignore"):
                r = {"<": v < w, ">": v > w, "<=": v <= w, ">=": v >= w, "==": v == w, "!=": v != w}[op].astype(float)
            return np.where(np.isnan(v) | np.isnan(w), NaN, r)
        return v

    def add(self):
        v = self.mul()
        while self.peek() in ("+", "-"):
            v = v + self.mul() if self.take() == "+" else v - self.mul()
        return v

    def mul(self):
        v = self.unary()
        while self.peek() in ("*", "/"):
            if self.take() == "*":
                v = v * self.unary()
            else:
                d = self.unary()
                with np.errstate(divide="ignore", invalid="ignore"):
                    v = v / np.where(d == 0, NaN, d)
        return v

    def unary(self):
        if self.peek() == "-":
            self.take(); return -self.unary()
        if self.peek() == "!":
            self.take(); return (np.nan_to_num(self.unary()) == 0).astype(float)
        return self.pow()

    def pow(self):
        v = self.atom()
        if self.peek() == "^":
            self.take()
            with np.errstate(invalid="ignore", over="ignore"):
                v = np.power(v, self.unary())
        return v

    def _len(self, x) -> int:
        n = float(np.nanmax(x)) if isinstance(x, np.ndarray) else float(x)
        if not 1 <= n <= MAX_LEN:
            raise ScriptError(f"a length must be 1–{MAX_LEN}")
        return int(n)

    def atom(self):
        tok = self.take()
        n = len(self.b.c)
        if re.fullmatch(r"\d+\.?\d*|\.\d+", tok):
            return np.full(n, float(tok))
        if tok == "(":
            v = self.expr(); self.take(")"); return v
        if re.fullmatch(r"[A-Za-z_]\w*", tok):
            if self.peek() == "(":
                if tok not in FUNCS:
                    raise ScriptError(f"unknown function {tok}")
                self.take("(")
                args = []
                if self.peek() != ")":
                    args.append(self.expr())
                    while self.peek() == ",":
                        self.take(); args.append(self.expr())
                self.take(")")
                want = FUNCS[tok]
                if (isinstance(want, int) and len(args) != want) or (isinstance(want, tuple) and len(args) not in want):
                    raise ScriptError(f"{tok} takes {want if isinstance(want, int) else ' or '.join(map(str, want))} arguments")
                return self.call(tok, args)
            if tok in self.env:
                return self.env[tok]
            if tok in SERIES:
                if not self.series_ok:   # R10: yearly ratios run over the company's figures, not prices
                    raise ScriptError(f"'{tok}' is a price series; yearly ratios use the company's figures")
                b = self.b
                return {"open": b.o, "high": b.h, "low": b.l, "close": b.c, "volume": b.v, "hl2": (b.h + b.l) / 2,
                        "hlc3": (b.h + b.l + b.c) / 3, "ohlc4": (b.o + b.h + b.l + b.c) / 4}[tok].astype(float)
            raise ScriptError(f"unknown name {tok}")
        raise ScriptError(f"unexpected '{tok}'")

    def call(self, f, a):
        from app.technical.chart.studies import rma, wma
        from app.technical.chart.studies_more import _rsi_of
        L = self._len
        if f == "sma": return sma(a[0], L(a[1]))
        if f == "ema": return ema(a[0], L(a[1]))
        if f == "rma": return rma(a[0], L(a[1]))
        if f == "wma": return wma(a[0], L(a[1]))
        if f == "rsi": return _rsi_of(a[0], L(a[1]))
        if f == "atr":
            if not self.series_ok:
                raise ScriptError("atr needs prices; yearly ratios use the company's figures")
            return atr_series(self.b, L(a[0]), "rma")
        if f == "highest": return _hh(a[0], L(a[1]))
        if f == "lowest": return _ll(a[0], L(a[1]))
        if f == "stdev": return _stdev(a[0], L(a[1]))
        if f == "sum": return _sum(a[0], L(a[1]))
        if f == "change": return _change(a[0], L(a[1]) if len(a) > 1 else 1)
        if f == "roc":
            k = L(a[1]); prev = _shift(a[0], k)
            with np.errstate(divide="ignore", invalid="ignore"):
                return 100 * (a[0] - prev) / np.where(prev == 0, NaN, prev)
        if f == "prev": return _shift(a[0], L(a[1]))
        if f == "abs": return np.abs(a[0])
        if f == "min": return np.fmin(a[0], a[1])
        if f == "max": return np.fmax(a[0], a[1])
        if f == "log":
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.log(np.where(a[0] <= 0, NaN, a[0]))
        if f == "sqrt": return np.sqrt(np.where(a[0] < 0, NaN, a[0]))
        if f == "cross_up": return _cross(a[0], a[1])[0].astype(float)
        if f == "cross_down": return _cross(a[0], a[1])[1].astype(float)
        if f == "nz": return np.where(np.isnan(a[0]), a[1] if len(a) > 1 else 0.0, a[0])
        raise ScriptError(f"unknown function {f}")


def run_script(code: str, b: Bars, fields: dict[str, np.ndarray] | None = None) -> dict[str, np.ndarray]:
    """Lines `name = expression` define a value; `plot name = expression` (or a bare expression) is drawn. Nothing is
    executed but these arithmetic expressions over the candles.

    `fields` (R10, yearly ratios): named series of the same length as `b`, e.g. a company's revenue by fiscal year.
    With them the price series and atr are refused, and the field names cannot be reassigned. Without them nothing
    changes."""
    if len(code) > MAX_CODE:
        raise ScriptError(f"at most {MAX_CODE} characters")
    lines = [x.strip() for x in re.split(r"[\n;]", code) if x.strip() and not x.strip().startswith("//")]
    if not lines:
        raise ScriptError("the script is empty")
    if len(lines) > MAX_LINES:
        raise ScriptError(f"at most {MAX_LINES} lines")
    env: dict[str, np.ndarray] = dict(fields or {})
    plots: dict[str, np.ndarray] = {}
    for k, line in enumerate(lines, 1):
        plot = line.startswith("plot ")
        body = line[5:].strip() if plot else line
        m = re.fullmatch(r"([A-Za-z_]\w*)\s*=(?!=)\s*(.+)", body)
        name, src = (m.group(1), m.group(2)) if m else (f"value{len(plots) + 1}" if len(plots) else "value", body)
        if name in SERIES or name in FUNCS or (fields and name in fields):
            raise ScriptError(f"line {k}: '{name}' is a built-in name")
        try:
            p = _Parser(_tokens(src), env, b, series_ok=fields is None)
            v = p.expr()
            if p.peek() is not None:
                raise ScriptError(f"unexpected '{p.peek()}'")
        except ScriptError as e:
            raise ScriptError(f"line {k}: {e}") from None
        v = np.asarray(v, dtype=float)
        if v.shape != b.c.shape:
            v = np.full(len(b.c), float(v.flat[0]) if v.size else NaN)
        env[name] = v
        if plot or not m:
            plots[name] = v
    if not plots:                                           # nothing marked: draw the last value
        plots[name] = env[name]
    return plots


def _script(b, p):
    pane = "price" if p.get("pane") == "price" else "own"
    return {"lines": run_script(str(p.get("code") or ""), b), "pane": pane}


# ── the list ────────────────────────────────────────────────────────────────────────────────────────────────────────
DIR = {"direction": "both"}
PROFILES = [
    Study("tpo", "Time price opportunity (TPO)", "Profiles", "price", {"sessions": 5, "rows": 30, "period_minutes": 30}, _tpo, intraday_only=True, tab="profiles"),
    Study("session_tpo", "Session TPO", "Profiles", "price", {"sessions": 3, "rows": 30, "period_minutes": 30}, _session_tpo, intraday_only=True, tab="profiles"),
    Study("auto_anchored_vp", "Auto anchored volume profile", "Profiles", "price", {"lookback": 100, "rows": 24}, _auto_anchored_vp, APPROX, tab="profiles"),
    Study("fixed_range_vp_ind", "Fixed range volume profile", "Profiles", "price", {"start": 0, "end": 0, "rows": 24}, _fixed_vp,
          "start/end: candle times (0 = the last 50 candles). " + APPROX, tab="profiles"),
    Study("periodic_vp", "Periodic volume profile", "Profiles", "price", {"period": "auto", "periods": 12, "rows": 24}, _periodic_vp, APPROX, tab="profiles"),
    Study("session_vp", "Session volume profile", "Profiles", "price", {"sessions": 5, "rows": 24}, _session_vp, APPROX, intraday_only=True, tab="profiles"),
    Study("session_vp_hd", "Session volume profile HD", "Profiles", "price", {"sessions": 3, "rows": 70}, _session_vp, APPROX, intraday_only=True, tab="profiles"),
    Study("visible_vp", "Visible range volume profile", "Profiles", "price", {"rows": 30}, _visible_vp, APPROX, tab="profiles"),
]

CHART_KINDS = [("double_top", "Double top"), ("double_bottom", "Double bottom"), ("triple_top", "Triple top"), ("triple_bottom", "Triple bottom"),
               ("head_shoulders", "Head and shoulders"), ("inverse_head_shoulders", "Inverse head and shoulders"), ("bull_flag", "Bullish flag"),
               ("bear_flag", "Bearish flag"), ("bull_pennant", "Bullish pennant"), ("bear_pennant", "Bearish pennant"), ("cup_handle", "Cup and handle"),
               ("inverted_cup_handle", "Inverted cup and handle"), ("rectangle", "Rectangle"), ("ascending_triangle", "Ascending triangle"),
               ("descending_triangle", "Descending triangle"), ("symmetrical_triangle", "Symmetrical triangle"), ("rising_wedge", "Rising wedge"),
               ("falling_wedge", "Falling wedge"), ("elliott_impulse", "Elliott wave")]
PATNOTE = "Patterns describe what the candles did; they are not a forecast. Many fail."


def _pattern_studies() -> list[Study]:
    from app.technical.chart.patterns.candles import RULES
    out = [Study("chart_all", "All chart patterns", "Chart patterns", "price", {}, lambda b, p: _chart_found(b, None), PATNOTE, tab="patterns")]
    out += [Study(f"chart_{k}", name, "Chart patterns", "price", {}, (lambda kk: lambda b, p: _chart_found(b, kk))(k), PATNOTE, tab="patterns") for k, name in CHART_KINDS]
    out.append(Study("cdl_all", "All candlestick patterns", "Candlestick patterns", "price", {}, lambda b, p: _candles_found(b, None), PATNOTE, tab="patterns"))
    out += [Study(f"cdl_{r.id}", r.name, "Candlestick patterns", "price", {}, (lambda rid: lambda b, p: _candles_found(b, rid))(r.id), r.conditions, tab="patterns")
            for r in RULES.values()]
    return out


STRATEGIES = [
    Study("st_bar_updown", "Bar up/down strategy", "Strategies", "price", {**DIR}, _s_bar_updown, tab="strategies"),
    Study("st_bb", "Bollinger Bands strategy", "Strategies", "price", {"length": 20, "mult": 2.0, **DIR}, _s_bb, tab="strategies"),
    Study("st_bb_directed", "Bollinger Bands strategy directed", "Strategies", "price", {"length": 20, "mult": 2.0, "direction": "long"}, _s_bb_directed, tab="strategies"),
    Study("st_channel", "Channel breakout strategy", "Strategies", "price", {"length": 5, **DIR}, _s_channel, tab="strategies"),
    Study("st_consecutive", "Consecutive up/down strategy", "Strategies", "price", {"bars": 3, **DIR}, _s_consecutive, tab="strategies"),
    Study("st_greedy", "Greedy strategy", "Strategies", "price", {**DIR}, _s_greedy, tab="strategies"),
    Study("st_inside", "Inside bar strategy", "Strategies", "price", {**DIR}, _s_inside, tab="strategies"),
    Study("st_keltner", "Keltner channels strategy", "Strategies", "price", {"length": 20, "mult": 1.5, **DIR}, _s_keltner, tab="strategies"),
    Study("st_macd", "MACD strategy", "Strategies", "price", {"fast": 12, "slow": 26, "signal": 9, **DIR}, _s_macd, tab="strategies"),
    Study("st_momentum", "Momentum strategy", "Strategies", "price", {"length": 12, **DIR}, _s_momentum, tab="strategies"),
    Study("st_ma_cross", "Moving average cross strategy", "Strategies", "price", {"length": 9, **DIR}, _s_ma_cross, tab="strategies"),
    Study("st_ma2", "MovingAvg2Line cross strategy", "Strategies", "price", {"fast": 9, "slow": 18, **DIR}, _s_ma2, tab="strategies"),
    Study("st_outside", "Outside bar strategy", "Strategies", "price", {**DIR}, _s_outside, tab="strategies"),
    Study("st_psar", "Parabolic SAR strategy", "Strategies", "price", {"step": 0.02, "max": 0.2, **DIR}, _s_psar, tab="strategies"),
    Study("st_pivot_ext", "Pivot extension strategy", "Strategies", "price", {"left": 4, "right": 2, **DIR}, _s_pivot_ext, tab="strategies"),
    Study("st_pivot_rev", "Pivot reversal strategy", "Strategies", "price", {"left": 4, "right": 2, **DIR}, _s_pivot_rev, tab="strategies"),
    Study("st_price_channel", "Price channel strategy", "Strategies", "price", {"length": 20, **DIR}, _s_price_channel, tab="strategies"),
    Study("st_rsi", "RSI strategy", "Strategies", "price", {"length": 14, "oversold": 30, "overbought": 70, **DIR}, _s_rsi, tab="strategies"),
    Study("st_stoch", "Stochastic slow strategy", "Strategies", "price", {"length": 14, "oversold": 20, "overbought": 80, **DIR}, _s_stoch, tab="strategies"),
    Study("st_supertrend", "Supertrend strategy", "Strategies", "price", {"atr_length": 10, "multiplier": 3.0, **DIR}, _s_supertrend, tab="strategies"),
    Study("st_ratings", "Technical ratings strategy (counts)", "Strategies", "price", {"threshold": 0.1, **DIR}, _s_ratings, tab="strategies"),
    Study("st_volty", "Volty expan close strategy", "Strategies", "price", {"length": 5, "mult": 0.75, **DIR}, _s_volty, tab="strategies"),
]

SCRIPT = Study("script", "My script", "My scripts", "own", {"code": "", "pane": "own", "name": "My script"}, _script,
               "Your own formula; see the examples in My scripts.", tab="scripts")


def w6_studies() -> list[Study]:
    return PROFILES + _pattern_studies() + STRATEGIES + [SCRIPT, OPTIONS_OI]


# ── W12: option open interest on the chart ───────────────────────────────────────────────────────────────────────────
def _options_oi(b, p):
    """Today's option chain from NSE (read now, not stored): the strikes with the most call and put open interest and
    the max-pain strike, as levels across the last candles. NSE keeps no free history of open interest, so this shows
    the current chain only, not OI over time."""
    from app.technical.chart.screens import options
    stock = (b.ctx or {}).get("stock")
    if stock is None:
        raise ValueError("needs the chart's symbol")
    oc = options(stock, None)
    if "error" in oc:
        raise ValueError(oc["error"])
    n = len(b.t)
    i0 = max(0, n - int(p["candles"]))
    seg = lambda price, label, dash=False: {"t0": int(b.t[i0]), "p0": float(price), "t1": int(b.t[-1]), "p1": float(price), "text": label, "dash": dash}
    k = int(p["levels"])
    calls = sorted([r for r in oc["rows"] if r["ce"]], key=lambda r: -r["ce"]["oi"])[:k]
    puts = sorted([r for r in oc["rows"] if r["pe"]], key=lambda r: -r["pe"]["oi"])[:k]
    segs = [seg(r["strike"], f"call OI {r['ce']['oi']:,} @ {r['strike']:g}") for r in calls] + [seg(r["strike"], f"put OI {r['pe']['oi']:,} @ {r['strike']:g}") for r in puts]
    if oc.get("max_pain"):
        segs.append(seg(oc["max_pain"], f"max pain {oc['max_pain']:g}", True))
    return {"segments": segs, "table": [["Expiry", oc["expiry"]], ["PCR (OI)", str(oc["pcr"])], ["Max pain", f"{oc['max_pain']:g}" if oc.get("max_pain") else "—"]]}


OPTIONS_OI = Study("options_oi", "Open interest by strike (today's chain)", "Options", "price", {"levels": 3, "candles": 60}, _options_oi,
                   "From NSE's option chain, read when drawn and never stored: no history of open interest is available.", daily_only=False, tab="options")
