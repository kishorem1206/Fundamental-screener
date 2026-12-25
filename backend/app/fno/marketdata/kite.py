"""Zerodha Kite Connect: quotes, candles and the account, read only; cannot trade.

The key and the day's login are the ones in the app's Broker settings (app/fno/accounts.py). Kite ends every session at 06:00 IST.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import threading
import urllib.parse
from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ..analysis.pricing import IST
from .http import Response, Throttle, fetch
from .models import INDICES, ChainSnapshot, DataUnavailable, Future, Login, OptionQuote, Underlying
from .ticker import Ticker

API = "https://api.kite.trade"
# The only paths this client will ever call. Holdings, and everything that places, changes or cancels, are absent on purpose.
# /orders, /gtt/triggers and /alerts are read with GET only: the user allowed it on 23 Dec 2026, for the Orders page.
# Kite places or changes through other paths (/orders/regular, /gtt/triggers/123) or methods, and none of those pass.
# /portfolio/positions is read, never changed: the user allowed it on 23 Dec 2026, for the strategy
# builder and the Positions page, which also shows what was closed today.
# /margins/basket works out the margin a set of trades would need. It is a calculator and places nothing.
# /user/margins/equity is the account's free funds. The user allowed it on 23 Dec 2026, to show Margin available.
READ_PATHS = ("/quote", "/instruments/NFO", "/instruments/BFO", "/user/margins/equity", "/portfolio/positions",
              "/orders", "/gtt/triggers", "/alerts")
SEND_PATHS = ("/margins/basket",)
SPOT_KEYS = {"NIFTY": "NSE:NIFTY 50", "BANKNIFTY": "NSE:NIFTY BANK", "SENSEX": "BSE:SENSEX"}
VIX_KEY = "NSE:INDIA VIX"
HISTORY_PATH = re.compile(r"/instruments/historical/\d+/(5|15|30|60)?minute")  # past candles, read only
HISTORY_DAYS = 60  # the most one-minute history Kite returns per request
BATCH = 450  # Kite allows 500 instruments per quote call


def _exchange(symbol: str) -> str:
    return "BFO" if symbol == "SENSEX" else "NFO"


def _when(text: str | datetime | None) -> datetime | None:
    if not text or isinstance(text, datetime):  # the live feed gives times, /quote gives text
        return text or None
    try:
        ts = datetime.fromisoformat(text)
    except ValueError:
        return None
    ts = ts if ts.tzinfo else ts.replace(tzinfo=IST)
    return ts if ts.year > 2000 else None  # Kite uses 1970 for "never traded"


class KiteData:
    name = "Zerodha Kite"
    has_futures = True

    def __init__(self, login: Callable[[], Login], cache_dir: Path,
                 http: Callable[..., Response] = fetch, clock: Callable[[], datetime] | None = None,
                 throttle: Throttle | None = None, ticker: Ticker | None = None) -> None:
        self._login, self.cache_dir, self.ticker = login, cache_dir, ticker
        self._http, self._now = http, clock or (lambda: datetime.now(IST))
        self._throttle = throttle or Throttle(1.0)
        self._past = throttle or Throttle(0.35)  # past candles have their own limit, 3 a second
        self._instruments: dict[str, tuple[date, dict]] = {}
        self._lock = threading.Lock()
        self._ended: str | None = None  # the session Kite said is over
        self._no_prices: str | None = None  # the session whose key is not allowed quotes
        self._asked: str | None = None  # the session whose key has been tried

    # ---------- login (made in the app's Broker settings) ----------

    def _token(self) -> str | None:
        token = self._login().token
        return token if token != self._ended else None

    @property
    def configured(self) -> bool:
        return self._login().configured

    @property
    def connected(self) -> bool:
        """Logged in: enough for positions, orders, funds and margin."""
        return self._token() is not None

    @property
    def gives_prices(self) -> bool:
        """Logged in with a key that has Zerodha's paid market-data plan. A free key is refused every quote, so it is
        tried once per login, and prices then come from the next source instead of failing."""
        token = self._token()
        if not token:
            return False
        if self._asked != token:
            try:
                self._raw("GET", "/quote", urllib.parse.urlencode({"i": VIX_KEY}))
            except DataUnavailable:
                if self._no_prices != token:
                    return self._token() is not None  # Kite is busy or down, which says nothing about the plan
            self._asked = token
        return self._no_prices != token

    # ---------- transport ----------

    def _call(self, method: str, path: str, query: str = "", body: bytes | None = None,
              auth: bool = True) -> dict:
        r = self._raw(method, path, query, body, auth)
        return r.json()

    def _raw(self, method: str, path: str, query: str = "", body: bytes | None = None,
             auth: bool = True) -> Response:
        past = method == "GET" and HISTORY_PATH.fullmatch(path)
        if not past and path not in {"GET": READ_PATHS, "POST": SEND_PATHS}.get(method, ()):
            raise ValueError(f"{path} is not a market-data endpoint")
        headers = {"X-Kite-Version": "3", **({"Content-Type": "application/json"} if body and body[:1] == b"[" else {})}
        if auth:
            login, token = self._login(), self._token()
            if not token:
                raise DataUnavailable("Kite is not logged in for today.")
            headers["Authorization"] = f"token {login.key}:{token}"
        (self._past if past else self._throttle).wait()
        try:
            r = self._http(method, f"{API}{path}{'?' + query if query else ''}", headers, body)
        except OSError as e:
            raise DataUnavailable(f"Kite could not be reached ({e}).") from e
        if r.status == 200:
            return r
        error = r.json()
        if error.get("error_type") == "TokenException":
            if auth:
                self._ended = token
            raise DataUnavailable("The Kite login has expired. Log in again.")
        if error.get("error_type") == "PermissionException" and (past or path == "/quote"):
            self._no_prices = token
            raise DataUnavailable("This Kite key has no market-data plan, so Kite gives it no prices.")
        if r.status == 429:
            raise DataUnavailable("Kite is limiting requests. It will retry shortly.")
        raise DataUnavailable(f"Kite returned an error: {error.get('message') or r.status}")

    # ---------- market data ----------

    def _book(self, exchange: str) -> dict:
        """Contracts for one exchange: {underlying: {"options": {expiry: [row]}, "futures": [row]}}."""
        today = self._now().date()
        with self._lock:
            held = self._instruments.get(exchange)
            if held and held[0] == today:
                return held[1]
            path = self.cache_dir / f"kite_{exchange}_{today}.csv"
            if path.exists():
                text = path.read_text()
            else:
                text = self._raw("GET", f"/instruments/{exchange}").body.decode()
                if not text.startswith("instrument_token,"):
                    raise DataUnavailable("Kite's instrument list was not in the expected format.")
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                for old in self.cache_dir.glob(f"kite_{exchange}_*.csv"):
                    old.unlink()
                path.write_text(text)
            book: dict = defaultdict(lambda: {"options": defaultdict(list), "futures": []})
            for row in csv.DictReader(io.StringIO(text)):
                if not row["expiry"] or date.fromisoformat(row["expiry"]) < today:
                    continue
                if row["instrument_type"] in ("CE", "PE"):
                    book[row["name"]]["options"][date.fromisoformat(row["expiry"])].append(row)
                elif row["instrument_type"] == "FUT":
                    book[row["name"]]["futures"].append(row)
            self._instruments[exchange] = (today, dict(book))
            return self._instruments[exchange][1]

    def _entry(self, symbol: str) -> dict:
        entry = self._book(_exchange(symbol)).get(symbol)
        if not entry or not entry["options"]:
            raise DataUnavailable(f"Kite lists no options for {symbol}.")
        return entry

    def underlyings(self) -> list[Underlying]:
        # Anything with an index-style name that is not in our three is left out: its spot
        # symbol differs from its option symbol, so it needs an explicit mapping first.
        other_indices = {"FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "NIFTYFPI"}
        stocks = sorted(s for s, e in self._book("NFO").items()
                        if e["options"] and s not in INDICES and s not in other_indices)
        return [Underlying(s, "index") for s in INDICES] + [Underlying(s, "stock") for s in stocks]

    def expiries(self, symbol: str) -> list[date]:
        return sorted(self._entry(symbol)["options"])

    def _quotes(self, keys: list[str], follow: dict[str, int] | None = None) -> dict:
        """`follow` keeps them up to date from Zerodha's live feed afterwards, for what a page asks again and again. It holds
        Kite's numbers where they are known; the first answer gives the others."""
        live = self.ticker if follow is not None else None
        held = live.read(keys) if live else {}
        out: dict = {k: q for k, q in held.items() if q}
        keys = [k for k in keys if k not in held]
        for i in range(0, len(keys), BATCH):
            query = urllib.parse.urlencode([("i", k) for k in keys[i:i + BATCH]])
            out.update(self._call("GET", "/quote", query).get("data") or {})
        if live and keys:
            live.follow({k: (int(token), out.get(k)) for k in keys if (token := (out.get(k) or {}).get("instrument_token") or follow.get(k))})
        return out

    @property
    def streaming(self) -> bool:
        """The live feed is bringing prices as they change, so a page may ask every second."""
        return bool(self.ticker and self.ticker.streaming)

    def spots(self, symbols: list[str]) -> dict[str, tuple[float, float | None]]:
        """symbol -> (last price, previous close) of the index or share itself."""
        keys = {SPOT_KEYS.get(s, f"NSE:{s}"): s for s in symbols}
        return {keys[k]: (q["last_price"], (q.get("ohlc") or {}).get("close") or None)
                for k, q in self._quotes(list(keys)).items() if k in keys and q.get("last_price")}

    def days(self, symbols: list[str], follow: bool = False) -> dict[str, dict]:
        """symbol -> today's candle of the index or share so far, with the close before, the shares traded and Kite's number for it."""
        keys = {SPOT_KEYS.get(s, f"NSE:{s}"): s for s in symbols}
        out = {}
        for k, q in self._quotes(list(keys), {} if follow else None).items():
            day, at = q.get("ohlc") or {}, _when(q.get("timestamp"))
            if k in keys and at and q.get("last_price") and all(day.get(x) for x in ("open", "high", "low")):
                out[keys[k]] = {"day": at.date().isoformat(), "bar": (day["open"], max(day["high"], q["last_price"]), min(day["low"], q["last_price"]), q["last_price"]),
                                "before": day.get("close") or None, "volume": int(q.get("volume") or 0), "token": int(q.get("instrument_token") or 0)}
        return out

    def month(self, symbols: list[str], month: str) -> dict[str, dict]:
        """symbol -> its future expiring in `month` (such as 2026-12) now, the CE and PE at the strike nearest to it, and the open
        interest of its first three futures."""
        listed, others, out = {}, {}, {}
        for s in symbols:
            entry = self._book(_exchange(s)).get(s) or {"options": {}, "futures": []}
            row = next((r for r in entry["futures"] if r["expiry"][:7] == month), None)
            if row:
                listed[f"{_exchange(s)}:{row['tradingsymbol']}"] = s, row, entry["options"].get(date.fromisoformat(row["expiry"]), [])
                others |= {f"{_exchange(s)}:{r['tradingsymbol']}": (s, r["expiry"]) for r in sorted(entry["futures"], key=lambda r: r["expiry"])[:3]}
        near, quotes, ois = {}, self._quotes(list(listed | others)), defaultdict(dict)
        for k, (s, expiry) in others.items():
            if k in quotes:
                ois[s][expiry] = int(quotes[k].get("oi") or 0)
        for k, q in quotes.items():
            if k not in listed or not q.get("last_price"):
                continue
            s, row, options = listed[k]
            at = _when(q.get("timestamp"))
            out[s] = {"expiry": row["expiry"], "at": at or self._now(), "price": q["last_price"], "before": (q.get("ohlc") or {}).get("close") or None, "oi": int(q.get("oi") or 0),
                      "ois": ois[s], "strike": None, "CE": None, "PE": None}
            sides: dict[float, dict[str, str]] = defaultdict(dict)
            for r in options:
                sides[float(r["strike"])][r["instrument_type"]] = r["tradingsymbol"]
            strike = min((x for x, v in sides.items() if len(v) == 2), key=lambda x: abs(x - q["last_price"]), default=None)  # noqa: B023
            if strike is not None:
                out[s]["strike"] = strike
                near |= {f"{_exchange(s)}:{name}": (s, side) for side, name in sides[strike].items()}
        for k, q in self._quotes(list(near)).items():
            if k in near:
                depth = q.get("depth") or {}
                bid, ask = ((depth.get(side) or [{}])[0].get("price") or None for side in ("buy", "sell"))
                s, side = near[k]
                out[s][side] = (bid + ask) / 2 if bid and ask and bid <= ask else q.get("last_price") or None
        return out

    def hours(self, token: int, since: date, until: date) -> list[tuple[datetime, float, float, float, float]]:
        """(start, open, high, low, close) of each hour, oldest first."""
        query = urllib.parse.urlencode({"from": f"{since} 00:00:00", "to": f"{until} 23:59:59"})
        data = self._call("GET", f"/instruments/historical/{token}/60minute", query).get("data") or {}
        return [(datetime.fromisoformat(c[0]), *c[1:5]) for c in data.get("candles") or []]

    def futures(self, symbol: str) -> list[Future]:
        exchange = _exchange(symbol)
        rows = sorted(self._entry(symbol)["futures"], key=lambda r: r["expiry"])
        numbers = {f"{exchange}:{r['tradingsymbol']}": int(r["instrument_token"]) for r in rows}
        data = self._quotes(list(numbers), numbers) if rows else {}
        return [Future(r["tradingsymbol"], q["last_price"], date.fromisoformat(r["expiry"]), int(r["lot_size"]),
                       (q.get("ohlc") or {}).get("close") or None, int(q.get("oi") or 0))
                for r in rows if (q := data.get(f"{exchange}:{r['tradingsymbol']}") or {}).get("last_price")]

    def _contract(self, symbol: str, right: str, strike: float, expiry: date) -> dict:
        entry = self._entry(symbol)
        rows = entry["futures"] if right == "FUT" else entry["options"].get(expiry, [])
        for r in rows:
            if date.fromisoformat(r["expiry"]) == expiry and (right == "FUT" or (r["instrument_type"] == right and float(r["strike"]) == strike)):
                return r
        raise DataUnavailable(f"Kite does not list {symbol} {expiry:%d %b} {'future' if right == 'FUT' else f'{strike:g} {right}'}.")

    def margin(self, symbol: str, legs: list[tuple[str, float, date, str, int]]) -> dict[str, float]:
        """What the broker would block for (right, strike, expiry, side, shares) held together, and while they are being placed."""
        basket = [{"exchange": _exchange(symbol), "tradingsymbol": self._contract(symbol, right, strike, expiry)["tradingsymbol"],
                   "transaction_type": side, "variety": "regular", "product": "NRML", "order_type": "MARKET", "quantity": shares,
                   "price": 0, "trigger_price": 0} for right, strike, expiry, side, shares in legs]
        data = self._call("POST", "/margins/basket", "consider_positions=false&mode=compact", json.dumps(basket).encode()).get("data") or {}
        try:
            return {"final": float(data["final"]["total"]), "initial": float(data["initial"]["total"])}
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable("Kite did not return a margin figure.") from e

    def funds(self) -> dict[str, float]:
        """Free funds of the logged-in account in the equity and F&O segment. Nothing else of the reply is kept."""
        data = self._call("GET", "/user/margins/equity").get("data") or {}
        try:
            return {"available": float(data["net"])}
        except (KeyError, TypeError, ValueError) as e:
            raise DataUnavailable("Kite did not return the free funds.") from e

    def positions(self, closed: bool = False) -> dict:
        """Open option and futures positions in the symbols this app covers. Quantities are in shares, sold ones minus.
        `others` counts open F&O positions in anything else. With `closed`, those closed today are in it too, and each
        row has the profit already booked and the shares and value bought and sold today; `shares` are the day's
        intraday trades in shares themselves."""
        data = self._call("GET", "/portfolio/positions").get("data") or {}
        if not isinstance(data.get("net"), list):
            raise DataUnavailable("Kite did not return the open positions.")
        held = [p for p in data["net"] if p.get("exchange") in ("NFO", "BFO") and (p.get("quantity") or closed)]
        known = {(x, r["tradingsymbol"]): (name, r) for x in {p["exchange"] for p in held} for name, e in self._book(x).items()
                 for r in (*(r for some in e["options"].values() for r in some), *e["futures"])}
        covered = {u.symbol for u in self.underlyings()} if held else set()
        out = []
        for p in held:
            name, r = known.get((p["exchange"], p["tradingsymbol"]), (None, None))
            if name not in covered or p["exchange"] != _exchange(name):
                continue
            right = r["instrument_type"]
            out.append({"symbol": name, "right": right, "strike": 0.0 if right == "FUT" else float(r["strike"]), "expiry": date.fromisoformat(r["expiry"]),
                        "lot_size": int(r["lot_size"]), "quantity": int(p["quantity"]), "average": float(p.get("average_price") or 0),
                        "last": float(p.get("last_price") or 0) or None, "pnl": float(p.get("pnl") or 0), "product": str(p.get("product") or "")})
            if closed:
                worth = lambda k: float(p.get(k) or 0)  # noqa: B023, E731
                out[-1] |= {"booked": worth("sell_value") - worth("buy_value") + out[-1]["quantity"] * out[-1]["average"],
                            "today": {side: (int(worth(f"day_{side}_quantity")), worth(f"day_{side}_value")) for side in ("buy", "sell")}}
        shares = [{"symbol": p["tradingsymbol"], "quantity": int(p.get("quantity") or 0), "average": float(p.get("average_price") or 0),
                   "last": float(p.get("last_price") or 0) or None,
                   "booked": float(p.get("sell_value") or 0) - float(p.get("buy_value") or 0) + int(p.get("quantity") or 0) * float(p.get("average_price") or 0)}
                  for p in data["net"] if closed and p.get("exchange") in ("NSE", "BSE") and p.get("product") == "MIS"]
        return {"shares": sorted(shares, key=lambda x: x["symbol"]), "rows": sorted(out, key=lambda x: (x["symbol"], x["expiry"], x["strike"], x["right"])),
                "others": sum(bool(p.get("quantity")) for p in held) - sum(bool(x["quantity"]) for x in out)}

    def priced(self, positions: dict) -> dict:
        """`positions(closed=True)` with the open contracts at their price of this second, where the live feed has it."""
        numbers = {}
        for i, p in enumerate(positions["rows"]):
            if p["quantity"]:
                r = self._contract(p["symbol"], p["right"], p["strike"], p["expiry"])
                numbers[f"{_exchange(p['symbol'])}:{r['tradingsymbol']}"] = i, int(r["instrument_token"])
        if not (self.ticker and numbers and self.gives_prices):
            return positions
        try:
            got = self._quotes(list(numbers), {k: token for k, (_, token) in numbers.items()})
        except DataUnavailable:
            return positions  # with the prices Kite gave beside them
        rows = list(positions["rows"])
        for k, (i, _) in numbers.items():
            if last := (got.get(k) or {}).get("last_price"):
                rows[i] = {**rows[i], "last": last}
        return {**positions, "rows": rows}

    def _named(self, keys: set[tuple[str, str]]) -> dict[tuple[str, str], dict]:
        """(exchange, Kite's code) -> which contract that is, for futures and options of any name."""
        return {(x, r["tradingsymbol"]): {"symbol": name, "right": r["instrument_type"], "strike": 0.0 if r["instrument_type"] == "FUT" else float(r["strike"]), "expiry": date.fromisoformat(r["expiry"]), "lot_size": int(r["lot_size"])}
                for x in {x for x, _ in keys} & {"NFO", "BFO"} for name, e in self._book(x).items()
                for r in (*(r for some in e["options"].values() for r in some), *e["futures"]) if (x, r["tradingsymbol"]) in keys}

    def _listed(self, path: str, what: str, query: str = "") -> list[dict]:
        data = self._call("GET", path, query).get("data")
        if not isinstance(data, list):
            raise DataUnavailable(f"Kite did not return {what}.")
        return data

    def _instrument(self, row: dict, named: dict, last: dict | None = None) -> dict:
        key = row.get("exchange") or "", row.get("tradingsymbol") or ""
        blank = {"symbol": key[1], "right": None, "strike": None, "expiry": None, "lot_size": None}
        return {**(named.get(key) or blank), "exchange": key[0], "last": (last or {}).get(":".join(key), {}).get("last_price") or None}

    def day_orders(self) -> list[dict]:
        """Today's orders of the account, newest first. Quantities are in shares. Kite forgets them overnight."""
        rows = self._listed("/orders", "the day's orders")
        keys = {(r.get("exchange") or "", r.get("tradingsymbol") or "") for r in rows}
        named, last, out = self._named(keys), self._quotes([":".join(k) for k in sorted(keys)]) if keys else {}, []
        for r in rows:
            status, worth = str(r.get("status") or ""), lambda k: float(r.get(k) or 0) or None  # noqa: B023, E731
            state = {"COMPLETE": "done", "CANCELLED": "cancelled", "REJECTED": "rejected"}.get(status, "waiting" if status == "TRIGGER PENDING" else "open")
            out.append({**self._instrument(r, named, last), "id": str(r.get("order_id")), "at": _when(r.get("order_timestamp")), "side": r.get("transaction_type"), "product": r.get("product") or "",
                        "kind": r.get("order_type") or "", "variety": r.get("variety") or "", "quantity": int(r.get("quantity") or 0), "filled": int(r.get("filled_quantity") or 0),
                        "price": worth("price"), "trigger": worth("trigger_price"), "average": worth("average_price"), "state": state, "message": r.get("status_message") or None})
        return sorted(out, key=lambda x: (x["at"] is not None, x["at"] and x["at"].timestamp(), x["id"]), reverse=True)

    def stops(self) -> list[dict]:
        """GTT: orders Kite holds until a price is reached. Finished ones stay in Kite's list for about a week."""
        rows = self._listed("/gtt/triggers", "the stop-loss orders")
        of = [r.get("condition") or {} for r in rows]
        keys = {(c.get("exchange") or "", c.get("tradingsymbol") or "") for c in of}
        named, last = self._named(keys), self._quotes([":".join(k) for k in sorted(keys)]) if keys else {}
        out = [{**self._instrument(c, named, last), "id": str(r.get("id")), "status": r.get("status") or "", "at": _when(r.get("created_at")), "until": _when(r.get("expires_at")), "triggers": [float(v) for v in c.get("trigger_values") or []],
                "legs": [{"side": o.get("transaction_type"), "quantity": int(o.get("quantity") or 0), "price": float(o.get("price") or 0) or None, "product": o.get("product") or "",
                          "message": ((o.get("result") or {}).get("order_result") or {}).get("rejection_reason") or None} for o in r.get("orders") or []]} for r, c in zip(rows, of)]
        return sorted(out, key=lambda x: (x["status"] == "active", x["at"] is not None, x["at"] and x["at"].timestamp()), reverse=True)

    def price_alerts(self) -> list[dict]:
        """The account's alerts. Those of type `ato` place orders when their condition comes true."""
        rows = [r for r in self._listed("/alerts", "the alerts") if r.get("status") != "deleted"]
        items = [(r.get("basket") or {}).get("items") or [] for r in rows]
        named = self._named({(x.get("exchange") or "", x.get("tradingsymbol") or "") for r, some in zip(rows, items) for x in (*some, {"exchange": r.get("lhs_exchange"), "tradingsymbol": r.get("lhs_tradingsymbol")})})
        side = lambda r, p: {"exchange": r.get(f"{p}_exchange") or "", "symbol": r.get(f"{p}_tradingsymbol") or "", "of": r.get(f"{p}_attribute") or ""}  # noqa: E731
        return [{"id": str(r.get("uuid")), "name": r.get("name") or r.get("lhs_tradingsymbol") or "", "acts": r.get("type") == "ato", "enabled": r.get("status") == "enabled", "why": r.get("disabled_reason") or None,
                 "left": side(r, "lhs"), "operator": r.get("operator") or "", "right": side(r, "rhs") if r.get("rhs_type") == "instrument" else None, "value": None if r.get("rhs_type") == "instrument" else float(r.get("rhs_constant") or 0),
                 "count": int(r.get("alert_count") or 0), "at": _when(r.get("created_at")), "changed": _when(r.get("updated_at")),
                 "legs": [{**self._instrument(x, named), "side": (p := x.get("params") or {}).get("transaction_type"), "quantity": int(p.get("quantity") or 0), "price": float(p.get("price") or 0) or None, "product": p.get("product") or "", "kind": p.get("order_type") or ""} for x in some]}
                for r, some in zip(rows, items)]

    def tokens(self, symbol: str) -> dict[str, int]:
        """Kite's numbers for the index or share itself and for India VIX."""
        keys = {"spot": SPOT_KEYS.get(symbol, f"NSE:{symbol}"), "vix": VIX_KEY}
        quotes = self._quotes(list(keys.values()))
        found = {name: int(t) for name, key in keys.items() if (t := (quotes.get(key) or {}).get("instrument_token"))}
        if "spot" not in found:
            raise DataUnavailable(f"Kite does not know {symbol}.")
        return found

    def contract_tokens(self, symbol: str) -> dict[tuple[str, float, str], int]:
        """(expiry, strike, CE | PE | FUT) -> Kite's number, for every listed contract. A future has strike 0."""
        entry = self._entry(symbol)
        rows = [r for some in entry["options"].values() for r in some] + entry["futures"]
        return {(r["expiry"], float(r["strike"] or 0) if r["instrument_type"] != "FUT" else 0.0, r["instrument_type"]): int(r["instrument_token"]) for r in rows}

    def past(self, token: int, minutes: int, since: date, until: date) -> list[tuple[datetime, float, int, int]]:
        """(start, close, volume, open interest) of each candle in which it traded, oldest first."""
        query = urllib.parse.urlencode({"from": f"{since} 00:00:00", "to": f"{until} 23:59:59", "oi": 1})
        data = self._call("GET", f"/instruments/historical/{token}/{'' if minutes == 1 else minutes}minute", query).get("data") or {}
        return [(datetime.fromisoformat(c[0]), c[4], int(c[5] or 0), int(c[6] or 0) if len(c) > 6 else 0) for c in data.get("candles") or []]

    def contract_closes(self, symbol: str, right: str, strike: float, expiry: date, since: date, until: date) -> list[tuple[datetime, float]]:
        """15-minute closes of one contract, oldest first."""
        token = int(self._contract(symbol, right, strike, expiry)["instrument_token"])
        query = urllib.parse.urlencode({"from": f"{since} 00:00:00", "to": f"{until} 23:59:59"})
        data = self._call("GET", f"/instruments/historical/{token}/15minute", query).get("data") or {}
        return [(datetime.fromisoformat(t), close) for t, _, _, _, close, *_ in data.get("candles") or []]

    def candles(self, symbol: str, since: date, until: date) -> list[tuple]:
        """One-minute candles of the index or share: (time, open, high, low, close, volume), oldest first."""
        key = SPOT_KEYS.get(symbol, f"NSE:{symbol}")
        token = (self._quotes([key]).get(key) or {}).get("instrument_token")
        if not token:
            raise DataUnavailable(f"Kite does not know {symbol}.")
        out: list[tuple] = []
        while since <= until:
            end = min(since + timedelta(days=HISTORY_DAYS - 1), until)
            query = urllib.parse.urlencode({"from": f"{since} 00:00:00", "to": f"{end} 23:59:59"})
            data = self._call("GET", f"/instruments/historical/{int(token)}/minute", query).get("data") or {}
            out += [(datetime.fromisoformat(t), *rest[:5]) for t, *rest in data.get("candles") or []]
            since = end + timedelta(days=1)
        return out

    def chain(self, symbol: str, expiry: date) -> ChainSnapshot:
        entry = self._entry(symbol)
        contracts = entry["options"].get(expiry)
        if not contracts:
            raise DataUnavailable(f"Kite lists no {symbol} options expiring {expiry}.")
        exchange = _exchange(symbol)
        spot_key = SPOT_KEYS.get(symbol, f"NSE:{symbol}")
        futures = sorted(entry["futures"], key=lambda r: r["expiry"])
        # The future that expires with this chain if there is one, otherwise the nearest after it.
        future = next((f for f in futures if date.fromisoformat(f["expiry"]) >= expiry), None)
        numbers = {f"{exchange}:{c['tradingsymbol']}": int(c["instrument_token"]) for c in (*contracts, *([future] if future else []))}
        keys = [spot_key, *numbers]
        if symbol in INDICES:
            keys.append(VIX_KEY)
        data = self._quotes(keys, numbers)
        spot = data.get(spot_key)
        if not spot or not spot.get("last_price"):
            raise DataUnavailable(f"Kite has no price for {symbol} right now.")

        quotes, stamps = [], []
        for c in contracts:
            q = data.get(f"{exchange}:{c['tradingsymbol']}")
            if not q:
                continue  # Kite omits instruments that have never traded
            depth = q.get("depth") or {}
            best = lambda side: (depth.get(side) or [{}])[0].get("price") or None  # noqa: E731
            stamp = _when(q.get("timestamp"))
            if stamp:
                stamps.append(stamp)
            quotes.append(OptionQuote(
                symbol=c["tradingsymbol"], strike=float(c["strike"]), right=c["instrument_type"],
                lot_size=int(c["lot_size"]), ltp=q.get("last_price") or None, bid=best("buy"), ask=best("sell"),
                volume=int(q.get("volume") or 0), oi=int(q.get("oi") or 0),
                prev_close=(q.get("ohlc") or {}).get("close") or None,
                last_trade_time=_when(q.get("last_trade_time"))))
        if not quotes:
            raise DataUnavailable(f"Kite has no quotes for {symbol} expiring {expiry}.")
        fut = data.get(f"{exchange}:{future['tradingsymbol']}") if future else None
        return ChainSnapshot(
            underlying=symbol, source=self.name, live=True, streaming=self.streaming,
            # Exchange time, not wall-clock time: after hours this stays at the close.
            captured_at=max(stamps) if stamps else self._now(),
            expiry=expiry, expiries=tuple(self.expiries(symbol)), spot=spot["last_price"],
            prev_close=(spot.get("ohlc") or {}).get("close") or None, quotes=tuple(quotes),
            future=Future(future["tradingsymbol"], fut["last_price"], date.fromisoformat(future["expiry"]))
            if fut and fut.get("last_price") else None,
            vix=(data.get(VIX_KEY) or {}).get("last_price") or None,
            vix_prev=((data.get(VIX_KEY) or {}).get("ohlc") or {}).get("close") or None,
            today=day if all(day := tuple((spot.get("ohlc") or {}).get(k) for k in ("open", "high", "low"))) else None)
