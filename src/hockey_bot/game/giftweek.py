"""«Неделя подарков»: one gift a Moscow day for seven days, in the shop.

The gift of every day is the same for everyone and listed in advance (economy.GIFT_WEEK);
a day's gift can be taken only on that day, once (grant_once "giftweek:<day>").
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import change_coins, grant_once

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
FIRST = date.fromisoformat(economy.GIFT_WEEK_FIRST_DAY)


def start() -> datetime:
    return datetime.fromisoformat(economy.GIFT_WEEK_START)


def end() -> datetime:
    last = FIRST + timedelta(days=len(economy.GIFT_WEEK))
    return datetime(last.year, last.month, last.day, tzinfo=UTC) - MSK


def day_index(now: datetime | None = None) -> int | None:
    """0..6 while the week is on, else None."""
    now = now or datetime.now(UTC)
    if not start() <= now < end():
        return None
    return ((now + MSK).date() - FIRST).days


def day_date(index: int) -> date:
    return FIRST + timedelta(days=index)


def title(index: int) -> str:
    kind, value = economy.GIFT_WEEK[index]
    if kind == "coins":
        return f"{value} монет"
    if kind == "pass_xp":
        return f"{value} опыта FACEOFF Pass"
    from hockey_bot.game.packs import pack_name

    return pack_name(f"pick:{value}" if kind == "card" else str(value))


def key(index: int) -> str:
    return f"giftweek:{index + 1}"


async def ready(session: AsyncSession, user_id: int, now: datetime) -> bool:
    index = day_index(now)
    if index is None:
        return False
    taken = await session.scalar(
        select(RewardGrant.id).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key == key(index)
        )
    )
    return taken is None


async def claim(session: AsyncSession, user: User, now: datetime) -> str:
    index = day_index(now)
    if index is None:
        raise GameError("Неделя подарков сейчас не идёт.")
    k = key(index)
    if not await grant_once(session, user.id, k):
        raise AlreadyDone("Подарок этого дня уже у вас. Следующий — завтра в 00:00 МСК.")
    kind, value = economy.GIFT_WEEK[index]
    if kind == "pass_xp":
        from hockey_bot.game import nhlpass

        added, _ = await nhlpass.add_xp(session, user, int(value), now)
        if added:
            return f"+{added} опыта FACEOFF Pass"
        await change_coins(session, user.id, 300, "giftweek", k)  # no pass season right now
        return "+300 монет"
    got = await loot.grant(session, user, kind, value, k)
    return got.text if got else title(index)
