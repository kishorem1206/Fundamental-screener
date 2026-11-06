"""Every trendline's lifecycle: when it formed, how it ended, and which line came next.

Revision ID: 0058
Revises: 0057
Create Date: 2026-11-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trendline_lines", sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True), sa.Column("timeframe", sa.String(), primary_key=True), sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("number", sa.Integer(), nullable=False), sa.Column("lead", sa.Boolean(), nullable=False), sa.Column("state", sa.String(), nullable=False), sa.Column("kind", sa.String()), sa.Column("reason", sa.String()),
        sa.Column("start_date", sa.Date(), nullable=False), sa.Column("start_price", sa.Numeric(16, 2), nullable=False), sa.Column("second_date", sa.Date(), nullable=False), sa.Column("second_price", sa.Numeric(16, 2), nullable=False),
        sa.Column("slope", sa.Float(), nullable=False), sa.Column("touches", JSONB(), nullable=False), sa.Column("created_on", sa.Date(), nullable=False), sa.Column("activated_on", sa.Date()), sa.Column("ended_on", sa.Date()),
        sa.Column("next_number", sa.Integer()), sa.Column("resistance", sa.Numeric(16, 2), nullable=False), sa.Column("distance_pct", sa.Numeric(8, 2)), sa.Column("quality", sa.Numeric(5, 1), nullable=False),
        sa.Column("confirmed", sa.Boolean(), nullable=False), sa.Column("pokes", sa.Integer(), nullable=False), sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False))


def downgrade() -> None:
    op.drop_table("trendline_lines")
