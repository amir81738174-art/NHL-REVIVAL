"""«Trick or Treating» — one day inside Halloween (31.10 MSK, economy.TRICK_*).

Every player walks his own street of TRICK_DOORS houses. A knock opens the next door; knocks come
from matches (TRICK_START_KNOCKS at the start, more for a match with a person than with a bot).
What is behind a door is decided by the server from the player, the street and the door
(`door_kind`), so pressing again or reopening the screen never changes it:
- treat: candies at once;
- trick: the street ghosts call him out — a match of mode «trick» against a boss account
  (no rating, like a boss fight); `on_match` pays the candies and opens the next door;
- surprise: a bag of candies and a pack.
The last house is always haunted: a stronger ghost line and a big bag. After it a new street
opens (`TRICK_STREET_BONUS` more candies, stronger ghosts); the first street walked to the end
gives a pack once. Candies are event_points under TRICK_CODE (unique source keys, so nothing is
paid twice); «Ведьмин час» doubles them. `finish` (runner) pays the places once after the end.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, EventPoints, Match, TrickPlayer, User
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once

CODE = economy.TRICK_CODE
START = datetime.fromisoformat(economy.TRICK_START)
END = datetime.fromisoformat(economy.TRICK_END)
MSK = timedelta(hours=3)
DONE_KEY = f"{CODE}:done"
CHAT_WINDOW = timedelta(minutes=10)
START_WINDOW = timedelta(hours=3)  # the start post still goes out after a late deploy


def is_active(now: datetime) -> bool:
    return START <= now < END


def is_visible(now: datetime) -> bool:
    """The button shows from the announcement (TRICK_POST_AT) to a day after the end."""
    return datetime.fromisoformat(economy.TRICK_POST_AT) <= now < END + timedelta(days=1)


def witching(now: datetime) -> bool:
    """«Ведьмин час»: the first TRICK_WITCHING_MINUTES of the listed MSK hours."""
    msk = now + MSK
    return (
        is_active(now)
        and msk.hour in economy.TRICK_WITCHING_MSK
        and msk.minute < economy.TRICK_WITCHING_MINUTES
    )


def next_witching(now: datetime) -> datetime | None:
    day = (START + MSK).replace(hour=0, minute=0, second=0, microsecond=0)
    for hour in economy.TRICK_WITCHING_MSK:
        at = day + timedelta(hours=hour) - MSK
        if at + timedelta(minutes=economy.TRICK_WITCHING_MINUTES) > now:
            return at
    return None


def chat_slots() -> list[tuple[str, datetime]]:
    """The chat posts of the day: the start, every witching hour, the top every hour from 10:30
    MSK and the results right after the end (their moments, UTC)."""
    day = (START + MSK).replace(hour=0, minute=0, second=0, microsecond=0) - MSK
    slots = [("start", START)]
    slots += [(f"witch:{h}", day + timedelta(hours=h)) for h in economy.TRICK_WITCHING_MSK]
    slots += [(f"top:{h}", day + timedelta(hours=h, minutes=30)) for h in range(10, 24)]
    slots.append(("final", END + timedelta(minutes=2)))
    return slots


def due_slot(now: datetime) -> str | None:
    """The chat post due now: within CHAT_WINDOW after its moment, so a restart later skips it."""
    for code, at in chat_slots():
        window = START_WINDOW if code == "start" else CHAT_WINDOW
        if at <= now < at + window:
            return code
    return None


def door_kind(user_id: int, street: int, door: int) -> str:
    if door >= economy.TRICK_DOORS:
        return "haunted"
    seed = hashlib.sha256(f"{CODE}:{user_id}:{street}:{door}".encode()).digest()
    roll = int.from_bytes(seed[:4], "big") % sum(w for _, w in economy.TRICK_ODDS)
    for kind, weight in economy.TRICK_ODDS:
        if roll < weight:
            return kind
        roll -= weight
    return "treat"


def candies(kind: str, street: int, now: datetime) -> int:
    base = economy.TRICK_CANDIES[kind] * (1 + economy.TRICK_STREET_BONUS * (street - 1))
    return round(base * (economy.TRICK_WITCHING_MULT if witching(now) else 1))


def ghost_ovr(street: int, haunted: bool) -> float:
    ovr = economy.TRICK_GHOST_OVR + economy.TRICK_GHOST_STEP * (street - 1)
    return min(economy.TRICK_GHOST_MAX, ovr + (economy.TRICK_GHOST_HAUNTED if haunted else 0))


def knocks_left(p: TrickPlayer) -> int:
    return economy.TRICK_START_KNOCKS + p.knocks_earned - p.knocks_used


async def player(session: AsyncSession, user_id: int) -> TrickPlayer:
    """The player's row, created on first use, locked for this transaction."""
    await session.execute(
        insert(TrickPlayer)
        .values(user_id=user_id)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    return await session.get(TrickPlayer, user_id, with_for_update=True, populate_existing=True)


async def _add(session: AsyncSession, user: User, points: int, key: str) -> bool:
    row = await session.execute(
        insert(EventPoints)
        .values(
            event_code=CODE, user_id=user.id, side=user.side or "NHL", points=points, source_key=key
        )
        .on_conflict_do_nothing(constraint="uq_event_points_source")
        .returning(EventPoints.id)
    )
    return row.first() is not None


async def total(session: AsyncSession, user_id: int) -> int:
    value = await session.scalar(
        select(func.coalesce(func.sum(EventPoints.points), 0)).where(
            EventPoints.event_code == CODE, EventPoints.user_id == user_id
        )
    )
    return int(value or 0)


async def ranking(session: AsyncSession, limit: int | None = None) -> list[tuple[int, int]]:
    """(user_id, candies), best first; a tie goes to who got there earlier."""
    q = (
        select(EventPoints.user_id, func.sum(EventPoints.points).label("c"))
        .where(EventPoints.event_code == CODE)
        .group_by(EventPoints.user_id)
        .order_by(func.sum(EventPoints.points).desc(), func.max(EventPoints.created_at))
    )
    if limit:
        q = q.limit(limit)
    return [(uid, int(c)) for uid, c in (await session.execute(q)).all()]


async def place_of(session: AsyncSession, user_id: int) -> int | None:
    for place, (uid, _) in enumerate(await ranking(session), 1):
        if uid == user_id:
            return place
    return None


async def _advance(session: AsyncSession, p: TrickPlayer, user: User) -> list[str]:
    """Open the next door; the end of a street opens the next one (the first once gives a pack)."""
    extra = []
    p.door += 1
    if p.door > economy.TRICK_DOORS:
        if p.street == 1 and await grant_once(session, user.id, f"{CODE}:street1"):
            got = await loot.grant(
                session, user, "pack", economy.TRICK_STREET_PACK, f"{CODE}:street1"
            )
            if got:
                extra.append(f"Первая улица пройдена: {got.text}")
        p.street += 1
        p.door = 1
    return extra


@dataclass(frozen=True, slots=True)
class Knock:
    kind: str  # treat | trick | surprise | haunted
    candies: int
    street: int
    door: int
    extra: tuple[str, ...] = ()


async def knock(session: AsyncSession, user: User, now: datetime) -> Knock:
    """Knock on the next door. A trick waiting for its match is shown again, not knocked twice."""
    if not is_active(now):
        raise GameError("Trick or Treating идёт 31.10 с 00:00 до 24:00 МСК.")
    p = await player(session, user.id)
    street, door = p.street, p.door
    if p.pending:
        return Knock(door_kind(user.id, street, door), 0, street, door)
    if knocks_left(p) <= 0:
        raise GameError(
            "Стуки закончились. Сыграйте матч: победа над игроком +2 стука, "
            "поражение +1, матч с ботом +1."
        )
    p.knocks_used += 1
    kind = door_kind(user.id, street, door)
    if kind in ("trick", "haunted"):
        p.pending = True
        await session.flush()
        return Knock(kind, 0, street, door)
    got = candies(kind, street, now)
    key = f"{CODE}:door:{street}:{door}"
    await _add(session, user, got, key)
    extra = []
    if kind == "surprise":
        pack = await loot.grant(session, user, "pack", economy.TRICK_SURPRISE_PACK, key)
        if pack:
            extra.append(pack.text)
    extra += await _advance(session, p, user)
    await session.flush()
    return Knock(kind, got, street, door, tuple(extra))


async def start_match(
    session: AsyncSession, user_id: int, timing, now: datetime, rng: random.Random
) -> Match:
    """The match behind a trick door, against the street ghosts."""
    from hockey_bot.game import bots, matchmaking
    from hockey_bot.game.matches import create_match

    if not is_active(now):
        raise GameError("Trick or Treating уже закончился.")
    user = await session.get(User, user_id)
    if user is None or user.side is None:
        raise GameError("Сначала выберите сторону: /start")
    p = await player(session, user_id)
    if not p.pending:
        raise AlreadyDone("За этой дверью вас никто не ждёт. Постучитесь в следующую.")
    if p.pending_match_id is not None:
        running = await session.get(Match, p.pending_match_id)
        if running is not None and running.status == "active":
            raise AlreadyDone("Матч с призраками уже идёт — табло выше в чате.")
    await matchmaking._check_ready(session, user)
    haunted = door_kind(user_id, p.street, p.door) == "haunted"
    ghosts = await bots.ensure_boss(session, economy.TRICK_GHOST_NAME)
    lineup = await bots.fixed_lineup(session, ghost_ovr(p.street, haunted), rng)
    match = await create_match(
        session, user_id, ghosts.id, "trick", timing, now, lineups={ghosts.id: lineup}
    )
    p.pending_match_id = match.id
    await session.flush()
    return match


async def on_match(
    session: AsyncSession, user: User, match: Match, *, won: bool, vs_bot: bool, now: datetime
) -> dict | None:
    """Called from rewards.finalize_match for a rewarded match of one player."""
    if user.is_bot or not is_active(now) or match.mode == "friendly":
        return None
    p = await player(session, user.id)
    if match.mode == "trick":
        if not p.pending or p.pending_match_id != match.id:
            return None
        haunted = door_kind(user.id, p.street, p.door) == "haunted"
        kind = ("haunted_" if haunted else "trick_") + ("win" if won else "loss")
        got = candies(kind, p.street, now)
        await _add(session, user, got, f"{CODE}:match:{match.id}")
        p.pending, p.pending_match_id = False, None
        extra = await _advance(session, p, user)
        await session.flush()
        return {"candies": got, "extra": extra, "haunted": haunted}
    if vs_bot or match.mode == "boss":
        gained = economy.TRICK_KNOCKS_BOT
    else:
        gained = economy.TRICK_KNOCKS_PVP_WIN if won else economy.TRICK_KNOCKS_PVP_LOSS
    p.knocks_earned += gained
    await session.flush()
    return {"knocks": gained}


@dataclass(frozen=True, slots=True)
class View:
    active: bool
    street: int
    door: int
    knocks: int
    pending: str | None  # trick | haunted while a door waits for its match
    candies: int
    place: int | None
    witching: bool
    next_witching: datetime | None


async def view(session: AsyncSession, user: User, now: datetime) -> View:
    p = await session.get(TrickPlayer, user.id)
    street, door = (p.street, p.door) if p else (1, 1)
    return View(
        active=is_active(now),
        street=street,
        door=door,
        knocks=knocks_left(p) if p else economy.TRICK_START_KNOCKS,
        pending=door_kind(user.id, street, door) if p and p.pending else None,
        candies=await total(session, user.id),
        place=await place_of(session, user.id),
        witching=witching(now),
        next_witching=next_witching(now),
    )


async def finish(session: AsyncSession, now: datetime) -> list[tuple[int, str]]:
    """Pay the places once after the end. Returns (user_id, reward text) of what was paid now."""
    if now < END:
        return []
    done = await session.execute(
        insert(AppSetting)
        .values(key=DONE_KEY, value={"at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return []
    paid = []
    for place, (user_id, got) in enumerate(await ranking(session), 1):
        prize = next((p for p in economy.TRICK_PRIZES if p[0] <= place <= p[1]), None)
        if prize is None:
            break
        user = await session.get(User, user_id)
        if user is None or user.is_banned:
            continue
        key = f"{CODE}:place"
        if not await grant_once(session, user.id, key, {"place": place, "candies": got}):
            continue
        reward = await loot.grant(session, user, prize[2], prize[3], key)
        text = reward.text if reward else ""
        await notices.push(session, user.id, "trick_prize", place=place, candies=got, reward=text)
        paid.append((user.id, text))
    await session.flush()
    return paid
