"""Creator giveaways: players join by the creator's post link (t.me/<bot>?start=g_<id>) or from
the creator's page; at the end the winners are drawn and paid at once.

Two kinds of prizes:
- paid by the game: a prize from economy.GIVEAWAY_PRIZES (at most GIVEAWAY_PER_WEEK a week);
- paid by the creator: «own_coins» (an amount per winner) or «own_cards» (his tradable cards,
  one per winner). They are taken from him at creation and held by the bot's escrow account,
  so he cannot spend, sell or trade them meanwhile; what nobody wins goes back to him.

Who may join: a player with a side and GIVEAWAY_ENTRY_MIN_MATCHES matches whose account existed
before the giveaway was created (a fresh account cannot farm it); never the creator himself,
so a creator cannot hand his own prize to himself. The draw uses `secrets` (never a seeded RNG),
happens once (the row is locked, its status changes in the same transaction as the payments)
and writes notices: each winner gets a message, the creator the result post for his channel.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import (
    AppSetting,
    CoinLedger,
    Creator,
    Giveaway,
    GiveawayEntry,
    Trade,
    TradeItem,
    User,
    UserCard,
)
from hockey_bot.game import creators, economy, notices
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotEnoughCoins, NotFound
from hockey_bot.game.ledger import change_coins, lock_user

PREFIX = "g_"
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)
OWN = ("own_coins", "own_cards")
# The escrow account holding creators' prize cards: a hidden bot row, below the boss ids, so it
# is never picked as an opponent (bots.pick_bot takes tg_id > BOSS_TG_BASE).
ESCROW_TG_ID = -7_009_000_000


def link(bot_username: str, giveaway_id: int) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{giveaway_id}"


def parse(start_payload: str) -> int | None:
    raw = start_payload[len(PREFIX) :] if start_payload.startswith(PREFIX) else ""
    return int(raw) if raw.isdigit() else None


def prize_title(code: str) -> str:
    if code in economy.GIVEAWAY_OWN_TITLES:
        return economy.GIVEAWAY_OWN_TITLES[code]
    return economy.GIVEAWAY_PRIZES[code]["title"]


def funded_by_creator(giveaway: Giveaway) -> bool:
    return giveaway.prize in OWN


async def get(session: AsyncSession, giveaway_id: int, lock: bool = False) -> Giveaway:
    query = select(Giveaway).where(Giveaway.id == giveaway_id)
    if lock:
        query = query.with_for_update()
    giveaway = await session.scalar(query)
    if giveaway is None:
        raise NotFound("Розыгрыш не найден.")
    return giveaway


async def of_creator(session: AsyncSession, creator_id: int, limit: int = 10) -> list[Giveaway]:
    return list(
        (
            await session.scalars(
                select(Giveaway)
                .where(Giveaway.creator_id == creator_id)
                .order_by(Giveaway.id.desc())
                .limit(limit)
            )
        ).all()
    )


async def open_list(session: AsyncSession, limit: int = 10) -> list[Giveaway]:
    return list(
        (
            await session.scalars(
                select(Giveaway)
                .where(Giveaway.status == "open")
                .order_by(Giveaway.ends_at)
                .limit(limit)
            )
        ).all()
    )


async def entry_of(session: AsyncSession, giveaway_id: int, user_id: int) -> GiveawayEntry | None:
    return await session.get(GiveawayEntry, (giveaway_id, user_id))


async def winners(session: AsyncSession, giveaway_id: int) -> list[tuple[User, str]]:
    rows = (
        await session.execute(
            select(User, GiveawayEntry.prize_text)
            .join(GiveawayEntry, GiveawayEntry.user_id == User.id)
            .where(GiveawayEntry.giveaway_id == giveaway_id, GiveawayEntry.won.is_(True))
            .order_by(User.display_name)
        )
    ).all()
    return [(u, t or "") for u, t in rows]


# --- the escrow of creators' prizes ------------------------------------------------------------


async def escrow_user(session: AsyncSession) -> User:
    user = await session.scalar(select(User).where(User.tg_id == ESCROW_TG_ID))
    if user is None:
        user = User(
            tg_id=ESCROW_TG_ID, display_name="FACEOFF · розыгрыши", side="NHL", is_bot=True, coins=0
        )
        session.add(user)
        await session.flush()
    return user


async def _move_card(session: AsyncSession, card: UserCard, owner: User, source: str) -> None:
    """Give a card to a new owner like a trade does: card points reset, the trade lock restarts,
    open trades that offered it are cancelled."""
    card.user_id = owner.id
    card.acquired_matches = owner.matches_played
    card.trophies = 0
    card.source = source[:48]
    offered = select(TradeItem.trade_id).where(TradeItem.card_id == card.id)
    await session.execute(
        update(Trade)
        .where(Trade.id.in_(offered), Trade.status.in_(("invited", "open")))
        .values(status="cancelled")
    )


async def giveable_cards(session: AsyncSession, user: User):
    """The creator's cards he may put into a giveaway: the same rules as for a trade."""
    from hockey_bot.game import trades

    return await trades.tradable_cards(session, user)


# --- the cards a creator is choosing for a giveaway (kept between button presses) ---------------


def _pick_key(user_id: int) -> str:
    return f"creator:gwpick:{user_id}"


async def picked(session: AsyncSession, user_id: int) -> list[int]:
    row = await session.get(AppSetting, _pick_key(user_id))
    return [int(i) for i in (row.value.get("ids", []) if row else [])]


async def toggle_pick(session: AsyncSession, user: User, card_id: int) -> list[int]:
    """Add a card to the choice (it must be giveable) or take it out."""
    ids = await picked(session, user.id)
    if card_id in ids:
        ids.remove(card_id)
    else:
        if len(ids) >= economy.GIVEAWAY_OWN_CARDS_MAX:
            raise GameError(f"Не больше {economy.GIVEAWAY_OWN_CARDS_MAX} карт в одном розыгрыше.")
        from hockey_bot.game import trades

        await trades._check(session, user, card_id)
        ids.append(card_id)
    value = {"ids": ids}
    await session.execute(
        insert(AppSetting)
        .values(key=_pick_key(user.id), value=value)
        .on_conflict_do_update(index_elements=[AppSetting.key], set_={"value": value})
    )
    return ids


async def clear_pick(session: AsyncSession, user_id: int) -> None:
    row = await session.get(AppSetting, _pick_key(user_id))
    if row is not None:
        await session.delete(row)


# --- creating ----------------------------------------------------------------------------------


async def _check_limits(
    session: AsyncSession, creator: Creator, game_funded: bool, now: datetime
) -> None:
    await session.execute(select(Creator.id).where(Creator.id == creator.id).with_for_update())
    running = await session.scalar(
        select(func.count())
        .select_from(Giveaway)
        .where(Giveaway.creator_id == creator.id, Giveaway.status == "open")
    )
    if (running or 0) >= economy.GIVEAWAY_OPEN_AT_ONCE:
        raise GameError(
            f"У вас уже {running} активных розыгрыша — новый можно начать после итогов."
        )
    if not game_funded:
        return
    week = await session.scalar(
        select(func.count())
        .select_from(Giveaway)
        .where(
            Giveaway.creator_id == creator.id,
            Giveaway.status != "cancelled",
            Giveaway.prize.not_in(OWN),
            Giveaway.created_at >= now - timedelta(days=7),
        )
    )
    if (week or 0) >= economy.GIVEAWAY_PER_WEEK:
        raise GameError(
            f"Не больше {economy.GIVEAWAY_PER_WEEK} розыгрышей с призами от игры за 7 дней. "
            "Свои монеты и карты разыгрывать можно без этого лимита."
        )


def _check_hours(hours: int) -> None:
    if hours not in economy.GIVEAWAY_DURATIONS_HOURS:
        raise GameError("Выберите длительность из списка.")


async def create(
    session: AsyncSession, creator: Creator, prize: str, count: int, hours: int, now: datetime
) -> Giveaway:
    """A giveaway with a prize paid by the game."""
    spec = economy.GIVEAWAY_PRIZES.get(prize)
    if spec is None:
        raise GameError("Такого приза нет в списке.")
    if count not in economy.GIVEAWAY_WINNER_CHOICES or count > spec["max_winners"]:
        raise GameError(f"«{spec['title']}» — не больше {spec['max_winners']} победителей.")
    _check_hours(hours)
    await _check_limits(session, creator, True, now)
    giveaway = Giveaway(
        creator_id=creator.id,
        prize=prize,
        prize_label=spec["title"],
        winners=count,
        ends_at=now + timedelta(hours=hours),
        status="open",
    )
    session.add(giveaway)
    await session.flush()
    return giveaway


async def create_own_coins(
    session: AsyncSession, creator: Creator, each: int, count: int, hours: int, now: datetime
) -> Giveaway:
    """The creator's own coins: `each` to every winner, all taken from his balance now."""
    if each not in economy.GIVEAWAY_OWN_COINS_CHOICES:
        raise GameError("Выберите сумму из списка.")
    if count not in economy.GIVEAWAY_WINNER_CHOICES:
        raise GameError("Выберите число победителей из списка.")
    _check_hours(hours)
    await _check_limits(session, creator, False, now)
    owner = await lock_user(session, creator.user_id)
    if owner.coins < each * count:  # before the row exists: nothing to undo on a refusal
        raise NotEnoughCoins(f"Не хватает монет: нужно {each * count}, у вас {owner.coins}.")
    giveaway = Giveaway(
        creator_id=creator.id,
        prize="own_coins",
        prize_label=f"{each} монет от креатора",
        coins_each=each,
        winners=count,
        ends_at=now + timedelta(hours=hours),
        status="open",
    )
    session.add(giveaway)
    await session.flush()
    await change_coins(
        session, creator.user_id, -each * count, "giveaway", f"gw:{giveaway.id}:hold"
    )
    return giveaway


async def create_own_cards(
    session: AsyncSession, creator: Creator, card_ids: list[int], hours: int, now: datetime
) -> Giveaway:
    """The creator's own cards, one per winner; they go to the escrow account now."""
    from hockey_bot.game import trades

    ids = list(dict.fromkeys(card_ids))
    if not 1 <= len(ids) <= economy.GIVEAWAY_OWN_CARDS_MAX:
        raise GameError(f"Выберите от 1 до {economy.GIVEAWAY_OWN_CARDS_MAX} карт.")
    _check_hours(hours)
    await _check_limits(session, creator, False, now)
    owner = await session.get(User, creator.user_id)
    rows, names = [], []
    for card_id in ids:
        row, card = await trades._check(session, owner, card_id, lock=True)
        rows.append(row)
        names.append(f"{card.short_name} {card.ovr}")
    giveaway = Giveaway(
        creator_id=creator.id,
        prize="own_cards",
        prize_label=("Карта креатора: " if len(ids) == 1 else "Карты креатора: ")
        + ", ".join(names),
        card_ids=ids,
        winners=len(ids),
        ends_at=now + timedelta(hours=hours),
        status="open",
    )
    session.add(giveaway)
    await session.flush()
    escrow = await escrow_user(session)
    for row in rows:
        await _move_card(session, row, escrow, f"gw:{giveaway.id}:hold")
    await session.flush()
    return giveaway


# --- joining, cancelling -----------------------------------------------------------------------


async def join(session: AsyncSession, user: User, giveaway_id: int, now: datetime) -> Giveaway:
    giveaway = await get(session, giveaway_id, lock=True)
    if giveaway.status != "open" or giveaway.ends_at <= now:
        raise GameError("Розыгрыш уже закончился.")
    if await entry_of(session, giveaway.id, user.id) is not None:
        raise AlreadyDone("Вы уже участвуете. Итоги придут сюда, в бот.")
    creator = await session.get(Creator, giveaway.creator_id)
    if creator is not None and creator.user_id == user.id:
        raise GameError("В своём розыгрыше участвовать нельзя — призы только для зрителей.")
    if user.is_banned or user.side is None:
        raise GameError("Сначала выберите сторону: НХЛ или КХЛ.")
    if user.created_at >= giveaway.created_at:
        raise GameError("Участвовать могут аккаунты, созданные до начала розыгрыша.")
    if user.matches_played < economy.GIVEAWAY_ENTRY_MIN_MATCHES:
        need = economy.GIVEAWAY_ENTRY_MIN_MATCHES - user.matches_played
        raise GameError(f"Для участия сыграйте ещё {need} матч(а) — так мы отсекаем ботов и фейки.")
    session.add(GiveawayEntry(giveaway_id=giveaway.id, user_id=user.id))
    giveaway.entries += 1
    await session.flush()
    return giveaway


async def _return_rest(
    session: AsyncSession, giveaway: Giveaway, creator: Creator, paid: int
) -> None:
    """Give the creator back what nobody won (all of it after a cancel)."""
    if giveaway.prize == "own_coins":
        # exactly what was held, never more (the ledger is the source of truth)
        held = -(
            await session.scalar(
                select(func.coalesce(func.sum(CoinLedger.delta), 0)).where(
                    CoinLedger.user_id == creator.user_id,
                    CoinLedger.source_key == f"gw:{giveaway.id}:hold",
                )
            )
            or 0
        )
        left = held - paid * (giveaway.coins_each or 0)
        if left > 0:
            await change_coins(session, creator.user_id, left, "giveaway", f"gw:{giveaway.id}:back")
    elif giveaway.prize == "own_cards":
        owner = await session.get(User, creator.user_id)
        escrow = await escrow_user(session)
        for card_id in giveaway.card_ids or []:
            card = await session.get(UserCard, card_id, with_for_update=True)
            if card is not None and card.user_id == escrow.id:
                await _move_card(session, card, owner, f"gw:{giveaway.id}:back")


async def cancel(session: AsyncSession, creator: Creator, giveaway_id: int) -> Giveaway:
    giveaway = await get(session, giveaway_id, lock=True)
    if giveaway.creator_id != creator.id:
        raise Forbidden("Это не ваш розыгрыш.")
    if giveaway.status != "open":
        raise AlreadyDone("Розыгрыш уже завершён.")
    if giveaway.entries > 0:
        raise GameError(
            "В розыгрыше уже есть участники — отменить его нельзя, только дождаться итогов."
        )
    giveaway.status = "cancelled"
    await _return_rest(session, giveaway, creator, 0)
    await session.flush()
    return giveaway


# --- the draw ----------------------------------------------------------------------------------


async def tick(session: AsyncSession, now: datetime) -> int:
    """Draw every giveaway that has ended. Returns how many were drawn."""
    due = (
        await session.scalars(
            select(Giveaway)
            .where(Giveaway.status == "open", Giveaway.ends_at <= now)
            .with_for_update(skip_locked=True)
        )
    ).all()
    for giveaway in due:
        await draw(session, giveaway, now)
    return len(due)


async def _pay(
    session: AsyncSession, giveaway: Giveaway, user: User, index: int, cards: list[UserCard]
) -> str:
    key = f"gw:{giveaway.id}"
    if giveaway.prize == "own_coins":
        await change_coins(session, user.id, giveaway.coins_each, "giveaway", key)
        return f"{giveaway.coins_each} монет"
    if giveaway.prize == "own_cards":
        card = cards[index]
        await _move_card(session, card, user, key)
        from hockey_bot.game import cards as card_service

        owned = await card_service.get_card(session, user.id, card.id)
        return f"{owned.short_name} · OVR {owned.ovr}"
    kind, value = economy.GIVEAWAY_PRIZES[giveaway.prize]["reward"]
    return await creators.grant_reward(session, user, kind, value, key) or giveaway.prize_label


async def draw(session: AsyncSession, giveaway: Giveaway, now: datetime) -> list[int]:
    if giveaway.status != "open":
        return []
    creator = await session.get(Creator, giveaway.creator_id)
    pool = list(
        (
            await session.scalars(
                select(GiveawayEntry)
                .join(User, User.id == GiveawayEntry.user_id)
                .where(
                    GiveawayEntry.giveaway_id == giveaway.id,
                    User.is_banned.is_(False),
                    User.id != creator.user_id,  # never the creator, whatever happened
                )
                .order_by(GiveawayEntry.user_id)
            )
        ).all()
    )
    rng = secrets.SystemRandom()
    chosen = rng.sample(pool, min(giveaway.winners, len(pool)))
    cards: list[UserCard] = []
    if giveaway.prize == "own_cards":
        escrow = await escrow_user(session)
        for card_id in giveaway.card_ids or []:
            card = await session.get(UserCard, card_id, with_for_update=True)
            if card is not None and card.user_id == escrow.id:
                cards.append(card)
        rng.shuffle(cards)
        chosen = chosen[: len(cards)]
    won_ids = []
    for index, entry in enumerate(chosen):
        user = await session.get(User, entry.user_id)
        text = await _pay(session, giveaway, user, index, cards)
        entry.won = True
        entry.prize_text = text[:160]
        won_ids.append(user.id)
        await notices.push(
            session, user.id, "gw_won", giveaway_id=giveaway.id, prize=entry.prize_text
        )
    await _return_rest(session, giveaway, creator, len(chosen))
    giveaway.status = "drawn"
    giveaway.drawn_at = now
    await notices.push(session, creator.user_id, "gw_report", giveaway_id=giveaway.id)
    await session.flush()
    return won_ids
