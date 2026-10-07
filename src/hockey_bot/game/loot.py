"""Granting rewards from tables: daily trophies, Prediction Pass levels, Team of the Week.

Every grant is idempotent through its `source_key` (coin ledger, pack source or reward grant).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import User
from hockey_bot.game import economy
from hockey_bot.game.cards import add_card
from hockey_bot.game.ledger import change_coins
from hockey_bot.game.packs import COLLECTION_TITLES, grant_pack, pack_name  # noqa: F401


@dataclass(frozen=True, slots=True)
class Loot:
    kind: str  # coins | pack | card | plus
    text: str
    coins: int = 0
    card_id: int | None = None


async def grant(
    session: AsyncSession,
    user: User,
    kind: str,
    value: object,
    source_key: str,
    rng: random.Random | None = None,  # kept for old call sites; nothing here is random
) -> Loot | None:
    """Give one reward. Returns None if this source_key was already paid.

    Nothing is random: a card reward is the right to choose a card of that collection yourself.
    """
    if kind == "coins":
        amount = (value[0] + value[1]) // 2 if isinstance(value, tuple) else int(value)
        if not await change_coins(session, user.id, amount, "reward", source_key):
            return None
        return Loot("coins", f"{amount} монет", coins=amount)
    if kind == "pack":
        pack_type = "pick:cap_hit" if value == "cap_hit" else str(value)
        if await grant_pack(session, user.id, pack_type, source_key) is None:
            return None
        return Loot("pack", f"{pack_name(pack_type)}: выберите в «Магазине»")
    if kind == "card":
        pack_type = f"pick:{value}"
        if await grant_pack(session, user.id, pack_type, source_key) is None:
            return None
        return Loot("pack", f"{pack_name(pack_type)}: выберите в «Магазине»")
    if kind == "template":  # one exact card at a given level
        template_id, level = value
        card = await add_card(session, user.id, template_id, source=source_key[:48], level=level)
        title = COLLECTION_TITLES.get(card.collection, card.collection)
        return Loot("card", f"{card.name} · {title} · OVR {card.ovr}", card_id=card.id)
    if kind == "plus":
        from hockey_bot.game import plus

        until = await plus.grant(session, user, int(value), datetime.now(UTC), source_key)
        return Loot("plus", f"FACEOFF+ на {value} дней (до {until + timedelta(hours=3):%d.%m})")
    raise ValueError(f"unknown reward kind {kind}")


def trophy(number: int) -> tuple[str, str, str, object]:
    """The trophy of the N-th rewarded win of the day (1-based): always the same."""
    ladder = economy.TROPHY_LADDER
    return ladder[min(max(number, 1), len(ladder)) - 1]
