"""FACEOFF MAKE: design contests of the players.

The contests are listed in economy.MAKE_CONTESTS (one at a time). While a contest is open a
player sends one picture as his work; a new picture replaces the old one. Admins take a work
down (it cannot be sent again) or pick the winner; the prize card is drawn by hand. The section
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
    """The last day for works, Moscow time (the end is at 00:00 MSK of the next day)."""
    return (_end(contest) + timedelta(hours=3) - timedelta(seconds=1)).strftime("%d.%m")


@dataclass(frozen=True, slots=True)
class View:
    contest: dict | None
    open: bool
    entries: int  # works in the gallery
    mine: MakeEntry | None
    winners: list[str]  # names of the winners, once picked


async def view(session: AsyncSession, user_id: int, now: datetime) -> View:
    contest = current(now)
    if contest is None:
        return View(None, False, 0, None, [])
    key = contest["key"]
    count = await session.scalar(
        select(func.count()).where(MakeEntry.contest == key, MakeEntry.status.in_(SHOWN))
    )
    mine = await session.scalar(
        select(MakeEntry).where(MakeEntry.contest == key, MakeEntry.user_id == user_id)
    )
    names = await session.scalars(
        select(User.display_name)
        .join(MakeEntry, MakeEntry.user_id == User.id)
        .where(MakeEntry.contest == key, MakeEntry.status == "winner")
        .order_by(MakeEntry.id)
    )
    return View(contest, is_open(contest, now), count or 0, mine, list(names))


# --- waiting for the picture -------------------------------------------------------------------
def _input_key(user_id: int) -> str:
    return f"make:input:{user_id}"


async def ask(session: AsyncSession, user_id: int, now: datetime) -> None:
    """The player pressed «Отправить работу»: his next picture is the work."""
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
) -> tuple[MakeEntry, bool]:
    """Save the player's work in the open contest. Returns (entry, replaced an older one)."""
    contest = current(now)
    if not is_open(contest, now):
        raise GameError("Сейчас приём работ закрыт.")
    key = contest["key"]
    old = await session.scalar(
        select(MakeEntry)
        .where(MakeEntry.contest == key, MakeEntry.user_id == user.id)
        .with_for_update()
    )
    if old is not None and old.status == "removed":
        raise GameError("Ваша работа снята модератором, отправить новую нельзя.")
    if old is not None and old.status == "winner":
        raise GameError("Ваша работа уже победила — менять её нельзя.")
    if old is not None:
        old.photo_id, old.file_id, old.updated_at = photo_id, file_id, now
        await session.flush()
        return old, True
    entry = MakeEntry(contest=key, user_id=user.id, photo_id=photo_id, file_id=file_id)
    session.add(entry)
    await session.flush()
    return entry, False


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
    if entry.status == "removed":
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
    if entry.status == "removed":
        raise GameError("Эта работа снята — победителем её сделать нельзя.")
    fresh = entry.status != "winner"
    if fresh:
        entry.status = "winner"
        await audit(session, admin_tg_id, "make_winner", entry.user_id, {"entry": entry.id})
    return entry, await session.get(User, entry.user_id), fresh
