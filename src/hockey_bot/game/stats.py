"""Leaderboard, rank and match history."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Match, User


async def leaderboard(session: AsyncSession, limit: int = 10) -> list[User]:
    return list(
        (
            await session.scalars(
                select(User)
                .where(User.matches_played > 0, User.is_banned.is_(False))
                .order_by(User.rating.desc(), User.wins.desc(), User.id)
                .limit(limit)
            )
        ).all()
    )


async def rank_of(session: AsyncSession, user: User) -> int | None:
    if user.matches_played == 0:
        return None
    better = await session.scalar(
        select(func.count())
        .select_from(User)
        .where(
            User.matches_played > 0,
            User.is_banned.is_(False),
            or_(User.rating > user.rating, (User.rating == user.rating) & (User.wins > user.wins)),
        )
    )
    return int(better or 0) + 1


@dataclass(frozen=True, slots=True)
class HistoryRow:
    match_id: int
    opponent_name: str
    my_score: int
    opp_score: int
    won: bool
    decided_in: str | None
    rating_delta: int
    mode: str
    status: str
    finished_at: datetime | None


async def history(session: AsyncSession, user_id: int, limit: int = 10) -> list[HistoryRow]:
    matches = (
        await session.scalars(
            select(Match)
            .where(
                or_(Match.home_user_id == user_id, Match.away_user_id == user_id),
                Match.status.in_(["finished", "cancelled"]),
            )
            .order_by(Match.id.desc())
            .limit(limit)
        )
    ).all()
    rows = []
    for m in matches:
        home = m.home_user_id == user_id
        opponent = await session.get(User, m.away_user_id if home else m.home_user_id)
        rows.append(
            HistoryRow(
                match_id=m.id,
                opponent_name=opponent.display_name if opponent else "?",
                my_score=m.home_score if home else m.away_score,
                opp_score=m.away_score if home else m.home_score,
                won=m.winner_user_id == user_id,
                decided_in=m.decided_in,
                rating_delta=m.home_rating_delta if home else m.away_rating_delta,
                mode=m.mode,
                status=m.status,
                finished_at=m.finished_at,
            )
        )
    return rows
