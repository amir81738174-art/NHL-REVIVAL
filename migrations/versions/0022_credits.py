"""Credits: earned by playing, saved up for a road card the player picks.

Revision ID: 0022
Revises: 0021
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("credits", sa.Integer, nullable=False, server_default="0"))
    op.add_column("users", sa.Column("credit_target", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "credit_target")
    op.drop_column("users", "credits")
