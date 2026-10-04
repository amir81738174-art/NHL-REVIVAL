"""Card trophies (Brawl Stars style): per card, 0..1000.

Revision ID: 0008
Revises: 0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_cards",
        sa.Column("trophies", sa.SmallInteger, nullable=False, server_default="0"),
    )
    op.create_check_constraint("trophies_range", "user_cards", "trophies BETWEEN 0 AND 1000")


def downgrade() -> None:
    op.drop_constraint("trophies_range", "user_cards", type_="check")
    op.drop_column("user_cards", "trophies")
