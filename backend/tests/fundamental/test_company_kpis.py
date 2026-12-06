"""Company KPI reader (app/fundamental/company_kpis/). Offline: the model's reply is faked."""
import inspect
import re
from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.fundamental.company_kpis import extract, runner
from app.fundamental.results import estimates
from app.fundamental.company_kpis.pages import Page
from app.fundamental.quick_analysis.runner import needs_screener_read
from app.routes.analysis.company_kpis import period_key

PAGE = Page(5, "Q2 FY27 Operational KPIs Occupancy 49.2% 52.0% 41.2% Q2 FY27 Q2 FY26 Q1 FY27 OP Consultations 5,07,114 4,27,595 ARPOB 63,413")
PLAN = Page(33, "Rainbow Mumbai hospital likely to commence by Q1 FY28")


def _kpi(value, period="Q2 FY27", page=5, metric="Occupancy", segment="Company"):
    return {"section": "Operational KPIs", "segment": segment, "metric": metric, "unit": "%", "page": page, "values": [{"period": period, "value": value}]}


def test_a_number_printed_on_its_page_is_kept():
    kept, _, rejected = extract.clean({"kpis": [_kpi(49.2)]}, [PAGE])
    assert rejected == 0 and kept[0]["value"] == 49.2 and kept[0]["period"] == "Q2 FY27" and kept[0]["page"] == 5


def test_indian_commas_and_strings_match():
    kept, _, rejected = extract.clean({"kpis": [_kpi(507114, metric="OP"), _kpi("63,413", metric="ARPOB")]}, [PAGE])
    assert rejected == 0 and [k["value"] for k in kept] == [507114, 63413]


def test_an_invented_number_is_rejected_not_rounded():
    kept, _, rejected = extract.clean({"kpis": [_kpi(49.3), _kpi(49)]}, [PAGE])
    assert not kept and rejected == 2


def test_a_period_not_on_the_page_is_rejected():
    kept, _, rejected = extract.clean({"kpis": [_kpi(49.2, period="Q3 FY27")]}, [PAGE])
    assert not kept and rejected == 1


def test_a_nearby_page_is_accepted_and_corrected_but_a_far_one_is_not():
    assert extract.clean({"kpis": [_kpi(49.2, page=6)]}, [PAGE])[0][0]["page"] == 5
    assert not extract.clean({"kpis": [_kpi(49.2, page=9)]}, [PAGE])[0]


def test_the_first_copy_of_a_figure_stands():
    kept, _, _ = extract.clean({"kpis": [_kpi(49.2), _kpi(49.2)]}, [PAGE])
    assert len(kept) == 1


def test_a_plan_must_quote_the_page_word_for_word():
    good = {"topic": "Expansion", "text": "Mumbai opens by Q1 FY28.", "quote": "likely to commence by Q1 FY28", "page": 33}
    made_up = {**good, "quote": "will certainly open in Q1 FY28"}
    _, plans, rejected = extract.clean({"plans": [good, made_up]}, [PLAN])
    assert len(plans) == 1 and rejected == 1


def test_broken_replies_do_not_crash():
    assert extract.clean({"kpis": ["x", {"values": [None]}], "plans": ["y"]}, [PAGE])[0] == []
    assert extract.clean({}, [PAGE]) == ([], [], 0)


def test_the_filing_after_the_quarter_end_is_used_not_an_older_one():
    filings = [{"an_dt": "30-Jul-2026 17:30:08", "attchmntFile": "old"}, {"an_dt": "31-Oct-2026 19:49:35", "attchmntFile": "new"}, {"an_dt": "bad", "attchmntFile": "x"}]
    assert runner.pick_filing(filings, date(2026, 9, 30))["attchmntFile"] == "new"
    assert runner.pick_filing(filings[:1], date(2026, 9, 30)) is None


class _Query:
    def __init__(self, rows): self.rows = rows
    def filter(self, *a): return self
    def order_by(self, *a): return self
    def all(self): return self.rows
    def __iter__(self): return iter(self.rows)


class _Db:
    def __init__(self, meetings, decks): self.meetings, self.decks = meetings, decks
    def query(self, *columns): return _Query(self.decks if columns[0] is runner.CompanyDeck else self.meetings)


def _deck(status, attempts=1, read=date(2026, 10, 31)):
    return SimpleNamespace(stock_id="NSE:A", quarter=date(2026, 9, 30), status=status, attempts=attempts, read_at=datetime(read.year, read.month, read.day, tzinfo=timezone.utc))


def test_earlier_quarters_run_back_newest_first():
    assert runner._earlier(date(2026, 9, 30), 3) == [date(2026, 6, 30), date(2026, 3, 31), date(2025, 12, 31)]


def test_a_quarter_is_read_once():
    meeting, today = [("NSE:A", date(2026, 10, 28))], date(2026, 11, 1)
    assert runner.due(_Db(meeting, []), today) == [("NSE:A", date(2026, 9, 30))]
    for status in ("READ", "NO_TEXT", "NO_KPIS"):
        assert runner.due(_Db(meeting, [_deck(status)]), today) == []


def test_a_missing_filing_waits_a_few_days_then_stops():
    meeting = [("NSE:A", date(2026, 10, 28))]
    assert runner.due(_Db(meeting, [_deck("NO_FILING")]), date(2026, 11, 1))
    assert not runner.due(_Db(meeting, [_deck("NO_FILING")]), date(2026, 11, 20))


def test_a_failed_read_gets_three_tries():
    meeting = [("NSE:A", date(2026, 10, 28))]
    assert runner.due(_Db(meeting, [_deck("FAILED", attempts=2)]), date(2026, 11, 1))
    assert not runner.due(_Db(meeting, [_deck("FAILED", attempts=3)]), date(2026, 11, 1))


def test_two_meetings_in_a_quarter_are_one_read():
    assert len(runner.due(_Db([("NSE:A", date(2026, 10, 10)), ("NSE:A", date(2026, 10, 28))], []), date(2026, 11, 1))) == 1


def test_periods_sort_newest_first():
    labels = ["Q1 FY27", "H1 FY26", "Q2 FY26", "FY26", "Q2 FY27", "H1 FY27", "Sep"]
    assert sorted(labels, key=period_key, reverse=True)[:3] == ["H1 FY27", "Q2 FY27", "Q1 FY27"]


def test_fundamentals_are_not_reread_on_a_timer():
    seen = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert needs_screener_read(True, False, None)            # a new company
    assert not needs_screener_read(True, False, seen)        # on file: however old, only results re-read it
    assert needs_screener_read(True, True, seen)             # the results job
    assert not needs_screener_read(False, True, seen)


def test_every_table_the_runner_queries_by_hand_exists():
    """A hand-written query named a table that does not exist, and only the nightly job found out."""
    named = re.findall(r'text\("select .*? from (\w+)', inspect.getsource(runner))
    assert named and [t for t in named if t not in runner.CompanyDeck.metadata.tables] == []



def test_a_wild_analyst_range_makes_the_average_unreliable():
    assert estimates.doubtful(7.6, 216.0)               # Rainbow, October 2026
    assert not estimates.doubtful(5.3, 22.54) and not estimates.doubtful(None, 216.0) and not estimates.doubtful(-2.0, 30.0)
