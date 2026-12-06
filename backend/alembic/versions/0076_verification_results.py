"""Deterministic validation results (app/fundamental/validation/, Claude migration plan Phase 2), recorded in shadow mode.

Revision ID: 0076
Revises: 0075
"""
import sqlalchemy as sa
from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "fa_verification_results",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.String, nullable=False),
        sa.Column("company_id", sa.String, nullable=False),
        sa.Column("analysis_id", sa.String, nullable=True),
        sa.Column("check_name", sa.String, nullable=False),
        sa.Column("status", sa.String, nullable=False),
        sa.Column("reason", sa.String, nullable=True),
        sa.Column("statement_type", sa.String, nullable=True),
        sa.Column("period", sa.String, nullable=True),
        sa.Column("difference", sa.Float, nullable=True),
        sa.Column("denominator", sa.Float, nullable=True),
        sa.Column("ratio", sa.Float, nullable=True),
        sa.Column("tolerance", sa.Float, nullable=True),
        sa.Column("details", sa.JSON, nullable=True),
        sa.Column("mode", sa.String, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_fa_verification_results_run_id", "fa_verification_results", ["run_id"])
    op.create_index("ix_fa_verification_results_status", "fa_verification_results", ["status"])
    op.create_index("ix_fa_verification_company_created", "fa_verification_results", ["company_id", "created_at"])


def downgrade() -> None:
    op.drop_table("fa_verification_results")
