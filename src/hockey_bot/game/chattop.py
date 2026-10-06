"""Daily top-3 of our Telegram chat by messages: counted live, paid after the Moscow day ends.

Only players of the bot (not banned, not admins) take places; rewards go through grant_once,
so a restart or a second run never pays twice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, ChatActivity, User
from hockey_bot.game import economy, loot

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


def day_of(now: datetime) -> date:
    return (now + MSK).date()


def counts(text: str | None, has_media: bool) -> bool:
    return has_media or len((text or "").strip()) >= 3


async def record(session: AsyncSession, tg_id: int, name: str, day: date) -> None:
    stmt = insert(ChatActivity).values(day=day, tg_id=tg_id, name=name[:128], messages=1)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["day", "tg_id"],
            set_={"messages": ChatActivity.messages + 1, "name": stmt.excluded.name},
        )
    )


@dataclass(frozen=True, slots=True)
class Place:
    place: int
    user: User
    name: str
    messages: int


async def standings(
    session: AsyncSession, day: date, exclude_tg: set[int] = frozenset(), limit: int = 3
) -> list[Place]:
    rows = (
        await session.execute(
            select(ChatActivity, User)
            .join(User, User.tg_id == ChatActivity.tg_id)
            .where(
                ChatActivity.day == day,
                ChatActivity.messages >= economy.CHAT_TOP_MIN_MESSAGES,
                User.is_bot.is_(False),
                User.is_banned.is_(False),
                ChatActivity.tg_id.not_in(exclude_tg or {0}),
            )
            .order_by(ChatActivity.messages.desc(), ChatActivity.tg_id)
            .limit(limit)
        )
    ).all()
    return [Place(i, u, a.name, a.messages) for i, (a, u) in enumerate(rows, 1)]


def reward_text(place: int) -> str:
    parts = []
    for kind, value in economy.CHAT_TOP_REWARDS[place]:
        if kind == "coins":
            parts.append(f"{value} монет")
        elif value == "standard":
            parts.append("пак из 3 карточек")
        else:
            parts.append("карточка")
    return " + ".join(parts)


async def finish(
    session: AsyncSession, day: date, exclude_tg: set[int] = frozenset()
) -> list[Place] | None:
    """Pay the day's top-3 once. None if this day was already finished."""
    done = await session.execute(
        insert(AppSetting)
        .values(key=f"chattop_done:{day.isoformat()}", value={"at": day.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    top = await standings(session, day, exclude_tg)
    for p in top:
        for i, (kind, value) in enumerate(economy.CHAT_TOP_REWARDS[p.place]):
            await loot.grant(
                session, p.user, kind, value, f"chattop:{day.isoformat()}:{p.place}:{i}"
            )
    return top


async def board(session: AsyncSession, day: date, limit: int = 20) -> list[tuple[str, int, int]]:
    """Everyone who wrote today (players or not): (name, messages, tg_id), most active first."""
    rows = (
        await session.scalars(
            select(ChatActivity)
            .where(ChatActivity.day == day)
            .order_by(ChatActivity.messages.desc(), ChatActivity.tg_id)
            .limit(limit)
        )
    ).all()
    return [(r.name, r.messages, r.tg_id) for r in rows]
