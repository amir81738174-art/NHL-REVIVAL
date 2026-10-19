"""«Что сделать сейчас»: one hint on the main menu, so a player always sees his next step.

The first thing that applies wins: an empty slot in the line (no matches without a full line),
a card to choose waiting in the shop, the free gift of the day, the daily quests left, and
otherwise a match. Read-only: nothing is created or changed here.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game import cards, packs, quests, shop
from hockey_bot.sim.types import SLOTS


async def hint(session: AsyncSession, user: User, now: datetime) -> str:
    lineup = await cards.get_lineup(session, user.id)
    if len(lineup) < len(SLOTS):
        return "В звене есть пустой слот — откройте «Состав» и поставьте игрока."
    if await packs.list_unopened(session, user.id):
        return "Вас ждёт карта на выбор — откройте «Магазин»."
    gift = await session.scalar(
        select(RewardGrant.source_key).where(
            RewardGrant.user_id == user.id,
            RewardGrant.source_key == f"gift:{shop.msk_day(now).isoformat()}",
        )
    )
    if gift is None:
        return "Подарок дня бесплатно ждёт в «Магазине»."
    daily = [q for q in await quests.current(session, user.id, now) if q.kind == "daily"]
    done = sum(q.completed_at is not None for q in daily)
    if daily and done < len(daily):
        return f"Квесты дня: {done} из {len(daily)} — смотрите «Задания»."
    return "Нажмите «Найти соперника» — матч идёт около минуты."
