"""Setups (app/technical/setups): one row per stock and setup with today's reading. Shared by every setup (Qullamaggie
first, Minervini next). Research display only: no score, gate or decision reads it.

Revision ID: 0091
Revises: 0090
"""
import sqlalchemy as sa
from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "setup_scan",
        sa.Column("setup", sa.String(20), nullable=False),           # qullamaggie | …
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("as_of", sa.Date, nullable=False),
        sa.Column("status", sa.String(12), nullable=False),          # the setup's own statuses, or LEFT_OUT
        sa.Column("eligible", sa.Boolean, nullable=False),
        sa.Column("metrics", sa.JSON, nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("setup", "stock_id"),
    )
    op.create_index("ix_setup_scan_status", "setup_scan", ["setup", "status"])


def downgrade() -> None:
    op.drop_index("ix_setup_scan_status", table_name="setup_scan")
    op.drop_table("setup_scan")
