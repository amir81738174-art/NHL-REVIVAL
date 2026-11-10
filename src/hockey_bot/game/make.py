"""FACEOFF MAKE: design contests of the players.

The contests are listed in economy.MAKE_CONTESTS (one at a time). While a contest is open a
player sends up to MAKE_MAX_WORKS pictures; he can delete his own work to free a place. Admins
take a work down (it keeps its place: the limit cannot be got round) or pick the winner; the
prize card is drawn by hand. The section
keeps showing a contest for MAKE_REVIEW_DAYS after its end, with the result.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, MakeEntry, User
from hockey_bot.game import economy
from hockey_bot.game.errors import GameError, NotFound

SHOWN = ("active", "winner")  # works the gallery shows
COUNTED = ("active", "winner", "removed")  # works that take one of the player's places


def _start(c: dict) -> datetime:
    return datetime.fromisoformat(c["start"])


def _end(c: dict) -> datetime:
    return datetime.fromisoformat(c["end"])


def current(now: datetime | None = None) -> dict | None:
    """The contest shown now: open, or ended less than MAKE_REVIEW_DAYS ago; else None."""
    now = now or datetime.now(UTC)
    review = timedelta(days=economy.MAKE_REVIEW_DAYS)
    shown = [c for c in economy.MAKE_CONTESTS if _start(c) <= now < _end(c) + review]
    return max(shown, key=_start) if shown else None


def by_key(key: str) -> dict:
    for c in economy.MAKE_CONTESTS:
        if c["key"] == key:
            return c
    raise NotFound("Конкурс не найден.")


def is_open(contest: dict | None, now: datetime | None = None) -> bool:
    now = now or datetime.now(UTC)
    return contest is not None and _start(contest) <= now < _end(contest)


def deadline(contest: dict) -> str:
    """The last day for works, Moscow time: «30.11» when the end is at 00:00 MSK of the next day,
    else the day and the hour, «13.11 12:00 МСК»."""
    end = _end(contest) + timedelta(hours=3)
    if end.hour == 0 and end.minute == 0:
        return (end - timedelta(seconds=1)).strftime("%d.%m")
    return end.strftime("%d.%m %H:%M") + " МСК"


def until_phrase(contest: dict) -> str:
    """«до 30.11 включительно» for a whole last day, «до 13.11 12:00 МСК» for an hour."""
    when = deadline(contest)
    return f"до {when}" if "МСК" in when else f"до {when} включительно"


@dataclass(frozen=True, slots=True)
class View:
    contest: dict | None
    open: bool
    entries: int  # works in the gallery
    mine: list[MakeEntry]  # the player's works, deleted ones left out
    winners: list[str]  # names of the winners, once picked

    @property
    def used(self) -> int:
        return sum(1 for e in self.mine if e.status in COUNTED)

    @property
    def can_send(self) -> bool:
        return self.open and self.used < economy.MAKE_MAX_WORKS


async def view(session: AsyncSession, user_id: int, now: datetime) -> View:
    contest = current(now)
    if contest is None:
        return View(None, False, 0, [], [])
    key = contest["key"]
    count = await session.scalar(
        select(func.count()).where(MakeEntry.contest == key, MakeEntry.status.in_(SHOWN))
    )
    mine = await mine_of(session, key, user_id)
    names = await session.scalars(
        select(User.display_name)
        .join(MakeEntry, MakeEntry.user_id == User.id)
        .where(MakeEntry.contest == key, MakeEntry.status == "winner")
        .order_by(MakeEntry.id)
    )
    return View(contest, is_open(contest, now), count or 0, mine, list(dict.fromkeys(names)))


async def mine_of(session: AsyncSession, key: str, user_id: int) -> list[MakeEntry]:
    rows = await session.scalars(
        select(MakeEntry)
        .where(
            MakeEntry.contest == key, MakeEntry.user_id == user_id, MakeEntry.status != "deleted"
        )
        .order_by(MakeEntry.id)
    )
    return list(rows)


# --- waiting for the picture -------------------------------------------------------------------
def _input_key(user_id: int) -> str:
    return f"make:input:{user_id}"


async def ask(session: AsyncSession, user_id: int, now: datetime) -> None:
    """The player pressed «Отправить работу»: his next pictures are works."""
    stmt = insert(AppSetting).values(key=_input_key(user_id), value={"at": now.isoformat()})
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


async def asking(session: AsyncSession, user_id: int, now: datetime) -> bool:
    row = await session.get(AppSetting, _input_key(user_id))
    if row is None:
        return False
    started = datetime.fromisoformat(row.value["at"])
    return now - started < timedelta(minutes=economy.MAKE_INPUT_MINUTES)


async def stop_asking(session: AsyncSession, user_id: int) -> None:
    await session.execute(delete(AppSetting).where(AppSetting.key == _input_key(user_id)))


# --- works -----------------------------------------------------------------------------------
async def submit(
    session: AsyncSession, user: User, photo_id: str, file_id: str, now: datetime
) -> tuple[MakeEntry, int]:
    """Save a new work of the player in the open contest. The caller holds the player's row lock
    (two pictures at once cannot both take the last place). Returns (entry, works used now)."""
    contest = current(now)
    if not is_open(contest, now):
        raise GameError("Сейчас приём работ закрыт.")
    key = contest["key"]
    used = await session.scalar(
        select(func.count()).where(
            MakeEntry.contest == key,
            MakeEntry.user_id == user.id,
            MakeEntry.status.in_(COUNTED),
        )
    )
    if (used or 0) >= economy.MAKE_MAX_WORKS:
        raise GameError(
            f"У вас уже {economy.MAKE_MAX_WORKS} работ. Удалите одну в «Мои работы», "
            "чтобы прислать новую."
        )
    entry = MakeEntry(contest=key, user_id=user.id, photo_id=photo_id, file_id=file_id)
    session.add(entry)
    await session.flush()
    return entry, (used or 0) + 1


async def delete_own(session: AsyncSession, user_id: int, entry_id: int, now: datetime) -> None:
    """The author deletes his work while the contest takes works; its place is free again."""
    entry = await session.get(MakeEntry, entry_id, with_for_update=True)
    if entry is None or entry.user_id != user_id or entry.status == "deleted":
        raise NotFound("Работа не найдена.")
    if entry.status != "active":
        raise GameError("Эту работу удалить нельзя.")
    if not is_open(by_key(entry.contest), now):
        raise GameError("Приём работ закрыт — удалять работы уже нельзя.")
    entry.status, entry.updated_at = "deleted", now


async def gallery(session: AsyncSession, key: str) -> list[tuple[MakeEntry, str]]:
    """Works of a contest in the order they came, with the authors' names."""
    rows = await session.execute(
        select(MakeEntry, User.display_name)
        .join(User, User.id == MakeEntry.user_id)
        .where(MakeEntry.contest == key, MakeEntry.status.in_(SHOWN))
        .order_by(MakeEntry.id)
    )
    return [(entry, name) for entry, name in rows.all()]


async def _entry(session: AsyncSession, entry_id: int) -> MakeEntry:
    entry = await session.get(MakeEntry, entry_id, with_for_update=True)
    if entry is None:
        raise NotFound("Работа не найдена.")
    return entry


async def remove(session: AsyncSession, admin_tg_id: int, entry_id: int) -> MakeEntry:
    """An admin takes a work down; the player cannot send another one to this contest."""
    from hockey_bot.game.admin import audit

    entry = await _entry(session, entry_id)
    if entry.status in ("removed", "deleted"):
        raise GameError("Эта работа уже снята.")
    entry.status = "removed"
    await audit(session, admin_tg_id, "make_remove", entry.user_id, {"entry": entry.id})
    return entry


async def pick_winner(
    session: AsyncSession, admin_tg_id: int, entry_id: int
) -> tuple[MakeEntry, User, bool]:
    """An admin picks a winner. Returns (entry, author, newly picked); a repeat changes nothing."""
    from hockey_bot.game.admin import audit

    entry = await _entry(session, entry_id)
    if entry.status in ("removed", "deleted"):
        raise GameError("Эта работа снята — победителем её сделать нельзя.")
    fresh = entry.status != "winner"
    if fresh:
        entry.status = "winner"
        await audit(session, admin_tg_id, "make_winner", entry.user_id, {"entry": entry.id})
    return entry, await session.get(User, entry.user_id), fresh


async def pay_participants(session: AsyncSession, now: datetime) -> int:
    """After a contest with «participation_coins» ends: every player whose work stayed in the
    gallery (not taken down by an admin) gets the coins once. Returns the players paid now."""
    from hockey_bot.game import notices
    from hockey_bot.game.ledger import change_coins

    paid = 0
    for contest in economy.MAKE_CONTESTS:
        coins = int(contest.get("participation_coins") or 0)
        if not coins or now < _end(contest):
            continue
        key = contest["key"]
        users = (
            await session.scalars(
                select(MakeEntry.user_id)
                .where(MakeEntry.contest == key, MakeEntry.status.in_(SHOWN))
                .distinct()
            )
        ).all()
        for user_id in users:
            if await change_coins(session, user_id, coins, "make", f"make:{key}:part"):
                await notices.push(
                    session, user_id, "make_part", title=contest["title"], coins=coins
                )
                paid += 1
    return paid
