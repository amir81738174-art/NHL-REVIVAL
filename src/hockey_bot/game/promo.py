"""Promo codes of bloggers: each code gives one Promo card, once per account, while it has
activations left (economy.PROMO_CODES).

The count of activations of a code lives in app_settings ("promo:used:<CODE>") and is changed
under a row lock, so the limit holds with simultaneous presses. A player who opens the link
before choosing a side gets the card right after the side choice ("promo:wait:<user id>").
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from hockey_bot.db.models import AppSetting, RewardGrant, User
from hockey_bot.game import economy, loot
from hockey_bot.game.errors import AlreadyDone, GameError, NotFound
from hockey_bot.game.ledger import grant_once

PREFIX = "p_"
INPUT_MINUTES = 10  # after «Промокоды» the next text message is taken as a code


def normalize(code: str) -> str:
    return "".join(ch for ch in code.strip().upper() if ch.isascii() and ch.isalnum())


def parse(start_payload: str) -> str | None:
    """The code of a start link t.me/<bot>?start=p_<CODE>, else None."""
    return normalize(start_payload[len(PREFIX) :]) if start_payload.startswith(PREFIX) else None


def link(bot_username: str, code: str) -> str:
    return f"https://t.me/{bot_username}?start={PREFIX}{code}"


def _spec(code: str) -> dict:
    spec = economy.PROMO_CODES.get(code)
    if spec is None:
        raise NotFound("Такого промокода нет. Проверьте, как он написан.")
    return spec


async def _used(session: AsyncSession, code: str, lock: bool = False) -> int:
    key = f"promo:used:{code}"
    if lock:
        await session.execute(
            insert(AppSetting).values(key=key, value={"n": 0}).on_conflict_do_nothing()
        )
        row = await session.get(AppSetting, key, with_for_update=True)
    else:
        row = await session.get(AppSetting, key)
    return int(row.value.get("n", 0)) if row else 0


async def redeem(session: AsyncSession, user: User, raw_code: str, now: datetime) -> str:
    """Give the card of the code. Raises GameError with the reason for the player."""
    code = normalize(raw_code)
    spec = _spec(code)
    if spec.get("until") and now >= datetime.fromisoformat(spec["until"]):
        raise GameError("Срок этого промокода закончился.")
    if user.side is None:
        raise GameError("Сначала выберите сторону, затем введите промокод ещё раз.")
    used = await _used(session, code, lock=True)  # the lock serialises activations of a code
    key = f"promo:{code}"
    if await session.scalar(
        select(RewardGrant.id).where(RewardGrant.user_id == user.id, RewardGrant.source_key == key)
    ):
        raise AlreadyDone("Вы уже активировали этот промокод.")
    if used >= spec["limit"]:
        raise GameError(f"Промокод закончился: все {spec['limit']} активаций разобраны.")
    if not await grant_once(session, user.id, key):
        raise AlreadyDone("Вы уже активировали этот промокод.")
    row = await session.get(AppSetting, f"promo:used:{code}")
    row.value = {"n": used + 1}
    got = await loot.grant(session, user, "template", (spec["card"], 0), key)
    return got.text if got else spec["card"]


async def remember(session: AsyncSession, user_id: int, code: str) -> None:
    """A code from the start link of a player who has not chosen a side yet."""
    stmt = insert(AppSetting).values(key=f"promo:wait:{user_id}", value={"code": code})
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


async def redeem_waiting(session: AsyncSession, user: User, now: datetime) -> str | None:
    """After the side choice: the remembered code, if any. Returns the reward or the reason."""
    key = f"promo:wait:{user.id}"
    row = await session.get(AppSetting, key)
    if row is None:
        return None
    code = row.value.get("code", "")
    await session.execute(delete(AppSetting).where(AppSetting.key == key))
    try:
        return "Промокод: " + await redeem(session, user, code, now)
    except GameError as exc:
        return exc.message


async def ask(session: AsyncSession, user_id: int, now: datetime) -> None:
    """The player opened «Промокоды»: his next text message is a code."""
    stmt = insert(AppSetting).values(key=f"promo:input:{user_id}", value={"at": now.isoformat()})
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


async def asking(session: AsyncSession, user_id: int, now: datetime) -> bool:
    row = await session.get(AppSetting, f"promo:input:{user_id}")
    if row is None:
        return False
    return now - datetime.fromisoformat(row.value["at"]) < timedelta(minutes=INPUT_MINUTES)


async def stop_asking(session: AsyncSession, user_id: int) -> None:
    await session.execute(delete(AppSetting).where(AppSetting.key == f"promo:input:{user_id}"))


@dataclass(frozen=True, slots=True)
class CodeStats:
    code: str
    blogger: str
    card: str
    used: int
    limit: int
    until: str | None


async def stats(session: AsyncSession) -> list[CodeStats]:
    out = []
    for code, spec in economy.PROMO_CODES.items():
        out.append(
            CodeStats(
                code,
                spec.get("blogger", ""),
                spec["card"],
                await _used(session, code),
                spec["limit"],
                spec.get("until"),
            )
        )
    return out
