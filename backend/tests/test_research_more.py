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
