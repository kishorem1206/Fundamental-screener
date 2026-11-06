"""Results calendar: Yahoo's own actual EPS, to tell a real surprise from a different basis.

Revision ID: 0060
Revises: 0059
Create Date: 2026-11-02
"""
from alembic import op
import sqlalchemy as sa

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("results_calendar", sa.Column("eps_actual_yahoo", sa.Numeric(16, 2), nullable=True))
    op.add_column("results_calendar", sa.Column("history_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("results_calendar", "history_on")
    op.drop_column("results_calendar", "eps_actual_yahoo")
