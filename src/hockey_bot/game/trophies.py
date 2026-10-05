"""Card trophies like Brawl Stars: each card of the line earns its own trophies.

The player's total is the sum over all cards. After every FACEOFF Pass season each card loses
TROPHY_RESET_SHARE of its trophies and the player gets coins for them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.ledger import change_coins, grant_once


@dataclass(frozen=True, slots=True)
class CardTrophies:
    card_id: int
    name: str
    before: int
    delta: int

    @property
    def after(self) -> int:
        return self.before + self.delta


async def total(session: AsyncSession, user_id: int) -> int:
    value = await session.scalar(
        select(func.coalesce(func.sum(UserCard.trophies), 0)).where(UserCard.user_id == user_id)
    )
    return int(value or 0)


async def apply_match(
    session: AsyncSession, user_id: int, card_ids: list[int], won: bool, overtime: bool
) -> list[CardTrophies]:
    """Change the trophies of every card that played. Returns per-card changes."""
    if not card_ids:
        return []
    rows = (
        await session.execute(
            select(UserCard, CardTemplate.last_name)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(UserCard.user_id == user_id, UserCard.id.in_(card_ids))
            .order_by(UserCard.id)
            .with_for_update(of=UserCard)
        )
    ).all()
    out = []
    for card, last_name in rows:
        delta = economy.trophy_delta(card.trophies, won, overtime)
        out.append(CardTrophies(card.id, last_name.title(), card.trophies, delta))
        card.trophies += delta
    await session.flush()
    return out


def _totals_subquery():
    return (
        select(UserCard.user_id, func.sum(UserCard.trophies).label("trophies"))
        .group_by(UserCard.user_id)
        .subquery()
    )


async def leaderboard(session: AsyncSession, limit: int = 10) -> list[tuple[User, int]]:
    sub = _totals_subquery()
    score = func.coalesce(sub.c.trophies, 0)
    rows = (
        await session.execute(
            select(User, score)
            .outerjoin(sub, sub.c.user_id == User.id)
            .where(User.matches_played > 0, User.is_banned.is_(False), User.is_bot.is_(False))
            .order_by(score.desc(), User.wins.desc(), User.id)
            .limit(limit)
        )
    ).all()
    return [(user, int(value)) for user, value in rows]


async def rank_of(session: AsyncSession, user: User) -> int | None:
    if user.matches_played == 0:
        return None
    mine = await total(session, user.id)
    sub = _totals_subquery()
    score = func.coalesce(sub.c.trophies, 0)
    better = await session.scalar(
        select(func.count())
        .select_from(User)
        .outerjoin(sub, sub.c.user_id == User.id)
        .where(
            User.matches_played > 0,
            User.is_banned.is_(False),
            User.is_bot.is_(False),
            (score > mine) | ((score == mine) & (User.wins > user.wins)),
        )
    )
    return int(better or 0) + 1


def ended_seasons(now: datetime) -> list[str]:
    return [
        code
        for code, _title, _start, end in economy.NHL_PASS_SEASONS
        if datetime.fromisoformat(end) <= now
    ]


async def season_reset(session: AsyncSession, now: datetime) -> list[tuple[int, int, str]]:
    """Cut every card by 20 % after a season, pay coins once per user and season.

    Returns (user_id, coins, season code) for notifications.
    """
    out = []
    for code in ended_seasons(now):
        user_ids = (
            await session.scalars(select(UserCard.user_id).where(UserCard.trophies > 0).distinct())
        ).all()
        for user_id in user_ids:
            if not await grant_once(session, user_id, f"trophy_reset:{code}"):
                continue
            cards = (
                await session.scalars(
                    select(UserCard)
                    .where(UserCard.user_id == user_id, UserCard.trophies > 0)
                    .with_for_update()
                )
            ).all()
            cut_total = 0
            for card in cards:
                cut = int(card.trophies * economy.TROPHY_RESET_SHARE)
                card.trophies -= cut
                cut_total += cut
            coins = cut_total * economy.TROPHY_RESET_COINS_PER_TROPHY
            if coins:
                await change_coins(
                    session, user_id, coins, "trophy_reset", f"trophy_reset:{code}:coins"
                )
            out.append((user_id, coins, code))
    await session.flush()
    return out
