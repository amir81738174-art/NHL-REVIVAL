"""Trade rooms: invitation status, both-side confirmations, chat, input state.

Revision ID: 0011
Revises: 0010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("trade_status", "trades", type_="check")
    op.create_check_constraint(
        "trade_status",
        "trades",
        "status IN ('invited','open','proposed','done','declined','cancelled')",
    )
    for name in ("from_ready", "to_ready"):
        op.add_column(
            "trades", sa.Column(name, sa.Boolean, nullable=False, server_default="false")
        )
    op.add_column("users", sa.Column("chat_trade_id", sa.BigInteger))
    op.add_column("users", sa.Column("trade_prompt_at", sa.DateTime(timezone=True)))
    op.create_table(
        "trade_messages",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "trade_id",
            sa.BigInteger,
            sa.ForeignKey("trades.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("text", sa.String(500), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_trade_messages_trade_id", "trade_messages", ["trade_id"])
    # old-style unfinished trades cannot continue in the new flow
    op.execute("UPDATE trades SET status = 'cancelled' WHERE status IN ('open', 'proposed')")


def downgrade() -> None:
    op.drop_table("trade_messages")
    op.drop_column("users", "trade_prompt_at")
    op.drop_column("users", "chat_trade_id")
    op.drop_column("trades", "to_ready")
    op.drop_column("trades", "from_ready")
