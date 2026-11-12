"""NSE's list of exchange-traded funds (eq_etfseclist.csv), so the Daily Market Intelligence page can
tell an ETF from a share: an ETF's volume is market makers and fund flows, not accumulation.
"""
from alembic import op
import sqlalchemy as sa

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "nse_etfs",
        sa.Column("symbol", sa.String, primary_key=True),
        sa.Column("name", sa.String),
        sa.Column("underlying", sa.String),
        sa.Column("asset", sa.String),
        sa.Column("isin", sa.String),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("nse_etfs")
