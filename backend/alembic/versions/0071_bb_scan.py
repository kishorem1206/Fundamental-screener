"""Bollinger screener scan results (app/technical/bollinger/scan.py): one row per stock and timeframe, replaced each scan.

Revision ID: 0071
Revises: 0070
"""
import sqlalchemy as sa
from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bb_scan",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timeframe", sa.String(4), nullable=False),
        sa.Column("signal", sa.String(32), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False),
        sa.Column("detail", sa.String, nullable=True),
        sa.Column("last_completed", sa.String, nullable=True),      # start of the last completed candle
        sa.Column("metrics", sa.JSON, nullable=False),              # engine.metrics without the recent path
        sa.Column("reasons", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("stock_id", "timeframe"),
    )
    op.create_index("bb_scan_signal_idx", "bb_scan", ["timeframe", "signal"])


def downgrade() -> None:
    op.drop_index("bb_scan_signal_idx", table_name="bb_scan")
    op.drop_table("bb_scan")
