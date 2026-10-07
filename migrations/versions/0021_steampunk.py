"""Steampunk event (gears, blueprints, equipment worn on cards) and interface themes.

Revision ID: 0021
Revises: 0020
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("theme", sa.String(32), nullable=True))
    op.create_table(
        "steam_wallet",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("gears", sa.Integer, nullable=False, server_default="0"),
        sa.Column("blueprints", sa.Integer, nullable=False, server_default="0"),
        sa.Column("day", sa.Date, nullable=True),
        sa.Column("day_matches", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "steam_gear",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("tier", sa.Integer, nullable=False, server_default="1"),
        sa.Column(
            "user_card_id",
            sa.BigInteger,
            sa.ForeignKey("user_cards.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("user_id", "code", name="uq_steam_gear"),
    )
    op.create_index("ix_steam_gear_user_id", "steam_gear", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_steam_gear_user_id", table_name="steam_gear")
    op.drop_table("steam_gear")
    op.drop_table("steam_wallet")
    op.drop_column("users", "theme")
