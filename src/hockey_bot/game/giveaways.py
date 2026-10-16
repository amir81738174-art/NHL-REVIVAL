"""Creator giveaways: the creator picks a prize from economy.GIVEAWAY_PRIZES (paid by the game),
the number of winners and the duration; players join by the creator's post link
(t.me/<bot>?start=g_<id>) or from the creator's page.

Who may join: a player with a side and GIVEAWAY_ENTRY_MIN_MATCHES matches whose account existed
before the giveaway was created (a fresh account cannot farm it). At the end the runner draws the
winners with `secrets` (never a seeded RNG), pays every prize at once through grant_once-based
keys «gw:<id>», and writes notices: each winner gets a message, the creator gets the result post
for his channel. A draw happens once: the row is locked and its status changes in the same
transaction as the payments.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Creator, Giveaway, GiveawayEntry, User
from hockey_bot.game import creators, economy, notices
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound

PREFIX = "g_"
MSK = timedelta(hours=economy.DAILY_RESET_UTC_OFFSET_HOURS)


def link(bot_username: str, giveaway_id: int) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{giveaway_id}"


def parse(start_payload: str) -> int | None:
    raw = start_payload[len(PREFIX) :] if start_payload.startswith(PREFIX) else ""
    return int(raw) if raw.isdigit() else None


def prize_title(code: str) -> str:
    return economy.GIVEAWAY_PRIZES[code]["title"]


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


async def create(
    session: AsyncSession, creator: Creator, prize: str, count: int, hours: int, now: datetime
) -> Giveaway:
    spec = economy.GIVEAWAY_PRIZES.get(prize)
    if spec is None:
        raise GameError("Такого приза нет в списке.")
    if count not in economy.GIVEAWAY_WINNER_CHOICES or count > spec["max_winners"]:
        raise GameError(f"«{spec['title']}» — не больше {spec['max_winners']} победителей.")
    if hours not in economy.GIVEAWAY_DURATIONS_HOURS:
        raise GameError("Выберите длительность из списка.")
    await session.execute(select(Creator.id).where(Creator.id == creator.id).with_for_update())
    running = await session.scalar(
        select(func.count())
        .select_from(Giveaway)
        .where(Giveaway.creator_id == creator.id, Giveaway.status == "open")
    )
    if running:
        raise GameError("У вас уже идёт розыгрыш — новый можно начать после его итогов.")
    week = await session.scalar(
        select(func.count())
        .select_from(Giveaway)
        .where(
            Giveaway.creator_id == creator.id,
            Giveaway.status != "cancelled",
            Giveaway.created_at >= now - timedelta(days=7),
        )
    )
    if (week or 0) >= economy.GIVEAWAY_PER_WEEK:
        raise GameError(f"Не больше {economy.GIVEAWAY_PER_WEEK} розыгрышей за 7 дней.")
    if prize == "creator_card":
        month_start = (now + MSK).replace(day=1, hour=0, minute=0, second=0, microsecond=0) - MSK
        cards_this_month = await session.scalar(
            select(func.count())
            .select_from(Giveaway)
            .where(
                Giveaway.creator_id == creator.id,
                Giveaway.prize == "creator_card",
                Giveaway.status != "cancelled",
                Giveaway.created_at >= month_start,
            )
        )
        if (cards_this_month or 0) >= economy.GIVEAWAY_CREATOR_CARD_PER_MONTH:
            raise GameError("Карту креатора можно разыграть один раз в месяц.")
    giveaway = Giveaway(
        creator_id=creator.id,
        prize=prize,
        winners=count,
        ends_at=now + timedelta(hours=hours),
        status="open",
    )
    session.add(giveaway)
    await session.flush()
    return giveaway


async def join(session: AsyncSession, user: User, giveaway_id: int, now: datetime) -> Giveaway:
    giveaway = await get(session, giveaway_id, lock=True)
    if giveaway.status != "open" or giveaway.ends_at <= now:
        raise GameError("Розыгрыш уже закончился.")
    if await entry_of(session, giveaway.id, user.id) is not None:
        raise AlreadyDone("Вы уже участвуете. Итоги придут сюда, в бот.")
    creator = await session.get(Creator, giveaway.creator_id)
    if creator is not None and creator.user_id == user.id:
        raise GameError("В своём розыгрыше участвовать нельзя.")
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
    await session.flush()
    return giveaway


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


async def draw(session: AsyncSession, giveaway: Giveaway, now: datetime) -> list[int]:
    if giveaway.status != "open":
        return []
    creator = await session.get(Creator, giveaway.creator_id)
    pool = list(
        (
            await session.scalars(
                select(GiveawayEntry)
                .join(User, User.id == GiveawayEntry.user_id)
                .where(GiveawayEntry.giveaway_id == giveaway.id, User.is_banned.is_(False))
                .order_by(GiveawayEntry.user_id)
            )
        ).all()
    )
    rng = secrets.SystemRandom()
    chosen = rng.sample(pool, min(giveaway.winners, len(pool)))
    kind, value = economy.GIVEAWAY_PRIZES[giveaway.prize]["reward"]
    won_ids = []
    for entry in chosen:
        user = await session.get(User, entry.user_id)
        text = await creators.grant_reward(session, user, creator, kind, value, f"gw:{giveaway.id}")
        entry.won = True
        entry.prize_text = (text or prize_title(giveaway.prize))[:160]
        won_ids.append(user.id)
        await notices.push(
            session, user.id, "gw_won", giveaway_id=giveaway.id, prize=entry.prize_text
        )
    giveaway.status = "drawn"
    giveaway.drawn_at = now
    await notices.push(session, creator.user_id, "gw_report", giveaway_id=giveaway.id)
    await session.flush()
    return won_ids
