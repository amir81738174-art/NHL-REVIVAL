"""Predictions are closed: the mega quest «Угадай 60 исходов» becomes «25 побед в ОТ/буллитах».

Open rows of the current season are switched in place; progress is counted again from the season
start (finished matches won in OT or a shootout), at most 24: the next such win completes it.

Revision ID: 0023
Revises: 0022
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE quests q
        SET code = 'm_ot', metric = 'ot_wins', target = 25,
            progress = LEAST(24, (
                SELECT count(*) FROM matches m
                WHERE m.winner_user_id = q.user_id
                  AND m.status = 'finished'
                  AND m.decided_in IN ('OT', 'SO')
                  AND m.finished_at >= TIMESTAMPTZ '2026-10-04 21:00:00+00'
            ))
        WHERE q.kind = 'mega' AND q.code = 'm_correct' AND q.completed_at IS NULL
        """
    )


def downgrade() -> None:
    op.execute(
        "UPDATE quests SET code = 'm_correct', metric = 'correct_predictions', target = 60, "
        "progress = 0 WHERE kind = 'mega' AND code = 'm_ot' AND completed_at IS NULL"
    )
