"""Clans: clans, their members, points of a clan season; users.clan_left_at for the rejoin pause.

Revision ID: 0036
Revises: 0035
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0036"
down_revision: str | None = "0035"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("clan_left_at", sa.DateTime(timezone=True)))
    op.create_table(
        "clans",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("name", sa.String(24), nullable=False),
        sa.Column(
            "owner_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("invite", sa.String(16), nullable=False, unique=True),
        sa.Column("is_open", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("uq_clans_name", "clans", [sa.text("lower(name)")], unique=True)
    op.create_table(
        "clan_members",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "clan_id", sa.BigInteger, sa.ForeignKey("clans.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("role", sa.String(8), nullable=False, server_default="member"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_clan_members_clan", "clan_members", ["clan_id"])
    op.create_table(
        "clan_points",
        sa.Column("season", sa.String(16), primary_key=True),
        sa.Column(
            "clan_id", sa.BigInteger, sa.ForeignKey("clans.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("points", sa.Integer, nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("points >= 0", name="clan_points_non_negative"),
    )
    op.create_index("ix_clan_points_clan", "clan_points", ["season", "clan_id"])


def downgrade() -> None:
    op.drop_index("ix_clan_points_clan", table_name="clan_points")
    op.drop_table("clan_points")
    op.drop_index("ix_clan_members_clan", table_name="clan_members")
    op.drop_table("clan_members")
    op.drop_index("uq_clans_name", table_name="clans")
    op.drop_table("clans")
    op.drop_column("users", "clan_left_at")
