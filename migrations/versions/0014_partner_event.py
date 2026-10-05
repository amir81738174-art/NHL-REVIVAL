"""Partner event progress (FACEOFF x ICE Cards).

Revision ID: 0014
Revises: 0013
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "partner_progress",
        sa.Column("event", sa.String(32), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("partner_matches", sa.Integer, nullable=False, server_default="0"),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.Column("done_sent", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("rewarded_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("partner_progress")
