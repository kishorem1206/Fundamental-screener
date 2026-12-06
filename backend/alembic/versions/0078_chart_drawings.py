"""Chart workspace: per-user drawings (docs/specs/tradingview/, roadmap Phase 6). User content only.

Revision ID: 0078
Revises: 0077
"""
import sqlalchemy as sa
from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chart_drawings",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stock_id", sa.String, nullable=False),
        sa.Column("tf_scope", sa.String, nullable=False, server_default="all"),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("points", sa.JSON, nullable=False),
        sa.Column("style", sa.JSON, nullable=False),
        sa.Column("text", sa.String, nullable=True),
        sa.Column("locked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_chart_drawings_user_stock", "chart_drawings", ["user_id", "stock_id"])


def downgrade() -> None:
    op.drop_index("ix_chart_drawings_user_stock", table_name="chart_drawings")
    op.drop_table("chart_drawings")
