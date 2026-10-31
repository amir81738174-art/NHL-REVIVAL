"""Test mode of a separate test bot (TEST_MODE=1, never with APP_ENV=production).

`apply` shifts FACEOFF Pass season 2 to start at TEST_SEASON_START (default: now), so testers see
it before the release, and switches off every post to our real chat and channel. The tester
commands (bot/handlers/testmode.py) skip the grind: pass XP, a level, runes, coins, Pass+,
«Рывок», and a reset of the player's season. Nothing here is reachable in production: the router
is only built when settings.test_mode is on.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import Pack, PassProgress, RewardGrant, User
from hockey_bot.game import economy, nhlpass
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import change_coins

SEASON_DAYS = 28


def apply(start: datetime | None = None) -> datetime:
    """Season 1 ends and season 2 «Вальхалла» starts at `start`; no posts to the real chat or
    channel. Returns the start."""
    start = (start or datetime.now(UTC)).replace(second=0, microsecond=0)
    end = start + timedelta(days=SEASON_DAYS)
    s1 = economy.NHL_PASS_SEASONS[0]
    economy.NHL_PASS_SEASONS = (
        (s1[0], s1[1], s1[2], start.isoformat()),
        ("s2", "Вальхалла", start.isoformat(), end.isoformat()),
    )
    economy.SOCIAL_CARDS = {k: (v[0], "", v[2]) for k, v in economy.SOCIAL_CARDS.items()}
    return start


def season(now: datetime) -> nhlpass.PassSeason:
    found = nhlpass.season_at(now)
    if found is None or nhlpass.rules(found.code) is None:
        raise GameError("Сейчас нет сезона с новыми правилами.")
    return found


async def add_xp(session: AsyncSession, user: User, amount: int, now: datetime) -> int:
    """Pass XP as is (no FACEOFF+ or last week multipliers). Returns the level after."""
    s = season(now)
    stmt = insert(PassProgress).values(user_id=user.id, season=s.code, xp=amount)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PassProgress.user_id, PassProgress.season],
            set_={"xp": PassProgress.xp + amount, "updated_at": now},
        )
    )
    return nhlpass.level_of(await nhlpass.get_xp(session, user.id, s), s.code)


async def set_level(session: AsyncSession, user: User, level: int, now: datetime) -> int:
    """Put the player at the start of a level (bonus levels count past 30)."""
    s = season(now)
    if not 0 <= level <= 60:
        raise GameError("Уровень от 0 до 60.")
    costs, bonus = nhlpass.costs(s.code), nhlpass.rules(s.code)["bonus_xp"]
    xp = sum(costs[:level]) + max(0, level - len(costs)) * bonus
    have = await nhlpass.get_xp(session, user.id, s)
    if xp < have:
        raise GameError("Уровень можно только поднять. Чтобы начать заново — /t_reset.")
    return await add_xp(session, user, xp - have, now)


async def add_runes(session: AsyncSession, user: User, amount: int, now: datetime) -> int:
    s = season(now)
    await nhlpass.add_runes(session, user.id, s, amount)
    return await nhlpass.get_runes(session, user.id, s)


async def add_coins(session: AsyncSession, user: User, amount: int) -> int:
    await change_coins(session, user.id, amount, "test", f"test:{uuid4().hex}")
    return (await session.get(User, user.id)).coins


async def reset(session: AsyncSession, user: User, now: datetime) -> None:
    """Forget the player's season: XP, runes, claimed levels, Pass+, «Рывок», first wins, Forge
    purchases, unopened choices from them and the theme. Cards already taken stay."""
    s = season(now)
    keys = (
        f"npass:{s.code}:%",
        f"forge:{s.code}:%",
        f"pass_first_win:{s.code}:%",
        f"passplus:{s.code}",
        f"passboost:{s.code}",
        f"theme:{economy.VALHALLA_THEME}",
    )
    await session.execute(
        delete(PassProgress).where(PassProgress.user_id == user.id, PassProgress.season == s.code)
    )
    await session.execute(
        delete(RewardGrant).where(
            RewardGrant.user_id == user.id, or_(*(RewardGrant.source_key.like(k) for k in keys))
        )
    )
    await session.execute(
        delete(Pack).where(
            Pack.user_id == user.id,
            Pack.status == "unopened",
            or_(
                Pack.source_key.like(f"npass:{s.code}:%"), Pack.source_key.like(f"forge:{s.code}:%")
            ),
        )
    )
    fresh = await session.get(User, user.id)
    if fresh is not None and fresh.theme == economy.VALHALLA_THEME:
        fresh.theme = None
