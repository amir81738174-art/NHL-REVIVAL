"""Card trades between players: several cards for several (e.g. many mid cards for one top).

Flow: the owner starts an offer from a card, may add more of his cards and addresses it to a
player by Telegram ID -> that player ticks one or more of his cards and sends a proposal ->
the owner accepts or declines. Every check is repeated under row locks at the moment of the
swap, so a card sold, moved into the line or traded elsewhere in between cannot be swapped.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import CardTemplate, LineupSlot, Trade, TradeItem, User, UserCard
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


async def _items(session: AsyncSession, trade_id: int, user_id: int) -> list[int]:
    return list(
        (
            await session.scalars(
                select(TradeItem.card_id)
                .where(TradeItem.trade_id == trade_id, TradeItem.user_id == user_id)
                .order_by(TradeItem.id)
            )
        ).all()
    )


async def _cards(session: AsyncSession, ids: list[int]) -> list[OwnedCard]:
    return [(await _owned_card(session, i))[1] for i in ids]


@dataclass(frozen=True, slots=True)
class TradeView:
    trade: Trade
    owner: User
    partner: User | None
    give: list[OwnedCard]  # owner's cards
    take: list[OwnedCard]  # partner's cards (picked so far / proposed)


async def view(session: AsyncSession, trade_id: int, partner_id: int | None = None) -> TradeView:
    trade = await session.get(Trade, trade_id)
    if trade is None:
        raise NotFound("Обмен не найден.")
    owner = await session.get(User, trade.from_user_id)
    pid = trade.to_user_id or partner_id
    partner = await session.get(User, pid) if pid else None
    give = await _cards(session, await _items(session, trade.id, trade.from_user_id))
    take = await _cards(session, await _items(session, trade.id, pid)) if pid else []
    return TradeView(trade, owner, partner, give, take)


async def new_draft(session: AsyncSession, user_id: int, now: datetime) -> Trade:
    """«Новый обмен» from the trades tab: reuse an untouched draft or start one."""
    draft = await draft_of(session, user_id, now)
    if draft is not None:
        return draft
    trade = Trade(
        token=secrets.token_urlsafe(9),
        from_user_id=user_id,
        status="open",
        expires_at=now + timedelta(hours=economy.TRADE_OFFER_HOURS),
    )
    session.add(trade)
    await session.flush()
    return trade


@dataclass(frozen=True, slots=True)
class TradeRow:
    trade_id: int
    partner: str | None
    give: int  # cards from the owner
    take: int  # cards from the partner
    mine: bool  # I am the owner
    state: str  # your_move | waiting | draft


async def my_trades(session: AsyncSession, user_id: int, now: datetime) -> list[TradeRow]:
    rows = (
        await session.scalars(
            select(Trade)
            .where(
                Trade.status.in_(ACTIVE),
                Trade.expires_at > now,
                (Trade.from_user_id == user_id) | (Trade.to_user_id == user_id),
            )
            .order_by(Trade.id.desc())
            .limit(20)
        )
    ).all()
    out = []
    for t in rows:
        mine = t.from_user_id == user_id
        other_id = t.to_user_id if mine else t.from_user_id
        other = await session.get(User, other_id) if other_id else None
        give = len(await _items(session, t.id, t.from_user_id))
        take = len(await _items(session, t.id, t.to_user_id)) if t.to_user_id else 0
        if mine:
            state = (
                "draft"
                if t.to_user_id is None
                else ("your_move" if t.status == "proposed" else "waiting")
            )
        else:
            state = "your_move" if t.status == "open" else "waiting"
        out.append(TradeRow(t.id, other.display_name if other else None, give, take, mine, state))
    out.sort(key=lambda r: (r.state != "your_move", -r.trade_id))
    return out


async def reject(session: AsyncSession, user_id: int, trade_id: int) -> Trade:
    """The addressed player turns the offer down."""
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None or trade.to_user_id != user_id or trade.status not in ACTIVE:
        raise NotFound("Обмен не найден.")
    trade.status = "declined"
    await session.flush()
    return trade


async def create_offer(session: AsyncSession, user_id: int, card_id: int, now: datetime) -> Trade:
    user = await lock_user(session, user_id)
    await _check(session, user, card_id)
    existing = await session.scalar(
        select(Trade)
        .join(TradeItem, TradeItem.trade_id == Trade.id)
        .where(
            Trade.from_user_id == user_id,
            TradeItem.card_id == card_id,
            Trade.status == "open",
            Trade.expires_at > now,
        )
    )
    if existing is not None:
        return existing
    trade = await draft_of(session, user_id, now)  # add to the unsent offer, if any
    if trade is not None and len(await _items(session, trade.id, user_id)) >= (
        economy.TRADE_MAX_CARDS
    ):
        trade = None
    if trade is None:
        trade = Trade(
            token=secrets.token_urlsafe(9),
            from_user_id=user.id,
            status="open",
            expires_at=now + timedelta(hours=economy.TRADE_OFFER_HOURS),
        )
        session.add(trade)
        await session.flush()
    session.add(TradeItem(trade_id=trade.id, user_id=user.id, card_id=card_id))
    await session.flush()
    return trade


async def _open_trade(session: AsyncSession, trade_id: int, now: datetime) -> Trade:
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None or trade.expires_at <= now or trade.status not in ACTIVE:
        raise NotFound("Это предложение обмена уже недействительно.")
    if trade.status == "proposed":
        raise AlreadyDone("Предложение уже отправлено — ждём решения владельца.")
    return trade


async def toggle(
    session: AsyncSession, user_id: int, trade_id: int, card_id: int, now: datetime
) -> bool:
    """Add or remove one of the user's cards on his side. Returns True if now selected."""
    trade = await _open_trade(session, trade_id, now)
    if user_id not in (trade.from_user_id, trade.to_user_id):
        raise Forbidden("Это предложение обмена адресовано не вам.")
    existing = await session.scalar(
        select(TradeItem).where(
            TradeItem.trade_id == trade.id,
            TradeItem.user_id == user_id,
            TradeItem.card_id == card_id,
        )
    )
    if existing is not None:
        await session.delete(existing)
        await session.flush()
        return False
    if len(await _items(session, trade.id, user_id)) >= economy.TRADE_MAX_CARDS:
        raise GameError(f"Не больше {economy.TRADE_MAX_CARDS} карточек с одной стороны.")
    user = await lock_user(session, user_id)
    await _check(session, user, card_id)
    session.add(TradeItem(trade_id=trade.id, user_id=user_id, card_id=card_id))
    await session.flush()
    return True


async def draft_of(session: AsyncSession, user_id: int, now: datetime) -> Trade | None:
    """The user's latest open offer that is not addressed to anyone yet."""
    return await session.scalar(
        select(Trade)
        .where(
            Trade.from_user_id == user_id,
            Trade.status == "open",
            Trade.to_user_id.is_(None),
            Trade.expires_at > now,
        )
        .order_by(Trade.id.desc())
        .limit(1)
    )


async def address(
    session: AsyncSession, user_id: int, target_tg_id: int, now: datetime, trade_id: int | None
) -> tuple[Trade, User]:
    """Send the offer to a player by Telegram ID."""
    if trade_id is None:
        trade = await draft_of(session, user_id, now)
        if trade is None:
            raise NotFound("Сначала откройте карточку и нажмите «Обменять».")
        trade_id = trade.id
    trade = await _open_trade(session, trade_id, now)
    if trade.from_user_id != user_id:
        raise Forbidden("Это не ваш обмен.")
    if not await _items(session, trade.id, user_id):
        raise GameError("Сначала отметьте хотя бы одну свою карточку.")
    target = await session.scalar(select(User).where(User.tg_id == target_tg_id))
    if target is None:
        raise NotFound("Игрок с таким Telegram ID ещё не запускал бота.")
    if target.id == user_id:
        raise Forbidden("Нельзя меняться с самим собой.")
    if trade.to_user_id is not None and trade.to_user_id != target.id:
        raise AlreadyDone("Это предложение уже отправлено другому игроку.")
    trade.to_user_id = target.id
    await session.flush()
    return trade, target


async def propose(session: AsyncSession, user_id: int, trade_id: int, now: datetime) -> Trade:
    """The friend sends his ticked cards to the owner."""
    trade = await _open_trade(session, trade_id, now)
    if trade.to_user_id != user_id:
        raise Forbidden("Это предложение обмена адресовано не вам.")
    mine = await _items(session, trade.id, user_id)
    if not mine:
        raise GameError("Отметьте хотя бы одну свою карточку.")
    user = await lock_user(session, user_id)
    for card_id in mine:
        await _check(session, user, card_id)
    trade.to_user_id, trade.status = user_id, "proposed"
    await session.execute(
        delete(TradeItem).where(
            TradeItem.trade_id == trade.id,
            TradeItem.user_id.not_in([trade.from_user_id, user_id]),
        )
    )
    await session.flush()
    return trade


async def decide(
    session: AsyncSession, user_id: int, trade_id: int, accept: bool, now: datetime
) -> TradeView:
    """Owner accepts or declines; on accept all cards change hands at once."""
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None:
        raise NotFound("Обмен не найден.")
    if trade.from_user_id != user_id:
        raise Forbidden("Это не ваш обмен.")
    if trade.status != "proposed":
        raise AlreadyDone("Этот обмен уже закрыт.")
    assert trade.to_user_id is not None
    if not accept:
        trade.status = "declined"
        await session.flush()
        return await view(session, trade.id)
    first, second = sorted((trade.from_user_id, trade.to_user_id))
    users = {first: await lock_user(session, first), second: await lock_user(session, second)}
    owner, partner = users[trade.from_user_id], users[trade.to_user_id]
    give_ids = await _items(session, trade.id, owner.id)
    take_ids = await _items(session, trade.id, partner.id)
    give_rows = [(await _check(session, owner, i, lock=True))[0] for i in give_ids]
    take_rows = [(await _check(session, partner, i, lock=True))[0] for i in take_ids]
    for row, new_owner in [(r, partner) for r in give_rows] + [(r, owner) for r in take_rows]:
        row.user_id = new_owner.id
        row.acquired_matches = new_owner.matches_played
        row.trophies = 0
        row.source = f"trade:{trade.id}"
    trade.status, trade.done_at = "done", now
    moved = give_ids + take_ids
    others = select(TradeItem.trade_id).where(
        TradeItem.card_id.in_(moved), TradeItem.trade_id != trade.id
    )
    await session.execute(
        update(Trade)
        .where(Trade.id.in_(others), Trade.status.in_(ACTIVE))
        .values(status="cancelled")
    )
    await session.flush()
    return await view(session, trade.id)


async def cancel(session: AsyncSession, user_id: int, trade_id: int) -> None:
    trade = await session.scalar(select(Trade).where(Trade.id == trade_id).with_for_update())
    if trade is None or trade.from_user_id != user_id:
        raise NotFound("Обмен не найден.")
    if trade.status in ACTIVE:
        trade.status = "cancelled"
        await session.flush()
