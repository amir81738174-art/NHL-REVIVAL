"""Trades with several cards per side (trade_items).

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trade_items",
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
        sa.Column(
            "card_id",
            sa.BigInteger,
            sa.ForeignKey("user_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.UniqueConstraint("trade_id", "card_id", name="uq_trade_item"),
    )
    op.create_index("ix_trade_items_trade_id", "trade_items", ["trade_id"])
    op.create_index("ix_trade_items_card_id", "trade_items", ["card_id"])
    op.execute(
        "INSERT INTO trade_items (trade_id, user_id, card_id) "
        "SELECT id, from_user_id, from_card_id FROM trades"
    )
    op.execute(
        "INSERT INTO trade_items (trade_id, user_id, card_id) "
        "SELECT id, to_user_id, to_card_id FROM trades WHERE to_card_id IS NOT NULL"
    )
    op.drop_index("ix_trades_from_card_id", "trades")
    op.drop_index("ix_trades_to_card_id", "trades")
    op.drop_column("trades", "from_card_id")
    op.drop_column("trades", "to_card_id")


def downgrade() -> None:
    op.add_column("trades", sa.Column("from_card_id", sa.BigInteger))
    op.add_column("trades", sa.Column("to_card_id", sa.BigInteger))
    op.drop_table("trade_items")
