"""«Розыгрыш мишек» (economy.BEARS): one finished match during the day enters the draw.

No sign-up: `entrants` are the people with at least BEARS["min_matches"] finished matches between
the start and the end. `finish` (runner) draws the winners once after the end behind an AppSetting
marker (random.SystemRandom, no repeats, admins and banned accounts left out), stores them and
pushes a `bear_win` notice; bot/tricksync.py posts the result to our channel and the admins.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, Match, User
from hockey_bot.game import economy, notices

B = economy.BEARS
START = datetime.fromisoformat(B["start"])
END = datetime.fromisoformat(B["end"])
KEY = f"{B['code']}:winners"


def is_active(now: datetime) -> bool:
    return START <= now < END


async def entrants(session: AsyncSession, exclude_tg: Iterable[int] = ()) -> list[int]:
    """User ids that played enough finished matches in the window, oldest account first."""
    played = (
        select(User.id)
        .join(Match, or_(Match.home_user_id == User.id, Match.away_user_id == User.id))
        .where(
            Match.status == "finished",
            Match.finished_at >= START,
            Match.finished_at < END,
            User.is_bot.is_(False),
            User.is_banned.is_(False),
            User.tg_id.not_in(list(exclude_tg) or [0]),
        )
        .group_by(User.id)
        .having(func.count(Match.id) >= B["min_matches"])
        .order_by(User.id)
    )
    return list(await session.scalars(played))


async def result(session: AsyncSession) -> dict | None:
    """The stored draw: {"user_ids", "entrants", "at"}, or None before it."""
    row = await session.get(AppSetting, KEY)
    return dict(row.value) if row else None


async def winners(session: AsyncSession) -> list[int] | None:
    row = await session.get(AppSetting, KEY)
    return list(row.value["user_ids"]) if row else None


async def finish(
    session: AsyncSession, now: datetime, exclude_tg: Iterable[int] = (), rng=None
) -> list[int] | None:
    """Draw once after the end. Returns the winners drawn now, or None."""
    if now < END:
        return None
    pool = await entrants(session, exclude_tg)
    rng = rng or random.SystemRandom()
    picked = rng.sample(pool, min(B["winners"], len(pool)))
    done = await session.execute(
        insert(AppSetting)
        .values(key=KEY, value={"user_ids": picked, "entrants": len(pool), "at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    for place, user_id in enumerate(picked, 1):
        await notices.push(session, user_id, "bear_win", place=place)
    await session.flush()
    return picked
