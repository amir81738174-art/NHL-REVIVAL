"""Halloween event: boss damage per act.

Revision ID: 0017
Revises: 0016
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "event_damage",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("event_code", sa.String(48), sa.ForeignKey("game_events.code"), nullable=False),
        sa.Column(
            "user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("act", sa.SmallInteger, nullable=False),
        sa.Column("damage", sa.Integer, nullable=False),
        sa.Column("final", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("source_key", sa.String(160), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "event_code", "user_id", "source_key", name="uq_event_damage_source"
        ),
    )
    op.create_index("ix_event_damage_act", "event_damage", ["event_code", "act"])


def downgrade() -> None:
    op.drop_index("ix_event_damage_act", table_name="event_damage")
    op.drop_table("event_damage")
