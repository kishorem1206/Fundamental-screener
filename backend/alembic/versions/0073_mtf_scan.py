"""Multi-timeframe RSI and MACD screeners (app/technical/mtf): per stock, timeframe and indicator readings, and the score.

Revision ID: 0073
Revises: 0072
"""
import sqlalchemy as sa
from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mtf_scan",
        sa.Column("indicator", sa.String(8), nullable=False),        # 'RSI' or 'MACD'
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timeframe", sa.String(4), nullable=False),
        sa.Column("signal", sa.String(32), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False),
        sa.Column("detail", sa.String, nullable=True),
        sa.Column("last_completed", sa.String, nullable=True),
        sa.Column("metrics", sa.JSON, nullable=False),
        sa.Column("reasons", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("indicator", "stock_id", "timeframe"),
    )
    op.create_table(
        "mtf_confluence",
        sa.Column("indicator", sa.String(8), nullable=False),
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("score", sa.Numeric(5, 1), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("intraday", sa.Boolean, nullable=False),
        sa.Column("detail", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("indicator", "stock_id"),
    )


def downgrade() -> None:
    op.drop_table("mtf_confluence")
    op.drop_table("mtf_scan")
