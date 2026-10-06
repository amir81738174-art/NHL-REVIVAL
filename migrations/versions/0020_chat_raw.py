"""Community event: all chat messages per day (relaxed anti-flood), next to the top-3 count.

Revision ID: 0020
Revises: 0019
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "chat_activity", sa.Column("raw", sa.Integer, nullable=False, server_default="0")
    )


def downgrade() -> None:
    op.drop_column("chat_activity", "raw")
