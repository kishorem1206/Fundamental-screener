"""Days Kite covered: each trading day on which a person was logged in to Kite and the day's
trades were read. Kite's API gives only the current day's trades, so a trading day missing here
(and not covered by an uploaded tradebook) is a day whose trades the app does not have.
"""
from alembic import op
import sqlalchemy as sa

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pf_kite_days",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("trades", sa.Integer, nullable=False, server_default="0"),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("pf_kite_days")
