"""Partner contest (economy.CONTEST): subscriptions to three channels, tickets for matches, a draw.

The bot checks the subscriptions (bot/handlers/contest.py, getChatMember) and then calls join().
An entry is a one-time grant «contest:<code>» whose payload keeps the player's matches at that
moment; tickets grow with the matches played after joining. finish() runs in the creators tick
once the contest is over: an AppSetting marker makes the draw happen once, winners are drawn by
tickets without repeats, each gets the prize card under its own grant key and a notice.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, RewardGrant, User
from hockey_bot.game import economy, loot, notices
from hockey_bot.game.errors import AlreadyDone, GameError
from hockey_bot.game.ledger import grant_once

C = economy.CONTEST
START = datetime.fromisoformat(C["start"])
END = datetime.fromisoformat(C["end"])
KEY = f"contest:{C['code']}"
LINK = f"c_{C['code']}"


def is_open(now: datetime) -> bool:
    return START <= now < END


def tickets(matches_since: int) -> int:
    return min(C["max_tickets"], 1 + max(0, matches_since) // C["matches_per_ticket"])


@dataclass(frozen=True, slots=True)
class Entry:
    joined: bool
    tickets: int
    to_next: int | None  # matches to the next ticket, None at the cap


async def entry(session: AsyncSession, user: User) -> Entry:
    row = await session.scalar(
        select(RewardGrant).where(RewardGrant.user_id == user.id, RewardGrant.source_key == KEY)
    )
    if row is None:
        return Entry(False, 0, None)
    since = user.matches_played - int((row.payload or {}).get("matches", 0))
    have = tickets(since)
    if have >= C["max_tickets"]:
        return Entry(True, have, None)
    return Entry(True, have, C["matches_per_ticket"] - max(0, since) % C["matches_per_ticket"])


async def join(session: AsyncSession, user: User, now: datetime) -> None:
    """Call only after the bot has seen the player in every chat of the contest."""
    if not is_open(now):
        raise GameError("Розыгрыш сейчас не идёт.")
    if user.side is None or user.is_banned:
        raise GameError("Сначала выберите сторону: НХЛ или КХЛ.")
    if user.matches_played < C["min_matches"]:
        need = C["min_matches"] - user.matches_played
        raise GameError(f"Сыграйте ещё {need} матч(а) — и вы в розыгрыше.")
    payload = {"matches": user.matches_played, "at": now.isoformat()}
    if not await grant_once(session, user.id, KEY, payload):
        raise AlreadyDone("Вы уже участвуете.")


@dataclass(frozen=True, slots=True)
class Stats:
    entries: int
    tickets: int
    since_post: int  # accounts created after the start that joined


async def stats(session: AsyncSession) -> Stats:
    rows = (
        await session.execute(
            select(RewardGrant, User)
            .join(User, User.id == RewardGrant.user_id)
            .where(RewardGrant.source_key == KEY)
        )
    ).all()
    total = sum(
        tickets(u.matches_played - int((g.payload or {}).get("matches", 0))) for g, u in rows
    )
    fresh = sum(1 for _, u in rows if u.created_at >= START)
    return Stats(len(rows), total, fresh)


async def finish(session: AsyncSession, now: datetime, rng: random.Random | None = None):
    """Draw the winners once after the end. Returns their user ids, or None."""
    if now < END:
        return None
    done = await session.execute(
        insert(AppSetting)
        .values(key=f"{KEY}:done", value={"at": now.isoformat()})
        .on_conflict_do_nothing(index_elements=["key"])
        .returning(AppSetting.key)
    )
    if done.first() is None:
        return None
    rows = (
        await session.execute(
            select(RewardGrant, User)
            .join(User, User.id == RewardGrant.user_id)
            .where(RewardGrant.source_key == KEY, User.is_banned.is_(False))
            .order_by(RewardGrant.id)
        )
    ).all()
    pool = [
        (u, tickets(u.matches_played - int((g.payload or {}).get("matches", 0)))) for g, u in rows
    ]
    rng = rng or random.SystemRandom()
    winners: list[User] = []
    while pool and len(winners) < C["winners"]:
        pick = rng.choices(range(len(pool)), weights=[t for _, t in pool])[0]
        winners.append(pool.pop(pick)[0])
    for place, user in enumerate(winners, start=1):
        if await grant_once(session, user.id, f"{KEY}:win"):
            await loot.grant(session, user, "template", (C["prize"], 0), f"{KEY}:win")
            await notices.push(session, user.id, "contest_win", place=place)
    record = insert(AppSetting).values(
        key=f"{KEY}:winners", value={"user_ids": [u.id for u in winners]}
    )
    await session.execute(
        record.on_conflict_do_update(index_elements=["key"], set_={"value": record.excluded.value})
    )
    await session.flush()
    return [u.id for u in winners]
