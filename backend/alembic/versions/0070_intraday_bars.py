"""Intraday candles for the Bollinger screener (Important md files/Bollinger band.md, 19 Nov 2026).

`intraday_bars`: 5-minute and 60-minute candles inside NSE's 09:15–15:30 session. NSE has no intraday history,
so the app records its own 5-minute candles from NSE's minute feed (source NSE) and fills the past once from
Yahoo (source YAHOO); an NSE candle replaces a Yahoo one for the same start. `bb_intraday_watch`: stocks that get
intraday candles beyond Nifty 500 (flagged by the daily scan, or opened by the user).

Revision ID: 0070
Revises: 0069
"""
import sqlalchemy as sa
from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "intraday_bars",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interval", sa.String(4), nullable=False),            # '5m' or '60m'
        sa.Column("bar_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open", sa.Numeric(16, 4), nullable=False),
        sa.Column("high", sa.Numeric(16, 4), nullable=False),
        sa.Column("low", sa.Numeric(16, 4), nullable=False),
        sa.Column("close", sa.Numeric(16, 4), nullable=False),
        sa.Column("volume", sa.BigInteger, nullable=True),
        sa.Column("source", sa.String(8), nullable=False),              # 'NSE' or 'YAHOO'
        sa.Column("samples", sa.SmallInteger, nullable=True),           # NSE: minute samples inside the candle
        sa.Column("cum_volume", sa.BigInteger, nullable=True),          # NSE: day's running volume at the last sample
        sa.Column("partial", sa.Boolean, nullable=False, server_default=sa.false()),  # recording began mid-candle
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("stock_id", "interval", "bar_start"),
    )
    op.create_index("intraday_bars_start_idx", "intraday_bars", ["interval", "bar_start"])
    op.create_table(
        "bb_intraday_watch",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("reason", sa.String, nullable=False),                 # 'opened' or 'flagged'
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("bb_intraday_watch")
    op.drop_index("intraday_bars_start_idx", table_name="intraday_bars")
    op.drop_table("intraday_bars")
