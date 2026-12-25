"""Every background job and step in plain words: what it does, when, how long it takes the first time, and how to read
its result (the Background jobs page; user, 25 Dec 2026).

A step is known by its module, as in the job lists; its arguments count only where they change what it does.
`seconds`: a measured time, used until the record holds some (ledger.usual_seconds). None: never measured.
"""
from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from app.jobs import ledger

Result = tuple[int | None, str]                 # stocks gone through, work done


@dataclass(frozen=True)
class Step:
    name: str
    does: str
    seconds: float | None = None
    unit: str = "stocks"
    read: Callable[[dict, str], Result] | None = None


@dataclass(frozen=True)
class Job:
    name: str
    when: str
    does: str
    where: str
    popup: bool = True                          # shown over the pages while it runs; not for what runs all day


def _n(x) -> str:
    """12,34,567 as in the rest of the app."""
    s = str(int(x or 0))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    return re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail


def _of(stocks: str | None, text: str) -> Callable[[dict, str], Result]:
    """`text` with {keys} of the printed result."""
    def read(d: dict, _: str) -> Result:
        return (int(d[stocks]) if stocks else None), re.sub(r"\{(\w+)\}", lambda m: _n(d[m[1]]), text)
    return read


def _scan(d: dict, text: str) -> Result:
    if m := re.search(r"scan: (\{.*\})", text):             # the Bollinger scan prints its watch list after it
        d = ast.literal_eval(m[1])
    failed = f", {_n(d['failed'])} could not be read" if d.get("failed") else ""
    return d["stocks"], f"{_n(d['rows'])} readings stored{failed}"


def _prices(d: dict, _: str) -> Result:
    s = d.get("stocks") or {}
    rebuilt = len(s.get("rebuilt_for_adjustment") or [])
    more = f", {rebuilt} adjusted for a split, bonus or dividend" if rebuilt else ""
    return ((d.get("coverage") or {}).get("stocks") or {}).get("count"), f"{_n(s.get('bars_appended'))} daily prices added{more}"


def _setups(d: dict, _: str) -> Result:
    methods = [v for v in d.values() if isinstance(v, dict)]
    return max(v["stocks"] for v in methods), f"{len(methods)} methods read, prices to {d['day']}"


def _bhavcopy(d: dict, _: str) -> Result:
    return None, f"{d['fetched']} new day{'s' if d['fetched'] != 1 else ''} stored" if d["fetched"] else "No new file"


def _risk(_: dict, text: str) -> Result:
    new, letters = re.search(r"'new_orders': (\d+)", text), re.search(r"CREDIT: \{'letters': (\d+)", text)
    return None, ", ".join(x for x in (f"{_n(new[1])} new SEBI orders" if new else "", f"{_n(letters[1])} rating letters" if letters else "") if x)


def _actions(_: dict, text: str) -> Result:
    m = re.search(r"ACTIONS DONE: (\d+) stocks read, (\d+) actions stored", text)
    return (int(m[1]), f"{_n(m[2])} splits, bonuses and dividends stored") if m else (None, "")


def _kpis(d: dict, _: str) -> Result:
    return None, f"{_n(d.get('READ', 0))} filings read, {_n(d['due'])} were waiting"


def _results(d: dict, text: str) -> Result:
    m = re.search(r"due: \d+ meetings, (\d+) stocks to read", text)
    return (int(m[1]) if m else None), f"{_n(d.get('DONE', 0))} new results read"


def _listings(d: dict, _: str) -> Result:
    new, more = d["added"], len(d["added"]) - 6
    names = ": " + ", ".join(new[:6]) + (f" and {more} more" if more > 0 else "") if new else ""
    later = f", {_n(d['failed'])} could not be read and will be tried again" if d["failed"] else ""
    return None, f"{_n(d['candidates'])} listings checked, {_n(len(new)) if new else 'no'} new compan{'y' if len(new) == 1 else 'ies'}{names}{later}"


def _imports(d: dict, _: str) -> Result:
    return None, f"{_n(d['imported'])} accounts imported"


STEPS: dict[str, Step] = {
    "app.markets.daily.runner": Step("NSE's daily file", "Downloads NSE's price and delivery file for every session not stored yet, and the index closes.", 20, "days", _bhavcopy),
    "app.prices.runner": Step("Daily prices", "Adds each stock's final open, high, low, close and volume, and adjusts older prices for splits, bonuses and rights.", 57, "stocks", _prices),
    "app.prices.runner --shares": Step("Share counts", "Reads each company's issued shares from NSE, for market value.", None, "stocks", lambda d, _: (d.get("updated"), f"{_n(d.get('updated'))} share counts updated")),
    "scripts.refresh_price_scores": Step("Relative strength and technical scores", "Scores every stock's price against the market and refreshes the decisions built on it.", 40, "stocks",
                                         lambda _, t: (lambda m: (int(m[1]), f"{_n(m[2])} scores changed") if m else (None, ""))(re.search(r"PRICE SCORES: (\d+) stocks, (\d+)", t))),
    "app.canslim.runner": Step("CANSLIM", "Scores every stock on the seven CANSLIM letters.", 30, "stocks", _of("stocks", "{with_canslim} stocks scored")),
    "app.technical.stages.runner": Step("Stages", "Works out each stock's Weinstein stage from weekly prices.", 100, "stocks", _of("stocks", "{stocks} stages stored")),
    "app.technical.trendlines.runner": Step("Trendline pressure", "Finds the falling lines each stock is pressing against, daily and weekly.", 100, "stocks", _of("stocks", "{lines} lines stored")),
    "app.markets.structure.runner": Step("Market structure", "Works out sector rotation and market breadth.", 25, "indices", _of(None, "{indices} indices, {readings} readings stored")),
    "app.convergence.runner": Step("Combined score", "Puts quality, trend, strength, price and risk together for every stock.", 10, "stocks", _of("stocks", "{stocks} stocks rated")),
    "app.technical.bollinger.gapfill": Step("Missing 5-minute days", "Fills days the app was off with Yahoo's 5-minute prices.", None, "stocks", _of("stocks_with_gaps", "{days} missing days looked for")),
    "app.technical.bollinger.yahoo_bars": Step("5-minute prices", "Replaces the approximate 5-minute candles built from NSE's minute prices with Yahoo's real ones, for the last 5 sessions.", 104, "stocks",
                                               _of("stocks", "{candles} candles stored")),
    "app.technical.bollinger.scan": Step("Bollinger scan", "Reads the Bollinger Bands on ten timeframes, 5 minutes to a month.", 110, "stocks", _scan),
    "app.technical.mtf.scan": Step("RSI and MACD scan", "Reads RSI and MACD on ten timeframes.", 135, "stocks", _scan),
    "app.technical.elliott.scan": Step("Elliott Wave scan", "Counts waves on five timeframes, 1 hour to a month.", 122, "stocks", _scan),
    "app.technical.setups.scan": Step("Setups scan", "Checks every stock against the seven named methods.", 30, "stocks", _setups),
    "app.technical.opportunities.structure_job": Step("Daily structure", "Finds each stock's recent highs, lows, ranges and volume, for the Opportunities lists.", 8, "stocks", _of("stocks", "{stored} stocks stored")),
    "app.technical.opportunities.build": Step("Opportunities lists", "Builds the day's lists from all the scans and saves them.", 12, "stocks", _of(None, "{rows} list entries saved")),
    "app.portfolio.nightly": Step("Broker imports", "Brings in the day's trades and holdings from the connected brokers (read only).", None, "accounts", _imports),
    "app.fundamental.results.runner": Step("New results", "Re-reads the companies that reported the day before, and their scores.", None, "stocks", _results),
    "app.fundamental.results.estimates": Step("Estimates before results", "Notes what analysts expect from companies about to report.", None, "meetings", _of(None, "{past_meetings} past meetings checked")),
    "app.markets.macro.runner": Step("Macro, flows and news", "Updates interest rates, inflation, foreign flows and the news.", None, "sources"),
    "app.fundamental.company_kpis.runner": Step("Company KPIs", "Reads key figures from new filings with a free AI model, within its daily limit.", None, "filings", _kpis),
    "app.fundamental.results.full_analysis": Step("Full analyses", "Runs the full analysis again for companies whose new quarter has arrived, at most 10 a night, with free AI models.", None, "companies", _of("run", "{completed} finished")),
    "app.fundamental.risk.runner": Step("SEBI orders and rating letters", "Reads new SEBI orders and credit rating letters, and refreshes the decisions.", None, "letters", _risk),
    "app.ingestion.estimate_revisions_client": Step("Analyst estimates", "Reads the analysts' estimates for every stock, to see them rise or fall over time.", None, "stocks", _of("read", "{with_estimates} stocks have estimates")),
    "app.ingestion.nse_mcp.runner": Step("Corporate actions", "Reads splits, bonuses, rights and dividends from NSE.", None, "stocks", _actions),
    "scripts.update_ipo_universe": Step("New listings", "Reads NSE's list of IPOs. A main-board company listed in the last two years that the app does not have is added, with its industry, shares, market value, "
                                         "prices since its listing day and a quick score. SME listings are left out.", None, "companies", _listings),
    "scripts.refresh_nifty_lists": Step("Index lists", "Checks which stocks are in each Nifty index.", None, "indices", lambda *_: (None, "Lists checked")),
    "app.technical.trendlines.backtest": Step("Trendline past results", "Measures how earlier trendline breakouts went.", None, "stocks", _of("stocks", "{setups} past cases")),
    "app.technical.elliott.backtest": Step("Elliott past results", "Measures how earlier Elliott Wave readings went.", None, "stocks", _of("stocks", "{readings} past readings")),
    "app.technical.setups.history": Step("Setups past results", "Measures how earlier breakouts of the seven methods went.", 270, "methods", lambda *_: (None, "Past results saved")),
    "app.technical.bollinger.maintain": Step("Tidy 5-minute prices", "Packs old 5-minute prices into hourly ones and removes those over 90 days old.", None, "stocks", _of(None, "{pruned_5m} old candles removed")),
    # done inside the backend or the F&O job, not as modules
    "fno.calendars": Step("Calendars", "Expiry days, holidays and results dates.", 2),
    "fno.closing": Step("F&O closing prices", "NSE's closing option and futures prices.", 5),
    "fno.candles": Step("Daily candles", "Daily prices of every F&O stock.", 5),
    "fno.flows": Step("FII and DII figures", "What foreign and Indian institutions bought and sold.", 5),
    "fno.details": Step("Earlier days", "Fills in missing details of earlier sessions.", 5),
    "fno.minutes": Step("Option prices", "Saves NSE's NIFTY and BANKNIFTY option prices once a minute.", None, "minutes"),
}

JOBS: dict[str, Job] = {
    "prices": Job("Live prices", "Every minute while the market is open", "Reads NSE's prices, updates today's candle of every stock, builds the 5-minute candles and checks your chart alerts.", "In the app", popup=False),
    "live": Job("Screens during the day", "About every 5 minutes while the market is open", "Works out the price-based screens again on the newest prices.", "In the app", popup=False),
    "evening": Job("Evening update", "When NSE's daily file is out, from about 18:00", "Stores the day's final prices and works out every price-based screen again. A step that fails or is cut off runs again, up to three times.", "In the app"),
    "weekly": Job("Weekly job", "Sunday 9:00", "Slower reads that need not run every day: estimates, SEBI orders, rating letters, share counts, and how past setups went. If the Mac was off, it starts by itself the next time the app is open and the market is closed.", "On the Mac"),
    "ipo": Job("New listings (IPOs)", "Once a week: Sunday 9:00, or when the app is next open with the market closed", "Adds the companies that listed on NSE's main board since the last time.", "In the app"),
    "daily": Job("Nightly job", "Every day 20:30", "The evening update, and also broker imports, new results, news, macro figures, company KPIs and full analyses.", "On the Mac"),
    "fno-minutes": Job("Option prices by the minute", "Monday to Friday, 9:10 to 15:36", "Saves the NIFTY and BANKNIFTY option chain every minute for the F&O charts. NSE keeps no past minutes, so a missed minute cannot be fetched later.", "On the Mac", popup=False),
    "fno-files": Job("F&O files", "Every 30 minutes", "Fetches the exchanges' newest files for the F&O pages.", "In the app", popup=False),
}


def step(module: str) -> Step:
    """Its own entry, else that of the module without arguments."""
    return STEPS.get(module) or STEPS.get(module.split()[0]) or Step(module.split()[0], "")


def unit(module: str) -> str:
    return step(module).unit


def plan(job: str) -> list[str]:
    from app.jobs import nightly
    from app.prices import live

    chains = {"daily": [n for n, _, _ in nightly.DAILY], "weekly": [n for n, _, _ in nightly.WEEKLY], "evening": list(live.CATCH_UP), "live": list(live.RECALCULATE)}
    return chains.get(job) or {"fno-files": ["fno.calendars", "fno.closing", "fno.candles", "fno.flows", "fno.details"], "fno-minutes": ["fno.minutes"], "ipo": ["scripts.update_ipo_universe"]}.get(job, [])


def result(module: str, text: str) -> Result:
    """(stocks, work done) from what a step printed. Nothing printed: a scan with no new prices."""
    if not text.strip():
        return None, ledger.NOTHING_NEW
    s = step(module)
    if s.read is None:
        return None, "Finished"
    try:
        return s.read(_printed(text), text)
    except (KeyError, TypeError, ValueError, SyntaxError):       # it printed something else than usual
        return None, "Finished"


def _printed(text: str) -> dict:
    """The result a step prints: "NAME: {...}" on its last such line, or a JSON object over several lines."""
    start = text.rfind("\n{\n") + 1 if "\n{\n" in text else 0 if text.startswith("{\n") else None
    if start is not None:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    for line in reversed(text.splitlines()):
        if m := re.search(r"\{.*\}", line):
            try:
                return ast.literal_eval(m[0])
            except (ValueError, SyntaxError):
                continue
    return {}
