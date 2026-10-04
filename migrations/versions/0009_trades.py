"""Card trades and the per-card trade lock (owner's matches since the card arrived).

Revision ID: 0009
Revises: 0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_cards",
        sa.Column("acquired_matches", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "trades",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("token", sa.String(32), nullable=False, unique=True),
        sa.Column(
            "from_user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "from_card_id",
            sa.BigInteger,
            sa.ForeignKey("user_cards.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("to_user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE")),
        sa.Column(
            "to_card_id", sa.BigInteger, sa.ForeignKey("user_cards.id", ondelete="CASCADE")
        ),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('open','proposed','done','declined','cancelled')", name="trade_status"
        ),
    )
    op.create_index("ix_trades_from_card_id", "trades", ["from_card_id"])
    op.create_index("ix_trades_to_card_id", "trades", ["to_card_id"])


def downgrade() -> None:
    op.drop_table("trades")
    op.drop_column("user_cards", "acquired_matches")
