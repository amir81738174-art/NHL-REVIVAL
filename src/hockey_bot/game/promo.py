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


@dataclass(frozen=True, slots=True)
class Redeemed:
    text: str  # the card as the reward line
    template_id: str
    slot: str | None  # where the card went into the line, None if the line is stronger there


async def _place(session: AsyncSession, user_id: int, card_id: int) -> str | None:
    """Put the new card into the weakest fitting slot of the line if it is stronger there."""
    from hockey_bot.game import cards
    from hockey_bot.sim.types import SLOTS

    card = await cards.get_card(session, user_id, card_id)
    lineup = await cards.get_lineup(session, user_id)

    def native(slot: str) -> bool:
        return slot == card.position or (card.position == "D" and slot in ("LD", "RD"))

    # the player's own position first (no off-position penalty), the weakest slot first
    fitting = sorted(
        (s for s in SLOTS if cards.slot_accepts(s, card.position)),
        key=lambda s: (not native(s), lineup[s].ovr if s in lineup else -1),
    )
    for slot in fitting:
        if slot not in lineup or lineup[slot].ovr < card.ovr:
            await cards.set_slot(session, user_id, slot, card_id)
            return slot
    return None


async def redeem(session: AsyncSession, user: User, raw_code: str, now: datetime) -> Redeemed:
    """Give the card of the code and put it into the line if it is stronger there.
    Raises GameError with the reason for the player."""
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
    slot = await _place(session, user.id, got.card_id) if got and got.card_id else None
    return Redeemed(got.text if got else spec["card"], spec["card"], slot)


async def remember(session: AsyncSession, user_id: int, code: str) -> None:
    """A code from the start link of a player who has not chosen a side yet."""
    stmt = insert(AppSetting).values(key=f"promo:wait:{user_id}", value={"code": normalize(code)})
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["key"], set_={"value": stmt.excluded.value})
    )


async def take_waiting(session: AsyncSession, user_id: int) -> str | None:
    """After the side choice: the code remembered from the start link (once), or None."""
    key = f"promo:wait:{user_id}"
    row = await session.get(AppSetting, key)
    if row is None:
        return None
    await session.execute(delete(AppSetting).where(AppSetting.key == key))
    return row.value.get("code") or None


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
