"""Messages per day in our Telegram chat (daily top-3 rewards).

Revision ID: 0019
Revises: 0018
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_activity",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("tg_id", sa.BigInteger, primary_key=True),
        sa.Column("name", sa.String(128), nullable=False, server_default=""),
        sa.Column("messages", sa.Integer, nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("chat_activity")
