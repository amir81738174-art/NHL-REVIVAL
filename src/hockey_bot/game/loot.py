"""Granting rewards from tables: daily trophies, Prediction Pass levels, Team of the Week.

Every grant is idempotent through its `source_key` (coin ledger, pack source or reward grant).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, User
from hockey_bot.game import economy
from hockey_bot.game.cards import add_card
from hockey_bot.game.ledger import change_coins
from hockey_bot.game.packs import PACK_NAMES, grant_pack

COLLECTION_TITLES = {
    "first_line": "First Line",
    "totw": "Team of the Week",
    "prediction_pass": "Prediction Pass",
}


@dataclass(frozen=True, slots=True)
class Loot:
    kind: str  # coins | pack | card
    text: str
    coins: int = 0
    card_id: int | None = None


async def grant(
    session: AsyncSession,
    user: User,
    kind: str,
    value: object,
    source_key: str,
    rng: random.Random | None = None,
) -> Loot | None:
    """Give one reward. Returns None if this source_key was already paid."""
    rng = rng or random.SystemRandom()
    if kind == "coins":
        amount = rng.randint(*value) if isinstance(value, tuple) else int(value)
        if not await change_coins(session, user.id, amount, "reward", source_key):
            return None
        return Loot("coins", f"{amount} монет", coins=amount)
    if kind == "pack":
        pack_type = str(value)
        if await grant_pack(session, user.id, pack_type, source_key) is None:
            return None
        return Loot("pack", f"{PACK_NAMES.get(pack_type, 'Пак')} — откройте в «Паки»")
    if kind == "card":
        query = select(CardTemplate).where(
            CardTemplate.collection == str(value), CardTemplate.enabled.is_(True)
        )
        if value == "first_line" and user.side:
            query = query.where(CardTemplate.league == user.side)
        pool = list((await session.scalars(query.order_by(CardTemplate.id))).all())
        if not pool:  # empty collection: fall back to a pack instead of losing the reward
            return await grant(session, user, "pack", "standard", source_key, rng)
        card = await add_card(session, user.id, rng.choice(pool).id, source=source_key[:48])
        title = COLLECTION_TITLES.get(str(value), str(value))
        return Loot("card", f"{card.name} · {title} · OVR {card.ovr}", card_id=card.id)
    raise ValueError(f"unknown reward kind {kind}")


def roll_trophy(rng: random.Random) -> tuple[str, str, str, object]:
    roll = rng.random() * sum(row[2] for row in economy.TROPHY_TABLE)
    for code, title, weight, kind, value in economy.TROPHY_TABLE:
        if roll < weight:
            return code, title, kind, value
        roll -= weight
    code, title, _, kind, value = economy.TROPHY_TABLE[0]
    return code, title, kind, value
