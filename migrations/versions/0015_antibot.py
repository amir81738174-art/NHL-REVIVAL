"""Anti-autoclicker: human checks, reaction times.

Revision ID: 0015
Revises: 0014
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("check_required_at", sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("check_reason", sa.String(64)))
    op.add_column("users", sa.Column("check_passed_at", sa.DateTime(timezone=True)))
    op.add_column("match_decisions", sa.Column("reaction_ms", sa.Integer))
    op.create_table(
        "human_checks",
        sa.Column("token", sa.String(32), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("params", postgresql.JSONB, nullable=False),
        sa.Column("attempts", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("passed_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("human_checks")
    op.drop_column("match_decisions", "reaction_ms")
    for name in ("check_passed_at", "check_reason", "check_required_at"):
        op.drop_column("users", name)
