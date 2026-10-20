"""FACEOFF Pass: a 30-level reward track per season; FACEOFF Pass+ is the second track of FACEOFF+.

Pass XP comes from matches, wins, daily trophies and correct predictions. A reached level only
sends a notice; the player takes the rewards with «Забрать» on the pass screen (claim), paid
idempotently (one reward grant per season, track and level).
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy import update as sql_update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import LineupSlot, PassProgress, RewardGrant, User, UserCard
from hockey_bot.game import economy, loot, notices, plus
from hockey_bot.game.errors import GameError
from hockey_bot.game.ledger import grant_once


@dataclass(frozen=True, slots=True)
class PassSeason:
    code: str
    title: str
    starts_at: datetime
    ends_at: datetime


def season_at(now: datetime) -> PassSeason | None:
    for code, title, start, end in economy.NHL_PASS_SEASONS:
        s, e = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if s <= now < e:
            return PassSeason(code, title, s, e)
    return None


def level_of(xp: int) -> int:
    return min(economy.PASS_MAX_LEVEL, xp // economy.PASS_LEVEL_XP)


async def get_xp(session: AsyncSession, user_id: int, season: PassSeason) -> int:
    value = await session.scalar(  # SQL read: the row may have been updated by an upsert
        select(PassProgress.xp).where(
            PassProgress.user_id == user_id, PassProgress.season == season.code
        )
    )
    return int(value or 0)


async def add_xp(
    session: AsyncSession, user: User, amount: int, now: datetime, is_plus: bool | None = None
) -> tuple[int, list[str]]:
    """Add pass XP (x1.2 for FACEOFF+). Returns (xp added, notices about newly reached levels)."""
    season = season_at(now)
    if season is None or amount <= 0:
        return 0, []
    before = level_of(await get_xp(session, user.id, season))
    if is_plus is None:
        is_plus = await plus.is_plus(session, user.id, now)
    if is_plus:
        amount = round(amount * economy.PLUS_PASS_XP_MULTIPLIER)
    stmt = insert(PassProgress).values(user_id=user.id, season=season.code, xp=amount)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[PassProgress.user_id, PassProgress.season],
            set_={"xp": PassProgress.xp + amount, "updated_at": now},
        )
    )
    after = level_of(await get_xp(session, user.id, season))
    if after <= before:
        return amount, []
    return amount, [f"FACEOFF Pass · уровень {after}: награда ждёт, заберите её в «Пассе»"]


def pass_key(season: PassSeason) -> str:
    return f"passplus:{season.code}"


async def has_pass(session: AsyncSession, user_id: int, season: PassSeason) -> bool:
    """FACEOFF Pass+ bought alone for this season (given by an admin)."""
    found = await session.scalar(
        select(RewardGrant.id).where(
            RewardGrant.user_id == user_id, RewardGrant.source_key == pass_key(season)
        )
    )
    return found is not None


async def grant_pass(session: AsyncSession, user_id: int, now: datetime, payload: dict) -> bool:
    """Open the Pass+ track of the current season for a player. False if he has it already."""
    season = season_at(now)
    if season is None:
        raise GameError("Сейчас нет сезона FACEOFF Pass.")
    if not await grant_once(session, user_id, pass_key(season), payload):
        return False
    await notices.push(session, user_id, "pass_given", season=season.code)
    return True


async def paid_track(session: AsyncSession, user_id: int, now: datetime, is_plus: bool) -> bool:
    """The Pass+ track is open with FACEOFF+ or with Pass+ bought alone."""
    season = season_at(now)
    return is_plus or (season is not None and await has_pass(session, user_id, season))


async def pending(
    session: AsyncSession, user_id: int, now: datetime, is_plus: bool | None = None
) -> list[tuple[int, str]]:
    """Reached levels whose rewards were not taken yet: (level, track)."""
    season = season_at(now)
    if season is None:
        return []
    if is_plus is None:
        is_plus = await plus.is_plus(session, user_id, now)
    is_plus = await paid_track(session, user_id, now, is_plus)
    level = level_of(await get_xp(session, user_id, season))
    taken = set(
        (
            await session.scalars(
                select(RewardGrant.source_key).where(
                    RewardGrant.user_id == user_id,
                    RewardGrant.source_key.like(f"npass:{season.code}:%"),
                )
            )
        ).all()
    )
    tracks = ("free", "plus") if is_plus else ("free",)
    return [
        (lvl, track)
        for lvl in range(1, level + 1)
        for track in tracks
        if f"npass:{season.code}:{track}:{lvl}" not in taken
    ]


async def _give(
    session: AsyncSession, user: User, kind: str, value: object, key: str, season: PassSeason
):
    if kind == "card" and value == "season":
        value = economy.SEASON_COLLECTION.get(season.code, "first_ice")
    if kind == "lineup_xp":
        ids = (
            await session.scalars(
                select(LineupSlot.user_card_id).where(LineupSlot.user_id == user.id)
            )
        ).all()
        await session.execute(
            sql_update(UserCard)
            .where(UserCard.user_id == user.id, UserCard.id.in_(ids))
            .values(xp=UserCard.xp + int(value))
        )
        return f"+{value} опыта карточкам звена"
    reward = await loot.grant(session, user, kind, value, key, random.SystemRandom())
    return reward.text if reward else None


async def claim(
    session: AsyncSession, user: User, now: datetime, is_plus: bool | None = None
) -> list[str]:
    season = season_at(now)
    if season is None:
        return []
    if is_plus is None:
        is_plus = await plus.is_plus(session, user.id, now)
    is_plus = await paid_track(session, user.id, now, is_plus)
    level = level_of(await get_xp(session, user.id, season))
    texts = []
    tracks = ("free", "plus") if is_plus else ("free",)
    for lvl in range(1, level + 1):
        for track in tracks:
            key = f"npass:{season.code}:{track}:{lvl}"
            if not await grant_once(session, user.id, key, {"level": lvl}):
                continue
            kind, value = economy.pass_reward(track, lvl)
            text = await _give(session, user, kind, value, key, season)
            if text:
                label = "FACEOFF Pass+" if track == "plus" else "FACEOFF Pass"
                texts.append(f"{label} · уровень {lvl}: {text}")
    return texts


def reward_label(kind: str, value: object) -> str:
    if kind == "coins":
        return f"{value} монет"
    if kind == "pack":
        from hockey_bot.game.packs import pack_name

        return pack_name(str(value))
    if kind == "lineup_xp":
        return f"+{value} опыта звену"
    if kind == "template":
        names = {
            "pass_plus:NHL_VANCOUVER_6_BOESER": "Бёзер 77 · эксклюзив",
            "pass_plus:NHL_DALLAS_24_HINTZ": "Хинц 78 · эксклюзив",
            "pass_plus:NHL_TORONTO_91_TAVARES": "Таварес 80 · карта сезона",
        }
        return names.get(value[0], "эксклюзивная карта")
    if kind == "card" and value == "totw":
        return "Карта TOTW на выбор"
    return "Карта «Первый лёд»"


@dataclass(slots=True)
class PassView:
    season: PassSeason | None
    xp: int
    level: int
    in_level: int
    is_plus: bool
    plus_until: datetime | None
    upcoming: list[tuple[int, str, str]]  # level, free reward, plus reward
    pending: int = 0  # reached levels × tracks waiting for «Забрать»


async def view(session: AsyncSession, user_id: int, now: datetime) -> PassView:
    season = season_at(now)
    until = await plus.active_until(session, user_id, now)
    if season is None:
        return PassView(None, 0, 0, 0, until is not None, until, [])
    xp = await get_xp(session, user_id, season)
    level = level_of(xp)
    start = min(level + 1, economy.PASS_MAX_LEVEL - 4)
    upcoming = [
        (
            lvl,
            reward_label(*economy.pass_reward("free", lvl)),
            reward_label(*economy.pass_reward("plus", lvl)),
        )
        for lvl in range(max(1, start), max(1, start) + 5)
    ]
    in_level = xp - level * economy.PASS_LEVEL_XP if level < economy.PASS_MAX_LEVEL else 0
    paid = await paid_track(session, user_id, now, until is not None)
    waiting = len(await pending(session, user_id, now, paid))
    return PassView(season, xp, level, in_level, paid, until, upcoming, waiting)


async def claimed_plus_levels(session: AsyncSession, user_id: int, season: PassSeason) -> int:
    keys = (
        await session.scalars(
            select(RewardGrant.source_key).where(
                RewardGrant.user_id == user_id,
                RewardGrant.source_key.like(f"npass:{season.code}:plus:%"),
            )
        )
    ).all()
    return len(keys)
