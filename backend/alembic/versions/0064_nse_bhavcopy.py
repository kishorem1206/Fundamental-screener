"""NSE's full daily bhavcopy (sec_bhavdata_full): official close, previous close, traded quantity,
turnover, number of trades, and delivery quantity and percentage, per symbol and series, for the
Daily Market Intelligence page (app/markets/daily/).
"""
from alembic import op
import sqlalchemy as sa

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "nse_bhavcopy_daily",
        sa.Column("bar_date", sa.Date, primary_key=True),
        sa.Column("symbol", sa.String, primary_key=True),
        sa.Column("series", sa.String, primary_key=True),
        sa.Column("stock_id", sa.String, sa.ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("prev_close", sa.Numeric(16, 4)),
        sa.Column("open", sa.Numeric(16, 4)),
        sa.Column("high", sa.Numeric(16, 4)),
        sa.Column("low", sa.Numeric(16, 4)),
        sa.Column("close", sa.Numeric(16, 4), nullable=False),
        sa.Column("avg_price", sa.Numeric(16, 4)),
        sa.Column("volume", sa.BigInteger),
        sa.Column("turnover_lacs", sa.Numeric(18, 4)),
        sa.Column("trades", sa.BigInteger),
        sa.Column("deliv_qty", sa.BigInteger),
        sa.Column("deliv_pct", sa.Numeric(6, 2)),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("nse_bhavcopy_daily_stock_idx", "nse_bhavcopy_daily", ["stock_id", "bar_date"])


def downgrade() -> None:
    op.drop_index("nse_bhavcopy_daily_stock_idx", table_name="nse_bhavcopy_daily")
    op.drop_table("nse_bhavcopy_daily")
