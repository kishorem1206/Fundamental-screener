"""Portfolio per person: holdings and settings get an owner; broker connections, tradebook,
positions; time each person actively uses the app.

The holdings already stored belong to the first admin (the app's owner before accounts existed).

Revision ID: 0062
Revises: 0061
Create Date: 2026-11-06
"""
from alembic import op
import sqlalchemy as sa

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pf_holdings", sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=True))
    op.execute("update pf_holdings set user_id = (select min(id) from auth_users where role = 'admin')")
    op.execute("delete from pf_holdings where user_id is null")
    op.alter_column("pf_holdings", "user_id", nullable=False)
    op.drop_index("pf_holdings_source_idx", "pf_holdings")
    op.create_index("pf_holdings_user_source_idx", "pf_holdings", ["user_id", "source"])

    # One shared settings row before; never written, so it is rebuilt keyed by person.
    op.drop_table("pf_settings")
    op.create_table(
        "pf_settings",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "pf_connections",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("kind", sa.String(), primary_key=True),
        sa.Column("api_key", sa.String(), nullable=True),
        sa.Column("api_secret", sa.String(), nullable=True),
        sa.Column("token", sa.String(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("account_id", sa.String(), nullable=True),
        sa.Column("account_name", sa.String(), nullable=True),
        sa.Column("url", sa.String(), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_import_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_import", sa.JSON(), nullable=True),
        sa.Column("last_error", sa.String(), nullable=True),
    )

    op.create_table(
        "pf_trades",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("symbol", sa.String(), nullable=False),
        sa.Column("isin", sa.String(), nullable=True),
        sa.Column("exchange", sa.String(), nullable=True),
        sa.Column("segment", sa.String(), nullable=True),
        sa.Column("series", sa.String(), nullable=True),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("trade_type", sa.String(), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 4), nullable=False),
        sa.Column("price", sa.Numeric(20, 4), nullable=False),
        sa.Column("trade_id", sa.String(), nullable=True),
        sa.Column("order_id", sa.String(), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("pf_trades_user_date_idx", "pf_trades", ["user_id", "trade_date"])
    # The same exchange trade read twice (tradebook CSV, then Kite, then the sheet) is stored once.
    op.create_index("pf_trades_unique_trade", "pf_trades", ["user_id", "exchange", "trade_id"], unique=True,
                    postgresql_where=sa.text("trade_id is not null"))

    op.create_table(
        "pf_positions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("stock_id", sa.String(), sa.ForeignKey("stocks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("symbol", sa.String(), nullable=False),
        sa.Column("exchange", sa.String(), nullable=True),
        sa.Column("product", sa.String(), nullable=True),
        sa.Column("quantity", sa.Numeric(20, 4), nullable=False),
        sa.Column("overnight_quantity", sa.Numeric(20, 4), nullable=True),
        sa.Column("average_price", sa.Numeric(20, 4), nullable=True),
        sa.Column("last_price", sa.Numeric(20, 4), nullable=True),
        sa.Column("close_price", sa.Numeric(20, 4), nullable=True),
        sa.Column("pnl", sa.Numeric(20, 2), nullable=True),
        sa.Column("realised", sa.Numeric(20, 2), nullable=True),
        sa.Column("unrealised", sa.Numeric(20, 2), nullable=True),
        sa.Column("day_buy_quantity", sa.Numeric(20, 4), nullable=True),
        sa.Column("day_sell_quantity", sa.Numeric(20, 4), nullable=True),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw", sa.JSON(), nullable=True),
    )

    op.create_table(
        "auth_usage",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("auth_users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("hour", sa.SmallInteger(), primary_key=True),
        sa.Column("section", sa.String(), primary_key=True),
        sa.Column("seconds", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("auth_usage")
    op.drop_table("pf_positions")
    op.drop_index("pf_trades_unique_trade", "pf_trades")
    op.drop_index("pf_trades_user_date_idx", "pf_trades")
    op.drop_table("pf_trades")
    op.drop_table("pf_connections")
    op.drop_table("pf_settings")
    op.create_table(
        "pf_settings",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.drop_index("pf_holdings_user_source_idx", "pf_holdings")
    op.create_index("pf_holdings_source_idx", "pf_holdings", ["source"])
    op.drop_column("pf_holdings", "user_id")
