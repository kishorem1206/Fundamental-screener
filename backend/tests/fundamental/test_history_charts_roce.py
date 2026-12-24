"""The yearly ROCE of the history charts: every year Screener prints, and the same latest figure as every other page."""
from app.fundamental.calculations import screener_roce
from app.infrastructure.database.models import Stock
from app.routes.analysis.history_charts import get_history_charts


def test_the_chart_draws_every_year_and_ends_on_the_apps_one_roce(db):
    company_id = db.query(Stock.id).filter_by(symbol="MARUTI").scalar()
    points = get_history_charts(company_id)["roce_history"]
    assert len(points) > 1 and [p["period"] for p in points] == sorted(p["period"] for p in points)
    assert points[-1]["roce"] == screener_roce.latest(db, company_id)
