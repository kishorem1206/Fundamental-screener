"""Tradebook imports: a history of every Kite tradebook upload, each trade linked to the import that
brought it (so an import can be undone), the auction flag Kite's tradebook carries, and the conflicts
found when a known trade ID arrives with different details (flagged, never overwritten).
"""
from alembic import op
import sqlalchemy as sa

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pf_imports",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("filename", sa.String, nullable=False),
        sa.Column("file_size", sa.Integer),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String, nullable=False),            # COMPLETED | FAILED | UNDONE
        sa.Column("total_records", sa.Integer, nullable=False, server_default="0"),
        sa.Column("new_records", sa.Integer, nullable=False, server_default="0"),
        sa.Column("duplicate_records", sa.Integer, nullable=False, server_default="0"),
        sa.Column("rejected_records", sa.Integer, nullable=False, server_default="0"),
        sa.Column("conflict_records", sa.Integer, nullable=False, server_default="0"),
        sa.Column("exception_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("first_trade_date", sa.Date),
        sa.Column("last_trade_date", sa.Date),
        sa.Column("summary", sa.JSON),
        sa.Column("error", sa.String),
        sa.Column("undone_at", sa.DateTime(timezone=True)),
    )
    op.add_column("pf_trades", sa.Column("import_id", sa.Integer, sa.ForeignKey("pf_imports.id", ondelete="SET NULL"), nullable=True))
    op.add_column("pf_trades", sa.Column("auction", sa.Boolean, nullable=True))
    op.create_index("pf_trades_import_idx", "pf_trades", ["import_id"])
    op.create_table(
        "pf_trade_conflicts",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("auth_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("import_id", sa.Integer, sa.ForeignKey("pf_imports.id", ondelete="CASCADE"), nullable=True),
        sa.Column("trade_pk", sa.BigInteger, sa.ForeignKey("pf_trades.id", ondelete="CASCADE"), nullable=True),
        sa.Column("exchange", sa.String),
        sa.Column("trade_id", sa.String, nullable=False),
        sa.Column("symbol", sa.String),
        sa.Column("differences", sa.JSON, nullable=False),        # {field: [stored, incoming]}
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column("resolution", sa.String),
    )


def downgrade() -> None:
    op.drop_table("pf_trade_conflicts")
    op.drop_index("pf_trades_import_idx", table_name="pf_trades")
    op.drop_column("pf_trades", "auction")
    op.drop_column("pf_trades", "import_id")
    op.drop_table("pf_imports")
