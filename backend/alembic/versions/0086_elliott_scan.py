"""Elliott Wave screener (app/technical/elliott, E2): one row per stock and timeframe with the primary count, its zone,
invalidation and ranking parts, and one summary row per stock. Research display only: no score reads these tables.

Revision ID: 0086
Revises: 0085
"""
import sqlalchemy as sa
from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "elliott_scan",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timeframe", sa.String(4), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),          # OK | INSUFFICIENT_DATA | NO_COUNT
        sa.Column("setup", sa.String(10), nullable=True),            # W2 … ABC_DONE
        sa.Column("pattern", sa.String(16), nullable=True),
        sa.Column("direction", sa.String(4), nullable=True),
        sa.Column("state", sa.String(16), nullable=True),            # FORMING … TURNING, INVALIDATED for 5 candles
        sa.Column("implication", sa.String(4), nullable=True),
        sa.Column("context", sa.String(4), nullable=True),
        sa.Column("leg", sa.String(4), nullable=True),
        sa.Column("price", sa.Float, nullable=True),
        sa.Column("atr", sa.Float, nullable=True),
        sa.Column("zone_low", sa.Float, nullable=True),
        sa.Column("zone_high", sa.Float, nullable=True),
        sa.Column("zone_n", sa.SmallInteger, nullable=True),
        sa.Column("projection", sa.Float, nullable=True),
        sa.Column("invalidation", sa.Float, nullable=True),
        sa.Column("invalidation_side", sa.String(5), nullable=True),
        sa.Column("structure_invalidation", sa.Float, nullable=True),
        sa.Column("zone_pct", sa.Float, nullable=True),
        sa.Column("zone_atr", sa.Float, nullable=True),
        sa.Column("inval_pct", sa.Float, nullable=True),
        sa.Column("inval_atr", sa.Float, nullable=True),
        sa.Column("validity", sa.Float, nullable=True),
        sa.Column("agreement", sa.Float, nullable=True),
        sa.Column("total", sa.Float, nullable=True),
        sa.Column("parts", sa.JSON, nullable=True),
        sa.Column("close_call", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("alt_setup", sa.String(10), nullable=True),
        sa.Column("alt_direction", sa.String(4), nullable=True),
        sa.Column("invalidated", sa.JSON, nullable=True),             # the last count that broke, while shown
        sa.Column("history", sa.JSON, nullable=True),                 # count changes, newest first (at most 10)
        sa.Column("limited", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("last_completed", sa.String, nullable=True),
        sa.Column("reading", sa.JSON, nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("stock_id", "timeframe"),
    )
    op.create_index("ix_elliott_scan_tf_setup_state", "elliott_scan", ["timeframe", "setup", "state"])
    op.create_index("ix_elliott_scan_tf_total", "elliott_scan", ["timeframe", "total"])
    op.create_table(
        "elliott_summary",
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False, primary_key=True),
        sa.Column("best_tf", sa.String(4), nullable=True),
        sa.Column("setup", sa.String(10), nullable=True),
        sa.Column("direction", sa.String(4), nullable=True),
        sa.Column("state", sa.String(16), nullable=True),
        sa.Column("total", sa.Float, nullable=True),
        sa.Column("timeframes", sa.JSON, nullable=False),             # tf → [setup, direction, state, total]
        sa.Column("intraday", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("limited", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("elliott_summary")
    op.drop_index("ix_elliott_scan_tf_total", table_name="elliott_scan")
    op.drop_index("ix_elliott_scan_tf_setup_state", table_name="elliott_scan")
    op.drop_table("elliott_scan")
