"""A FIFO allocation can belong to an approved event's disposal (a delisting or a buyback: review.py), which has no
trade row behind it: the check that every allocation has a sale accepts one identified by its event. The event
link cascades, since the ledger is derived and rebuilt after every change.

Revision ID: 0089
Revises: 0088
"""
from alembic import op

revision = "0089"
down_revision = "0088"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations")
    op.create_check_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations",
                               "(sale_kind = 'SALE' and sell_trade_pk is not null) or (sale_kind = 'TRANSFER_OUT' and transfer_lot_id is not null) "
                               "or (sale_kind in ('DELISTING', 'BUYBACK') and event_id is not null)")
    op.drop_constraint("pf_fifo_allocations_event_id_fkey", "pf_fifo_allocations", type_="foreignkey")
    op.create_foreign_key("pf_fifo_allocations_event_id_fkey", "pf_fifo_allocations", "pf_corporate_events", ["event_id"], ["id"], ondelete="CASCADE")


def downgrade() -> None:
    op.execute("delete from pf_fifo_allocations where sale_kind in ('DELISTING', 'BUYBACK')")
    op.drop_constraint("pf_fifo_allocations_event_id_fkey", "pf_fifo_allocations", type_="foreignkey")
    op.create_foreign_key("pf_fifo_allocations_event_id_fkey", "pf_fifo_allocations", "pf_corporate_events", ["event_id"], ["id"], ondelete="SET NULL")
    op.drop_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations")
    op.create_check_constraint("pf_fifo_allocations_has_a_sale", "pf_fifo_allocations",
                               "(sale_kind = 'SALE' and sell_trade_pk is not null) or (sale_kind = 'TRANSFER_OUT' and transfer_lot_id is not null)")
