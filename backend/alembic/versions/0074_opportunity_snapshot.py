"""Daily Technical Opportunity Dashboard (app/technical/opportunities): one snapshot of each category's list per market day, so the
next day can tell which refined entry setups were invalidated.

Revision ID: 0074
Revises: 0073
"""
import sqlalchemy as sa
from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opportunity_snapshot",
        sa.Column("as_of", sa.Date, nullable=False),                  # the daily candle the lists were built on
        sa.Column("category", sa.String(16), nullable=False),         # upper, monthly_lower, div_macd, confluence, refined
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer, nullable=True),                 # position in the ranked list (None: listed, not ranked)
        sa.Column("label", sa.String(40), nullable=False),
        sa.Column("score", sa.Numeric(6, 1), nullable=True),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("as_of", "category", "stock_id"),
    )


def downgrade() -> None:
    op.drop_table("opportunity_snapshot")
