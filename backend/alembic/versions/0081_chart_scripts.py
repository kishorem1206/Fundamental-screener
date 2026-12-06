"""Chart workspace: the user's own indicator formulas, "My scripts" (docs/specs/tradingview/WORKSPACE_PLAN_W1_W13.md, W6).
User content only: the formula text, never computed values.

Revision ID: 0081
Revises: 0080
"""
import sqlalchemy as sa
from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_scripts",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("code", sa.Text, nullable=False),
        sa.Column("pane", sa.String, nullable=False, server_default="own"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_chart_scripts_user_name"),
    )


def downgrade() -> None:
    op.drop_table("chart_scripts")
