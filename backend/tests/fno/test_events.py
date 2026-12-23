import json
import urllib.error
from datetime import date, datetime

import pytest

from app.fno.analysis import economy
from app.fno.analysis.pricing import IST
from app.fno.marketdata import events

NOW = datetime(2026, 12, 23, 16, 0, tzinfo=IST)
HOLIDAYS = {date(2026, 12, 25): "Christmas"}


def rows(values=None, expected=None, now=NOW):
    return {r["id"]: r for r in economy.events(values or {}, expected or {}, HOLIDAYS, now)}


def test_every_row_of_the_saved_economic_calendar_is_there_at_the_same_time():
    saved = """12-23T20:30 US New Home Sales|12-24T19:00 US Initial Jobless Claims|12-25T00:00 IN Market Holiday: Christmas
12-28T16:00 IN Industrial Production YoY|12-31T00:30 US FOMC Minutes|12-31T07:00 CN NBS Manufacturing PMI|12-31T19:00 US Initial Jobless Claims
01-07T16:00 IN Fiscal Year GDP Growth|01-07T19:00 US Initial Jobless Claims|01-08T19:00 US Non-Farm Payrolls|01-12T16:00 IN Inflation Rate YoY
01-12T20:30 US Existing Home Sales|01-13T19:00 US Inflation Rate YoY|01-14T12:00 IN WPI Inflation YoY|01-14T19:00 US Initial Jobless Claims
01-15T19:00 US Retail Sales YoY|01-15T19:45 US Industrial Production YoY|01-18T07:30 CN GDP Growth Rate YoY""".replace("\n", "|").split("|")
    ours = [f"{r['at'][5:16]} {r['country']} {r['name']}" for r in rows().values() if "2026-12-22" <= r["at"][:10] <= "2027-01-18"]
    assert sorted(ours) == sorted(saved)


@pytest.mark.parametrize("year, days", [
    (2026, "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25"),
    (2027, "01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24"),
    (2028, "01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25"),
])
def test_us_holidays_match_the_exchange_list(year, days):
    assert [d.isoformat()[5:] for d in economy.us_holidays(year)] == days.split()


def test_figures_line_up_with_the_period_they_cover():
    values = {"us_new_homes": {"2026-09": 650_000, "2026-10": 701_000}, "us_claims": {"2026-12-12": 181_000},
              "us_payrolls": {"2026-11": -6000}, "in_gdp_year": {"2025-26": 7.8}, "cn_gdp": {"2026-Q3": 4.5}}
    r = rows(values, {"us_new_homes|2026-12-23": "655K"})
    homes = r["us_new_homes|2026-12-23"]
    assert (homes["period"], homes["expected"], homes["actual"], homes["previous"]) == ("Nov 2026", "0.655M", None, "0.701M")
    assert [x["value"] for x in homes["recent"]] == ["0.701M", "0.65M"]
    assert r["us_claims|2026-12-24"]["previous"] == "181K" and r["us_claims|2026-12-31"]["previous"] is None
    assert r["us_payrolls|2027-01-08"]["previous"] == "−6K"
    assert r["in_gdp_year|2027-01-07"]["previous"] == "7.8%" and r["cn_gdp|2027-01-18"]["previous"] == "4.5%"
    later = rows({"us_new_homes": {"2026-10": 701_000, "2026-11": 640_000}}, now=datetime(2026, 12, 23, 20, 30, tzinfo=IST))
    assert later["us_new_homes|2026-12-23"]["actual"] == "0.64M"


def test_a_figure_is_not_shown_as_actual_before_its_time():
    assert rows({"us_new_homes": {"2026-11": 1.0}})["us_new_homes|2026-12-23"]["actual"] is None


def test_the_fed_rate_before_and_after_a_meeting():
    r = rows({"us_fed": {"2026-12-08": 4.0, "2026-12-09": 4.0, "2026-12-10": 4.25, "2026-12-22": 4.25}})
    assert (r["us_fed|2026-12-09"]["previous"], r["us_fed|2026-12-09"]["actual"]) == ("4%", "4.25%")
    assert (r["us_fed|2027-01-27"]["previous"], r["us_fed|2027-03-17"]["previous"]) == ("4.25%", None)


def test_usual_dates_step_over_weekends_and_holidays():
    days = {(k, d) for k, d, _, _ in economy.schedule({date(2027, 1, 12)})}
    assert ("in_cpi", date(2027, 1, 13)) in days
    assert ("in_wpi", date(2027, 2, 15)) in days  # the 14th is a Sunday
    assert ("in_gdp", date(2027, 2, 26)) in days  # the 28th is a Sunday, so the Friday before
    assert ("us_claims", date(2026, 11, 25)) in days and ("us_claims", date(2026, 11, 26)) not in days  # Thanksgiving


@pytest.mark.parametrize("period, before", [("2027-01", "2026-12"), ("2026-Q1", "2025-Q4"), ("2026-27 Q1", "2025-26 Q4"),
                                            ("2026-27", "2025-26"), ("2026-12-19", "2026-12-12")])
def test_period_before(period, before):
    assert economy.period_before(period) == before


def test_quarterly_gdp_names_the_quarter_that_ended():
    held = {d: p for k, d, p, _ in economy.schedule(set()) if k == "in_gdp"}
    assert (held[date(2026, 11, 30)], held[date(2027, 2, 26)], held[date(2027, 5, 31)], held[date(2027, 8, 31)]) == ("2026-27 Q2", "2026-27 Q3", "2026-27 Q4", "2027-28 Q1")


@pytest.mark.parametrize("subject, expected", [
    ("Interim Dividend - Rs 5 Per Share", [("Dividend", "Interim dividend of ₹5 per share", 1)]),
    ("Interim Dividend - Re  0.50 Per Share", [("Dividend", "Interim dividend of ₹0.50 per share", 1)]),
    ("Special Dividend - Rs 2 Per Share/ Interim Dividend - Rs 3 Per Share", [("Dividend", "Special dividend of ₹2 per share, Interim dividend of ₹3 per share", 1)]),
    ("Bonus 3:1", [("Bonus", "3 new shares for every 1 held", 4)]),
    ("Bonus 1:2", [("Bonus", "1 new share for every 2 held", 1.5)]),
    ("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share", [("Split", "Each share becomes 5 (face value ₹10 to ₹2)", 5)]),
    ("Face Value Split (Sub-Division) - From Rs 5 /- Per Share To Re 1/- Per Share", [("Split", "Each share becomes 5 (face value ₹5 to ₹1)", 5)]),
    ("Rights 2:21 @ Premium Rs 13/-", [("Other", "Rights 2:21 @ Premium Rs 13/-", 1)]),
    ("Demerger", [("Other", "Demerger", 1)]), ("Interest Payment", []), ("Annual General Meeting", []),
])
def test_reading_what_a_company_announced(subject, expected):
    assert events.read_action(subject) == expected


@pytest.mark.parametrize("day, quarter", [(date(2027, 1, 12), "Q3 FY 26-27"), (date(2027, 5, 9), "Q4 FY 26-27"),
                                          (date(2027, 7, 20), "Q1 FY 27-28"), (date(2026, 11, 25), "Q2 FY 26-27")])
def test_results_quarter(day, quarter):
    assert events.results_quarter(day) == quarter


def test_a_split_does_not_look_like_a_crash():
    assert events.moved(2750, 55_000, 20) == pytest.approx(0)
    assert events.moved(2750, 2700, 20) == pytest.approx(50 / 2700)  # the source had adjusted it already
    assert events.moved(99, 100, 1) == pytest.approx(-0.01)


def part(data):
    return {"at": NOW.isoformat(), "data": data}


def test_stock_events_keep_only_shares_with_options():
    doc = {"sectors": part({"BOSCHLTD": ["Bosch Ltd.", "Automobile"]}),
           "actions": part([{"day": "2026-12-23", "symbol": s, "name": "x", "subject": t} for s, t in
                            (("BOSCHLTD", "Bonus 3:1"), ("BOSCHLTD", "Bonus 3:1"), ("TINY", "Bonus 1:1"),
                             ("BOSCHLTD", "Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share"))]),
           "results": part([{"day": "2027-02-03", "symbol": "BOSCHLTD", "name": "x"}])}
    daily = {"BOSCHLTD": [("2026-12-22", 55_000.0, 1), ("2026-12-23", 2_750.0, 1)]}
    chain = {"BOSCHLTD": [("2026-12-22", "2026-12-29", 25, 1, 1, 1, 1, 1, 999_999), ("2026-12-23", "2026-12-29", 500, 1, 1, 1, 1, 1, 4_000_000),
                          ("2026-12-23", "2027-01-25", 500, 1, 1, 1, 1, 1, 1_000_000)]}
    out = events.stock_events(doc, daily, chain)
    assert [(r["day"], r["kind"]) for r in out] == [("2026-12-23", "Bonus"), ("2026-12-23", "Split"), ("2027-02-03", "Results")]
    assert all(r["change"] == pytest.approx(0) and r["contracts"] == 10_000 and r["liquid"] for r in out)
    assert out[0]["name"] == "Bosch Ltd." and out[0]["sector"] == "Automobile"
    assert events.stock_events(doc, daily, {})[0]["contracts"] == 0


def test_forecasts_and_the_chinese_figures_hidden_in_them():
    blob = json.dumps([
        {"title": "New Home Sales", "country": "USD", "date": "2026-12-23T10:00:00-05:00", "forecast": "655K", "previous": "701K"},
        {"title": "New Home Sales", "country": "CAD", "date": "2026-12-23T10:00:00-05:00", "forecast": "1K", "previous": "1K"},
        {"title": "Manufacturing PMI", "country": "CNY", "date": "2026-12-30T20:30:00-05:00", "forecast": "49.6", "previous": "49.5"}]).encode()
    expected, china = events.read_forecasts(blob)
    assert expected == {"us_new_homes|2026-12-23": "655K", "cn_pmi|2026-12-31": "49.6"}
    assert china == {"cn_pmi": {"2026-11": 49.5}}


def test_reading_the_statistics_ministry():
    blob = json.dumps({"data": [{"year": 2026, "month": "November", "x": "6.17"}, {"year": "2026-27", "quarter": "Q2", "x": "7.9"},
                                {"year": "2025-26", "quarter": None, "x": "7.8"}, {"year": 2026, "month": "October", "x": None}]}).encode()
    assert events.read_mospi(blob, "x") == {"2026-11": 6.17, "2026-27 Q2": 7.9, "2025-26": 7.8}
    with pytest.raises(ValueError):
        events.read_mospi(b'{"data": []}', "x")


@pytest.fixture
def web(monkeypatch):
    """The sources, as {part of the address: reply}. Anything else does not answer."""
    replies = {
        "holiday-master": json.dumps({"FO": [{"tradingDate": "25-Dec-2026", "description": "Christmas"}, {"tradingDate": "08-Nov-2026", "description": "Diwali Laxmi Pujan*"}]}),
        "corporateActions": json.dumps([{"symbol": "GAIL", "series": "EQ", "comp": "GAIL", "exDate": "22-Dec-2026", "subject": "Dividend - Rs 5 Per Share"}]),
        "event-calendar": json.dumps([{"symbol": "INFY", "company": "Infosys", "purpose": "Financial Results/Dividend", "date": "13-Jan-2027"},
                                      {"symbol": "TCS", "company": "TCS", "purpose": "Fund Raising", "date": "13-Jan-2027"}]),
        "ICSA": "observation_date,ICSA\n2026-12-05,195000\n2026-12-12,.\n",
    }
    asked = []
    def get(url, timeout=0):
        asked.append(url)
        for part_of, reply in replies.items():
            if part_of in url:
                return reply.encode()
        raise urllib.error.URLError("no answer")
    monkeypatch.setattr(events, "_fetch", get)
    monkeypatch.setattr(events, "_plain", get)
    return replies, asked


def test_one_failing_source_leaves_the_others_alone(web, tmp_path):
    store, log = events.CalendarStore(tmp_path / "data" / "calendar.json"), []
    store.fill(NOW, log.append)
    doc = store.read()
    assert doc["holidays"]["data"] == {"2026-12-25": "Christmas", "2026-11-08": "Diwali Laxmi Pujan"}
    assert [r["symbol"] for r in doc["results"]["data"]] == ["INFY"] and doc["actions"]["data"][0]["day"] == "2026-12-22"
    assert doc["figures"]["data"]["us_claims"] == {"2026-12-05": 195_000.0} and doc["figures"]["data"]["cn_pmi"] == {"2026-11": 49.4}
    assert "sectors" not in doc and any("sectors" in x for x in log)


def test_an_empty_reply_does_not_wipe_what_is_held(web, tmp_path):
    replies, asked = web
    store = events.CalendarStore(tmp_path / "calendar.json")
    store.fill(NOW, lambda _: None)
    replies["event-calendar"], replies["ICSA"] = "[]", "<html>busy</html>"
    asked.clear()
    store.fill(NOW.replace(hour=16, minute=10), lambda _: None)
    assert not any("event-calendar" in u or "holiday" in u for u in asked)  # asked a moment ago
    store.fill(NOW.replace(day=24), lambda _: None)
    doc = store.read()
    assert [r["symbol"] for r in doc["results"]["data"]] == ["INFY"]
    assert doc["figures"]["data"]["us_claims"] == {"2026-12-05": 195_000.0}
