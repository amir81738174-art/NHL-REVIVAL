"""One-for-one card trades between players.

Flow: the owner makes an offer for one card and sends the link -> a friend opens it and picks
one of his cards -> the owner accepts or declines. Every check is repeated under row locks at
the moment of the swap, so a card sold, moved into the line or traded elsewhere in between
cannot be swapped.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, LineupSlot, Trade, User, UserCard
from hockey_bot.game import economy
from hockey_bot.game.cards import OwnedCard, _owned
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import lock_user

ACTIVE = ("open", "proposed")


def lock_reason(card: OwnedCard, owner_matches: int) -> str | None:
    """Why the card cannot be traded now, or None."""
    if card.collection in economy.TRADE_LOCKED_COLLECTIONS:
        return "эксклюзивная карточка — не обменивается"
    left = card.acquired_matches + economy.TRADE_MIN_MATCHES - owner_matches
    if left > 0:
        return f"обмен откроется через {left} матч(ей)"
    return None


async def _in_lineup(session: AsyncSession, card_id: int) -> bool:
    return (
        await session.scalar(select(LineupSlot).where(LineupSlot.user_card_id == card_id))
        is not None
    )


async def _owned_card(session: AsyncSession, card_id: int, lock: bool = False):
    query = (
        select(UserCard, CardTemplate)
        .join(CardTemplate, CardTemplate.id == UserCard.template_id)
        .where(UserCard.id == card_id)
    )
    if lock:
        query = query.with_for_update(of=UserCard)
    row = (await session.execute(query)).first()
    if row is None:
        raise NotFound("Карточка не найдена.")
    return row[0], _owned(*row)


async def _check(session: AsyncSession, user: User, card_id: int, lock: bool = False):
    row, card = await _owned_card(session, card_id, lock)
    if row.user_id != user.id:
        raise Forbidden("Это уже не ваша карточка.")
    if await _in_lineup(session, card_id):
        raise GameError(f"{card.short_name} стоит в составе — сначала замените его.")
    reason = lock_reason(card, user.matches_played)
    if reason:
        raise GameError(f"{card.short_name}: {reason}.")
    return row, card


async def tradable_cards(session: AsyncSession, user: User) -> list[OwnedCard]:
    rows = (
        await session.execute(
            select(UserCard, CardTemplate)
            .join(CardTemplate, CardTemplate.id == UserCard.template_id)
            .where(UserCard.user_id == user.id)
        )
    ).all()
    out = []
    for row, tpl in rows:
        card = _owned(row, tpl)
        if lock_reason(card, user.matches_played) is None and not await _in_lineup(session, row.id):
            out.append(card)
    out.sort(key=lambda c: (-c.ovr, c.last_name, c.id))
    return out


async def create_offer(session: AsyncSession, user_id: int, card_id: int, now: datetime) -> Trade:
    user = await lock_user(session, user_id)
    await _check(session, user, card_id)
    existing = await session.scalar(
        select(Trade).where(
            Trade.from_card_id == card_id, Trade.status == "open", Trade.expires_at > now
        )
    )
    if existing is not None:
        return existing
    trade = Trade(
        token=secrets.token_urlsafe(9),
        from_user_id=user.id,
        from_card_id=card_id,
        status="open",
        expires_at=now + timedelta(hours=economy.TRADE_OFFER_HOURS),
    )
    session.add(trade)
    await session.flush()
    return trade


async def offer_view(session: AsyncSession, token: str, now: datetime):
    """(trade, offered card, owner) for an open offer."""
    trade = await session.scalar(select(Trade).where(Trade.token == token))
    if trade is None or trade.status != "open" or trade.expires_at <= now:
        raise NotFound("Это предложение обмена уже недействительно.")
    _, card = await _owned_card(session, trade.from_card_id)
    owner = await session.get(User, trade.from_user_id)
    return trade, card, owner


async def propose(
    session: AsyncSession, user_id: int, trade_id: int, card_id: int, now: datetime
) -> Trade:
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None or trade.expires_at <= now or trade.status not in ACTIVE:
        raise NotFound("Это предложение обмена уже недействительно.")
    if trade.from_user_id == user_id:
        raise Forbidden("Нельзя меняться с самим собой.")
    if trade.status == "proposed":
        raise AlreadyDone("На это предложение уже ответил другой игрок.")
    user = await lock_user(session, user_id)
    await _check(session, user, card_id)
    trade.to_user_id, trade.to_card_id, trade.status = user_id, card_id, "proposed"
    await session.flush()
    return trade


async def trades_today(session: AsyncSession, user_id: int, now: datetime) -> int:
    from hockey_bot.game.rewards import day_start

    return int(
        await session.scalar(
            select(func.count())
            .select_from(Trade)
            .where(
                Trade.status == "done",
                Trade.done_at >= day_start(now),
                or_(Trade.from_user_id == user_id, Trade.to_user_id == user_id),
            )
        )
        or 0
    )


async def decide(
    session: AsyncSession, user_id: int, trade_id: int, accept: bool, now: datetime
) -> tuple[Trade, OwnedCard, OwnedCard]:
    """Owner accepts or declines. Returns (trade, card the owner gave, card he got)."""
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None:
        raise NotFound("Обмен не найден.")
    if trade.from_user_id != user_id:
        raise Forbidden("Это не ваш обмен.")
    if trade.status != "proposed":
        raise AlreadyDone("Этот обмен уже закрыт.")
    assert trade.to_user_id is not None and trade.to_card_id is not None
    if not accept:
        trade.status = "declined"
        _, give = await _owned_card(session, trade.from_card_id)
        _, get = await _owned_card(session, trade.to_card_id)
        await session.flush()
        return trade, give, get
    first, second = sorted((trade.from_user_id, trade.to_user_id))
    users = {first: await lock_user(session, first), second: await lock_user(session, second)}
    owner, partner = users[trade.from_user_id], users[trade.to_user_id]
    for who in (owner, partner):
        if await trades_today(session, who.id, now) >= economy.TRADES_PER_DAY:
            raise GameError(
                f"Лимит {economy.TRADES_PER_DAY} обмена в день у {who.display_name} исчерпан."
            )
    give_row, give = await _check(session, owner, trade.from_card_id, lock=True)
    get_row, get = await _check(session, partner, trade.to_card_id, lock=True)
    give_row.user_id, get_row.user_id = partner.id, owner.id
    give_row.acquired_matches, get_row.acquired_matches = (
        partner.matches_played,
        owner.matches_played,
    )
    give_row.trophies = get_row.trophies = 0
    give_row.source, get_row.source = f"trade:{trade.id}", f"trade:{trade.id}"
    trade.status, trade.done_at = "done", now
    await session.execute(
        update(Trade)
        .where(
            Trade.id != trade.id,
            Trade.status.in_(ACTIVE),
            or_(
                Trade.from_card_id.in_([give_row.id, get_row.id]),
                Trade.to_card_id.in_([give_row.id, get_row.id]),
            ),
        )
        .values(status="cancelled")
    )
    await session.flush()
    return trade, give, get


async def cancel(session: AsyncSession, user_id: int, trade_id: int) -> None:
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None or trade.from_user_id != user_id:
        raise NotFound("Обмен не найден.")
    if trade.status in ACTIVE:
        trade.status = "cancelled"
        await session.flush()
