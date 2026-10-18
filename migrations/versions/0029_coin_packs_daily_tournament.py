"""Packs for coins with chances (pity counter per player) and the daily FACEOFF tournament.

Revision ID: 0029
Revises: 0026

0027 (daily top) and 0028 (All★Star) live on their own branches. Whichever of them is merged
before this one, this migration's down_revision must then point at the latest one, so the
history stays one line.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("pack_pity", sa.SmallInteger, nullable=False, server_default="0"),
    )
    op.add_column(
        "tournaments",
        sa.Column("kind", sa.String(12), nullable=False, server_default="creator"),
    )
    op.add_column("tournaments", sa.Column("reminded_at", sa.DateTime(timezone=True)))
    op.alter_column("tournaments", "creator_id", nullable=True)
    op.create_check_constraint("tournament_kind", "tournaments", "kind IN ('creator','daily')")
    op.create_check_constraint(
        "tournament_owner", "tournaments", "(kind = 'daily') = (creator_id IS NULL)"
    )
    # one daily tournament per start time, even if two bot instances create it at once
    op.create_index(
        "uq_tournaments_daily_start",
        "tournaments",
        ["starts_at"],
        unique=True,
        postgresql_where=sa.text("kind = 'daily'"),
    )


def downgrade() -> None:
    op.drop_index("uq_tournaments_daily_start", table_name="tournaments")
    op.execute("DELETE FROM tournaments WHERE kind = 'daily'")
    op.drop_constraint("tournament_owner", "tournaments", type_="check")
    op.drop_constraint("tournament_kind", "tournaments", type_="check")
    op.alter_column("tournaments", "creator_id", nullable=False)
    op.drop_column("tournaments", "reminded_at")
    op.drop_column("tournaments", "kind")
    op.drop_column("users", "pack_pity")
