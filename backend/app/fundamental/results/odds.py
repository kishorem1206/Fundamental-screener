"""Results odds: on past results days across the market, how often did stocks in a similar position before the
results beat the market that day? (R13, docs/analysis/trade-reference/IMPLEMENTATION_ROADMAP.md)

**Events.** Every company's quarterly results broadcast since 2021 (`results_broadcasts`, NSE's feeds; R13 backfill),
the earliest broadcast per quarter. The reaction session follows R7: a broadcast at or after 15:30 IST reacts the next
session, otherwise that day.

**Outcome.** Did the stock beat the market on the reaction session? Stock move = close on the reaction session ÷
close on the session before − 1; the market is the equal-weight average daily move of every NSE stock in our prices
(each day's moves clipped at ±25% so a bad print cannot swing it). The Nifty 50's history here only starts in Sep 2023.

**Eight facts known before the results**, all read at the close of the session before the reaction session:
  gap50       close ÷ its 50-day average − 1
  gap200      close ÷ its 200-day average − 1
  rs63        3-month return − the market's
  run20       1-month return − the market's (the run-up into results)
  off_high    close ÷ the highest high of the last 52 weeks − 1
  rsi14       14-day RSI (Wilder)
  vol_ratio   log(20-day average volume ÷ 120-day average volume)
  prev_rel    the stock's relative move on its previous results day (0 when none)

**Model.** Logistic regression on the standardised facts (each clipped at the training set's 1st and 99th percentiles),
a small ridge penalty, fitted on events whose reaction session is more than a year before the latest one. It is then
tested on that last year, which it never saw: the test table (by fifths of the predicted chance, cut points from the
training set) is always shown beside any reading. A stock's reading is the fifth it falls in today and how that fifth
did in the test year, against the base rate.

Display only. This describes how a crowd of past results days went; it is not a forecast for one company and feeds
no score.
"""
from __future__ import annotations

import threading
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.fundamental.results.reaction import sessions_for
from app.prices import breaks

FEATURES = ["gap50", "gap200", "rs63", "run20", "off_high", "rsi14", "vol_ratio", "prev_rel"]
ABOUT = {"gap50": "close vs its 50-day average", "gap200": "close vs its 200-day average", "rs63": "3-month return vs the market",
         "run20": "1-month run-up vs the market", "off_high": "distance below the 52-week high", "rsi14": "14-day RSI",
         "vol_ratio": "recent volume vs usual", "prev_rel": "move vs the market on the previous results day"}
SINCE = date(2021, 1, 1)
CLIP_DAY = 0.25
MAX_MOVE = 0.5                # a results-day move beyond ±50% is treated as a data fault and left out
MIN_STOCKS_A_DAY = 200
TEST_DAYS = 365
RIDGE = 1.0
_LOCK = threading.Lock()


# ── prices and features ───────────────────────────────────────────────────────

def load_prices(db: Session, since: date) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rows = db.execute(text("select stock_id, bar_date, close, high, volume from price_bars_daily where stock_id like 'NSE:%' "
                           "and close is not null and bar_date >= :d"), {"d": since}).all()
    df = breaks.clean_frame(db, pd.DataFrame(rows, columns=["s", "d", "c", "h", "v"]), "s", "d").copy()
    df[["c", "h", "v"]] = df[["c", "h", "v"]].astype(float)
    close = df.pivot(index="d", columns="s", values="c").sort_index()
    keep = close.notna().sum(axis=1) >= MIN_STOCKS_A_DAY             # real sessions only
    close = close[keep]
    high = df.pivot(index="d", columns="s", values="h").reindex(index=close.index, columns=close.columns)
    vol = df.pivot(index="d", columns="s", values="v").reindex(index=close.index, columns=close.columns)
    return close, high, vol


def market_level(close: pd.DataFrame) -> pd.Series:
    r = close.pct_change(fill_method=None).clip(-CLIP_DAY, CLIP_DAY)
    return (1 + r.mean(axis=1).fillna(0)).cumprod()


def _rsi(close: pd.DataFrame, n: int = 14) -> pd.DataFrame:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    down = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / down.replace(0, np.nan))


def features_panel(close: pd.DataFrame, high: pd.DataFrame, vol: pd.DataFrame, market: pd.Series) -> dict[str, pd.DataFrame]:
    """Each value at row t uses rows ≤ t only."""
    m = market.reindex(close.index)
    h = high.where(high.notna(), close)
    return {
        "gap50": close / close.rolling(50, min_periods=45).mean() - 1,
        "gap200": close / close.rolling(200, min_periods=180).mean() - 1,
        "rs63": close.pct_change(63, fill_method=None).sub(m.pct_change(63), axis=0),
        "run20": close.pct_change(20, fill_method=None).sub(m.pct_change(20), axis=0),
        "off_high": close / h.rolling(252, min_periods=126).max() - 1,
        "rsi14": _rsi(close),
        "vol_ratio": np.log(vol.rolling(20, min_periods=15).mean() / vol.rolling(120, min_periods=90).mean()).replace([np.inf, -np.inf], np.nan),
    }


# ── events ────────────────────────────────────────────────────────────────────

def event_table(evts: list[tuple[str, date, datetime]], close: pd.DataFrame, market: pd.Series,
                panel: dict[str, pd.DataFrame]) -> pd.DataFrame:
    days = list(close.index)
    row = {d: i for i, d in enumerate(days)}
    col = {s: j for j, s in enumerate(close.columns)}
    C, M = close.to_numpy(), market.reindex(close.index).to_numpy()
    P = {k: v.to_numpy() for k, v in panel.items()}
    out = []
    for sid, quarter, when in evts:
        j = col.get(sid)
        s = sessions_for(when, days)
        if j is None or s is None:
            continue
        b, o = row[s[0]], row[s[1]]
        cb, co = C[b, j], C[o, j]
        if not (cb > 0 and co > 0):
            continue
        move = co / cb - 1
        rel = move - (M[o] / M[b] - 1)
        out.append({"stock_id": sid, "quarter": quarter, "broadcast": when, "before": s[0], "on": s[1], "move": move, "rel": rel,
                    **{k: P[k][b, j] for k in P}})
    ev = pd.DataFrame(out)
    if ev.empty:
        return ev
    ev = ev.sort_values(["stock_id", "on"]).reset_index(drop=True)
    ev["prev_rel"] = 0.0
    for _, g in ev.groupby("stock_id", sort=False):                  # the previous results day, if over by `before`
        ons, rels, befores = g["on"].tolist(), g["rel"].tolist(), g["before"].tolist()
        for k, idx in enumerate(g.index):
            prior = [rels[i] for i in range(k) if ons[i] <= befores[k]]
            ev.at[idx, "prev_rel"] = prior[-1] if prior else 0.0
    ev["y"] = (ev["rel"] > 0).astype(int)
    return ev


# ── the model ─────────────────────────────────────────────────────────────────

def fit_logistic(X: np.ndarray, y: np.ndarray, ridge: float = RIDGE, iters: int = 50) -> np.ndarray:
    """Newton/IRLS; X without the intercept column. Returns [intercept, coefs...]."""
    A = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(A.shape[1])
    pen = np.eye(A.shape[1]) * ridge
    pen[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-A @ w))
        g = A.T @ (y - p) - pen @ w
        H = (A * (p * (1 - p))[:, None]).T @ A + pen
        step = np.linalg.solve(H, g)
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def predict(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(w[0] + X @ w[1:])))


def auc(y: np.ndarray, p: np.ndarray) -> float | None:
    pos, neg = p[y == 1], p[y == 0]
    if not len(pos) or not len(neg):
        return None
    ranks = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


class Scaler:
    def __init__(self, X: np.ndarray):
        self.lo, self.hi = np.nanpercentile(X, 1, axis=0), np.nanpercentile(X, 99, axis=0)
        Xc = np.clip(X, self.lo, self.hi)
        self.mu, self.sd = np.nanmean(Xc, axis=0), np.nanstd(Xc, axis=0)
        self.sd[self.sd == 0] = 1

    def __call__(self, X: np.ndarray) -> np.ndarray:
        return (np.clip(X, self.lo, self.hi) - self.mu) / self.sd

    def to_json(self) -> dict:
        return {k: getattr(self, k).tolist() for k in ("lo", "hi", "mu", "sd")}

    @classmethod
    def from_json(cls, d: dict) -> "Scaler":
        s = cls.__new__(cls)
        for k in ("lo", "hi", "mu", "sd"):
            setattr(s, k, np.array(d[k]))
        return s


def evaluate(ev: pd.DataFrame) -> dict:
    ev = ev[ev["move"].abs() <= MAX_MOVE].dropna(subset=FEATURES)
    cutoff = ev["on"].max() - timedelta(days=TEST_DAYS)
    train, test = ev[ev["on"] <= cutoff], ev[ev["on"] > cutoff]
    Xtr, ytr = train[FEATURES].to_numpy(float), train["y"].to_numpy()
    sc = Scaler(Xtr)
    w = fit_logistic(sc(Xtr), ytr)
    ptr = predict(w, sc(Xtr))
    cuts = np.quantile(ptr, [0.2, 0.4, 0.6, 0.8]).tolist()
    Xte, yte = test[FEATURES].to_numpy(float), test["y"].to_numpy()
    pte = predict(w, sc(Xte))
    base = float(ytr.mean())
    fifths = []
    for k in range(5):
        lo, hi = ([-np.inf] + cuts)[k], (cuts + [np.inf])[k]
        mtr, mte = (ptr > lo) & (ptr <= hi), (pte > lo) & (pte <= hi)
        fifths.append({"fifth": k + 1, "train_events": int(mtr.sum()), "train_beat": round(float(ytr[mtr].mean()), 4) if mtr.any() else None,
                       "test_events": int(mte.sum()), "test_predicted": round(float(pte[mte].mean()), 4) if mte.any() else None,
                       "test_beat": round(float(yte[mte].mean()), 4) if mte.any() else None})
    return {
        "weights": w.tolist(), "scaler": sc.to_json(), "cuts": cuts,
        "train": {"events": int(len(train)), "from": str(train["on"].min()), "to": str(train["on"].max()), "beat": round(base, 4)},
        "test": {"events": int(len(test)), "from": str(test["on"].min()), "to": str(test["on"].max()), "beat": round(float(yte.mean()), 4) if len(yte) else None,
                 "auc": round(auc(yte, pte), 4) if len(yte) else None,
                 "brier_model": round(float(np.mean((pte - yte) ** 2)), 5) if len(yte) else None,
                 "brier_base": round(float(np.mean((base - yte) ** 2)), 5) if len(yte) else None},
        "fifths": fifths,
        "coefficients": [{"feature": f, "about": ABOUT[f], "weight": round(float(c), 4)} for f, c in zip(FEATURES, w[1:])],
    }


def fifth_of(p: float, cuts: list[float]) -> int:
    return 1 + sum(1 for c in cuts if p > c)


# ── build, cache, per stock ───────────────────────────────────────────────────

def build(db: Session) -> dict:
    from app.fundamental.results.broadcasts import events
    close, high, vol = load_prices(db, SINCE - timedelta(days=400))
    market = market_level(close)
    panel = features_panel(close, high, vol, market)
    ev = event_table(events(db, SINCE), close, market, panel)
    model = evaluate(ev)
    model["market"] = {"dates": [d.isoformat() for d in market.index[-300:]], "level": [float(x) for x in market.iloc[-300:]]}
    model["events_total"] = int(len(ev))
    model["stocks"] = int(ev["stock_id"].nunique())
    model["built"] = date.today().isoformat()
    last = ev.sort_values("on").groupby("stock_id").tail(1)
    model["last_rel"] = {r.stock_id: [str(r.on), round(float(r.rel), 5)] for r in last.itertuples()}
    return model


def _key() -> str:
    return f"results_odds:v1:{date.today().isoformat()}"


def _prepare(key: str) -> None:
    from app.infrastructure.database.client import get_db
    from app.infrastructure.redis.client import cache_delete, cache_set_json
    db = get_db()
    try:
        with _LOCK:
            cache_set_json(key, build(db), 26 * 3600)
    except Exception as exc:  # noqa: BLE001
        from app.logger import logger
        logger.warning("results odds: not built", error=str(exc)[:200])
        db.rollback()
    finally:
        db.close()
        cache_delete(key + ":lock")


def model(wait: bool = False) -> dict | None:
    from app.infrastructure.redis.client import cache_get, cache_get_json, cache_set
    key = _key()
    hit = cache_get_json(key)
    if hit or not wait and cache_get(key + ":lock"):
        return hit
    if wait:
        _prepare(key)
        return cache_get_json(key)
    cache_set(key + ":lock", "1", 600)
    threading.Thread(target=_prepare, args=(key,), name="results-odds", daemon=True).start()
    return None


def stock_now(db: Session, stock_id: str, m: dict) -> dict | None:
    """The eight facts at the latest close, as if results came out after it."""
    rows = db.execute(text("select bar_date, close, high, volume from price_bars_daily where stock_id = :s and close is not null "
                           "order by bar_date desc limit 300"), {"s": stock_id}).all()
    rows = breaks.clean(db, stock_id, rows)
    if len(rows) < 200:
        return None
    df = pd.DataFrame(rows[::-1], columns=["d", "c", "h", "v"]).set_index("d").astype(float)
    mk = pd.Series(m["market"]["level"], index=[date.fromisoformat(d) for d in m["market"]["dates"]])
    idx = df.index.intersection(mk.index)
    if len(idx) < 200:
        return None
    df = df.loc[idx]
    panel = features_panel(df[["c"]].rename(columns={"c": stock_id}), df[["h"]].rename(columns={"h": stock_id}),
                           df[["v"]].rename(columns={"v": stock_id}), mk.loc[idx])
    facts = {k: float(v[stock_id].iloc[-1]) for k, v in panel.items()}
    last = m.get("last_rel", {}).get(stock_id)
    facts["prev_rel"] = last[1] if last else 0.0
    if any(np.isnan(facts[f]) for f in FEATURES):
        return None
    sc = Scaler.from_json(m["scaler"])
    p = float(predict(np.array(m["weights"]), sc(np.array([[facts[f] for f in FEATURES]])))[0])
    k = fifth_of(p, m["cuts"])
    return {"as_of": idx[-1].isoformat(), "facts": {f: round(facts[f], 4) for f in FEATURES}, "chance": round(p, 4), "fifth": k,
            "fifth_row": m["fifths"][k - 1], "previous_results_day": last[0] if last else None}


def for_stock(db: Session, stock_id: str, wait: bool = False) -> dict:
    m = model(wait)
    if not m:
        return {"status": "preparing"}
    nxt = db.execute(text("select board_date from results_calendar where stock_id = :c and board_date >= current_date order by board_date limit 1"),
                     {"c": stock_id}).scalar()
    return {"symbol": stock_id, "now": stock_now(db, stock_id, m), "next_results": nxt.isoformat() if nxt else None,
            "train": m["train"], "test": m["test"], "fifths": m["fifths"], "coefficients": m["coefficients"],
            "events_total": m["events_total"], "stocks": m["stocks"], "built": m["built"],
            "about": {f: ABOUT[f] for f in FEATURES},
            "source": "NSE results broadcast times (results_broadcasts) and NSE daily prices; market = equal-weight average of every NSE stock"}
