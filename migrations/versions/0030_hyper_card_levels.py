"""HYPER cards: card levels up to +12 (growth by matches to +10, HYPER at +12).

Revision ID: 0030
Revises: 0029
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("level_range", "user_cards", type_="check")
    op.create_check_constraint("level_range", "user_cards", "level BETWEEN 0 AND 12")


def downgrade() -> None:
    op.execute("UPDATE user_cards SET level = 5 WHERE level > 5")
    op.drop_constraint("level_range", "user_cards", type_="check")
    op.create_check_constraint("level_range", "user_cards", "level BETWEEN 0 AND 5")
