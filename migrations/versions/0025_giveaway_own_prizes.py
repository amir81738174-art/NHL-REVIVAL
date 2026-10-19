"""Creator giveaways funded by the creator: his own coins or cards, and a prize label.

Revision ID: 0025
Revises: 0024
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "giveaways", sa.Column("prize_label", sa.String(200), nullable=False, server_default="")
    )
    op.alter_column("giveaways", "prize_label", server_default=None)
    op.add_column("giveaways", sa.Column("coins_each", sa.Integer, nullable=True))
    op.add_column("giveaways", sa.Column("card_ids", JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("giveaways", "card_ids")
    op.drop_column("giveaways", "coins_each")
    op.drop_column("giveaways", "prize_label")
