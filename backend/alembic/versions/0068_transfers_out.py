"""Transfers out: shares that left the demat by off-market transfer (to another demat of yours, or a
gift), entered on the Reconciliation page as a TRANSFER_OUT lot in pf_opening_lots. They take lots
first in, first out at cost, with no gain or loss, as Zerodha's P&L books them. The FIFO ledger
records them as allocations whose sale side is the transfer, not a trade.

Revision ID: 0068
Revises: 0067
"""
import sqlalchemy as sa
from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("pf_fifo_allocations", "sell_trade_pk", nullable=True)
    op.add_column("pf_fifo_allocations", sa.Column("sale_kind", sa.String, nullable=False, server_default="SALE"))   # SALE | TRANSFER_OUT
    op.add_column("pf_fifo_allocations", sa.Column("transfer_lot_id", sa.Integer, sa.ForeignKey("pf_opening_lots.id", ondelete="CASCADE"), nullable=True))
    op.create_check_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations",
                               "(sale_kind = 'SALE' and sell_trade_pk is not null) or (sale_kind = 'TRANSFER_OUT' and transfer_lot_id is not null)")


def downgrade() -> None:
    op.execute("delete from pf_fifo_allocations where sale_kind <> 'SALE'")
    op.drop_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations")
    op.drop_column("pf_fifo_allocations", "transfer_lot_id")
    op.drop_column("pf_fifo_allocations", "sale_kind")
    op.alter_column("pf_fifo_allocations", "sell_trade_pk", nullable=False)
