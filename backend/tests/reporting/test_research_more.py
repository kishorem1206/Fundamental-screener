"""The research cards added for the remaining Mindful Finance gaps (15 Nov 2026)."""
from app.fundamental.bie.acquisitions import read_turnover
from app.reporting.governance import parse_board
from app.reporting.research_more import _trend, affects


def test_the_acquired_companys_latest_turnover_is_read_from_the_disclosure():
    text = ("6. Brief background about the entity acquired in terms of products/line of business acquired, date of incorporation, "
            "history of last 3 years turnover, country in which the acquired entity has presence and any other significant information (in brief)\n"
            "Incorporated in 2009. Turnover: FY 2022-23: Rs 410 crore; FY 2023-24: Rs 455 crore; FY 2024-25: Rs 512.5 crore. Presence: India.\n"
            "7. Cost of acquisition\n")
    value, fy, quote = read_turnover(text)
    assert value == 512.5e7 and fy == 2025 and quote == "Rs 512.5 crore"
    new_company = text.replace("Turnover: FY 2022-23: Rs 410 crore; FY 2023-24: Rs 455 crore; FY 2024-25: Rs 512.5 crore.", "Newly incorporated; not applicable.")
    assert read_turnover(new_company)[0] == 0.0
    assert read_turnover("no such table") == (None, None, None)


def test_each_driver_is_marked_by_the_line_it_moves():
    assert affects("Volume growth") == "revenue"
    assert affects("Price and mix") == "revenue and margin"
    assert affects("Input-cost pass-through") == "margin"
    assert affects("Credit cost (provisions ÷ advances)") == "margin"
    assert affects("Order inflow") == "revenue"


def test_the_board_is_read_from_the_governance_filing():
    xml = """<xbrli:xbrl>
      <in-capmkt:NameOfTheCompany contextRef="OneD">Adani Ports</in-capmkt:NameOfTheCompany>
      <in-capmkt:Title contextRef="D1">Mr</in-capmkt:Title><in-capmkt:NameOftheDirector contextRef="D1">Ashwani Gupta</in-capmkt:NameOftheDirector>
      <in-capmkt:PositionOfDirectorInBoardOne contextRef="D1">Executive Director</in-capmkt:PositionOfDirectorInBoardOne>
      <in-capmkt:PositionOfDirectorInBoardTwo contextRef="D1">CEO</in-capmkt:PositionOfDirectorInBoardTwo>
      <in-capmkt:Title contextRef="D2">Mr</in-capmkt:Title><in-capmkt:NameOftheDirector contextRef="D2">Bharat Sheth</in-capmkt:NameOftheDirector>
      <in-capmkt:PositionOfDirectorInBoardOne contextRef="D2">Non-Executive - Independent Director</in-capmkt:PositionOfDirectorInBoardOne>
      <in-capmkt:Title contextRef="D3">Mr</in-capmkt:Title><in-capmkt:NameOftheDirector contextRef="D3">Gautam Adani</in-capmkt:NameOftheDirector>
      <in-capmkt:PositionOfDirectorInBoardOne contextRef="D3">Non-Executive - Non Independent Director</in-capmkt:PositionOfDirectorInBoardOne>
      <in-capmkt:PositionOfDirectorInBoardTwo contextRef="D3">Chairperson</in-capmkt:PositionOfDirectorInBoardTwo>
    </xbrli:xbrl>"""
    board = parse_board(xml)
    assert [d["name"] for d in board["directors"]] == ["Mr Gautam Adani", "Mr Ashwani Gupta", "Mr Bharat Sheth"]   # chair, executives, others
    assert board["directors"][1]["positions"] == ["Executive Director", "CEO"]
    assert parse_board(xml.replace("in-capmkt", "in-bse-cg"))["directors"][0]["name"] == "Mr Gautam Adani"   # the older report's prefix


class _Bar:
    def __init__(self, close):
        self.close = close


def test_trend_reads_price_against_two_averages():
    rising = [_Bar(100 + i) for i in range(260)]
    falling = [_Bar(400 - i) for i in range(260)]
    assert _trend(rising, 50, 200)["state"] == "Up"
    assert _trend(falling, 50, 200)["state"] == "Down"
    assert _trend(rising[:100], 50, 200) is None   # too short for the slow average


def test_the_industry_card_reads_what_management_said(db):
    """A word missing from its query emptied the whole card in every report of 23 Dec 2026, and only the log said so."""
    from datetime import datetime, timezone
    from app.infrastructure.database.models import Stock
    from app.reporting.research_more import industry

    now = datetime.now(timezone.utc)
    stock = Stock(id="TEST:SAID", symbol="SAID", exchange="TEST", company_name="Said Test Ltd", is_active=True, created_at=now, updated_at=now)
    db.add(stock)
    db.flush()
    assert industry(db, stock)["management_says"] == []


def test_a_split_day_gives_a_reason_and_not_a_false_fall(monkeypatch):
    """Bosch, 23 Dec 2026: 20 shares for 1, and "-93.7% in a month, below its 49,846 average"."""
    from types import SimpleNamespace
    from app import glance
    from app.prices import basis
    from app.reporting import governance, research_context as rc, research_more as more

    for name in ("_valuation_and_segments", "_goodwill", "_deals", "_ownership", "_index_pe", "_macro", "_results_dates", "_canslim"):
        monkeypatch.setattr(rc, name, lambda *a, **k: None)
    for name in ("value_chain", "industry", "growth_mix", "cycle", "_framework_sector", "fair_values"):
        monkeypatch.setattr(more, name, lambda *a, **k: None)
    monkeypatch.setattr(more, "_sales", lambda *a: {})
    monkeypatch.setattr(governance, "build", lambda *a: None)
    monkeypatch.setattr(glance, "glance", lambda *a: {"stages": {"stage": 2}, "technical": {"rsi": {"value": 9.0}}, "market": None})
    monkeypatch.setattr(rc, "_returns", lambda *a: {"as_of": "2026-12-23", "close": 3060.0, "sma50": 49846.0, "sma200": 40000.0, "benchmarks": ["Nifty 50"],
                                                    "rows": [{"months": 1, "stock": -93.7, "Nifty 50": 0.4}], "beta": {"beta": 9.0}})
    monkeypatch.setattr(basis, "on_old_share_count", lambda *a: True)
    out = rc.build(SimpleNamespace(rollback=lambda: None), SimpleNamespace(id="NSE:X", symbol="X", sector=None))
    assert out["technical"] == {"withheld": basis.REASON} and out["trend_table"] is None
    rel = out["relative"]
    assert rel["rows"] == [{"months": 1, "stock": None, "Nifty 50": 0.4}] and rel["sma50"] is None and rel["beta"] is None and rel["close"] == 3060.0
    monkeypatch.setattr(basis, "on_old_share_count", lambda *a: False)
    monkeypatch.setattr(more, "trend_table", lambda *a: {"rows": []})
    out = rc.build(SimpleNamespace(rollback=lambda: None), SimpleNamespace(id="NSE:X", symbol="X", sector=None))
    assert out["relative"]["rows"][0]["stock"] == -93.7 and out["technical"]["stages"]["stage"] == 2


def test_deals_are_plain_text_and_listed_once():
    from datetime import date
    from types import SimpleNamespace
    from app.reporting.research_context import _deals

    long = "X Limited has informed the Exchange about acquisition of 38,222 equity shares of face value &#8377;10/- each in Creative Port " + "Development " * 20
    rows = [("ACQUISITION", date(2026, 11, 23), "X Limited has informed the Exchange about Acquisition of equity stake in APL"),
            ("ACQUISITION", date(2026, 11, 23), "X Limited has informed the Exchange about acquisition of equity stake in APL"), ("ACQUISITION", date(2026, 11, 7), long)]
    got = _deals(SimpleNamespace(execute=lambda *a: SimpleNamespace(all=lambda: rows)), "NSE:X")
    assert len(got) == 2 and "₹10/- each" in got[1]["text"] and got[1]["text"].count("Development") == 20      # whole: the cut at 240 letters is gone
