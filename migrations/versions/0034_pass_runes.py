"""FACEOFF Pass season 2: runes of the Forge (the season shop) on the pass progress.

Revision ID: 0034
Revises: 0033
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "pass_progress",
        sa.Column("runes", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_check_constraint("pass_runes_non_negative", "pass_progress", "runes >= 0")


def downgrade() -> None:
    op.drop_constraint("pass_runes_non_negative", "pass_progress", type_="check")
    op.drop_column("pass_progress", "runes")
