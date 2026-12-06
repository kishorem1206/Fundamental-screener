"""Daily price structure per stock (app/technical/opportunities/structure.py): averages, ATR compression, 52-week highs, returns
against benchmarks, horizontal resistance, volume, pullback and a structural reward:risk, for the opportunity dashboard.

Revision ID: 0075
Revises: 0074
"""
import sqlalchemy as sa
from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "daily_structure",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("as_of", sa.Date, nullable=False),           # the last completed session read
        sa.Column("metrics", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("daily_structure")
