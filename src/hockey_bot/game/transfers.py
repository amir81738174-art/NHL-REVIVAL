"""Collection Transfers: the free card in the shop.

Every player gets one Transfers card once while economy.TRANSFER_GIFT is on. The card is fixed
for each player (a hash of his id) and shown in the shop before he takes it, so nothing is drawn
at the moment of taking. The other cards come from «Трансферные сборки» (game/sbc.py).
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once

GIFT_KEY = "transfers:gift"
NAMES = {tid: name for tid, name, _, _ in economy.TRANSFER_SBC}


def gift_on(now: datetime | None = None) -> bool:
    if not economy.TRANSFER_SBC:
        return False
    a, b = (datetime.fromisoformat(x) for x in economy.TRANSFER_GIFT)
    return a <= (now or datetime.now(UTC)) < b


def gift_card(user_id: int) -> str:
    """The Transfers card of this player: always the same one."""
    if not economy.TRANSFER_SBC:
        raise GameError("Карты трансферов пока недоступны.")
    digest = hashlib.sha256(f"{GIFT_KEY}:{user_id}".encode()).digest()
    return economy.TRANSFER_SBC[int.from_bytes(digest[:8], "big") % len(economy.TRANSFER_SBC)][0]


def gift_name(user_id: int) -> str:
    return NAMES[gift_card(user_id)]


async def gift_ready(session: AsyncSession, user_id: int, now: datetime) -> bool:
    if not gift_on(now):
        return False
    taken = await session.scalar(
        select(RewardGrant.id).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key == GIFT_KEY
        )
    )
    return taken is None


async def claim_gift(session: AsyncSession, user: User, now: datetime) -> str:
    if not gift_on(now):
        raise GameError("Подарок Transfers сейчас недоступен.")
    if not await grant_once(session, user.id, GIFT_KEY):
        raise AlreadyDone("Подарок Transfers уже у вас.")
    got = await loot.grant(session, user, "template", (gift_card(user.id), 0), GIFT_KEY)
    return got.text if got else gift_name(user.id)
