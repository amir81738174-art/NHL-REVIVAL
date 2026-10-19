"""HYPER cards: an exclusive card that grows with matches and can be turned into HYPER for coins.

economy.HYPER_CARDS lists them. Every player takes the exclusive once for free (take). It starts at
its base OVR (level 0) and gets +1 for every HYPER_MATCHES_PER_LEVEL matches its owner plays after
taking it, up to +HYPER_MAX_LEVEL (on_match, in the transaction that finishes the match). At that
level the owner can buy HYPER (hypercharge): the card jumps to HYPER_LEVEL (+2 OVR), gets the HYPER
picture and its ability, which rides into the match as a sim gear code (OwnedCard.ability), a
team-wide effect in sim/engine.py. Coins and card XP never upgrade it (cards.upgrade_card refuses).

Taking is once per account (grant_once «hyper:take:<template>»), HYPER is paid once per card (coin
ledger key «hyper:<card id>»), both under the player's row lock: a repeated press never doubles.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, add_card, get_card
from hockey_bot.game.errors import AlreadyDone, Forbidden, NotEnoughCoins, NotFound
from hockey_bot.game.ledger import change_coins, grant_once, lock_user


def level_for(matches_since: int) -> int:
    return max(0, min(economy.HYPER_MAX_LEVEL, matches_since // economy.HYPER_MATCHES_PER_LEVEL))


def matches_to_next(card: OwnedCard, matches_played: int) -> int | None:
    """Matches left to the next +1, or None at the top of the growth."""
    if card.level >= economy.HYPER_MAX_LEVEL:
        return None
    since = matches_played - card.acquired_matches
    return (card.level + 1) * economy.HYPER_MATCHES_PER_LEVEL - since


async def on_match(session: AsyncSession, user_id: int, matches_played: int) -> None:
    """Raise the levels of the player's growing HYPER cards after a match (one UPDATE)."""
    if not economy.HYPER_CARDS:
        return
    target = func.least(
        economy.HYPER_MAX_LEVEL,
        func.greatest(0, matches_played - UserCard.acquired_matches)
        // economy.HYPER_MATCHES_PER_LEVEL,
    )
    await session.execute(
        update(UserCard)
        .where(
            UserCard.user_id == user_id,
            UserCard.template_id.in_(list(economy.HYPER_CARDS)),
            UserCard.level < target,
        )
        .values(level=target)
        .execution_options(synchronize_session=False)
    )


@dataclass(frozen=True, slots=True)
class Offer:
    template_id: str
    title: str


async def to_take(session: AsyncSession, user_id: int) -> list[Offer]:
    """HYPER cards the player has not taken yet (shown in the shop)."""
    taken = set(
        (
            await session.scalars(
                select(UserCard.template_id).where(
                    UserCard.user_id == user_id,
                    UserCard.template_id.in_(list(economy.HYPER_CARDS)),
                )
            )
        ).all()
    )
    out = []
    for template_id, spec in economy.HYPER_CARDS.items():
        if template_id in taken:
            continue
        tpl = await session.get(CardTemplate, template_id)
        if tpl is not None and tpl.enabled:
            out.append(Offer(template_id, spec["title"]))
    return out


async def take(session: AsyncSession, user_id: int, template_id: str) -> OwnedCard:
    spec = economy.HYPER_CARDS.get(template_id)
    tpl = await session.get(CardTemplate, template_id) if spec else None
    if tpl is None or not tpl.enabled:
        raise NotFound("Такой карты нет.")
    await lock_user(session, user_id)
    if not await grant_once(session, user_id, f"hyper:take:{template_id}"):
        raise AlreadyDone("Эта карта у вас уже есть.")
    return await add_card(session, user_id, template_id, source="hyper")


async def hypercharge(session: AsyncSession, user_id: int, card_id: int) -> OwnedCard:
    """Buy HYPER for a card at its top level: +2 OVR and the ability."""
    await lock_user(session, user_id)
    card = await get_card(session, user_id, card_id)
    spec = economy.HYPER_CARDS.get(card.template_id)
    if spec is None:
        raise Forbidden("Эта карта не становится HYPER.")
    if card.hyper_ready:
        raise AlreadyDone("Карта уже HYPER.")
    if card.level < economy.HYPER_MAX_LEVEL:
        raise Forbidden(
            f"HYPER открывается на +{economy.HYPER_MAX_LEVEL}: карта растёт на +1 "
            f"за каждые {economy.HYPER_MATCHES_PER_LEVEL} матчей."
        )
    try:
        paid = await change_coins(session, user_id, -spec["price"], "hyper", f"hyper:{card_id}")
    except NotEnoughCoins:
        raise NotEnoughCoins(f"HYPER стоит {spec['price']} монет.") from None
    if not paid:
        raise AlreadyDone("HYPER уже оплачен.")
    row = await session.get(UserCard, card_id, with_for_update=True)
    row.level = economy.HYPER_LEVEL
    await session.flush()
    return await get_card(session, user_id, card_id)
