"""Tutorial: five steps that teach the game by doing it (economy.TUTORIAL_STEPS).

Every step is checked against what the player really did (no extra counters): a played match,
the daily gift, a new card in the line, a squad building challenge, a card upgrade. Steps go in
order; the reward of the current step is claimed once (grant_once "tutorial:<code>"). The
player can skip the tutorial at any moment ("tutorial:skip"); it is never shown again then.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import LineupSlot, RewardGrant, User, UserCard
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once

SKIP_KEY = "tutorial:skip"
STEPS = tuple(code for code, _, _ in economy.TUTORIAL_STEPS)


def key(code: str) -> str:
    return f"tutorial:{code}"


@dataclass(frozen=True, slots=True)
class View:
    step: int  # index of the current step; len(STEPS) when all are claimed
    done: bool  # the current step's action is already done, its reward waits

    @property
    def finished(self) -> bool:
        return self.step >= len(STEPS)

    @property
    def code(self) -> str | None:
        return None if self.finished else STEPS[self.step]


async def _keys(session: AsyncSession, user_id: int, like: str) -> set[str]:
    return set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user_id, RewardGrant.source_key.like(like)
                )
            )
        ).all()
    )


async def action_done(session: AsyncSession, user: User, code: str) -> bool:
    """Whether the player did the action of a step (at any time)."""
    if code == "match":
        return user.matches_played >= 1
    if code == "gift":
        return bool(await _keys(session, user.id, "gift:%"))
    if code == "sbc":
        return bool(await _keys(session, user.id, "sbc:%"))
    if code == "lineup":
        source = await session.scalar(
            select(UserCard.source)
            .join(LineupSlot, LineupSlot.user_card_id == UserCard.id)
            .where(LineupSlot.user_id == user.id, UserCard.source != "starter")
            .limit(1)
        )
        return source is not None
    if code == "upgrade":
        level = await session.scalar(
            select(UserCard.level).where(UserCard.user_id == user.id, UserCard.level >= 1).limit(1)
        )
        return level is not None
    raise ValueError(code)


def eligible(user: User) -> bool:
    return (
        user.created_at >= datetime.fromisoformat(economy.TUTORIAL_SINCE)
        or user.matches_played < economy.TUTORIAL_MAX_MATCHES
    )


async def view(session: AsyncSession, user: User) -> View | None:
    """The tutorial state, or None when it is not offered (skipped, finished, old player)."""
    if user.side is None or not eligible(user) and not await _keys(session, user.id, "tutorial:%"):
        return None
    keys = await _keys(session, user.id, "tutorial:%")
    if SKIP_KEY in keys:
        return None
    step = next((i for i, code in enumerate(STEPS) if key(code) not in keys), len(STEPS))
    if step >= len(STEPS):
        return None
    return View(step, await action_done(session, user, STEPS[step]))


async def claim(session: AsyncSession, user: User) -> tuple[View | None, str]:
    """Pay the reward of the current step (its action must be done). Returns the new state."""
    current = await view(session, user)
    if current is None:
        raise GameError("Обучение уже пройдено или пропущено.")
    if not current.done:
        raise GameError("Сначала выполните шаг — кнопка ниже подскажет, куда идти.")
    code = current.code
    if not await grant_once(session, user.id, key(code)):
        raise AlreadyDone("Награда за этот шаг уже у вас.")
    _, kind, value = economy.TUTORIAL_STEPS[current.step]
    got = await loot.grant(session, user, kind, value, key(code))
    return await view(session, user), got.text if got else ""


async def skip(session: AsyncSession, user_id: int) -> bool:
    return await grant_once(session, user_id, SKIP_KEY)
