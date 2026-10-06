"""Community event: the whole chat collects messages, every player gets each reached step.

Messages are counted in chat_activity.raw (any message of 2+ characters or media, 3 s apart,
no repeats of one's own previous message). Steps are paid through grant_once, to every player
of the bot — also to players who join later, until COMMUNITY_GRACE_DAYS after the end.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import ChatActivity, RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.ledger import grant_once

MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
GOAL = economy.COMMUNITY_STEPS[-1][0]


def start() -> datetime:
    return datetime.fromisoformat(economy.COMMUNITY_START)


def end() -> datetime:
    return datetime.fromisoformat(economy.COMMUNITY_END)


def is_active(now: datetime) -> bool:
    return start() <= now < end()


def is_visible(now: datetime) -> bool:
    """Shown in the menu from the start until the grace period is over."""
    return start() <= now < end() + timedelta(days=economy.COMMUNITY_GRACE_DAYS)


def _days() -> tuple[date, date]:
    return (start() + MSK).date(), (end() + MSK - timedelta(seconds=1)).date()


def counts(text: str | None, has_media: bool) -> bool:
    return has_media or len((text or "").strip()) >= 2


async def record(session: AsyncSession, tg_id: int, name: str, day: date) -> None:
    stmt = insert(ChatActivity).values(day=day, tg_id=tg_id, name=name[:128], raw=1)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["day", "tg_id"],
            set_={"raw": ChatActivity.raw + 1, "name": stmt.excluded.name},
        )
    )


async def total(session: AsyncSession) -> int:
    first, last = _days()
    value = await session.scalar(
        select(func.coalesce(func.sum(ChatActivity.raw), 0)).where(
            ChatActivity.day >= first, ChatActivity.day <= last
        )
    )
    return int(value or 0)


async def contribution(session: AsyncSession, tg_id: int) -> int:
    first, last = _days()
    value = await session.scalar(
        select(func.coalesce(func.sum(ChatActivity.raw), 0)).where(
            ChatActivity.tg_id == tg_id, ChatActivity.day >= first, ChatActivity.day <= last
        )
    )
    return int(value or 0)


def reached(count: int) -> list[int]:
    """Indexes of the reached steps."""
    return [i for i, (need, _) in enumerate(economy.COMMUNITY_STEPS) if count >= need]


def reward_text(rewards) -> str:
    parts = []
    for kind, value in rewards:
        if kind == "coins":
            parts.append(f"{value} монет")
        elif kind == "pack":
            parts.append("пак из 3 карточек" if value == "standard" else "карточка")
        elif kind == "card":
            parts.append(
                {"first_line": "карта First Line", "totw": "карта Team of the Week"}.get(
                    str(value), "карта"
                )
            )
        elif kind == "plus":
            parts.append(f"FACEOFF+ на {value} дней")
        elif kind == "community_card":
            parts.append("эксклюзивная карта ивента")
    return " + ".join(parts)


def prose(rewards) -> str:
    """Rewards for a sentence: «a, b и c»."""
    parts = reward_text(rewards).split(" + ")
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " и " + parts[-1]


async def _grant_step(session: AsyncSession, user: User, index: int) -> bool:
    need, rewards = economy.COMMUNITY_STEPS[index]
    key = f"community:{need}"
    if not await grant_once(session, user.id, key):
        return False
    for i, (kind, value) in enumerate(rewards):
        sub = f"{key}:{i}"
        if kind == "community_card":
            if economy.COMMUNITY_CARD:
                await loot.grant(session, user, "template", (economy.COMMUNITY_CARD, 0), sub)
            continue
        await loot.grant(session, user, kind, value, sub)
    return True


async def pending_users(session: AsyncSession, index: int, limit: int = 500) -> list[User]:
    """Players who have not got this step yet."""
    key = f"community:{economy.COMMUNITY_STEPS[index][0]}"
    got = select(RewardGrant.user_id).where(RewardGrant.source_key == key)
    return list(
        (
            await session.scalars(
                select(User)
                .where(User.is_bot.is_(False), User.is_banned.is_(False), User.id.not_in(got))
                .order_by(User.id)
                .limit(limit)
            )
        ).all()
    )


async def grant(session: AsyncSession, user: User, index: int) -> bool:
    return await _grant_step(session, user, index)


@dataclass(frozen=True, slots=True)
class View:
    total: int
    mine: int
    reached: list[int]
    active: bool
    ends_at: datetime


async def view(session: AsyncSession, tg_id: int, now: datetime) -> View:
    count = await total(session)
    return View(count, await contribution(session, tg_id), reached(count), is_active(now), end())
