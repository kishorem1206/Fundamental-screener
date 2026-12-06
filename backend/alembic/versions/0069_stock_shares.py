"""NSE's issued share count on each stock, so market cap is NSE's close × NSE's shares (the user's
NSE-first rule, 15 Nov 2026). Filled weekly by app.prices.nse_market.refresh_shares.

Revision ID: 0069
Revises: 0068
"""
import sqlalchemy as sa
from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("stocks", sa.Column("shares_outstanding", sa.Numeric(20, 0), nullable=True))
    op.add_column("stocks", sa.Column("shares_as_of", sa.Date, nullable=True))


def downgrade() -> None:
    op.drop_column("stocks", "shares_as_of")
    op.drop_column("stocks", "shares_outstanding")
