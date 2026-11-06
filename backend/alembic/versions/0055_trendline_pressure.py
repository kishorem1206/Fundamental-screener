"""Trendline Pressure scanner: each stock's best falling line per timeframe.

Revision ID: 0055
Revises: 0054
Create Date: 2026-11-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None


def upgrade() -> None:
    n = lambda p, s: sa.Numeric(p, s)
    false = sa.false()
    op.create_table(
        "trendline_scores",
        sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True), sa.Column("timeframe", sa.String(), primary_key=True),
        sa.Column("as_of", sa.Date(), nullable=False), sa.Column("status", sa.String(), nullable=False), sa.Column("pressure", n(5, 1)), sa.Column("quality", n(5, 1), nullable=False),
        sa.Column("touches", sa.Integer(), nullable=False), sa.Column("close", n(16, 2), nullable=False), sa.Column("resistance", n(16, 2), nullable=False), sa.Column("distance_pct", n(8, 2), nullable=False),
        sa.Column("proximity", sa.String(), nullable=False), sa.Column("support", n(16, 2)), sa.Column("prior_advance_pct", n(10, 1)), sa.Column("volume_ratio", n(8, 2)),
        sa.Column("dry_up", n(5, 1)), sa.Column("dried_up", sa.Boolean(), nullable=False, server_default=false), sa.Column("accumulation", n(5, 1)),
        sa.Column("accumulating", sa.Boolean(), nullable=False, server_default=false), sa.Column("improving", sa.Boolean(), nullable=False, server_default=false), sa.Column("contraction", n(5, 1)),
        sa.Column("tightening", sa.Boolean(), nullable=False, server_default=false), sa.Column("rsi", n(6, 2)), sa.Column("rs", n(8, 2)), sa.Column("stage", sa.SmallInteger()), sa.Column("sub_stage", sa.String()),
        sa.Column("newly_near", sa.Boolean(), nullable=False, server_default=false), sa.Column("nifty_500", sa.Boolean(), nullable=False, server_default=false), sa.Column("detail", sa.JSON()),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_trendline_scores_status", "trendline_scores", ["status"])
    op.create_index("ix_trendline_scores_pressure", "trendline_scores", ["pressure"])


def downgrade() -> None:
    op.drop_table("trendline_scores")
