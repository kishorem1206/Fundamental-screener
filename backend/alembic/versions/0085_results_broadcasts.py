"""Results broadcast times for every company, from NSE's results feeds read by date range (R13, the results-odds model).

Revision ID: 0085
Revises: 0084
"""
import sqlalchemy as sa
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "results_broadcasts",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("quarter_end", sa.Date, nullable=False),
        sa.Column("basis", sa.String, nullable=False),
        sa.Column("broadcast_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("feed", sa.String, nullable=False),
        sa.PrimaryKeyConstraint("stock_id", "quarter_end", "basis"),
    )
    op.create_index("ix_results_broadcasts_broadcast_at", "results_broadcasts", ["broadcast_at"])


def downgrade() -> None:
    op.drop_index("ix_results_broadcasts_broadcast_at", table_name="results_broadcasts")
    op.drop_table("results_broadcasts")
