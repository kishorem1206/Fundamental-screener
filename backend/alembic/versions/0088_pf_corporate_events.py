"""Portfolio corporate events and the review queue (app/portfolio/review.py).

pf_corporate_events  a rename, demerger, merger, delisting or buyback that changes a person's holdings outside the
                     tradebook. AUTO rows are proposals built from NSE's records and the person's trades; nothing
                     changes P&L, FIFO or tax until the person approves one (status APPROVED).
pf_event_audit       every create, edit, approval and rejection of an event.
pf_opening_lots      gains `proposal`: where a proposed lot's values came from (NSE issue price, band, dates).
pf_fifo_allocations  gains `event_id`: the event a matched lot came through (a TMCV sale traced to the Tata Motors buy).

Revision ID: 0088
Revises: 0087
"""
import sqlalchemy as sa
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pf_corporate_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("event_type", sa.String, nullable=False),          # RENAME | DEMERGER | MERGER | DELISTING | BUYBACK
        sa.Column("symbol", sa.String, nullable=False),               # the stock held before the event (the parent)
        sa.Column("isin", sa.String, nullable=True),
        sa.Column("new_symbol", sa.String, nullable=True),            # renamed to, demerged child, merged into
        sa.Column("new_isin", sa.String, nullable=True),
        sa.Column("effective_on", sa.Date, nullable=False),           # ex-date or record date
        sa.Column("ratio", sa.Numeric(20, 6), nullable=True),         # new shares per old share
        sa.Column("cost_share", sa.Numeric(9, 6), nullable=True),     # DEMERGER: fraction of cost the parent keeps (0-1)
        sa.Column("price", sa.Numeric(20, 4), nullable=True),         # DELISTING exit price (0 = written off), BUYBACK price
        sa.Column("quantity", sa.Numeric(20, 4), nullable=True),      # BUYBACK: shares accepted; DELISTING: none = all held
        sa.Column("status", sa.String, nullable=False, server_default="PROPOSED"),   # PROPOSED | APPROVED | REJECTED
        sa.Column("source", sa.String, nullable=False, server_default="USER"),       # AUTO | USER
        sa.Column("evidence", sa.JSON, nullable=True),
        sa.Column("notes", sa.String, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "event_type", "symbol", "effective_on", name="uq_pf_event"),
    )
    op.create_table(
        "pf_event_audit",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.Integer, sa.ForeignKey("pf_corporate_events.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String, nullable=False),               # CREATE | UPDATE | APPROVE | REJECT | DELETE
        sa.Column("before", sa.JSON, nullable=True),
        sa.Column("after", sa.JSON, nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column("pf_opening_lots", sa.Column("proposal", sa.JSON, nullable=True))
    op.add_column("pf_fifo_allocations", sa.Column("event_id", sa.Integer,
                                                   sa.ForeignKey("pf_corporate_events.id", ondelete="SET NULL"), nullable=True))


def downgrade() -> None:
    op.drop_column("pf_fifo_allocations", "event_id")
    op.drop_column("pf_opening_lots", "proposal")
    op.drop_table("pf_event_audit")
    op.drop_table("pf_corporate_events")
