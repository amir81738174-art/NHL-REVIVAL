"""Team of the Week / Month: the best players of the past week (month) get a card (idempotent)."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from hockey_bot.db.models import Match, User
from hockey_bot.game import economy, loot
from hockey_bot.game.ledger import grant_once
from hockey_bot.game.rewards import day_start


def week_start(now: datetime) -> datetime:
    """Monday 00:00 Moscow time of the week containing `now` (as UTC)."""
    start = day_start(now)
    local = start + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
    return start - timedelta(days=local.weekday())


def month_start(now: datetime) -> datetime:
    """The 1st 00:00 Moscow time of the month containing `now` (as UTC)."""
    local = day_start(now) + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
    return day_start(now) - timedelta(days=local.day - 1)


async def week_leaders(
    session: AsyncSession,
    start: datetime,
    end: datetime,
    min_wins: int | None = None,
    top: int | None = None,
) -> list[tuple[int, int]]:
    bot = aliased(User)
    bots = select(bot.id).where(bot.is_bot.is_(True))
    rows = (
        await session.execute(
            select(Match.winner_user_id, func.count())
            .join(User, User.id == Match.winner_user_id)
            .where(
                User.is_bot.is_(False),
                # wins over computer opponents do not count: TOTW is for games with people
                Match.home_user_id.not_in(bots),
                Match.away_user_id.not_in(bots),
                Match.status == "finished",
                Match.mode == "ranked",
                Match.finished_at >= start,
                Match.finished_at < end,
                Match.winner_user_id.is_not(None),
            )
            .group_by(Match.winner_user_id)
            .having(func.count() >= (min_wins or economy.TOTW_MIN_WINS))
            .order_by(func.count().desc(), Match.winner_user_id)
            .limit(top or economy.TOTW_TOP_PLAYERS)
        )
    ).all()
    return [(int(uid), int(wins)) for uid, wins in rows]


async def award_past_week(
    session: AsyncSession, now: datetime, rng: random.Random | None = None
) -> list[tuple[int, int, str]]:
    """Award the week that ended at the last Monday 00:00 MSK. Returns (user, place, text)."""
    end = week_start(now)
    start = end - timedelta(days=7)
    awarded = []
    for place, (user_id, wins) in enumerate(await week_leaders(session, start, end), 1):
        key = f"totw:{(start + timedelta(hours=3)).date().isoformat()}"
        if not await grant_once(session, user_id, key, {"place": place, "wins": wins}):
            continue
        user = await session.get(User, user_id)
        reward = await loot.grant(session, user, "card", "totw", key, rng)
        if reward is not None:
            awarded.append((user_id, place, reward.text))
    return awarded


async def award_past_month(
    session: AsyncSession, now: datetime, rng: random.Random | None = None
) -> list[tuple[int, int, str]]:
    """Award the month that ended at the last 1st 00:00 MSK. Returns (user, place, text)."""
    end = month_start(now)
    start = month_start(end - timedelta(days=1))
    month = (start + timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)).strftime("%Y-%m")
    leaders = await week_leaders(
        session, start, end, economy.TOTM_MIN_WINS, economy.TOTM_TOP_PLAYERS
    )
    awarded = []
    for place, (user_id, wins) in enumerate(leaders, 1):
        key = f"totm:{month}"
        if not await grant_once(session, user_id, key, {"place": place, "wins": wins}):
            continue
        user = await session.get(User, user_id)
        reward = await loot.grant(session, user, "card", "totm", key, rng)
        if reward is not None:
            awarded.append((user_id, place, reward.text))
    return awarded
