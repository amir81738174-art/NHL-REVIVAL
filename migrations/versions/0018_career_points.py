"""«Путь в Зал славы»: users.career_points, backfilled from the card points of past matches.

Revision ID: 0018
Revises: 0017
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


BACKFILL_SQL = """
        UPDATE users u SET career_points = s.pts
        FROM (
            SELECT uid, SUM(d) AS pts FROM (
                SELECT m.home_user_id AS uid, (c ->> 1)::int AS d
                FROM matches m,
                     jsonb_array_elements(
                         COALESCE(m.rewards -> 'home' -> 'trophies' -> 'cards', '[]'::jsonb)
                     ) c
                WHERE m.status = 'finished'
                UNION ALL
                SELECT m.away_user_id AS uid, (c ->> 1)::int AS d
                FROM matches m,
                     jsonb_array_elements(
                         COALESCE(m.rewards -> 'away' -> 'trophies' -> 'cards', '[]'::jsonb)
                     ) c
                WHERE m.status = 'finished'
            ) t
            WHERE d > 0
            GROUP BY uid
        ) s
        WHERE u.id = s.uid
        """


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("career_points", sa.Integer, nullable=False, server_default="0")
    )
    # Every positive card-point change ever recorded in match results counts.
    op.execute(BACKFILL_SQL)


def downgrade() -> None:
    op.drop_column("users", "career_points")
