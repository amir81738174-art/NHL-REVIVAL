"""«Стартовый набор»: a cheap fixed set for the first purchase of an account, once.

An account is a first buyer while it has no grant of anything sold for money
(economy.PAID_GRANT_PREFIXES: the bundles, FACEOFF Pass+, this set) and no paid purchase.
Sold by hand like the bundles until the provider is on: the seller gives it with /starter.
The fire exclusive TOTS card, a TOTW card to choose, an Elite pack with chances (its odds are
shown, opened at once) and coins.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Purchase, RewardGrant, User
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.ledger import grant_once

KEY = "starter:bundle"


def is_on(now: datetime) -> bool:
    return now >= datetime.fromisoformat(economy.STARTER_SALE_START)


async def bought_before(session: AsyncSession, user_id: int) -> bool:
    """Has this account bought anything for money (or this set) already?"""
    grant = await session.scalar(
        select(RewardGrant.id)
        .where(
            RewardGrant.user_id == user_id,
            or_(
                *(
                    RewardGrant.source_key.like(f"{prefix}%")
                    for prefix in economy.PAID_GRANT_PREFIXES
                )
            ),
        )
        .limit(1)
    )
    if grant is not None:
        return True
    paid = await session.scalar(
        select(Purchase.id)
        .where(
            Purchase.user_id == user_id,
            Purchase.status == "paid",
            Purchase.provider != "coins",
        )
        .limit(1)
    )
    return paid is not None


async def got_it(session: AsyncSession, user_id: int) -> bool:
    found = await session.scalar(
        select(RewardGrant.id).where(RewardGrant.user_id == user_id, RewardGrant.source_key == KEY)
    )
    return found is not None


async def available(session: AsyncSession, user_id: int, now: datetime) -> bool:
    return is_on(now) and not await bought_before(session, user_id)


async def grant(session: AsyncSession, user: User) -> list[str]:
    """The exclusive, the TOTW choice, the Elite pack (opened at once) and the coins.
    An empty list if this account got the set before. The caller checks bought_before() first:
    the set is for the first purchase only."""
    from hockey_bot.game import coinpacks

    if not await grant_once(session, user.id, KEY):
        return []
    out = []
    got = await loot.grant(
        session, user, "template", (economy.STARTER_EXCLUSIVE, 0), f"{KEY}:exclusive"
    )
    if got:
        out.append(f"Эксклюзив: {got.text}")
    kind, value = economy.STARTER_TOTW
    got = await loot.grant(session, user, kind, value, f"{KEY}:totw")
    if got:
        out.append(got.text)
    opened = await coinpacks.open_pack(
        session, user.id, economy.STARTER_PACK, f"{user.id}:{KEY}", free=True
    )
    title = economy.COIN_PACKS[economy.STARTER_PACK]["title"]
    pack_cards = [f"{c.name} · OVR {c.ovr}" for c in opened.cards]
    out.append(f"{title}: " + ", ".join(pack_cards))
    got = await loot.grant(session, user, "coins", economy.STARTER_COINS, f"{KEY}:coins")
    if got:
        out.append(got.text)
    await notices.push(session, user.id, "starter_given", pack=pack_cards)
    return out
