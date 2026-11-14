"""«Пак Global Series»: one of the three Global Series · Finland 2026 cards, sold for money.

The cards (collection «global_series», scripts/build_global_series_cards.py) are exclusive: in no
other pack, choice or reward, untradable. Sold by hand like the starter set: the buyer writes to the
seller, the seller gives the pack with /gs_pack. Each pack is one card the player does not have
yet, at random with equal chances, so three packs give the whole collection. The grant key is
`gspack:<card>`: a card is never given twice; a player with all three gets nothing (the command
refuses, the money is not taken) and no longer sees the offer.
"""

from __future__ import annotations

import random
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import User, UserCard
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import grant_once

KEY = "gspack:"


def is_on(now: datetime) -> bool:
    return now >= datetime.fromisoformat(economy.GS_PACK_SALE_START)


async def missing(session: AsyncSession, user_id: int) -> list[str]:
    """The Global Series cards the player does not have yet, in the catalog order."""
    owned = set(
        await session.scalars(
            select(UserCard.template_id).where(
                UserCard.user_id == user_id, UserCard.template_id.in_(economy.GS_CARDS)
            )
        )
    )
    return [t for t in economy.GS_CARDS if t not in owned]


async def available(session: AsyncSession, user_id: int, now: datetime) -> bool:
    return is_on(now) and bool(await missing(session, user_id))


async def grant(session: AsyncSession, user: User, rng: random.Random | None = None) -> str:
    """One random card of the three the player lacks. The caller locks the user.
    Returns the card's text; GameError when the player already has all three."""
    left = await missing(session, user.id)
    for template_id in (rng or random.SystemRandom()).sample(left, len(left)):
        if not await grant_once(session, user.id, KEY + template_id):
            continue  # given before and sold since: never twice
        got = await loot.grant(session, user, "template", (template_id, 0), KEY + template_id)
        await notices.push(
            session, user.id, "gs_pack", template=template_id, level=0, card=got.text
        )
        return got.text
    raise GameError(
        f"У игрока #{user.id} уже есть все карты Global Series — пак ему не нужен. "
        "Деньги не берите."
    )
