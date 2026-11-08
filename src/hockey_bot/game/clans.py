"""Clans: players unite, their matches bring points to the clan, the top clans of a season are paid.

A player is in one clan at most (`clan_members`). The owner creates it for coins
(economy.CLAN_CREATE_PRICE), hands the role over, removes members and opens or closes it: an
open clan is listed in «Найти клан», any clan is joined by its invite link. Rewarded ranked and
tournament matches of a member add economy.CLAN_POINTS to his row of `clan_points` for the running
clan season (`on_match`, from rewards.finalize_match); a match against a member of the same clan
adds nothing. The clan's score is the sum of its rows, so a player who leaves takes nothing away
and brings nothing with him. Joining pauses CLAN_REJOIN_HOURS after leaving and stops in the last
CLAN_FREEZE_HOURS of a season. `finish` pays the places once after the end (AppSetting marker
`clans:settled:<season>`), every reward keyed `clan:<season>:<n>`.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, Clan, ClanMember, ClanPoints, User
from hockey_bot.game import economy
from hockey_bot.game.errors import AlreadyDone, Forbidden, GameError, NotFound
from hockey_bot.game.ledger import change_coins, lock_user

LINK_PREFIX = "cl_"
CREATE_LOCK = 7_800_000_001  # pg_advisory_xact_lock key: one clan creation at a time (unique names)
_NAME = re.compile(r"^[0-9A-Za-zА-Яа-яЁё][0-9A-Za-zА-Яа-яЁё .\-_]*[0-9A-Za-zА-Яа-яЁё.]$")


def is_open(now: datetime) -> bool:
    """Clans come out with the New Year update (economy.CLANS_OPEN_AT)."""
    return now >= datetime.fromisoformat(economy.CLANS_OPEN_AT)


# --- seasons ---------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Season:
    code: str
    title: str
    start: datetime
    end: datetime


SEASONS = tuple(
    Season(code, title, datetime.fromisoformat(start), datetime.fromisoformat(end))
    for code, title, start, end in economy.CLAN_SEASONS
)


def season_at(now: datetime) -> Season | None:
    """The season running now, else None."""
    return next((s for s in SEASONS if s.start <= now < s.end), None)


def shown_season(now: datetime) -> Season | None:
    """The running season, else the next one, else the last ended one (its results)."""
    running = season_at(now)
    if running:
        return running
    upcoming = [s for s in SEASONS if s.start > now]
    if upcoming:
        return min(upcoming, key=lambda s: s.start)
    return max(SEASONS, key=lambda s: s.end) if SEASONS else None


def frozen(now: datetime) -> bool:
    """The last hours of a season: nobody joins a clan."""
    s = season_at(now)
    return s is not None and now >= s.end - timedelta(hours=economy.CLAN_FREEZE_HOURS)


# --- names and links -------------------------------------------------------------------------
def clean_name(raw: str) -> str:
    """The name as stored: single spaces, checked length and letters; else GameError."""
    name = " ".join((raw or "").split())
    if not economy.CLAN_NAME_MIN <= len(name) <= economy.CLAN_NAME_MAX:
        raise GameError(
            f"Название — от {economy.CLAN_NAME_MIN} до {economy.CLAN_NAME_MAX} символов."
        )
    if not _NAME.match(name):
        raise GameError("В названии можно буквы, цифры, пробел, точку, дефис и подчёркивание.")
    return name


def parse(start_payload: str) -> str | None:
    """The invite code of a start link t.me/<bot>?start=cl_<code>, else None."""
    if not start_payload.startswith(LINK_PREFIX):
        return None
    code = start_payload[len(LINK_PREFIX) :]
    return code if code.isalnum() and len(code) <= 16 else None


def link(bot_username: str, clan: Clan) -> str:
    return f"https://t.me/{bot_username}?start={LINK_PREFIX}{clan.invite}"


# --- reading ---------------------------------------------------------------------------------
async def membership(session: AsyncSession, user_id: int) -> tuple[Clan, ClanMember] | None:
    row = (
        await session.execute(
            select(Clan, ClanMember)
            .join(ClanMember, ClanMember.clan_id == Clan.id)
            .where(ClanMember.user_id == user_id)
        )
    ).first()
    return (row[0], row[1]) if row else None


async def by_invite(session: AsyncSession, code: str) -> Clan | None:
    return await session.scalar(select(Clan).where(Clan.invite == code))


async def member_count(session: AsyncSession, clan_id: int) -> int:
    return (
        await session.scalar(
            select(func.count()).select_from(ClanMember).where(ClanMember.clan_id == clan_id)
        )
    ) or 0


def _scores(season: str):
    return (
        select(ClanPoints.clan_id, func.sum(ClanPoints.points).label("score"))
        .where(ClanPoints.season == season)
        .group_by(ClanPoints.clan_id)
        .subquery()
    )


@dataclass(frozen=True, slots=True)
class Row:
    place: int
    clan_id: int
    name: str
    score: int
    members: int


async def table(session: AsyncSession, season: str, limit: int | None = None) -> list[Row]:
    """Clans of a season with points, best first (ties: the older clan)."""
    scores = _scores(season)
    members = (
        select(ClanMember.clan_id, func.count().label("n")).group_by(ClanMember.clan_id).subquery()
    )
    query = (
        select(Clan.id, Clan.name, scores.c.score, func.coalesce(members.c.n, 0))
        .join(scores, scores.c.clan_id == Clan.id)
        .outerjoin(members, members.c.clan_id == Clan.id)
        .where(scores.c.score > 0)
        .order_by(scores.c.score.desc(), Clan.id)
    )
    if limit:
        query = query.limit(limit)
    rows = (await session.execute(query)).all()
    return [
        Row(i + 1, cid, name, int(score), int(n)) for i, (cid, name, score, n) in enumerate(rows)
    ]


async def place_of(session: AsyncSession, season: str, clan_id: int) -> tuple[int | None, int]:
    """(place or None without points, score) of a clan in a season."""
    for row in await table(session, season):
        if row.clan_id == clan_id:
            return row.place, row.score
    return None, 0


@dataclass(frozen=True, slots=True)
class Member:
    user_id: int
    name: str
    role: str
    points: int


async def members(session: AsyncSession, clan_id: int, season: str | None) -> list[Member]:
    """Members with their points in the season, the owner first, then by points."""
    points = (
        select(ClanPoints.user_id, ClanPoints.points)
        .where(ClanPoints.clan_id == clan_id, ClanPoints.season == (season or ""))
        .subquery()
    )
    rows = (
        await session.execute(
            select(User.id, User.display_name, ClanMember.role, func.coalesce(points.c.points, 0))
            .join(ClanMember, ClanMember.user_id == User.id)
            .outerjoin(points, points.c.user_id == User.id)
            .where(ClanMember.clan_id == clan_id)
        )
    ).all()
    found = [Member(uid, name, role, int(p)) for uid, name, role, p in rows]
    return sorted(found, key=lambda m: (m.role != "owner", -m.points, m.user_id))


async def open_clans(session: AsyncSession, now: datetime, limit: int = 8) -> list[Row]:
    """Open clans with a free place: the best of the shown season first, then the newest."""
    season = shown_season(now)
    scores = _scores(season.code if season else "")
    members_n = (
        select(ClanMember.clan_id, func.count().label("n")).group_by(ClanMember.clan_id).subquery()
    )
    rows = (
        await session.execute(
            select(
                Clan.id,
                Clan.name,
                func.coalesce(scores.c.score, 0),
                func.coalesce(members_n.c.n, 0),
            )
            .outerjoin(scores, scores.c.clan_id == Clan.id)
            .outerjoin(members_n, members_n.c.clan_id == Clan.id)
            .where(
                Clan.is_open.is_(True),
                func.coalesce(members_n.c.n, 0) < economy.CLAN_MAX_MEMBERS,
            )
            .order_by(func.coalesce(scores.c.score, 0).desc(), Clan.id.desc())
            .limit(limit)
        )
    ).all()
    return [Row(0, cid, name, int(s), int(n)) for cid, name, s, n in rows]


# --- changes ---------------------------------------------------------------------------------
async def create(session: AsyncSession, user: User, raw_name: str, key: str, now: datetime) -> Clan:
    """A new clan with the player as its owner, for CLAN_CREATE_PRICE coins (once per key)."""
    name = clean_name(raw_name)
    await lock_user(session, user.id)
    if await membership(session, user.id):
        raise AlreadyDone("Вы уже в клане. Чтобы создать свой, сначала выйдите из него.")
    await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": CREATE_LOCK})
    taken = await session.scalar(select(Clan.id).where(func.lower(Clan.name) == name.lower()))
    if taken:
        raise GameError("Такое название уже занято. Придумайте другое.")
    if not await change_coins(
        session, user.id, -economy.CLAN_CREATE_PRICE, "clan", f"clan:create:{key}"
    ):
        raise AlreadyDone("Этот клан уже создаётся.")
    clan = Clan(name=name, owner_id=user.id, invite=secrets.token_hex(5), is_open=True)
    session.add(clan)
    await session.flush()
    session.add(ClanMember(user_id=user.id, clan_id=clan.id, role="owner", joined_at=now))
    await session.flush()
    return clan


def rejoin_at(user: User) -> datetime | None:
    if user.clan_left_at is None:
        return None
    return user.clan_left_at + timedelta(hours=economy.CLAN_REJOIN_HOURS)


async def join(
    session: AsyncSession, user: User, clan_id: int, now: datetime, invite: str | None = None
) -> Clan:
    """Join a clan: an open one from the list, any one with its invite code."""
    fresh = await lock_user(session, user.id)
    if await membership(session, user.id):
        raise AlreadyDone("Вы уже в клане.")
    until = rejoin_at(fresh)
    if until is not None and now < until:
        raise GameError(
            "После выхода из клана нужно подождать сутки. Вступить можно с "
            f"{until + timedelta(hours=3):%d.%m %H:%M} МСК."
        )
    if frozen(now):
        raise GameError("Последние сутки сезона вступить в клан нельзя — дождитесь итогов.")
    clan = await session.scalar(select(Clan).where(Clan.id == clan_id).with_for_update())
    if clan is None:
        raise NotFound("Клан не найден — возможно, его распустили.")
    if not clan.is_open and invite != clan.invite:
        raise Forbidden("Клан закрыт: вступить можно только по ссылке-приглашению.")
    if await member_count(session, clan.id) >= economy.CLAN_MAX_MEMBERS:
        raise GameError(f"В клане уже {economy.CLAN_MAX_MEMBERS} игроков — мест нет.")
    session.add(ClanMember(user_id=user.id, clan_id=clan.id, role="member", joined_at=now))
    await session.flush()
    return clan


async def _owned(session: AsyncSession, user: User) -> Clan:
    """The clan of its owner, locked; else Forbidden."""
    found = await membership(session, user.id)
    if found is None:
        raise NotFound("Вы не в клане.")
    clan, member = found
    if member.role != "owner":
        raise Forbidden("Это может только глава клана.")
    return await session.scalar(select(Clan).where(Clan.id == clan.id).with_for_update())


async def leave(session: AsyncSession, user: User, now: datetime) -> tuple[str, bool]:
    """Leave the clan. The owner of a clan with other members hands the role over first; the
    owner alone dissolves it. Returns (clan name, dissolved)."""
    fresh = await lock_user(session, user.id)
    found = await membership(session, user.id)
    if found is None:
        raise NotFound("Вы не в клане.")
    clan, member = found
    clan = await session.scalar(select(Clan).where(Clan.id == clan.id).with_for_update())
    others = await member_count(session, clan.id) - 1
    if member.role == "owner" and others > 0:
        raise Forbidden("Сначала передайте роль главы другому игроку (кнопка у его имени).")
    name = clan.name
    await session.execute(delete(ClanMember).where(ClanMember.user_id == user.id))
    fresh.clan_left_at = now
    if member.role == "owner":
        await session.delete(clan)
    await session.flush()
    return name, member.role == "owner"


async def kick(session: AsyncSession, owner: User, target_id: int) -> str:
    """The owner removes a member. Returns the member's name."""
    clan = await _owned(session, owner)
    if target_id == owner.id:
        raise GameError("Себя исключить нельзя — можно выйти из клана.")
    member = await session.get(ClanMember, target_id, with_for_update=True)
    if member is None or member.clan_id != clan.id:
        raise NotFound("Этого игрока уже нет в клане.")
    await session.delete(member)
    target = await session.get(User, target_id)
    from hockey_bot.game import notices

    await notices.push(session, target_id, "clan_kicked", clan=clan.name)
    await session.flush()
    return target.display_name if target else "Игрок"


async def transfer(session: AsyncSession, owner: User, target_id: int) -> str:
    """The owner makes another member the owner. Returns the new owner's name."""
    clan = await _owned(session, owner)
    if target_id == owner.id:
        raise AlreadyDone("Вы уже глава клана.")
    member = await session.get(ClanMember, target_id, with_for_update=True)
    if member is None or member.clan_id != clan.id:
        raise NotFound("Этого игрока уже нет в клане.")
    old = await session.get(ClanMember, owner.id, with_for_update=True)
    old.role = "member"
    member.role = "owner"
    clan.owner_id = target_id
    from hockey_bot.game import notices

    await notices.push(session, target_id, "clan_owner", clan=clan.name)
    await session.flush()
    target = await session.get(User, target_id)
    return target.display_name if target else "Игрок"


async def set_open(session: AsyncSession, owner: User, is_open: bool) -> Clan:
    clan = await _owned(session, owner)
    clan.is_open = is_open
    return clan


async def new_invite(session: AsyncSession, owner: User) -> Clan:
    """A new invite code: the old link stops working."""
    clan = await _owned(session, owner)
    clan.invite = secrets.token_hex(5)
    return clan


async def rename(session: AsyncSession, clan_id: int, raw_name: str) -> tuple[str, str]:
    """Admin: a new name (an offensive one). Returns (old, new)."""
    name = clean_name(raw_name)
    await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": CREATE_LOCK})
    clan = await session.scalar(select(Clan).where(Clan.id == clan_id).with_for_update())
    if clan is None:
        raise NotFound("Клан не найден.")
    taken = await session.scalar(
        select(Clan.id).where(func.lower(Clan.name) == name.lower(), Clan.id != clan_id)
    )
    if taken:
        raise GameError("Такое название уже занято.")
    old, clan.name = clan.name, name
    return old, name


# --- matches ---------------------------------------------------------------------------------
async def on_match(
    session: AsyncSession, user: User, opponent: User, *, won: bool, now: datetime
) -> int | None:
    """Points of a rewarded ranked/tournament match for the player's clan (caller checks the
    mode and that the match is paid once). Returns the points added, or None."""
    season = season_at(now)
    if season is None or user.is_bot:
        return None
    clan_id = await session.scalar(select(ClanMember.clan_id).where(ClanMember.user_id == user.id))
    if clan_id is None:
        return None
    if not opponent.is_bot:
        their = await session.scalar(
            select(ClanMember.clan_id).where(ClanMember.user_id == opponent.id)
        )
        if their == clan_id:
            return None
    points = economy.CLAN_POINTS[(won, not opponent.is_bot)]
    if points <= 0:
        return None
    stmt = insert(ClanPoints).values(
        season=season.code, clan_id=clan_id, user_id=user.id, points=points, updated_at=now
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["season", "clan_id", "user_id"],
            set_={"points": ClanPoints.points + points, "updated_at": now},
        )
    )
    return points


# --- results ---------------------------------------------------------------------------------
def prize_of(place: int, score: int) -> tuple[tuple[str, object], ...]:
    for first, last, rewards in economy.CLAN_PRIZES:
        if first <= place <= last:
            return rewards
    if score >= economy.CLAN_SEASON_MIN_SCORE:
        return economy.CLAN_TAKING_PART
    return ()


async def finish(session: AsyncSession, now: datetime) -> int:
    """Pay every ended season once. Returns the number of members paid."""
    paid = 0
    for season in SEASONS:
        if now < season.end:
            continue
        done = await session.execute(
            insert(AppSetting)
            .values(key=f"clans:settled:{season.code}", value={"at": now.isoformat()})
            .on_conflict_do_nothing(index_elements=["key"])
            .returning(AppSetting.key)
        )
        if done.first() is None:
            continue
        paid += await _settle(session, season)
    return paid


async def _settle(session: AsyncSession, season: Season) -> int:
    from hockey_bot.game import loot, notices

    paid = 0
    for row in await table(session, season.code):
        rewards = prize_of(row.place, row.score)
        if not rewards:
            continue
        counted = (
            await session.execute(
                select(User, ClanPoints.points)
                .join(ClanPoints, ClanPoints.user_id == User.id)
                .join(
                    ClanMember,
                    (ClanMember.user_id == User.id) & (ClanMember.clan_id == row.clan_id),
                )
                .where(
                    ClanPoints.season == season.code,
                    ClanPoints.clan_id == row.clan_id,
                    ClanPoints.points >= economy.CLAN_MIN_POINTS,
                    User.is_bot.is_(False),
                    User.is_banned.is_(False),
                )
                .order_by(User.id)
            )
        ).all()
        for user, _points in counted:
            given = []
            for n, (kind, value) in enumerate(rewards):
                got = await loot.grant(session, user, kind, value, f"clan:{season.code}:{n}")
                if got:
                    given.append(got.text)
            if given:
                paid += 1
                await notices.push(
                    session,
                    user.id,
                    "clan_result",
                    season=season.title,
                    clan=row.name,
                    place=row.place,
                    score=row.score,
                    prize=given,
                )
    return paid
