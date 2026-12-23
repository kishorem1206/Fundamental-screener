"""The business model a person approved for a company (roadmap I3), and the audit of every change. New tables only.

Revision ID: 0090
Revises: 0089
"""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "company_business_models",
        sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("isin", sa.String(12)),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("primary_model", sa.String(80)),
        sa.Column("secondary_model", sa.String(80)),
        sa.Column("note", sa.Text()),
        sa.Column("evidence", JSONB(), nullable=False, server_default="{}"),
        sa.Column("approved_by", sa.String(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("(status = 'CURATED' and primary_model is not null) or (status = 'REVIEW' and primary_model is null)",
                           name="company_business_models_status"),
        sa.CheckConstraint("secondary_model is null or secondary_model <> primary_model", name="company_business_models_two_models"),
    )
    op.create_table(
        "company_business_model_audit",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("stock_id", sa.String(), nullable=False, index=True),
        sa.Column("action", sa.String(10), nullable=False),
        sa.Column("before", JSONB()),
        sa.Column("after", JSONB()),
        sa.Column("by", sa.String(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("company_business_model_audit")
    op.drop_table("company_business_models")
