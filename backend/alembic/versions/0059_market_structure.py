"""Market structure and breadth: the index list, daily readings, breadth and market condition.

Revision ID: 0059
Revises: 0058
Create Date: 2026-11-02
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None

# (index, shown as, group, its membership list if stored)
_LIST = [
    ("Nifty 50", "Nifty 50", "BROAD", "nifty-50"), ("Nifty 500", "Nifty 500", "BROAD", "nifty-500"), ("Nifty 100", "Nifty 100", "BROAD", "nifty-100"), ("Nifty 200", "Nifty 200", "BROAD", "nifty-200"),
    ("Nifty Next 50", "Nifty Next 50", "SIZE", "nifty-next-50"), ("Nifty Midcap 150", "Nifty Midcap 150", "SIZE", "nifty-midcap-150"), ("Nifty Smallcap 250", "Nifty Smallcap 250", "SIZE", "nifty-smallcap-250"),
    ("Nifty Bank", "Nifty Bank", "SECTOR", "nifty-bank"), ("Nifty Financial Services", "Nifty Fin Service", "SECTOR", "nifty-financial-services"), ("Nifty IT", "Nifty IT", "SECTOR", "nifty-it"),
    ("Nifty Auto", "Nifty Auto", "SECTOR", "nifty-auto"), ("Nifty FMCG", "Nifty FMCG", "SECTOR", "nifty-fmcg"), ("Nifty Pharma", "Nifty Pharma", "SECTOR", "nifty-pharma"),
    ("Nifty Healthcare Index", "Nifty Healthcare", "SECTOR", "nifty-healthcare"), ("Nifty Metal", "Nifty Metal", "SECTOR", "nifty-metal"), ("Nifty Realty", "Nifty Realty", "SECTOR", "nifty-realty"),
    ("Nifty Energy", "Nifty Energy", "SECTOR", "nifty-energy"), ("Nifty Oil & Gas", "Nifty Oil & Gas", "SECTOR", "nifty-oil-gas"), ("Nifty Media", "Nifty Media", "SECTOR", "nifty-media"),
    ("Nifty Consumer Durables", "Nifty Consumer Durables", "SECTOR", "nifty-consumer-durables"), ("Nifty Private Bank", "Nifty Private Bank", "SECTOR", "nifty-private-bank"), ("Nifty PSU Bank", "Nifty PSU Bank", "SECTOR", "nifty-psu-bank"),
    ("Nifty Capital Markets", "Nifty Capital Markets", "SECTOR", "nifty-capital-markets"), ("Nifty Chemicals", "Nifty Chemicals", "SECTOR", "nifty-chemicals"),
    ("Nifty Transportation & Logistics", "Nifty Transport & Logistics", "SECTOR", "nifty-transportation-logistics"),
    ("Nifty Infrastructure", "Nifty Infrastructure", "THEME", "nifty-infrastructure"), ("Nifty CPSE", "Nifty CPSE", "THEME", "nifty-cpse"), ("Nifty India Consumption", "Nifty Consumption", "THEME", "nifty-india-consumption"),
    ("Nifty India Defence", "Nifty India Defence", "THEME", "nifty-india-defence"), ("Nifty India Manufacturing", "Nifty India Manufacturing", "THEME", "nifty-india-manufacturing"),
]


def upgrade() -> None:
    table = op.create_table("market_universe", sa.Column("index_name", sa.String(), primary_key=True), sa.Column("label", sa.String(), nullable=False), sa.Column("group_name", sa.String(), nullable=False),
                            sa.Column("members_id", sa.String()), sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("sort", sa.Integer(), nullable=False))
    op.bulk_insert(table, [{"index_name": n, "label": label, "group_name": g, "members_id": m, "enabled": True, "sort": i} for i, (n, label, g, m) in enumerate(_LIST)])
    op.create_table("market_index_daily", sa.Column("index_name", sa.String(), primary_key=True), sa.Column("benchmark", sa.String(), primary_key=True), sa.Column("timeframe", sa.String(), primary_key=True), sa.Column("bar_date", sa.Date(), primary_key=True),
                    sa.Column("close", sa.Numeric(16, 2)), sa.Column("rs_ratio", sa.Numeric(8, 2), nullable=False), sa.Column("rs_momentum", sa.Numeric(8, 2), nullable=False), sa.Column("quadrant", sa.String(), nullable=False), sa.Column("rank", sa.Integer()),
                    sa.Column("rel_1m", sa.Numeric(8, 2)), sa.Column("rel_3m", sa.Numeric(8, 2)), sa.Column("rel_6m", sa.Numeric(8, 2)), sa.Column("rel_12m", sa.Numeric(8, 2)), sa.Column("abs_1m", sa.Numeric(8, 2)), sa.Column("abs_3m", sa.Numeric(8, 2)),
                    sa.Column("price_state", sa.String()), sa.Column("opportunity", sa.String(), nullable=False), sa.Column("weakening", sa.String()), sa.Column("reason", sa.String()), sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_market_index_latest", "market_index_daily", ["benchmark", "timeframe", "bar_date"])
    op.create_table("market_breadth_daily", sa.Column("universe", sa.String(), primary_key=True), sa.Column("bar_date", sa.Date(), primary_key=True), sa.Column("stocks", sa.Integer(), nullable=False), sa.Column("advances", sa.Integer(), nullable=False),
                    sa.Column("declines", sa.Integer(), nullable=False), sa.Column("unchanged", sa.Integer(), nullable=False), sa.Column("above_20", sa.Numeric(6, 2)), sa.Column("above_50", sa.Numeric(6, 2)), sa.Column("above_150", sa.Numeric(6, 2)), sa.Column("above_200", sa.Numeric(6, 2)),
                    sa.Column("new_highs", sa.Integer(), nullable=False), sa.Column("new_lows", sa.Integer(), nullable=False), sa.Column("bullish", sa.Numeric(6, 2)), sa.Column("bearish", sa.Numeric(6, 2)), sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("market_regime_daily", sa.Column("bar_date", sa.Date(), primary_key=True), sa.Column("condition", sa.String(), nullable=False), sa.Column("reasons", JSONB(), nullable=False))
    op.create_table("market_settings", sa.Column("key", sa.String(), primary_key=True), sa.Column("value", sa.Numeric(12, 4), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    for name in ("market_settings", "market_regime_daily", "market_breadth_daily", "market_index_daily", "market_universe"):
        op.drop_table(name)
