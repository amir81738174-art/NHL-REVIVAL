"""Event «Neon Coast: Большой куш»: the players of the event, their cash, stars and contracts.

Revision ID: 0037
Revises: 0036
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0037"
down_revision: str | None = "0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "neon_players",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("stars", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("dirty", sa.Integer, nullable=False, server_default="0"),
        sa.Column("clean", sa.Integer, nullable=False, server_default="0"),
        sa.Column("laundered", sa.Integer, nullable=False, server_default="0"),
        sa.Column("arrests", sa.Integer, nullable=False, server_default="0"),
        sa.Column("contracts_day", sa.Date),
        sa.Column(
            "contracts_done", postgresql.JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")
        ),
        sa.Column("contracts_total", sa.Integer, nullable=False, server_default="0"),
        sa.Column("reached_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "dirty >= 0 AND clean >= 0 AND laundered >= 0", name="neon_cash_non_negative"
        ),
        sa.CheckConstraint("stars BETWEEN 0 AND 5", name="neon_stars_range"),
    )
    op.create_index("ix_neon_players_rank", "neon_players", ["laundered", "reached_at"])


def downgrade() -> None:
    op.drop_index("ix_neon_players_rank", table_name="neon_players")
    op.drop_table("neon_players")
