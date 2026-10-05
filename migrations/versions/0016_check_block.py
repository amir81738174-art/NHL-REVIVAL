"""Anti-autoclicker: failed checks in a row and a temporary match block.

Revision ID: 0016
Revises: 0015
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("check_fails", sa.SmallInteger, nullable=False, server_default="0")
    )
    op.add_column("users", sa.Column("match_block_until", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("users", "match_block_until")
    op.drop_column("users", "check_fails")
