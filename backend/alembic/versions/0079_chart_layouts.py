"""Chart workspace: per-user named layouts (docs/specs/tradingview/, roadmap Phase 10). User content only.

Revision ID: 0079
Revises: 0078
"""
import sqlalchemy as sa
from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_layouts",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("layout", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_chart_layouts_user_name"),
    )
    op.create_index("ix_chart_layouts_user_id", "chart_layouts", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_chart_layouts_user_id", table_name="chart_layouts")
    op.drop_table("chart_layouts")
