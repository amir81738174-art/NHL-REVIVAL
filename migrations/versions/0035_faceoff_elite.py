"""Event «Элита FACEOFF»: the players of the elite (pink avatar), their 🩷 and checks.

Revision ID: 0035
Revises: 0034
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0035"
down_revision: str | None = "0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "elite_members",
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("hearts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("earned", sa.Integer, nullable=False, server_default="0"),
        sa.Column("pink", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("reached_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("daily_on", sa.Date),
        sa.CheckConstraint("hearts >= 0", name="elite_hearts_non_negative"),
    )
    op.create_index("ix_elite_members_rank", "elite_members", ["earned", "reached_at"])


def downgrade() -> None:
    op.drop_index("ix_elite_members_rank", table_name="elite_members")
    op.drop_table("elite_members")
