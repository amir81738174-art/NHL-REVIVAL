"""FACEOFF MAKE: players' works in design contests (up to five per player and contest).

Revision ID: 0033
Revises: 0032
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "make_entries",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True),
        sa.Column("contest", sa.String(32), nullable=False),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("photo_id", sa.Text, nullable=False),
        sa.Column("file_id", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('active', 'removed', 'winner', 'deleted')", name="make_status_valid"
        ),
    )
    op.create_index("ix_make_entries_contest", "make_entries", ["contest", "status", "id"])
    op.create_index("ix_make_entries_user", "make_entries", ["contest", "user_id"])


def downgrade() -> None:
    op.drop_index("ix_make_entries_user", "make_entries")
    op.drop_index("ix_make_entries_contest", "make_entries")
    op.drop_table("make_entries")
