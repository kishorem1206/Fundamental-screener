"""Company KPIs read from quarterly filings: the filing, its numbers and its stated plans.

Revision ID: 0054
Revises: 0053
Create Date: 2026-11-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None


def _stock() -> sa.Column:
    return sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False)


def _deck() -> sa.Column:
    return sa.Column("deck_id", sa.Integer(), sa.ForeignKey("company_decks.id", ondelete="CASCADE"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "company_decks", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), _stock(), sa.Column("quarter", sa.Date(), nullable=False),
        sa.Column("status", sa.String(), nullable=False), sa.Column("kind", sa.String()), sa.Column("filed_on", sa.Date()), sa.Column("url", sa.String()),
        sa.Column("pages", sa.Integer()), sa.Column("pages_read", sa.Integer()), sa.Column("kept", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected", sa.Integer(), nullable=False, server_default="0"), sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("note", sa.String()), sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("stock_id", "quarter", name="company_decks_stock_quarter_uniq"))
    op.create_index("ix_company_decks_stock_id", "company_decks", ["stock_id"])
    op.create_index("ix_company_decks_status", "company_decks", ["status"])
    op.create_table(
        "company_kpis", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), _deck(), _stock(),
        sa.Column("section", sa.String(), nullable=False), sa.Column("segment", sa.String(), nullable=False), sa.Column("metric", sa.String(), nullable=False),
        sa.Column("unit", sa.String()), sa.Column("period", sa.String(), nullable=False), sa.Column("value", sa.Numeric(22, 4), nullable=False), sa.Column("page", sa.Integer(), nullable=False))
    op.create_index("ix_company_kpis_deck_id", "company_kpis", ["deck_id"])
    op.create_index("ix_company_kpis_stock_id", "company_kpis", ["stock_id"])
    op.create_table(
        "company_plans", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), _deck(), _stock(), sa.Column("topic", sa.String(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False), sa.Column("quote", sa.Text(), nullable=False), sa.Column("page", sa.Integer(), nullable=False))
    op.create_index("ix_company_plans_deck_id", "company_plans", ["deck_id"])
    op.create_index("ix_company_plans_stock_id", "company_plans", ["stock_id"])


def downgrade() -> None:
    for name in ("company_plans", "company_kpis", "company_decks"):
        op.drop_table(name)
