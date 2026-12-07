"""Chart workspace: the user's watchlists (docs/specs/tradingview/WORKSPACE_PLAN_W1_W13.md, W9). User content only.

Revision ID: 0083
Revises: 0082
"""
import sqlalchemy as sa
from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_watchlists",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("items", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_chart_watchlists_user_name"),
    )


def downgrade() -> None:
    op.drop_table("chart_watchlists")
