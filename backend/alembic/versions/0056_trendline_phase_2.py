"""Trendline Pressure phase 2: backtest signals, manual lines, editable settings, VCP.

Revision ID: 0056
Revises: 0055
Create Date: 2026-11-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    n = lambda p, s: sa.Numeric(p, s)
    op.add_column("trendline_scores", sa.Column("vcp", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table("trendline_settings", sa.Column("key", sa.String(), primary_key=True), sa.Column("value", n(10, 3), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table(
        "trendline_manual", sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True), sa.Column("timeframe", sa.String(), primary_key=True),
        sa.Column("start_date", sa.Date(), nullable=False), sa.Column("start_price", n(16, 2), nullable=False), sa.Column("end_date", sa.Date(), nullable=False), sa.Column("end_price", n(16, 2), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table(
        "trendline_signals", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timeframe", sa.String(), nullable=False), sa.Column("status", sa.String(), nullable=False), sa.Column("detected_on", sa.Date(), nullable=False), sa.Column("close", n(16, 2), nullable=False),
        sa.Column("resistance", n(16, 2), nullable=False), sa.Column("distance_pct", n(8, 2), nullable=False), sa.Column("quality", n(5, 1), nullable=False), sa.Column("pressure", n(5, 1)), sa.Column("touches", sa.Integer(), nullable=False),
        sa.Column("dried_up", sa.Boolean(), nullable=False), sa.Column("accumulating", sa.Boolean(), nullable=False), sa.Column("tightening", sa.Boolean(), nullable=False), sa.Column("vcp", sa.Boolean(), nullable=False),
        sa.Column("market", sa.String(), nullable=False), sa.Column("nifty_500", sa.Boolean(), nullable=False), sa.Column("broke_out", sa.Boolean(), nullable=False), sa.Column("bars_to_break", sa.Integer()), sa.Column("failed", sa.Boolean(), nullable=False),
        sa.Column("best_pct", n(10, 2)), sa.Column("worst_pct", n(10, 2)), sa.Column("return_pct", n(10, 2)), sa.Column("excess_pct", n(10, 2)), sa.Column("reached", sa.Boolean(), nullable=False))
    op.create_index("ix_trendline_signals_stock_id", "trendline_signals", ["stock_id"])
    op.create_index("ix_trendline_signals_detected_on", "trendline_signals", ["detected_on"])


def downgrade() -> None:
    for name in ("trendline_signals", "trendline_manual", "trendline_settings"):
        op.drop_table(name)
    op.drop_column("trendline_scores", "vcp")
