"""Opponent queue (paired by hidden rating, newcomers with newcomers) and friend challenges."""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Challenge, Match, MatchmakingEntry, User
from hockey_bot.game import economy
from hockey_bot.game.cards import require_full_lineup
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.game.matches import Timing, create_match
from hockey_bot.game.settings_store import is_bots_enabled, is_matchmaking_enabled


async def _check_ready(session: AsyncSession, user: User) -> None:
    if user.is_banned:
        raise GameError("Доступ к матчам ограничен администратором.")
    if user.side is None:
        raise GameError("Сначала выберите сторону: НХЛ или КХЛ.")
    if user.active_match_id is not None:
        match = await session.get(Match, user.active_match_id)
        if match is None or match.status != "active":
            user.active_match_id = None  # stale pointer: the match is over, free the player
            await session.flush()
        else:
            raise GameError(
                f"Вы ещё в матче #{match.id} — табло выше в чате. "
                "Новый поиск откроется сразу после финальной сирены."
            )
    from datetime import UTC
    from datetime import datetime as _dt

    from hockey_bot.game import antibot  # local import: antibot imports errors only

    until = antibot.blocked_until(user, _dt.now(UTC))
    if until is not None:
        raise antibot.MatchBlocked(antibot.block_text(until))
    if antibot.needs_check(user):
        raise antibot.CheckRequired()
    await require_full_lineup(session, user.id)


@dataclass(frozen=True, slots=True)
class QueueResult:
    match: Match | None  # set if an opponent was found immediately


async def join_queue(
    session: AsyncSession, user_id: int, chat_id: int, timing: Timing, now: datetime
) -> QueueResult:
    if not await is_matchmaking_enabled(session):
        raise GameError("Подбор матчей временно остановлен. Попробуйте позже.")
    user = await session.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise NotFound("Игрок не найден.")
    await _check_ready(session, user)
    existing = await session.get(MatchmakingEntry, user_id)
    if existing is not None:
        raise AlreadyDone("Вы уже ищете соперника.")
    opponent = await session.scalar(
        select(MatchmakingEntry)
        .where(MatchmakingEntry.user_id != user_id)
        .order_by(MatchmakingEntry.joined_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if opponent is not None:
        await session.delete(opponent)
        await session.flush()
        match = await create_match(session, opponent.user_id, user_id, "ranked", timing, now)
        return QueueResult(match)
    await session.execute(
        insert(MatchmakingEntry)
        .values(user_id=user_id, rating=user.rating, side=user.side, chat_id=chat_id, joined_at=now)
        .on_conflict_do_nothing()
    )
    return QueueResult(None)


async def leave_queue(session: AsyncSession, user_id: int) -> bool:
    result = await session.execute(
        delete(MatchmakingEntry).where(MatchmakingEntry.user_id == user_id)
    )
    return bool(result.rowcount)


async def in_queue(session: AsyncSession, user_id: int) -> bool:
    return await session.get(MatchmakingEntry, user_id) is not None


@dataclass(frozen=True, slots=True)
class SweepResult:
    started: list[int]
    timed_out: list[int]  # telegram chat ids


def _window(waited: float) -> float:
    return economy.MM_BASE_WINDOW + economy.MM_WINDOW_PER_SECOND * max(0.0, waited)


def pair_up(
    waiting: list[MatchmakingEntry], played: dict[int, int], now: datetime
) -> list[tuple[MatchmakingEntry, MatchmakingEntry]]:
    """Pairs by hidden rating, longest waiting first. The allowed rating gap grows with the wait;
    newcomers (fewer than MM_NEWBIE_MATCHES games) meet newcomers until MM_TIER_RELAX_SECONDS.
    Whoever is left keeps waiting and gets a bot of his own strength after bot_after_seconds."""
    free = sorted(waiting, key=lambda e: e.joined_at)
    pairs = []
    while free:
        a = free.pop(0)
        wait_a = (now - a.joined_at).total_seconds()
        best = None
        for b in free:
            wait = max(wait_a, (now - b.joined_at).total_seconds())
            new_a = played.get(a.user_id, 0) < economy.MM_NEWBIE_MATCHES
            new_b = played.get(b.user_id, 0) < economy.MM_NEWBIE_MATCHES
            if new_a != new_b and wait < economy.MM_TIER_RELAX_SECONDS:
                continue
            gap = abs(a.rating - b.rating)
            if gap <= _window(wait) and (best is None or gap < abs(a.rating - best.rating)):
                best = b
        if best is not None:
            free.remove(best)
            pairs.append((a, best))
    return pairs


async def sweep_queue(
    session: AsyncSession,
    timing: Timing,
    now: datetime,
    timeout_seconds: float,
    bot_after_seconds: float = 0,
) -> SweepResult:
    """Pair waiting players (handles simultaneous joins) and expire old queue entries.

    With `bot_after_seconds` > 0 a player who waited that long (plus a random 0–12 s)
    gets a bot opponent instead of waiting further.
    """
    entries = list(
        (
            await session.scalars(
                select(MatchmakingEntry)
                .order_by(MatchmakingEntry.joined_at)
                .with_for_update(skip_locked=True)
            )
        ).all()
    )
    started: list[int] = []
    timed_out: list[int] = []
    waiting: list[MatchmakingEntry] = []
    for entry in entries:
        if (now - entry.joined_at).total_seconds() > timeout_seconds:
            timed_out.append(entry.chat_id)
            await session.delete(entry)
            continue
        waiting.append(entry)
    enabled = await is_matchmaking_enabled(session)
    if enabled and len(waiting) >= 2:
        played = dict(
            (
                await session.execute(
                    select(User.id, User.matches_played).where(
                        User.id.in_([e.user_id for e in waiting])
                    )
                )
            ).all()
        )
        for a, b in pair_up(waiting, played, now):
            waiting.remove(a)
            waiting.remove(b)
            await session.delete(a)
            await session.delete(b)
            await session.flush()
            try:
                async with session.begin_nested():
                    match = await create_match(session, a.user_id, b.user_id, "ranked", timing, now)
            except GameError:
                continue  # one of them is no longer ready (e.g. started a friend match)
            started.append(match.id)
    if enabled and bot_after_seconds > 0 and waiting and await is_bots_enabled(session):
        from hockey_bot.game import bots  # local import: bots imports this module's deps

        rng = random.SystemRandom()
        for entry in waiting:
            waited = (now - entry.joined_at).total_seconds()
            if waited < bots.wait_seconds(entry.user_id, entry.joined_at, bot_after_seconds):
                continue
            await session.delete(entry)
            await session.flush()
            try:
                async with session.begin_nested():
                    match = await bots.start_match(session, entry.user_id, timing, now, rng)
            except (GameError, ValueError):
                continue
            started.append(match.id)
    await session.flush()
    return SweepResult(started, timed_out)


async def create_challenge(
    session: AsyncSession, user_id: int, ttl_minutes: int, now: datetime
) -> Challenge:
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("Игрок не найден.")
    await _check_ready(session, user)
    challenge = Challenge(
        token=secrets.token_urlsafe(9),
        creator_id=user_id,
        status="open",
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    session.add(challenge)
    await session.flush()
    return challenge


async def get_challenge(session: AsyncSession, token: str) -> Challenge | None:
    return await session.scalar(select(Challenge).where(Challenge.token == token))


async def accept_challenge(
    session: AsyncSession, token: str, user_id: int, timing: Timing, now: datetime
) -> Match:
    challenge = await session.scalar(
        select(Challenge).where(Challenge.token == token).with_for_update()
    )
    if challenge is None:
        raise NotFound("Вызов не найден.")
    if challenge.creator_id == user_id:
        raise GameError("Это ваш собственный вызов. Отправьте ссылку другу.")
    if challenge.status != "open":
        raise AlreadyDone("Этот вызов уже принят или отменён.")
    if challenge.expires_at < now:
        challenge.status = "expired"
        raise GameError("Срок вызова истёк. Попросите друга прислать новую ссылку.")
    acceptor = await session.get(User, user_id)
    if acceptor is None:
        raise NotFound("Игрок не найден.")
    await _check_ready(session, acceptor)
    await leave_queue(session, user_id)
    await leave_queue(session, challenge.creator_id)
    match = await create_match(session, challenge.creator_id, user_id, "friendly", timing, now)
    challenge.status = "accepted"
    challenge.match_id = match.id
    await session.flush()
    return match
