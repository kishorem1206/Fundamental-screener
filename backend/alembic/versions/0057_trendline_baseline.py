"""What an ordinary stock did over the backtest's dates, for comparing setups against.

Revision ID: 0057
Revises: 0056
Create Date: 2026-11-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trendline_baseline", sa.Column("market", sa.String(), primary_key=True), sa.Column("nifty_500", sa.Boolean(), primary_key=True), sa.Column("readings", sa.Integer(), nullable=False),
        sa.Column("mean_excess", sa.Numeric(8, 2), nullable=False), sa.Column("median_excess", sa.Numeric(8, 2), nullable=False), sa.Column("beat_share", sa.Numeric(5, 1), nullable=False))


def downgrade() -> None:
    op.drop_table("trendline_baseline")
