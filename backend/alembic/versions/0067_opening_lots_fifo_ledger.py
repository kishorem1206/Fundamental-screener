"""Opening lots, the FIFO matching ledger, and their audit.

  pf_opening_lots      shares acquired outside the imported tradebook (IPO allotment, older holding,
                       transfer from another broker, corporate action, other). Never a trade. A lot
                       with no price is PENDING COST BASIS. Soft-deleted, so its history stays.
  pf_opening_lot_audit every create, edit and delete of an opening lot, with before and after.
  pf_fifo_allocations  how each sale was matched, first in, first out, to purchases and opening lots
                       (and any quantity left unmatched). Rebuilt from the ledger after every change.
  pf_fifo_rebuilds     each rebuild: why, and which stocks' matches changed.
"""
from alembic import op
import sqlalchemy as sa

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pf_opening_lots",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("symbol", sa.String, nullable=False),
        sa.Column("isin", sa.String),
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="SET NULL")),
        sa.Column("source_type", sa.String, nullable=False),      # IPO | EXISTING | TRANSFER | CORPORATE_ACTION | OTHER
        sa.Column("quantity", sa.Numeric(20, 4), nullable=False),
        sa.Column("price", sa.Numeric(20, 4)),                    # null: pending cost basis
        sa.Column("acquired_on", sa.Date, nullable=False),        # allotment / acquisition date
        sa.Column("credited_on", sa.Date),                        # demat credit date (IPO), optional
        sa.Column("notes", sa.String),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
    )
    op.create_index("pf_opening_lots_no_duplicate", "pf_opening_lots", ["user_id", "symbol", "source_type", "acquired_on", "quantity"],
                    unique=True, postgresql_where=sa.text("deleted_at is null"))
    op.create_table(
        "pf_opening_lot_audit",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("lot_id", sa.Integer, sa.ForeignKey("pf_opening_lots.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String, nullable=False),          # CREATE | UPDATE | DELETE
        sa.Column("before", sa.JSON),
        sa.Column("after", sa.JSON),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "pf_fifo_allocations",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symbol", sa.String, nullable=False),
        sa.Column("sell_trade_pk", sa.BigInteger, sa.ForeignKey("pf_trades.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lot_kind", sa.String, nullable=False),        # TRADE | OPENING | UNMATCHED
        sa.Column("buy_trade_pk", sa.BigInteger, sa.ForeignKey("pf_trades.id", ondelete="CASCADE")),
        sa.Column("opening_lot_id", sa.Integer, sa.ForeignKey("pf_opening_lots.id", ondelete="CASCADE")),
        sa.Column("sell_date", sa.Date, nullable=False),
        sa.Column("buy_date", sa.Date),
        sa.Column("quantity", sa.Numeric(20, 4), nullable=False),  # restated for later splits and bonuses
        sa.Column("buy_price", sa.Numeric(20, 4)),
        sa.Column("sell_price", sa.Numeric(20, 4), nullable=False),
        sa.Column("cost", sa.Numeric(20, 2)),                     # null: pending cost basis or unmatched
        sa.Column("proceeds", sa.Numeric(20, 2), nullable=False),
        sa.Column("realised", sa.Numeric(20, 2)),
        sa.Column("holding_days", sa.Integer),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("pf_fifo_allocations_user_symbol", "pf_fifo_allocations", ["user_id", "symbol"])
    op.create_table(
        "pf_fifo_rebuilds",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String, nullable=False),
        sa.Column("allocations", sa.Integer, nullable=False),
        sa.Column("changed_symbols", sa.JSON),
    )


def downgrade() -> None:
    op.drop_table("pf_fifo_rebuilds")
    op.drop_index("pf_fifo_allocations_user_symbol", table_name="pf_fifo_allocations")
    op.drop_table("pf_fifo_allocations")
    op.drop_table("pf_opening_lot_audit")
    op.drop_index("pf_opening_lots_no_duplicate", table_name="pf_opening_lots")
    op.drop_table("pf_opening_lots")
