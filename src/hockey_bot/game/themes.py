"""Interface themes: decorations over every rendered screen of the player who chose one.

A theme is owned once (RewardGrant «theme:<code>»): from paid early access bundles, the creator
theme from becoming an official creator (game/creators.make_creator).
The player switches between his themes and the usual look; the choice is users.theme.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import grant_once

# code: (name, short description, where it comes from)
THEMES: dict[str, tuple[str, str, str]] = {
    "halloween": (
        "Хэллоуин",
        "Паутина, летучие мыши, туман и тыквы на всех экранах",
        "Набор Хэллоуина",
    ),
    "steampunk": (
        "Стимпанк",
        "Латунные шестерни, чертёжная сетка и пар на всех экранах",
        "Ранний доступ Стимпанка",
    ),
    "bashkortostan": (
        "Башкортостан",
        "Флаг с кураем, памятник Салавату Юлаеву и башкирский орнамент на всех экранах",
        "Земля Салавата",
    ),
    "valhalla": (
        "Вальхалла",
        "Руны, северное сияние и топоры викингов на всех экранах",
        "FACEOFF Pass+ сезона «Вальхалла»",
    ),
    "elite": (
        "Элита FACEOFF",
        "Розовое сияние, сердечки и искры на всех экранах",
        "Цель «30 в элите» ивента «Элита FACEOFF»",
    ),
    "staff": (
        "Команда FACEOFF",
        "Индиго и золото: священная геометрия, нимб и звёзды на всех экранах",
        "Только команда FACEOFF",
    ),
    "creator": (
        "Креатор",
        "Зелёные кольца и знак креатора на всех экранах",
        "Только официальные креаторы",
    ),
}


async def grant(session: AsyncSession, user_id: int, code: str, source: str) -> bool:
    """Give a theme once and switch it on. False if the player already had it."""
    if code not in THEMES:
        raise GameError("Нет такого оформления.")
    if not await grant_once(session, user_id, f"theme:{code}", {"source": source}):
        return False
    user = await session.get(User, user_id)
    if user is not None:
        user.theme = code
    return True


async def owned(session: AsyncSession, user_id: int) -> list[str]:
    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id, RewardGrant.source_key.like("theme:%")
            )
        )
    ).all()
    have = {k[6:] for k in keys}
    return [c for c in THEMES if c in have]


async def choose(session: AsyncSession, user: User, code: str | None) -> None:
    """Switch to an owned theme, or back to the usual look with None."""
    if code is not None and code not in await owned(session, user.id):
        raise GameError(f"Это оформление пока не ваше: {THEMES[code][2].lower()}.")
    user.theme = code
