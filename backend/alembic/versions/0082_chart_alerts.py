"""Chart workspace: alerts and their history (docs/specs/tradingview/WORKSPACE_PLAN_W1_W13.md, W7). User content only:
the conditions the user set and when they fired.

Revision ID: 0082
Revises: 0081
"""
import sqlalchemy as sa
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_alerts",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("stock_id", sa.String, nullable=False, index=True),
        sa.Column("tf", sa.String, nullable=False),
        sa.Column("condition", sa.JSON, nullable=False),
        sa.Column("frequency", sa.String, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("message", sa.Text, nullable=True),
        sa.Column("notify", sa.JSON, nullable=False),
        sa.Column("status", sa.String, nullable=False, server_default="active"),
        sa.Column("last_fired_bar", sa.BigInteger, nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "chart_alert_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("alert_id", sa.Integer, sa.ForeignKey("chart_alerts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("fired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("bar_t", sa.BigInteger, nullable=False),
        sa.Column("price", sa.Float, nullable=True),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("delivery", sa.JSON, nullable=False),
        sa.Column("seen", sa.Boolean, nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_table("chart_alert_events")
    op.drop_table("chart_alerts")
