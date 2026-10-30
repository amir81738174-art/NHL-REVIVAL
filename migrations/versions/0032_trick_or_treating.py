"""«Trick or Treating» (31.10): a player's street, door, knocks and the door waiting for a match.

Revision ID: 0032
Revises: 0031
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trick_players",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("street", sa.Integer, nullable=False, server_default="1"),
        sa.Column("door", sa.Integer, nullable=False, server_default="1"),
        sa.Column("knocks_earned", sa.Integer, nullable=False, server_default="0"),
        sa.Column("knocks_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("pending", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("pending_match_id", sa.BigInteger),
    )
    op.create_index("ix_trick_players_match", "trick_players", ["pending_match_id"])


def downgrade() -> None:
    op.drop_index("ix_trick_players_match", "trick_players")
    op.drop_table("trick_players")
