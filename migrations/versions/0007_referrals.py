"""Referral pass: inviter link, qualification counter, claimed and notified levels.

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("referrer_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="SET NULL")),
    )
    op.create_index("ix_users_referrer_id", "users", ["referrer_id"])
    for name in ("referral_matches", "referral_level", "referral_notified"):
        op.add_column(
            "users", sa.Column(name, sa.SmallInteger, nullable=False, server_default="0")
        )
    op.add_column("users", sa.Column("referral_qualified_at", sa.DateTime(timezone=True)))
    # NHL Make moved from a mega quest to the referral pass.
    op.execute("DELETE FROM quests WHERE code = 'm_friendly'")


def downgrade() -> None:
    op.drop_column("users", "referral_qualified_at")
    for name in ("referral_notified", "referral_level", "referral_matches"):
        op.drop_column("users", name)
    op.drop_index("ix_users_referrer_id", "users")
    op.drop_column("users", "referrer_id")
