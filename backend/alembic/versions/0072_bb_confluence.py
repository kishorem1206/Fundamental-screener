"""Bollinger screener confluence score and entry readiness per stock (app/technical/bollinger/confluence.py), replaced each scan.

Revision ID: 0072
Revises: 0071
"""
import sqlalchemy as sa
from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bb_confluence",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("score", sa.Numeric(5, 1), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("intraday", sa.Boolean, nullable=False),
        sa.Column("detail", sa.JSON, nullable=False),   # parts, penalties, coverage, reasons, status reasons
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("bb_confluence_score_idx", "bb_confluence", ["score"])


def downgrade() -> None:
    op.drop_index("bb_confluence_score_idx", table_name="bb_confluence")
    op.drop_table("bb_confluence")
