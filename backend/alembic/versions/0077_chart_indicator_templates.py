"""Chart workspace: per-user indicator templates (docs/specs/tradingview/, roadmap Phase 5). User content only.

Revision ID: 0077
Revises: 0076
"""
import sqlalchemy as sa
from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_indicator_templates",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("specs", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_chart_indicator_templates_user_name"),
    )
    op.create_index("ix_chart_indicator_templates_user_id", "chart_indicator_templates", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_chart_indicator_templates_user_id", table_name="chart_indicator_templates")
    op.drop_table("chart_indicator_templates")
