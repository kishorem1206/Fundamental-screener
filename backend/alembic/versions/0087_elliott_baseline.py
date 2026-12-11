"""Elliott Wave historical check (app/technical/elliott/backtest.py, E6): how past readings went, one row per timeframe,
setup, direction and group. Display only ("not used to set any rule"); no score, gate or threshold reads it.

Revision ID: 0087
Revises: 0086
"""
import sqlalchemy as sa
from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "elliott_baseline",
        sa.Column("timeframe", sa.String(4), nullable=False),         # 1D | 1W
        sa.Column("setup", sa.String(10), nullable=False),            # W2 | W4 | C | W3 (early)
        sa.Column("direction", sa.String(4), nullable=False),         # up | down (the count's direction)
        sa.Column("grp", sa.String(16), nullable=False),              # all | zone:1 | zone:2 | zone:3+ | nifty500
        sa.Column("readings", sa.Integer, nullable=False),
        sa.Column("held", sa.Integer, nullable=False),                # reached the reference level first
        sa.Column("failed", sa.Integer, nullable=False),              # reached the failure level first
        sa.Column("unresolved", sa.Integer, nullable=False),          # neither within the horizon
        sa.Column("held_pct", sa.Float, nullable=True),               # of the resolved readings
        sa.Column("chance_pct", sa.Float, nullable=True),             # a coin-flip walk over the same two distances
        sa.Column("median_bars", sa.Float, nullable=True),            # to resolution, resolved readings
        sa.Column("first_date", sa.String(10), nullable=True),
        sa.Column("last_date", sa.String(10), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("timeframe", "setup", "direction", "grp"),
    )


def downgrade() -> None:
    op.drop_table("elliott_baseline")
